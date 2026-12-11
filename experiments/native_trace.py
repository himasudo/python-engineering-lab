"""Release/debug CPython 3.12.3 native-boundary probes using strace, GDB and readelf.

Question set (each record carries its own question, changed variable and limits):
  * how a stripped distribution interpreter is linked and loaded (ELF, PT_INTERP, NEEDED);
  * which system calls startup and one import actually issue, and which inputs change them;
  * how Python frames map onto native C frames in CPython 3.12;
  * where pymalloc, the raw allocator and glibc place objects in the process address space.
  * how the GIL is handed between two CPU-bound threads (futex calls, switch interval).

Run on a Linux x86-64 machine where an unprivileged process may ptrace its own child:

    python experiments/native_trace.py --release /usr/bin/python3.12 --debug /usr/bin/python3.12d

`--debug` is optional (Ubuntu/Debian/Mint package python3.12-dbg). Records whose tool or
interpreter is unavailable are written with status "skipped" instead of invented output.
Every probe runs in a fresh temporary directory with a minimal environment; nothing is
installed and no protection is changed. Raw traces are stored beside the JSON summary.
"""
from __future__ import annotations

import argparse
import collections
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = 'python-lab-native-trace-v1'
LABEL = 'Measured execution (ASSISTANT_RUN)'
ARENA_SIZE = 1 << 20  # pycore_obmalloc.h v3.12.3 on 64-bit: USE_LARGE_ARENAS -> ARENA_BITS 20
POOL_SIZE = 1 << 14   # USE_LARGE_POOLS -> POOL_BITS 14


def minimal_env(home: Path, extra: dict[str, str] | None = None) -> dict[str, str]:
    env = {'PATH': '/usr/bin:/bin', 'LANG': 'C.UTF-8', 'HOME': str(home)}
    if extra:
        env.update(extra)
    return env


def run(argv, cwd, env, timeout=180):
    proc = subprocess.run(argv, cwd=cwd, env=env, capture_output=True, text=True, timeout=timeout)
    return proc.returncode, proc.stdout, proc.stderr


def tool_version(argv):
    try:
        code, out, err = run(argv, '/', minimal_env(Path('/tmp')), timeout=30)
    except (OSError, subprocess.TimeoutExpired) as error:
        return f'unavailable: {error}'
    return (out or err).splitlines()[0] if (out or err) else f'exit {code}'


class Recorder:
    def __init__(self, out_json: Path, raw_dir: Path, workdir: Path):
        self.out_json = out_json
        self.raw_dir = raw_dir
        self.workdir = workdir
        self.records = []

    def raw(self, name: str, text: str) -> str:
        self.raw_dir.mkdir(parents=True, exist_ok=True)
        path = self.raw_dir / name
        path.write_text(self.scrub(text))
        try:
            return str(path.relative_to(ROOT))
        except ValueError:
            return str(path)

    def scrub(self, text: str) -> str:
        # Temporary directories are recorded by a stable placeholder; their real names are random.
        return text.replace(str(self.workdir), '$WORK')

    def add(self, **record):
        for key in ('stdout', 'stderr'):
            if isinstance(record.get(key), str):
                record[key] = self.scrub(record[key])
        if 'cwd' in record:
            record['cwd'] = self.scrub(str(record['cwd']))
        for key in [k for k in record if k.endswith('command')]:
            record[key] = [self.scrub(str(part)) for part in record[key]]
        record.setdefault('evidence', LABEL)
        self.records.append(record)
        print(f"[{record.get('status', 'captured')}] {record['id']}", file=sys.stderr)


# ---------------------------------------------------------------- strace parsing
# -I implies -E, which would make the interpreter ignore PYTHONMALLOC. Probes that change an
# environment variable use -s (no user site) and -P (no script directory on sys.path) instead;
# minimal_env() already removes every other PYTHON* variable.
ENV_FLAGS = ['-s', '-P']

LINE = re.compile(r'^(?:(?P<pid>\d+)\s+)?(?P<name>[a-z_0-9]+)\((?P<args>.*)\)\s+=\s+(?P<ret>0x[0-9a-f]+|-?\d+|\?)(?P<rest>.*)$')


def parse_strace(text: str):
    calls = []
    for raw in text.splitlines():
        if raw.startswith(' >'):
            if calls:
                calls[-1]['stack'].append(raw.strip()[2:])
            continue
        match = LINE.match(raw.strip())
        if match:
            calls.append({'name': match['name'], 'args': match['args'], 'ret': match['ret'], 'rest': match['rest'].strip(), 'stack': []})
    return calls


def parse_resumed(text):
    """strace -f splits a blocking call into '<unfinished ...>' and '<... futex resumed>' lines;
    with -k the stack is printed after the resumed line. Join each pair into one call line
    (at the position of its first line) and attach the stack that follows the resumed line."""
    pending, out, current = {}, [], None
    for raw in text.splitlines():
        line = raw.rstrip()
        if line.startswith(' >'):
            if current is not None:
                current.append(line)
            continue
        m = re.match(r'^(\d+)\s+(.*)$', line)
        if not m:
            current = None
            continue
        pid, body = m.groups()
        if body.endswith('<unfinished ...>'):
            block = [None]
            pending[pid] = (body[:-len('<unfinished ...>')].rstrip(), block)
            out.append(block)
            current = None
            continue
        r = re.match(r'^<\.\.\. (\w+) resumed>(.*)$', body)
        if r and pid in pending:
            start, block = pending.pop(pid)
            block[0] = f'{pid} {start}{r[2]}'
            current = block
            continue
        current = [f'{pid} {body}']
        out.append(current)
    return '\n'.join('\n'.join(block) for block in out if block[0] is not None)


def opened_paths(calls):
    result = []
    for call in calls:
        if call['name'] == 'openat':
            found = re.search(r'"([^"]*)"', call['args'])
            if found:
                result.append({'path': found[1], 'ok': not call['ret'].startswith('-'), 'error': call['rest'].split(' ')[0] if call['ret'].startswith('-') else None})
    return result


def strace_argv(trace_file: Path, extra: list[str]):
    return ['strace', '-f', '-qq', '-s', '160', '-o', str(trace_file), *extra]


# ---------------------------------------------------------------- probes
IDENTITY = r'''
import json, platform, struct, sys, sysconfig
keys = ['Py_DEBUG', 'Py_TRACE_REFS', 'Py_ENABLE_SHARED', 'WITH_PYMALLOC', 'SOABI', 'EXT_SUFFIX', 'CC', 'LDLIBRARY', 'PY_CFLAGS_NODIST']
print(json.dumps({'version': sys.version, 'executable': sys.executable, 'implementation': platform.python_implementation(),
  'platform': platform.platform(), 'pointer_bits': struct.calcsize('P') * 8, 'prefix': sys.prefix,
  'config': {k: sysconfig.get_config_var(k) for k in keys}, 'frozen_modules_option': sys._xoptions.get('frozen_modules')}))
'''


def probe_identity(rec, interpreters):
    for label, python in interpreters.items():
        argv = [python, '-I', '-c', IDENTITY]
        code, out, err = run(argv, rec.workdir, minimal_env(rec.workdir))
        package = None
        if shutil.which('dpkg-query'):
            owner = run(['dpkg', '-S', str(Path(python).resolve())], '/', minimal_env(rec.workdir))
            pkg = owner[1].split(':')[0] if owner[0] == 0 else None
            if pkg:
                ver = run(['dpkg-query', '-W', '-f', '${Package} ${Version} ${Architecture}', pkg], '/', minimal_env(rec.workdir))
                package = ver[1] if ver[0] == 0 else None
        note = run(['readelf', '-n', python], '/', minimal_env(rec.workdir))[1]
        build_id = re.search(r'Build ID: ([0-9a-f]+)', note)
        file_desc = run(['file', '-L', python], '/', minimal_env(rec.workdir))[1].strip() if shutil.which('file') else None
        rec.add(id=f'identity-{label}', question=f'Which exact {label} interpreter and build configuration produced the following records?',
                command=argv, cwd=rec.workdir, env={'PATH': '/usr/bin:/bin', 'LANG': 'C.UTF-8', 'HOME': '$WORK'},
                stdout=out, stderr=err, exit_code=code, expected_exit=0,
                observations={'distribution_package': package, 'gnu_build_id': build_id[1] if build_id else None, 'file': file_desc,
                              'python': json.loads(out) if code == 0 else None})


def probe_elf(rec, python, debug):
    argv = ['readelf', '-W', '-h', '-l', '-d', python]
    code, out, err = run(argv, '/', minimal_env(rec.workdir))
    loads = [line.split() for line in out.splitlines() if line.strip().startswith('LOAD')]
    segments = [{'offset': l[1], 'vaddr': l[2], 'filesz': l[4], 'memsz': l[5], 'flags': ' '.join(l[6:-1])} for l in loads]
    interp = re.search(r'Requesting program interpreter: ([^\]]+)\]', out)
    needed = re.findall(r'\(NEEDED\)\s+Shared library: \[([^\]]+)\]', out)
    elf_type = re.search(r'Type:\s+(\S+)', out)
    entry = re.search(r'Entry point address:\s+(\S+)', out)
    dyn = run(['nm', '-D', '--defined-only', python], '/', minimal_env(rec.workdir))[1]
    dyn_names = {line.split()[-1] for line in dyn.splitlines() if line.strip()}
    static_probe = ['new_arena', 'builtin_len', 'cfunction_vectorcall_O', 'pymain_run_python', '_PyEval_EvalFrameDefault', 'PyObject_Malloc', 'Py_BytesMain']
    symtab = {}
    if debug:
        names = run(['nm', debug], '/', minimal_env(rec.workdir))[1]
        debug_names = {line.split()[-1] for line in names.splitlines() if line.strip()}
        symtab = {name: name in debug_names for name in static_probe}
    rec.add(id='elf-release', question='How is the stripped release interpreter linked, and which of its functions can a tool name without debug information?',
            changed_variable='none (static inspection; no program execution)', command=argv, cwd='/', stdout=out, stderr=err, exit_code=code, expected_exit=0,
            evidence='Measured file inspection (ASSISTANT_RUN)',
            observations={'elf_type': elf_type[1] if elf_type else None, 'entry': entry[1] if entry else None,
                          'program_interpreter': interp[1] if interp else None, 'needed': needed, 'load_segments': segments,
                          'dynamic_symbol_count': len(dyn_names),
                          'release_dynamic_symbols': {name: name in dyn_names for name in static_probe},
                          'debug_build_symbol_table': symtab},
            limits=['Exported dynamic symbols are the only names available in the stripped release executable.',
                    'A file view does not show relocation or which pages become resident.'])
    ld = run(['env', 'LD_DEBUG=libs', python, '-I', '-S', '-c', 'pass'], rec.workdir, minimal_env(rec.workdir))
    searched = re.findall(r'find library=(\S+)', ld[2])
    initialised = re.findall(r'calling init: (\S+)', ld[2])
    rec.add(id='dynamic-linker-libs', question='Which shared objects does ld.so locate and initialise before CPython code runs?',
            changed_variable='LD_DEBUG=libs makes the dynamic linker report its own work on stderr',
            command=['env', 'LD_DEBUG=libs', python, '-I', '-S', '-c', 'pass'], cwd=rec.workdir,
            stdout=ld[1], stderr=ld[2][:6000], exit_code=ld[0], expected_exit=0,
            raw_trace=rec.raw('ld-debug-libs.txt', ld[2]),
            observations={'find_library_order': searched, 'init_order': initialised},
            limits=['Only libraries loaded at startup with -S appear; extension modules imported later are loaded by dlopen through the import system.'])


def summarize_startup(calls):
    names = collections.Counter(call['name'] for call in calls)
    opens = opened_paths(calls)
    ok = [o['path'] for o in opens if o['ok']]
    failed = [o for o in opens if not o['ok']]
    arena_maps = [c for c in calls if c['name'] == 'mmap' and f', {ARENA_SIZE}, PROT_READ|PROT_WRITE, MAP_PRIVATE|MAP_ANONYMOUS' in c['args']]
    milestones = []
    def first(pred, label):
        for index, call in enumerate(calls):
            if pred(call):
                milestones.append({'index': index, 'syscall': call['name'], 'what': label})
                return
    first(lambda c: c['name'] == 'execve', 'kernel replaces the program image')
    first(lambda c: c['name'] == 'openat' and 'ld.so.cache' in c['args'], 'ld.so reads its library cache')
    first(lambda c: c['name'] == 'openat' and 'libc.so.6' in c['args'], 'ld.so opens libc')
    first(lambda c: c['name'] == 'mmap' and f', {ARENA_SIZE}, PROT_READ|PROT_WRITE, MAP_PRIVATE|MAP_ANONYMOUS' in c['args'], 'first 1 MiB anonymous mapping (pymalloc arena size)')
    first(lambda c: c['name'] == 'openat' and 'pyvenv.cfg' in c['args'], 'getpath looks for pyvenv.cfg')
    first(lambda c: c['name'] == 'openat' and c['args'].count('.pyc') and not c['ret'].startswith('-'), 'first cached bytecode file opened')
    first(lambda c: c['name'] == 'openat' and 'site-packages' in c['args'], 'site-packages touched')
    first(lambda c: c['name'] == 'exit_group', 'process exits')
    return {'total_syscalls': len(calls), 'by_name': dict(names.most_common()), 'successful_opens': len(ok),
            'failed_opens': len(failed), 'failed_open_errors': dict(collections.Counter(o['error'] for o in failed)),
            'pyc_opened': sorted({p for p in ok if p.endswith('.pyc')}),
            'py_source_opened': sorted({p for p in ok if p.endswith('.py')}),
            'shared_objects_opened': [p for p in ok if '.so' in Path(p).name],
            'arena_sized_mmaps': len(arena_maps), 'milestones': milestones}


def probe_startup(rec, python):
    variants = [('default', ['-I', '-c', 'pass'], 'none (baseline)'),
                ('frozen-off', ['-I', '-X', 'frozen_modules=off', '-c', 'pass'], '-X frozen_modules=off: startup modules come from files instead of data compiled into the executable'),
                ('no-site', ['-I', '-S', '-c', 'pass'], '-S: site is not imported during initialisation')]
    summaries = {}
    for label, args, changed in variants:
        trace = rec.workdir / f'startup-{label}.strace'
        argv = strace_argv(trace, []) + [python, *args]
        code, out, err = run(argv, rec.workdir, minimal_env(rec.workdir))
        text = trace.read_text() if trace.exists() else ''
        raw = rec.raw(f'startup-{label}.strace.txt', text)
        summary = summarize_startup(parse_strace(text))
        summaries[label] = summary
        rec.add(id=f'startup-strace-{label}', question='Which system calls does `python -I -c pass` issue from execve to exit, and what changes when one startup input changes?',
                changed_variable=changed, command=argv, cwd=rec.workdir, env={'PATH': '/usr/bin:/bin', 'LANG': 'C.UTF-8', 'HOME': '$WORK'},
                stdout=out, stderr=err, exit_code=code, expected_exit=0, raw_trace=raw, observations=summary,
                predictions={'competing': ['Startup reads the standard-library modules it needs from .py/.pyc files every time.',
                                           'Some startup modules are frozen into the executable, so their files are never opened.']},
                limits=['strace changes timing and adds its own ptrace stops; no durations are recorded.',
                        'Counts describe this interpreter, filesystem and environment; another distribution layout opens other paths.'])
    if {'default', 'frozen-off'} <= summaries.keys():
        rec.records[-1].setdefault('comparison', {})
        rec.records[-1]['comparison'] = {
            'pyc_only_with_frozen_off': sorted(set(summaries['frozen-off']['pyc_opened']) - set(summaries['default']['pyc_opened'])),
            'pyc_only_with_site': sorted(set(summaries['default']['pyc_opened']) - set(summaries['no-site']['pyc_opened'])),
            'total_syscalls': {k: v['total_syscalls'] for k, v in summaries.items()}}


IMPORT_RUN = "import sys; sys.path.insert(0, '{root}'); import labpkg.mod; print(labpkg.mod.VALUE, labpkg.mod.__cached__)"


PYC_HEADERS = r'''
import importlib.util, json, sys
rows = []
for name in sys.argv[1:]:
    spec = importlib.util.find_spec(name)
    pyc = importlib.util.cache_from_source(spec.origin)
    head = open(pyc, 'rb').read(16)
    flags = int.from_bytes(head[4:8], 'little')
    row = {'module': name, 'flags': flags, 'hash_based': bool(flags & 1), 'check_source': bool(flags & 2)}
    if flags & 1:
        row['source_hash_matches'] = head[8:16] == importlib.util.source_hash(open(spec.origin, 'rb').read())
    rows.append(row)
print(json.dumps(rows))
'''


def probe_pyc_validation(rec, python):
    """Why a startup trace opens a standard-library .py right after its valid .pyc."""
    modules = ['encodings', 'encodings.aliases', 'encodings.utf_8', 'sitecustomize']
    argv = [python, '-I', '-c', PYC_HEADERS, *modules]
    code, out, err = run(argv, rec.workdir, minimal_env(rec.workdir))
    rows = json.loads(out) if code == 0 and out.strip() else []
    rec.add(id='pyc-header-flags', question='What invalidation mode do the distribution-installed startup .pyc files use?',
            changed_variable='none (reads 16-byte pyc headers and recomputes importlib.util.source_hash)', command=argv, cwd=rec.workdir,
            stdout=out, stderr=err, exit_code=code, expected_exit=0, observations={'headers': rows},
            limits=['Header flags describe how this distribution compiled its standard library; python.org builds may differ.'])
    for label, flags, changed in [('default', [], 'none (baseline: --check-hash-based-pycs default)'),
                                  ('never', ['--check-hash-based-pycs', 'never'], '--check-hash-based-pycs never: checked hash-based pycs are trusted without reading the source')]:
        trace = rec.workdir / f'pycmode-{label}.strace'
        argv = strace_argv(trace, ['-e', 'trace=openat']) + [python, '-I', *flags, '-c', 'pass']
        code, out, err = run(argv, rec.workdir, minimal_env(rec.workdir))
        text = trace.read_text() if trace.exists() else ''
        raw = rec.raw(f'pycmode-{label}.strace.txt', text)
        opened = [c for c in parse_strace(text) if c['name'] == 'openat' and not c['ret'].startswith('-')]
        paths = [re.search(r'"([^"]+)"', c['args']).group(1) for c in opened if '"' in c['args']]
        rec.add(id=f'pyc-check-mode-{label}', question='Does startup read standard-library source files when their .pyc is valid?',
                changed_variable=changed, command=argv, cwd=rec.workdir, stdout=out, stderr=err, exit_code=code, expected_exit=0, raw_trace=raw,
                predictions={'competing': ['A valid .pyc is used without touching the .py file.',
                                           'Checked hash-based pycs make the loader read and hash the source on every import.']},
                observations={'py_sources_opened': sorted({p for p in paths if p.endswith('.py')}),
                              'pyc_opened': sorted({p for p in paths if p.endswith('.pyc')})},
                limits=['openat only; the read() calls that follow are in the default startup trace.'])


def probe_import(rec, python):
    root = rec.workdir / 'import-tree'
    (root / 'labpkg').mkdir(parents=True)
    (root / 'labpkg' / '__init__.py').write_text('')
    (root / 'labpkg' / 'mod.py').write_text('VALUE = 7\n')
    bypass = rec.workdir / 'import-tree-B'
    shutil.copytree(root, bypass)
    steps = [('cold', root, [], 'no __pycache__ exists yet'),
             ('warm', root, [], 'cache written by the cold run is present and valid'),
             ('source-touched', root, [], 'source mtime moved forward 10 s; cached .pyc header now disagrees'),
             ('cold-dont-write', bypass, ['-B'], '-B (sys.dont_write_bytecode) on a fresh copy without cache')]
    for label, tree, flags, changed in steps:
        if label == 'source-touched':
            st = (tree / 'labpkg' / 'mod.py').stat()
            os.utime(tree / 'labpkg' / 'mod.py', (st.st_atime + 10, st.st_mtime + 10))
        trace = rec.workdir / f'import-{label}.strace'
        argv = strace_argv(trace, ['-e', 'trace=openat,newfstatat,statx,stat,lstat,getdents64,mkdir,rename,unlink']) + [python, '-I', *flags, '-c', IMPORT_RUN.format(root=tree)]
        code, out, err = run(argv, rec.workdir, minimal_env(rec.workdir))
        text = trace.read_text() if trace.exists() else ''
        relevant = [line for line in text.splitlines() if str(tree) in line]
        raw = rec.raw(f'import-{label}.strace.txt', '\n'.join(relevant) + '\n')
        calls = parse_strace('\n'.join(relevant))
        def matches(name, needle):
            return [c for c in calls if c['name'] == name and needle in c['args']]
        observations = {
            'syscalls_touching_tree': len(calls),
            'by_name': dict(collections.Counter(c['name'] for c in calls)),
            'directory_listings': [re.search(r'"([^"]*)"', c['args'])[1].replace(str(tree), '<tree>') for c in calls if c['name'] == 'openat' and 'O_DIRECTORY' in c['args']],
            'source_opened': bool(matches('openat', 'mod.py"')),
            'pyc_opened_for_read': bool([c for c in matches('openat', 'mod.cpython') if 'O_RDONLY' in c['args'] and '.pyc"' in c['args']]),
            'pyc_temp_created': bool([c for c in calls if c['name'] == 'openat' and 'O_CREAT' in c['args'] and '.pyc.' in c['args']]),
            'renamed_into_place': [re.sub(r'\.\d+"', '.<id>"', c['args'].replace(str(tree), '<tree>')) for c in calls if c['name'] == 'rename'],
            'enoent_on_tree': [re.search(r'"([^"]*)"', c['args'])[1].replace(str(tree), '<tree>') for c in calls if c['ret'].startswith('-') and 'ENOENT' in c['rest']],
            'stdout': out.strip().replace(str(tree), '<tree>'),
        }
        rec.add(id=f'import-strace-{label}', question='Which filesystem calls does importing labpkg.mod make on the project tree, and what decides whether the source or the cached bytecode is read?',
                changed_variable=changed, command=argv, cwd=rec.workdir, stdout=out, stderr=err, exit_code=code, expected_exit=0, raw_trace=raw,
                predictions={'competing': ['The path finder tests each candidate suffix (.py, .pyc, .so ...) with a separate stat call and sees ENOENT for the missing ones.',
                                           'FileFinder lists each directory once, then decides from its cached listing without stat calls for absent suffixes.']},
                observations=observations,
                limits=['Only calls whose arguments contain the temporary tree are kept; stdlib imports are filtered out.',
                        'The interpreter runs with -I, so cwd is not on sys.path and the tree is added explicitly.'])


GDB_INLINE = '''def measure(items):
    return len(items) + 1

def outer():
    divmod(7, 2)          # marker: the breakpoint on len is armed only after this call
    return measure([1, 2, 3])

print(outer())
'''
GDB_REENTRY = '''def measure(items):
    return len(items) + 1

def outer():
    divmod(7, 2)          # marker
    return sorted([[1, 2, 3]], key=measure)

print(outer())
'''


def gdb_stack(rec, debug, label, source, extra_cmds):
    script = rec.workdir / f'eval-{label}.py'
    script.write_text(source)
    cmds = ['set pagination off', 'set print frame-arguments none', 'set print entry-values no', 'set print address on',
            'break builtin_divmod', 'run', 'break builtin_len', 'continue', 'bt', 'py-bt', *extra_cmds, 'kill']
    argv = ['gdb', '-batch', '-nx', '-iex', 'add-auto-load-safe-path /usr/share/gdb/auto-load']
    for cmd in cmds:
        argv += ['-ex', cmd]
    argv += ['--args', debug, '-I', str(script)]
    code, out, err = run(argv, rec.workdir, minimal_env(rec.workdir))
    out = '\n'.join(line for line in out.splitlines() if not line.startswith('[') and 'No such file or directory' not in line)
    return argv, code, out, err


def frames_from_bt(text):
    return re.findall(r'^#\d+\s+(?:0x[0-9a-f]+ in )?([A-Za-z_][A-Za-z0-9_]*) ', text, re.M)


def probe_gdb_frames(rec, debug):
    for label, source, changed in [('inline', GDB_INLINE, 'measure() is called from bytecode in outer()'),
                                   ('native-reentry', GDB_REENTRY, 'measure() is called by sorted(), a C function, as its key callback')]:
        extra = ['frame function _PyEval_EvalFrameDefault', 'p frame->f_code->co_name', 'p frame->owner',
                 'p frame->previous->f_code->co_name', 'p frame->previous->owner',
                 'p frame->previous->previous->f_code->co_name', 'p frame->previous->previous->owner',
                 'p/x (unsigned long)frame', 'p/x (unsigned long)$sp',
                 'p (char*)frame >= (char*)tstate->datastack_chunk && (char*)frame < (char*)tstate->datastack_limit']
        argv, code, out, err = gdb_stack(rec, debug, label, source, extra)
        bt_text = out.split('Traceback (most recent call first):')[0]
        cframes = frames_from_bt(bt_text)
        pyframes = re.findall(r'File "[^"]*", line \d+, in (\S+)', out)
        evals = [i for i, f in enumerate(cframes) if f == '_PyEval_EvalFrameDefault']
        values = re.findall(r'^\$\d+ = (.*)$', out, re.M)
        rec.add(id=f'gdb-eval-frames-{label}', question='How many native evaluator invocations carry the Python call chain when len() runs inside measure()?',
                changed_variable=changed, command=argv, cwd=rec.workdir, stdout=out, stderr=err[-3000:], exit_code=code, expected_exit=0,
                interpreter='debug', predictions={'competing': ['Each Python call gets its own C-level _PyEval_EvalFrameDefault frame (pre-3.11 model).',
                                                                  'Python-to-Python calls from bytecode reuse the running evaluator; only calls made from C start a new one.']},
                observations={'native_frames_innermost_first': cframes, 'python_frames_innermost_first': pyframes,
                              'evaluator_invocations': len(evals), 'gdb_values': values},
                limits=['Ubuntu python3.12d is a Py_DEBUG build of the same 3.12.3 source; optimisation and inlining differ from the release executable.',
                        'GDB names inlined helpers only where debug information records them.'])


STRACE_K = {'inline': '''import os
def measure():
    return os.getppid()
def outer():
    return measure()
outer()
''', 'native-reentry': '''import os
def measure(item):
    return os.getppid()
def outer():
    return sorted([1], key=measure)
outer()
'''}


def probe_strace_k(rec, python):
    for label, source in STRACE_K.items():
        script = rec.workdir / f'kstack-{label}.py'
        script.write_text(source)
        trace = rec.workdir / f'kstack-{label}.strace'
        argv = strace_argv(trace, ['-k', '-e', 'trace=getppid']) + [python, '-I', str(script)]
        code, out, err = run(argv, rec.workdir, minimal_env(rec.workdir))
        text = trace.read_text() if trace.exists() else ''
        raw = rec.raw(f'kstack-{label}.strace.txt', text)
        calls = [c for c in parse_strace(text) if c['name'] == 'getppid']
        stack = calls[-1]['stack'] if calls else []
        symbols = [re.sub(r'^.*\(([^)+]*)(\+0x[0-9a-f]+)?\).*$', r'\1', frame) for frame in stack]
        rec.add(id=f'strace-k-release-{label}', question='Does the stripped release build show the same evaluator re-entry pattern at the getppid system call?',
                changed_variable='measure() called from bytecode' if label == 'inline' else 'measure() called by sorted() as key callback',
                command=argv, cwd=rec.workdir, stdout=out, stderr=err, exit_code=code, expected_exit=0, raw_trace=raw,
                observations={'getppid_calls': len(calls), 'stack_symbols_innermost_first': symbols,
                              'evaluator_invocations': symbols.count('_PyEval_EvalFrameDefault')},
                limits=['strace -k labels each return address with the nearest preceding exported symbol; static functions such as os_getppid are shown under an unrelated exported name plus an offset.',
                        'Only frames recoverable by the unwinder appear.'])


ALLOC = r'''
import gc, json, os, sys
def maps():
    out = []
    with open('/proc/self/maps') as f:
        for line in f:
            parts = line.split()
            lo, hi = (int(x, 16) for x in parts[0].split('-'))
            out.append((lo, hi, parts[1], parts[5] if len(parts) > 5 else ''))
    return out
def region(addr, table):
    for lo, hi, perms, name in table:
        if lo <= addr < hi:
            return name or '[anonymous]'
    return None
os.getppid()                                  # marker 1: before small objects
small = [bytes(100) for _ in range(30000)]
os.getppid()                                  # marker 2: before medium objects
medium = [bytes(1000) for _ in range(200)]
os.getppid()                                  # marker 3: before one large object
large = bytes(4 * 1024 * 1024)
os.getppid()                                  # marker 4: before release
table = maps()
small_ids = [id(o) for o in small]
strides = [b - a for a, b in zip(small_ids, small_ids[1:])]
per_pool = {}
for i in small_ids:
    per_pool[i >> 14] = per_pool.get(i >> 14, 0) + 1
result = {
  'sys_getsizeof': {'small': sys.getsizeof(small[0]), 'medium': sys.getsizeof(medium[0]), 'large': sys.getsizeof(large)},
  'small_ids': small_ids, 'medium_ids': [id(o) for o in medium], 'large_id': id(large),
  'small_regions': dict(__import__('collections').Counter(region(i, table) for i in small_ids)),
  'medium_regions': dict(__import__('collections').Counter(region(i, table) for i in [id(o) for o in medium])),
  'large_region': region(id(large), table),
  'stride_counts': dict(__import__('collections').Counter(strides).most_common(4)),
  'max_small_objects_per_16k_aligned_window': max(per_pool.values()),
}
del small; gc.collect()
os.getppid()                                  # marker 5: after release
print(json.dumps(result))
'''


def probe_arena_origin(rec, python):
    """Which code path issues the first 1 MiB anonymous mapping during startup."""
    trace = rec.workdir / 'arena-origin.strace'
    argv = strace_argv(trace, ['-k', '-e', 'trace=mmap']) + [python, '-I', '-c', 'pass']
    code, out, err = run(argv, rec.workdir, minimal_env(rec.workdir))
    text = trace.read_text() if trace.exists() else ''
    raw = rec.raw('arena-origin.strace.txt', text)
    arenas = [c for c in parse_strace(text) if c['name'] == 'mmap' and c['args'].startswith(f'NULL, {ARENA_SIZE},') and 'MAP_ANONYMOUS' in c['args']]
    stacks = [[re.sub(r'^.*\(([^)+]*)(\+0x[0-9a-f]+)?\).*$', r'\1', f) for f in c['stack']] for c in arenas]
    rec.add(id='arena-origin-strace-k', question='Is the 1 MiB anonymous mapping made at startup requested by the object allocator?',
            changed_variable='none (strace -k on mmap only)', command=argv, cwd=rec.workdir, stdout=out, stderr=err, exit_code=code, expected_exit=0,
            raw_trace=raw, observations={'arena_sized_anonymous_mmaps': len(arenas), 'stacks_innermost_first': stacks[:2],
                                         'via_PyObject_Malloc': [('PyObject_Malloc' in st) for st in stacks]},
            limits=['Stripped binary: static callers such as _PyMem_ArenaAlloc and new_arena appear under the nearest exported symbol (here PyMem_RawCalloc and PyObject_Malloc plus offsets).'])


GIL_SCRIPT = r'''
import json, os, resource, sys, threading, time
threads, interval, work = int(sys.argv[1]), float(sys.argv[2]), int(sys.argv[3])
sys.setswitchinterval(interval)
def spin(n):
    x = 0
    for _ in range(n):
        x += 1
workers = [threading.Thread(target=spin, args=(work // threads,)) for _ in range(threads)]
os.getppid()  # marker: work starts
t0 = time.perf_counter(); c0 = time.process_time()
for w in workers: w.start()
for w in workers: w.join()
wall = time.perf_counter() - t0; cpu = time.process_time() - c0
os.getppid()  # marker: work ends
ru = resource.getrusage(resource.RUSAGE_SELF)
print(json.dumps({'threads': threads, 'switch_interval': sys.getswitchinterval(), 'total_iterations': work,
                  'wall_s': round(wall, 3), 'cpu_s': round(cpu, 3), 'cpu_over_wall': round(cpu / wall, 2),
                  'voluntary_ctx_switches': ru.ru_nvcsw, 'involuntary_ctx_switches': ru.ru_nivcsw}))
'''


def probe_gil(rec, python):
    """GIL hand-offs between CPU-bound Python threads, seen as futex calls."""
    script = rec.workdir / 'gil.py'
    script.write_text(GIL_SCRIPT)
    work = 20_000_000
    variants = [('1-thread', 1, 0.005, 'one thread does all the work (baseline)'),
                ('2-threads', 2, 0.005, 'two threads share the same total work; default 5 ms switch interval'),
                ('2-threads-0.5ms', 2, 0.0005, 'two threads; switch interval lowered to 0.5 ms')]
    for label, threads, interval, changed in variants:
        argv = [python, '-I', str(script), str(threads), str(interval), str(work)]
        code, out, err = run(argv, rec.workdir, minimal_env(rec.workdir))
        timing = json.loads(out) if code == 0 and out.strip() else {}
        trace = rec.workdir / f'gil-{label}.strace'
        targv = strace_argv(trace, ['-e', 'trace=futex,getppid']) + argv
        tcode, tout, terr = run(targv, rec.workdir, minimal_env(rec.workdir))
        text = trace.read_text() if trace.exists() else ''
        # Join '<unfinished ...>' / '<... resumed>' pairs first. The first capture (11 December 2026)
        # parsed complete lines only and so dropped every futex call that blocked while the other
        # thread made a call; record gil-futex-parser-check in native-trials.json measures the gap.
        calls = parse_strace(parse_resumed(text))
        inside, marks, futex = False, 0, collections.Counter()
        for c in calls:
            if c['name'] == 'getppid':
                marks += 1
                inside = marks == 1
                continue
            if inside and c['name'] == 'futex':
                op = re.search(r'FUTEX_[A-Z_]+', c['args'])
                futex[op.group(0) if op else '?'] += 1
        raw = rec.raw(f'gil-{label}.strace.txt', '\n'.join(text.splitlines()[:400]) + '\n')
        rec.add(id=f'gil-handoff-{label}', question='Do two CPU-bound Python threads run in parallel, and what does a GIL hand-off cost in system calls?',
                changed_variable=changed, command=argv, traced_command=targv, cwd=rec.workdir, stdout=out, stderr=err, exit_code=code, expected_exit=0,
                traced_exit_code=tcode, raw_trace=raw,
                predictions={'competing': ['Two threads finish the same total work in about half the wall time (parallel execution).',
                                           'Only the thread holding the GIL runs bytecode; the other waits on a futex and is handed the GIL about once per switch interval.']},
                observations={'untraced_timing': timing, 'futex_calls_during_work': dict(futex), 'futex_total_during_work': sum(futex.values())},
                limits=['Timings are from one untraced run on a shared machine and vary between runs; compare cpu_over_wall and futex counts, not absolute seconds.',
                        'Futex counts come from a second, traced run of the same command; tracing slows each system call.',
                        'The default build has the GIL; free-threaded 3.13+ builds behave differently and are out of scope.'])


def probe_allocator(rec, interpreters):
    variants = [('release', interpreters.get('release'), {}, 'release build, default allocator'),
                ('release-pymalloc-off', interpreters.get('release'), {'PYTHONMALLOC': 'malloc'}, 'PYTHONMALLOC=malloc routes object memory to libc malloc'),
                ('debug-hooks', interpreters.get('debug'), {}, 'Py_DEBUG build: debug hooks wrap pymalloc by default')]
    script = rec.workdir / 'alloc.py'
    script.write_text(ALLOC)
    for label, python, extra_env, changed in variants:
        if not python:
            rec.add(id=f'allocator-bridge-{label}', status='skipped', reason='interpreter unavailable', changed_variable=changed)
            continue
        trace = rec.workdir / f'alloc-{label}.strace'
        argv = strace_argv(trace, ['-e', 'trace=mmap,munmap,brk,getppid']) + [python, *ENV_FLAGS, str(script)]
        code, out, err = run(argv, rec.workdir, minimal_env(rec.workdir, extra_env))
        text = trace.read_text() if trace.exists() else ''
        raw = rec.raw(f'alloc-{label}.strace.txt', text)
        calls = parse_strace(text)
        phases, current = collections.defaultdict(list), 0
        for call in calls:
            if call['name'] == 'getppid':
                current += 1
                continue
            phases[current].append(call)
        data = json.loads(out) if code == 0 and out.strip() else {}
        arena_maps = {}
        for phase, items in phases.items():
            for call in items:
                if call['name'] == 'mmap' and f', {ARENA_SIZE}, PROT_READ|PROT_WRITE, MAP_PRIVATE|MAP_ANONYMOUS' in call['args'] and call['args'].startswith('NULL'):
                    arena_maps[int(call['ret'], 16)] = phase
        def in_arena_from(ids, phase=None):
            starts = sorted(a for a, p in arena_maps.items() if phase is None or p == phase)
            hits = 0
            for i in ids:
                hits += any(a <= i < a + ARENA_SIZE for a in starts)
            return hits
        small = data.get('small_ids', [])
        medium = data.get('medium_ids', [])
        phase_summary = {str(p): dict(collections.Counter(
            f"{c['name']}({c['args'].split(',')[1].strip()})" if c['name'] in ('mmap', 'munmap') else c['name'] for c in items))
            for p, items in sorted(phases.items())}
        large_maps = [c for c in phases.get(3, []) if c['name'] == 'mmap']
        observations = {
            'syscalls_per_phase': phase_summary,
            'phase_names': {'0': 'startup', '1': '30000 x bytes(100)', '2': '200 x bytes(1000)', '3': 'one bytes(4 MiB)', '4': 'inspect maps; del small; gc.collect()', '5': 'exit'},
            'arena_mmaps_during_small_phase': sum(1 for p in arena_maps.values() if p == 1),
            'small_objects_inside_arenas_mapped_in_small_phase': in_arena_from(small, 1),
            'small_objects_inside_any_traced_arena': in_arena_from(small),
            'small_object_count': len(small),
            'medium_objects_inside_any_traced_arena': in_arena_from(medium),
            'arena_munmaps_after_release': sum(1 for c in phases.get(4, []) if c['name'] == 'munmap' and c['args'].endswith(f', {ARENA_SIZE}')),
            'large_object_mmap_calls': [c['args'].replace(str(rec.workdir), '$WORK') + ' = ' + c['ret'] for c in large_maps],
            'large_id_minus_mapping_start': (data['large_id'] - int(large_maps[0]['ret'], 16)) if large_maps and data else None,
        }
        for key in ('sys_getsizeof', 'small_regions', 'medium_regions', 'large_region', 'stride_counts', 'max_small_objects_per_16k_aligned_window'):
            observations[key] = data.get(key)
        rec.add(id=f'allocator-bridge-{label}', interpreter_flags=ENV_FLAGS, question='Which allocator layer and which kind of mapping hold a 133-byte, a 1033-byte and a 4 MiB object request?',
                changed_variable=changed, command=argv, cwd=rec.workdir, env_changes=extra_env, stdout=json.dumps({k: v for k, v in data.items() if not k.endswith('_ids')}),
                stderr=err, exit_code=code, expected_exit=0, raw_trace=raw, interpreter=label.split('-')[0],
                predictions={'competing': ['Every Python object is obtained from malloc, so small objects live in the brk heap.',
                                           'Requests up to 512 bytes are carved from 1 MiB pymalloc arenas obtained with mmap; larger ones go to the raw allocator.']},
                observations=observations,
                limits=['id() equals the object address in CPython; this is an implementation detail, not a language guarantee.',
                        'glibc decides between brk and mmap for raw allocations (M_MMAP_THRESHOLD, default 128 KiB, adjusted dynamically after frees).',
                        'Region names come from /proc/self/maps at one moment; adjacent anonymous mappings can be merged by the kernel into one line.',
                        'max_small_objects_per_16k_aligned_window counts addresses sharing one 16 KiB-aligned window; it equals objects per pool only when pymalloc is active.',
                        'Arena counts vary between runs by one, depending on how many partly used arenas startup left behind.'])


POOL_SCRIPT = '''objs = [bytes(100) for _ in range(50)]
probe = objs[25]
divmod(7, 2)   # marker
len(probe)
'''


def probe_gdb_pool(rec, debug):
    script = rec.workdir / 'pool.py'
    script.write_text(POOL_SCRIPT)
    for label, extra_env, changed in [('pymalloc', {'PYTHONMALLOC': 'pymalloc'}, 'PYTHONMALLOC=pymalloc removes the debug hooks: same size classes as a release build'),
                                      ('debug-hooks', {}, 'default Py_DEBUG allocator: debug hooks add guard words around each block')]:
        cmds = ['set pagination off', 'break builtin_divmod', 'run', 'break builtin_len', 'continue',
                'p sizeof(struct pool_header)', 'p/x (unsigned long)obj',
                'p ((PyVarObject*)obj)->ob_size',
                'p *(struct pool_header*)((unsigned long)obj & ~0x3fffUL)',
                'p ((struct pool_header*)((unsigned long)obj & ~0x3fffUL))->szidx',
                'p (((struct pool_header*)((unsigned long)obj & ~0x3fffUL))->szidx + 1) << 4',
                'p _PyRuntime._main_interpreter.obmalloc.mgmt.narenas_currently_allocated', 'kill']
        argv = ['gdb', '-batch', '-nx', '-iex', 'add-auto-load-safe-path /usr/share/gdb/auto-load']
        for cmd in cmds:
            argv += ['-ex', cmd]
        argv += ['--args', debug, *ENV_FLAGS, str(script)]
        code, out, err = run(argv, rec.workdir, minimal_env(rec.workdir, extra_env))
        out = '\n'.join(line for line in out.splitlines() if not line.startswith('[') and 'No such file or directory' not in line)
        values = re.findall(r'^\$\d+ = (.*)$', out, re.M)
        rec.add(id=f'gdb-pool-header-{label}', interpreter_flags=ENV_FLAGS, question='Which pool and size class does pymalloc use for one bytes(100) object, read with type information instead of guessed offsets?',
                changed_variable=changed, command=argv, cwd=rec.workdir, env_changes=extra_env, stdout=out, stderr=err[-2000:], exit_code=code, expected_exit=0,
                interpreter='debug', observations={'gdb_values': values},
                limits=['The pool header is located by masking the object address with POOL_SIZE-1 (16 KiB), as pymalloc itself does (POOL_ADDR in obmalloc.c).',
                        'The debug interpreter shares source with the release build; struct layouts are read from its DWARF information.'])


def probe_gdb_gil(rec, debug):
    """Read the GIL's structure and switch interval from the debug build's DWARF information."""
    cmds = ['set pagination off', 'break builtin_divmod', 'run',
            'p _PyRuntime._main_interpreter.ceval.gil->interval', 'p _PyRuntime._main_interpreter.ceval.gil->switch_number',
            'info line take_gil', 'info line drop_gil', 'ptype struct _gil_runtime_state', 'kill']
    argv = ['gdb', '-batch', '-nx', '-iex', 'add-auto-load-safe-path /usr/share/gdb/auto-load']
    for cmd in cmds:
        argv += ['-ex', cmd]
    argv += ['--args', debug, *ENV_FLAGS, '-c', 'import sys; sys.setswitchinterval(0.0005); divmod(1, 1)']
    code, out, err = run(argv, rec.workdir, minimal_env(rec.workdir))
    out = '\n'.join(line for line in out.splitlines() if not line.startswith('[') and 'No such file or directory' not in line)
    rec.add(id='gdb-gil-state', interpreter_flags=ENV_FLAGS, question='What state implements the GIL in this build, and in which unit is the switch interval stored?',
            changed_variable='sys.setswitchinterval(0.0005) before the breakpoint', command=argv, cwd=rec.workdir, stdout=out, stderr=err[-2000:],
            exit_code=code, expected_exit=0, interpreter='debug', observations={'gdb_values': re.findall(r'^\$\d+ = (.*)$', out, re.M)},
            limits=['Read from the debug build; the release build is compiled from the same source but its layout was not read directly.'])


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--release', default='/usr/bin/python3.12')
    parser.add_argument('--debug', default='/usr/bin/python3.12d')
    parser.add_argument('--out', default=str(ROOT / 'evidence' / 'native-trace.json'))
    args = parser.parse_args()
    out_json = Path(args.out).resolve()
    raw_dir = out_json.parent / 'native-trace'
    interpreters = {'release': args.release}
    if args.debug and Path(args.debug).exists():
        interpreters['debug'] = args.debug
    tools = {name: shutil.which(name) for name in ('strace', 'gdb', 'readelf', 'nm')}
    with tempfile.TemporaryDirectory(prefix='native-trace-') as tmp:
        rec = Recorder(out_json, raw_dir, Path(tmp).resolve())
        probe_identity(rec, interpreters)
        if tools['readelf'] and tools['nm']:
            probe_elf(rec, args.release, interpreters.get('debug'))
        if tools['strace']:
            probe_startup(rec, args.release)
            probe_pyc_validation(rec, args.release)
            probe_import(rec, args.release)
            probe_strace_k(rec, args.release)
            probe_arena_origin(rec, args.release)
            probe_gil(rec, args.release)
            probe_allocator(rec, interpreters)
        else:
            rec.add(id='strace-probes', status='skipped', reason='strace not found')
        if tools['gdb'] and 'debug' in interpreters:
            probe_gdb_frames(rec, interpreters['debug'])
            probe_gdb_pool(rec, interpreters['debug'])
            probe_gdb_gil(rec, interpreters['debug'])
        else:
            rec.add(id='gdb-probes', status='skipped', reason='gdb or debug interpreter not found')
        document = {'schema': SCHEMA, 'captured_utc': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()),
                    'host': {'kernel': os.uname().release, 'machine': os.uname().machine,
                             'tools': {'strace': tool_version(['strace', '-V']), 'gdb': tool_version(['gdb', '--version']),
                                       'readelf': tool_version(['readelf', '--version'])}},
                    'interpreters': interpreters, 'environment_policy': 'Each command ran with only PATH=/usr/bin:/bin, LANG=C.UTF-8, HOME=<temporary directory> plus the listed env_changes.',
                    'records': rec.records}
        out_json.write_text(json.dumps(document, indent=1) + '\n')
    print(out_json)


if __name__ == '__main__':
    main()
