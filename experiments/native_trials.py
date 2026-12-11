"""Repeated trials and GIL source attribution for the native records in native-trace.json.

native_trace.py captures one run of each native probe. This script answers two follow-up
questions with more than one run:

  1. How much do the timing and count results vary from run to run? Each configuration is
     repeated (--trials, default 15 for timing, 7 for traced runs), configurations are
     interleaved so that slow drift on a shared machine affects all of them, and the JSON
     keeps every trial plus median, quartiles, minimum and maximum.
  2. Which lines of Python/ceval_gil.c issue the futex calls seen in A22? strace -k on the
     debug interpreter (which has symbols) names the CPython function that made each futex
     call; GDB reads gil->switch_number at two markers in an untraced run, which counts
     actual GIL ownership changes without stopping the threads in between.

Usage (Ubuntu 24.04 / Linux Mint 22 with python3.12; python3.12-dbg, strace and gdb optional):

    python3 experiments/native_trials.py --out /tmp/native-trials.json

Probes whose tool or interpreter is missing are written with status "skipped" and a reason.
Every run uses a fresh temporary directory and a minimal environment; nothing is installed.
"""
from __future__ import annotations

import argparse
import collections
import json
import os
from pathlib import Path
import random
import re
import shutil
import statistics
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
import native_trace as nt  # noqa: E402  (shared helpers: environment, strace parsing, allocator script)

ROOT = nt.ROOT
SCHEMA = 'python-lab-native-trials-v1'
LABEL = 'Measured execution (ASSISTANT_RUN)'

GIL_SCRIPT = r'''
import json, os, resource, sys, threading, time
threads, interval, work = int(sys.argv[1]), float(sys.argv[2]), int(sys.argv[3])
sys.setswitchinterval(interval)
def spin(n):
    x = 0
    for _ in range(n):
        x += 1
workers = [threading.Thread(target=spin, args=(work // threads,)) for _ in range(threads)]
r0 = resource.getrusage(resource.RUSAGE_SELF)
os.getppid()  # marker: work starts
t0 = time.perf_counter(); c0 = time.process_time()
for w in workers: w.start()
for w in workers: w.join()
wall = time.perf_counter() - t0; cpu = time.process_time() - c0
os.getppid()  # marker: work ends
r1 = resource.getrusage(resource.RUSAGE_SELF)
print(json.dumps({'wall_s': wall, 'cpu_s': cpu, 'cpu_over_wall': cpu / wall,
                  'voluntary_ctx_switches_during_work': r1.ru_nvcsw - r0.ru_nvcsw,
                  'involuntary_ctx_switches_during_work': r1.ru_nivcsw - r0.ru_nivcsw}))
'''

# CPython functions in Python/ceval_gil.c and Python/thread_pthread.h that can reach a futex.


def summary(values):
    values = sorted(v for v in values if v is not None)
    if not values:
        return None
    q = statistics.quantiles(values, n=4, method='inclusive') if len(values) > 1 else [values[0]] * 3
    return {'n': len(values), 'median': statistics.median(values), 'p25': q[0], 'p75': q[2],
            'min': values[0], 'max': values[-1]}


def rounded(obj, digits=4):
    if isinstance(obj, float):
        return round(obj, digits)
    if isinstance(obj, dict):
        return {k: rounded(v, digits) for k, v in obj.items()}
    if isinstance(obj, list):
        return [rounded(v, digits) for v in obj]
    return obj


def host_facts():
    facts = {'kernel': os.uname().release, 'machine': os.uname().machine, 'online_cpus': os.cpu_count(),
             'sched_affinity_cpus': len(os.sched_getaffinity(0)) if hasattr(os, 'sched_getaffinity') else None,
             'libc': os.confstr('CS_GNU_LIBC_VERSION') if hasattr(os, 'confstr') else None}
    try:
        model = [l.split(':', 1)[1].strip() for l in Path('/proc/cpuinfo').read_text().splitlines() if l.startswith('model name')]
        facts['cpu_model'] = model[0] if model else None
    except OSError:
        facts['cpu_model'] = None
    try:
        facts['ptrace_scope'] = Path('/proc/sys/kernel/yama/ptrace_scope').read_text().strip()
    except OSError:
        facts['ptrace_scope'] = None
    return facts


def loadavg():
    try:
        return Path('/proc/loadavg').read_text().split()[:3]
    except OSError:
        return None


# ---------------------------------------------------------------- 1. untraced GIL timing trials
GIL_CONFIGS = [('1-thread', 1, 0.005), ('2-threads', 2, 0.005), ('2-threads-0.5ms', 2, 0.0005), ('4-threads', 4, 0.005)]


def probe_gil_timing(rec, python, trials, work, seed):
    script = rec.workdir / 'gil.py'
    script.write_text(GIL_SCRIPT)
    order_rng = random.Random(seed)
    samples = collections.defaultdict(list)
    sequence = []
    load_before = loadavg()
    for round_no in range(trials):
        order = GIL_CONFIGS[:]
        order_rng.shuffle(order)
        for label, threads, interval in order:
            argv = [python, '-I', str(script), str(threads), str(interval), str(work)]
            code, out, err = nt.run(argv, rec.workdir, nt.minimal_env(rec.workdir))
            data = json.loads(out) if code == 0 and out.strip() else {'exit_code': code, 'stderr': err[-500:]}
            data['round'] = round_no
            samples[label].append(data)
            sequence.append(label)
    load_after = loadavg()
    stats = {}
    for label, threads, interval in GIL_CONFIGS:
        rows = samples[label]
        stats[label] = {'threads': threads, 'switch_interval_s': interval,
                        'wall_s': summary([r.get('wall_s') for r in rows]),
                        'cpu_over_wall': summary([r.get('cpu_over_wall') for r in rows]),
                        'voluntary_ctx_switches': summary([r.get('voluntary_ctx_switches_during_work') for r in rows]),
                        'involuntary_ctx_switches': summary([r.get('involuntary_ctx_switches_during_work') for r in rows])}
    base = stats['1-thread']['wall_s']
    comparisons = {}
    for label in ('2-threads', '2-threads-0.5ms', '4-threads'):
        other = stats[label]['wall_s']
        if base and other:
            comparisons[f'{label}_vs_1-thread'] = {
                'median_wall_ratio': other['median'] / base['median'],
                'ranges_overlap': not (other['min'] > base['max'] or other['max'] < base['min'])}
    a, b = stats['2-threads']['wall_s'], stats['2-threads-0.5ms']['wall_s']
    if a and b:
        comparisons['2-threads-0.5ms_vs_2-threads'] = {'median_wall_ratio': b['median'] / a['median'],
                                                        'ranges_overlap': not (b['min'] > a['max'] or b['max'] < a['min'])}
    rec.add(id='gil-timing-trials', question='How much do wall time, CPU/wall and context switches vary across repeated untraced runs, and do the A22 conclusions survive that variation?',
            changed_variable='thread count (1, 2, 4) and, for two threads, switch interval (5 ms, 0.5 ms); the same total work in every configuration',
            command=[python, '-I', 'gil.py', '<threads>', '<interval>', str(work)], cwd=rec.workdir, trials_per_config=trials,
            execution_order='configurations shuffled within each round (seeded) so that drift affects all of them',
            load_average_before=load_before, load_average_after=load_after,
            observations={'per_config': rounded(stats), 'comparisons': rounded(comparisons),
                          'trials': {k: rounded(v) for k, v in samples.items()}},
            limits=['Shared virtual machine: other tenants can take CPU time. Medians and quartiles are reported instead of single values; read ratios, not seconds.',
                    'cpu_over_wall is process CPU time (all threads) divided by elapsed time. A value near 1 shows that on average one CPU was busy; it does not by itself prove that two threads never ran at the same instant. The mutual exclusion is established by the source (gil->locked is set only under gil->mutex in take_gil).',
                    'Voluntary context switches come from getrusage(RUSAGE_SELF) deltas around the work and include every thread of the process, including the main thread blocked in join().'])
    return stats


# ---------------------------------------------------------------- 2. futex attribution with symbols
def frame_name(entry):
    found = re.search(r'\(([^)+]+)(?:\+0x[0-9a-f]+)?\)', entry)
    return found[1] if found else entry


FRAME = re.compile(r'^(?P<obj>\S+)\((?P<sym>[^)+]*)(?:\+0x[0-9a-f]+)?\) \[(?P<off>0x[0-9a-f]+)\]')


def load_base(binary):
    """Virtual address of the PT_LOAD segment with file offset 0 (0x400000 for a non-PIE EXEC, 0 for PIE).
    strace -k prints file offsets; adding this base gives the address addr2line expects."""
    code, out, err = nt.run(['readelf', '-lW', binary], '/', nt.minimal_env(Path('/tmp')))
    for line in out.splitlines():
        parts = line.split()
        if parts[:1] == ['LOAD'] and int(parts[1], 16) == 0:
            return int(parts[2], 16)
    return 0


def resolve_lines(binary, offsets):
    """Map return-address file offsets inside `binary` to (function, file:line) with addr2line.
    One is subtracted so that the address falls inside the call instruction, not after it."""
    offsets = sorted(set(offsets))
    if not offsets or not shutil.which('addr2line'):
        return {}
    base = load_base(binary)
    argv = ['addr2line', '-f', '-e', binary] + [hex(base + int(o, 16) - 1) for o in offsets]
    code, out, err = nt.run(argv, '/', nt.minimal_env(Path('/tmp')))
    lines = out.splitlines()
    result = {}
    for i, off in enumerate(offsets):
        func, where = (lines[2 * i], lines[2 * i + 1]) if 2 * i + 1 < len(lines) else ('??', '??:0')
        where = re.sub(r'^.*/(Python|Modules|Objects|Include)/', r'\1/', where.split(' ')[0])
        result[off] = (func, where)
    return result


def frames_of(call):
    out = []
    for entry in call['stack']:
        m = FRAME.match(entry)
        if m:
            out.append((os.path.basename(m['obj']), m['sym'], m['off']))
    return out


def classify_futex(call, interpreter_basename, lines):
    """Key a futex call by the first ceval_gil.c source line on its stack (else the first interpreter
    frame), and by the libc function the interpreter called (the exported name nearest to it)."""
    frames = frames_of(call)
    first_index = next((i for i, f in enumerate(frames) if f[0] == interpreter_basename), None)
    if first_index is None:
        return {'site': '(no interpreter frame)', 'libc_entry': None, 'chain': []}
    libc_entry = frames[first_index - 1][1] if first_index > 0 else None
    resolved = [lines.get(off, (sym, '?')) for obj, sym, off in frames[first_index:] if obj == interpreter_basename]
    gil = next(((fn, where) for fn, where in resolved if where.startswith('Python/ceval_gil.c')), None)
    site = f'{gil[1]} {gil[0]}' if gil else f'{resolved[0][1]} {resolved[0][0]}'
    return {'site': site, 'libc_entry': libc_entry, 'chain': [f'{fn} {where}' for fn, where in resolved[:4]]}


def futex_op(args):
    found = re.search(r'FUTEX_[A-Z_]+(?:\|FUTEX_CLOCK_REALTIME)?', args)
    return found[0] if found else '?'


def futex_result(call):
    if call['ret'].startswith('-'):
        return call['rest'].split(' ')[0] or call['ret']
    return 'ok'


def between_markers(calls):
    inside, marks, result = False, 0, []
    for call in calls:
        if call['name'] == 'getppid':
            marks += 1
            inside = marks == 1
            continue
        if inside:
            result.append(call)
    return result


parse_resumed = nt.parse_resumed  # moved to native_trace.py so both scripts parse traces the same way


def probe_futex_attribution(rec, debug, work, configs):
    script = rec.workdir / 'gil.py'
    script.write_text(GIL_SCRIPT)
    base = os.path.basename(debug)
    for label, threads, interval in configs:
        trace = rec.workdir / f'futex-k-{label}.strace'
        argv = nt.strace_argv(trace, ['-k', '-e', 'trace=futex,getppid']) + [debug, '-I', str(script), str(threads), str(interval), str(work)]
        code, out, err = nt.run(argv, rec.workdir, nt.minimal_env(rec.workdir), timeout=600)
        text = trace.read_text() if trace.exists() else ''
        joined = parse_resumed(text)
        calls = between_markers(nt.parse_strace(joined))
        futexes = [c for c in calls if c['name'] == 'futex']
        lines = resolve_lines(debug, [off for c in futexes for obj, sym, off in frames_of(c) if obj == base])
        table = collections.Counter()
        chains = {}
        address_owner = {}
        for c in futexes:
            info = classify_futex(c, base, lines)
            op = futex_op(c['args'])
            key = (info['site'], info['libc_entry'] or '-', op, futex_result(c))
            table[key] += 1
            chains.setdefault(key, info['chain'])
            uaddr = c['args'].split(',')[0]
            address_owner.setdefault(uaddr, collections.Counter())[info['site']] += 1
        rows = [{'source_site': k[0], 'libc_function_called': k[1], 'futex_op': k[2], 'result': k[3], 'count': n,
                 'interpreter_frames_innermost_first': chains[k]} for k, n in table.most_common()]
        addresses = {f'address_{i + 1}': dict(v.most_common()) for i, (_, v) in enumerate(sorted(address_owner.items(), key=lambda kv: -sum(kv[1].values())))}
        excerpt = '\n'.join(joined.splitlines()[:600]) + '\n'
        raw = rec.raw(f'futex-k-{label}.strace.txt', excerpt)
        timeouts = sum(r['count'] for r in rows if 'take_gil' in r['source_site'] and r['result'] == 'ETIMEDOUT')
        from_gil = sum(r['count'] for r in rows if 'ceval_gil.c' in r['source_site'])
        rec.add(id=f'gil-futex-attribution-{label}', interpreter='debug',
                question='Which CPython functions issue the futex calls made while two threads compete for the GIL?',
                changed_variable=f'{threads} threads, switch interval {interval * 1000:g} ms; strace -k names the caller of every futex call',
                command=argv, cwd=rec.workdir, stdout=out, stderr=err[-2000:], exit_code=code, expected_exit=0, raw_trace=raw,
                observations={'futex_calls_between_markers': len(futexes), 'by_caller': rows,
                              'take_gil_timed_waits_that_timed_out': timeouts, 'futex_calls_from_ceval_gil_c': from_gil,
                              'futex_addresses_by_user': addresses},
                limits=['The debug build (-Og, Py_DEBUG) runs the same ceval_gil.c but each bytecode is slower, so it reaches each eval-breaker check later and the counts are not release-build counts.',
                        'strace stops every traced thread at each system call; the counts describe the traced run only.',
                        'Only futex calls between the two getppid markers are counted; they include the main thread waiting in join() and taking the GIL back afterwards.',
                        'libc is stripped: names inside libc.so.6 other than exported ones (pthread_cond_timedwait, pthread_mutex_lock, sem_post) are nearest-symbol labels and are not used for classification.'])


# ---------------------------------------------------------------- 3. GIL switch_number read by GDB at two markers
GDB_SWITCH = '''set pagination off
set breakpoint pending on
break os_getppid_impl
commands
silent
printf "SWITCH %lu LOCKED %d\\n", _PyRuntime._main_interpreter.ceval.gil->switch_number, _PyRuntime._main_interpreter.ceval.gil->locked._value
continue
end
run
'''


def probe_switch_number(rec, debug, trials, work, configs):
    if not shutil.which('gdb'):
        rec.add(id='gil-switch-number-trials', status='skipped', reason='gdb not found')
        return
    script = rec.workdir / 'gil.py'
    script.write_text(GIL_SCRIPT)
    cmdfile = rec.workdir / 'switch.gdb'
    cmdfile.write_text(GDB_SWITCH)
    results = collections.defaultdict(list)
    rng = random.Random(7)
    for _ in range(trials):
        order = configs[:]
        rng.shuffle(order)
        for label, threads, interval in order:
            argv = ['gdb', '-batch', '-nx', '-x', str(cmdfile), '--args', debug, '-I', str(script), str(threads), str(interval), str(work)]
            code, out, err = nt.run(argv, rec.workdir, nt.minimal_env(rec.workdir), timeout=600)
            values = [int(v) for v in re.findall(r'^SWITCH (\d+)', out, re.M)]
            timing = None
            for line in out.splitlines():
                if line.startswith('{'):
                    try:
                        timing = json.loads(line)
                    except ValueError:
                        pass
            delta = values[1] - values[0] if len(values) >= 2 else None
            row = {'switches_during_work': delta, 'marker_values': values, 'gdb_exit': code}
            if timing:
                row['wall_s'] = timing['wall_s']
                row['switches_per_second'] = delta / timing['wall_s'] if delta is not None and timing['wall_s'] else None
                row['interval_count_in_wall_time'] = timing['wall_s'] / interval
            results[label].append(row)
    per = {}
    for label, threads, interval in configs:
        rows = results[label]
        per[label] = {'threads': threads, 'switch_interval_s': interval,
                      'switches_during_work': summary([r.get('switches_during_work') for r in rows]),
                      'switches_per_second': summary([r.get('switches_per_second') for r in rows]),
                      'wall_s_under_gdb': summary([r.get('wall_s') for r in rows]),
                      'interval_count_in_wall_time': summary([r.get('interval_count_in_wall_time') for r in rows])}
    rec.add(id='gil-switch-number-trials', interpreter='debug',
            question='How many times does GIL ownership actually change during the work, and how does that compare with wall time divided by the switch interval?',
            changed_variable='thread count and switch interval; gil->switch_number read at the two getppid markers only',
            command=['gdb', '-batch', '-nx', '-x', 'switch.gdb', '--args', debug, '-I', 'gil.py', '<threads>', '<interval>', str(work)],
            gdb_script=GDB_SWITCH, cwd=rec.workdir, trials_per_config=trials,
            observations={'per_config': rounded(per), 'trials': {k: rounded(v) for k, v in results.items()}},
            limits=['switch_number counts take_gil() calls in which the new holder differs from gil->last_holder (Python/ceval_gil.c, take_gil, label _ready); it does not count drops that the same thread immediately re-takes.',
                    'Read from the debug build: same ceval_gil.c, slower bytecode. GDB stops the process only at the two markers and at thread creation/exit events.',
                    'Thread start and join are inside the measured interval, so a few switches belong to starting and joining the threads.'])


# ---------------------------------------------------------------- 4. release futex counts, repeated
def probe_release_futex(rec, python, trials, work, configs):
    script = rec.workdir / 'gil.py'
    script.write_text(GIL_SCRIPT)
    per = collections.defaultdict(list)
    for t in range(trials):
        for label, threads, interval in configs:
            trace = rec.workdir / f'rel-futex-{label}-{t}.strace'
            argv = nt.strace_argv(trace, ['-e', 'trace=futex,getppid']) + [python, '-I', str(script), str(threads), str(interval), str(work)]
            code, out, err = nt.run(argv, rec.workdir, nt.minimal_env(rec.workdir), timeout=600)
            text = trace.read_text() if trace.exists() else ''
            calls = [c for c in between_markers(nt.parse_strace(parse_resumed(text))) if c['name'] == 'futex']
            kinds = collections.Counter(f"{futex_op(c['args'])} -> {futex_result(c)}" for c in calls)
            per[label].append({'total': len(calls), 'by_op_and_result': dict(kinds), 'exit_code': code})
            trace.unlink(missing_ok=True)
    stats = {}
    for label, threads, interval in configs:
        rows = per[label]
        keys = sorted({k for r in rows for k in r['by_op_and_result']})
        stats[label] = {'threads': threads, 'switch_interval_s': interval, 'total': summary([r['total'] for r in rows]),
                        'by_op_and_result': {k: summary([r['by_op_and_result'].get(k, 0) for r in rows]) for k in keys}}
    rec.add(id='gil-release-futex-trials', interpreter='release',
            question='How stable are the release-build futex counts reported in A22, and which futex operations and results make them up?',
            changed_variable='thread count and switch interval; strace without -k (the release binary has no symbols for GIL functions)',
            command=[python, '-I', 'gil.py', '<threads>', '<interval>', str(work)], cwd=rec.workdir, trials_per_config=trials,
            observations={'per_config': rounded(stats), 'trials': per},
            limits=['Tracing slows every futex call and so changes how many hand-offs happen; these are traced-run counts.',
                    'Without symbols the calls are grouped by operation and result only. The attribution to take_gil/drop_gil comes from the debug-build record with the same operation pattern.'])


# ---------------------------------------------------------------- 5. repeatability of startup and allocator counts
def probe_startup_repeat(rec, python, trials):
    variants = [('default', ['-I', '-c', 'pass']), ('frozen-off', ['-I', '-X', 'frozen_modules=off', '-c', 'pass']), ('no-site', ['-I', '-S', '-c', 'pass'])]
    per = {}
    for label, flags in variants:
        counts, pycs = [], []
        for t in range(trials):
            trace = rec.workdir / f'startup-{label}-{t}.strace'
            argv = nt.strace_argv(trace, []) + [python, *flags]
            code, out, err = nt.run(argv, rec.workdir, nt.minimal_env(rec.workdir))
            calls = nt.parse_strace(trace.read_text() if trace.exists() else '')
            counts.append(len(calls))
            pycs.append(sum(1 for p in nt.opened_paths(calls) if p['path'].endswith('.pyc') and p['ok']))
            trace.unlink(missing_ok=True)
        per[label] = {'syscalls': summary(counts), 'pyc_opened': summary(pycs), 'all_counts': counts}
    rec.add(id='startup-syscalls-repeat', interpreter='release', question='Are the startup system-call counts in A18 stable across runs?',
            changed_variable='none; the same three commands repeated', trials_per_config=trials, command=[python, '<flags>'], cwd=rec.workdir,
            observations={'per_variant': per},
            limits=['Counts depend on the filesystem, the installed distribution layout and the environment; they are stable on one machine, not universal constants.'])


def probe_allocator_repeat(rec, python, trials):
    script = rec.workdir / 'alloc.py'
    script.write_text(nt.ALLOC)
    rows = []
    for t in range(trials):
        trace = rec.workdir / f'alloc-{t}.strace'
        argv = nt.strace_argv(trace, ['-e', 'trace=mmap,munmap,brk,getppid']) + [python, *nt.ENV_FLAGS, str(script)]
        code, out, err = nt.run(argv, rec.workdir, nt.minimal_env(rec.workdir))
        calls = nt.parse_strace(trace.read_text() if trace.exists() else '')
        trace.unlink(missing_ok=True)
        phase, phases = 0, collections.defaultdict(list)
        for c in calls:
            if c['name'] == 'getppid':
                phase += 1
                continue
            phases[phase].append(c)
        arena = lambda c: c['name'] == 'mmap' and c['args'].startswith(f'NULL, {nt.ARENA_SIZE},') and 'MAP_ANONYMOUS' in c['args']
        data = json.loads(out) if code == 0 and out.strip() else {}
        rows.append({'arena_mmaps_small_phase': sum(1 for c in phases[1] if arena(c)),
                     'arena_munmaps_after_release': sum(1 for c in phases[4] if c['name'] == 'munmap' and c['args'].endswith(f', {nt.ARENA_SIZE}')),
                     'most_common_stride': next(iter(data.get('stride_counts', {}) or {}), None),
                     'max_per_16k_window': data.get('max_small_objects_per_16k_aligned_window')})
    keys = rows[0].keys() if rows else []
    rec.add(id='allocator-repeat', interpreter='release', interpreter_flags=nt.ENV_FLAGS,
            question='Which allocator observations in A21 are fixed by the allocator design, and which vary from run to run?',
            changed_variable='none; the allocator script from native_trace.py repeated', trials_per_config=trials,
            command=[python, *nt.ENV_FLAGS, 'alloc.py'], cwd=rec.workdir,
            observations={'summary': {k: summary([int(r[k]) for r in rows if r[k] is not None]) for k in keys}, 'trials': rows},
            limits=['Stride and per-window counts follow from size-class arithmetic; arena counts depend on how full the arenas left by startup are.'])


# ---------------------------------------------------------------- 6. parser check for the first A22 capture
def probe_parser_check(rec, python, work):
    """Count futex calls in one trace twice: complete lines only (the first A22 method) and with
    '<unfinished ...>' / '<... resumed>' pairs joined. With -f, a call that blocks while another
    thread makes a call is split over two lines; a parser that reads complete lines only drops it."""
    script = rec.workdir / 'gil.py'
    script.write_text(GIL_SCRIPT)
    trace = rec.workdir / 'parser-check.strace'
    argv = nt.strace_argv(trace, ['-e', 'trace=futex,getppid']) + [python, '-I', str(script), '2', '0.005', str(work)]
    code, out, err = nt.run(argv, rec.workdir, nt.minimal_env(rec.workdir), timeout=600)
    text = trace.read_text() if trace.exists() else ''
    complete_only = sum(1 for c in between_markers(nt.parse_strace(text)) if c['name'] == 'futex')
    joined = sum(1 for c in between_markers(nt.parse_strace(parse_resumed(text))) if c['name'] == 'futex')
    rec.add(id='gil-futex-parser-check', interpreter='release',
            question='Why are the futex totals in native-trace.json (gil-handoff-*) much lower than the repeated counts?',
            changed_variable='parser only; one trace of the 2-thread, 5 ms configuration read two ways',
            command=[python, '-I', 'gil.py', '2', '0.005', str(work)], cwd=rec.workdir, exit_code=code, expected_exit=0,
            observations={'futex_between_markers_complete_lines_only': complete_only,
                          'futex_between_markers_unfinished_and_resumed_joined': joined,
                          'unfinished_lines_in_trace': text.count('<unfinished ...>'),
                          'futex_lines_in_trace': text.count('futex(')},
            limits=['One traced run; the point is the ratio between the two parsers on the same text, not the totals.'])
    trace.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--release', default='/usr/bin/python3.12')
    parser.add_argument('--debug', default='/usr/bin/python3.12d')
    parser.add_argument('--trials', type=int, default=15, help='untraced timing trials per configuration')
    parser.add_argument('--traced-trials', type=int, default=7, help='traced or debugged trials per configuration')
    parser.add_argument('--seed', type=int, default=20261211)
    parser.add_argument('--out', default=str(ROOT / 'evidence' / 'native-trials.json'))
    parser.add_argument('--only', choices=['parser-check'], help='run one probe and replace its record in an existing --out file')
    args = parser.parse_args()
    out_json = Path(args.out).resolve()
    raw_dir = out_json.parent / 'native-trials'
    debug = args.debug if args.debug and Path(args.debug).exists() else None
    have = {name: shutil.which(name) for name in ('strace', 'gdb')}
    two = [('2-threads', 2, 0.005), ('2-threads-0.5ms', 2, 0.0005)]
    if args.only:
        with tempfile.TemporaryDirectory(prefix='native-trials-') as tmp:
            rec = nt.Recorder(out_json, raw_dir, Path(tmp).resolve())
            if not have['strace']:
                rec.add(id='gil-futex-parser-check', status='skipped', reason='strace not found')
            else:
                probe_parser_check(rec, args.release, 20_000_000)
            document = json.loads(out_json.read_text())
            for record in rec.records:
                record['evidence'] = LABEL
                record['captured_utc'] = time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())
                record['host'] = host_facts()
                document['records'] = [r for r in document['records'] if r.get('id') != record['id']] + [record]
            out_json.write_text(json.dumps(document, indent=1) + '\n')
        print(out_json)
        return
    with tempfile.TemporaryDirectory(prefix='native-trials-') as tmp:
        rec = nt.Recorder(out_json, raw_dir, Path(tmp).resolve())
        probe_gil_timing(rec, args.release, args.trials, 20_000_000, args.seed)
        if have['strace']:
            probe_release_futex(rec, args.release, args.traced_trials, 20_000_000, two)
            probe_startup_repeat(rec, args.release, args.traced_trials)
            probe_allocator_repeat(rec, args.release, args.traced_trials)
            probe_parser_check(rec, args.release, 20_000_000)
            if debug:
                probe_futex_attribution(rec, debug, 2_000_000, two)
            else:
                rec.add(id='gil-futex-attribution', status='skipped', reason='debug interpreter not found (Ubuntu/Mint package python3.12-dbg)')
        else:
            rec.add(id='strace-trials', status='skipped', reason='strace not found')
        if debug and have['gdb']:
            probe_switch_number(rec, debug, args.traced_trials, 2_000_000, [('1-thread', 1, 0.005)] + two)
        else:
            rec.add(id='gil-switch-number-trials', status='skipped', reason='gdb or debug interpreter not found')
        document = {'schema': SCHEMA, 'captured_utc': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()), 'host': host_facts(),
                    'tools': {'strace': nt.tool_version(['strace', '-V']), 'gdb': nt.tool_version(['gdb', '--version'])},
                    'interpreters': {'release': args.release, 'debug': debug},
                    'environment_policy': 'Each command ran with only PATH=/usr/bin:/bin, LANG=C.UTF-8, HOME=<temporary directory>.',
                    'records': rec.records}
        for record in document['records']:
            record['evidence'] = LABEL
        out_json.write_text(json.dumps(document, indent=1) + '\n')
    print(out_json)


if __name__ == '__main__':
    main()
