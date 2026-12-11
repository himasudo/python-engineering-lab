"""Live execution tests: run short versions of the native experiments on this machine.

Kind: live execution tests. Unlike tests/test_native_trace.py and tests/test_native_trials.py,
which check retained evidence, these run /usr/bin/python3.12 (and, where installed, strace,
GDB and python3.12-dbg) now and assert the invariants that the sections rely on. They do not
assert machine-specific counts or times. Each test is skipped, with the reason, when its tool
is missing. Set LAB_SKIP_LIVE=1 to skip all of them.

Ubuntu 24.04 / Linux Mint 22:  sudo apt install python3.12-dbg strace gdb binutils
Runtime: a few seconds with every tool present (3 s on the capture machine).
"""
import json
import os
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'experiments'))
import native_trace as nt  # noqa: E402
import native_trials as tr  # noqa: E402

RELEASE = '/usr/bin/python3.12'
DEBUG = '/usr/bin/python3.12d'
SKIP_ALL = os.environ.get('LAB_SKIP_LIVE') == '1'


def need(*items):
    if SKIP_ALL:
        return unittest.skip('LAB_SKIP_LIVE=1')
    missing = [i for i in items if not (Path(i).exists() if i.startswith('/') else shutil.which(i))]
    if missing:
        return unittest.skip('not installed: ' + ', '.join(missing))
    return lambda f: f


class LiveBase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix='lab-live-')
        self.work = Path(self._tmp.name).resolve()
        self.script = self.work / 'gil.py'
        self.script.write_text(tr.GIL_SCRIPT)

    def tearDown(self):
        self._tmp.cleanup()

    def run_gil(self, python, threads, interval, work, prefix=()):
        code, out, err = nt.run([*prefix, python, '-I', str(self.script), str(threads), str(interval), str(work)],
                                self.work, nt.minimal_env(self.work), timeout=300)
        self.assertEqual(code, 0, err[-500:])
        return out


class LiveGilTests(LiveBase):
    @need(RELEASE)
    def test_two_cpu_bound_threads_do_not_use_two_cpus(self):
        rows = [json.loads(self.run_gil(RELEASE, 2, 0.005, 5_000_000).strip().splitlines()[-1]) for _ in range(3)]
        median = sorted(r['cpu_over_wall'] for r in rows)[1]
        self.assertLess(median, 1.5, rows)

    @need(RELEASE, 'strace')
    def test_futex_traffic_needs_a_second_thread_and_split_lines_must_be_joined(self):
        counts = {}
        for threads in (1, 2):
            trace = self.work / f't{threads}.strace'
            self.run_gil(RELEASE, threads, 0.005, 5_000_000, nt.strace_argv(trace, ['-e', 'trace=futex,getppid']))
            text = trace.read_text()
            joined = [c for c in tr.between_markers(nt.parse_strace(nt.parse_resumed(text))) if c['name'] == 'futex']
            complete = [c for c in tr.between_markers(nt.parse_strace(text)) if c['name'] == 'futex']
            counts[threads] = (len(complete), len(joined))
        self.assertGreater(counts[2][1], 5 * max(counts[1][1], 1), counts)
        self.assertGreater(counts[2][1], counts[2][0], counts)

    @need(DEBUG, 'strace', 'addr2line')
    def test_futex_calls_come_from_ceval_gil_c(self):
        trace = self.work / 'k.strace'
        self.run_gil(DEBUG, 2, 0.005, 500_000, nt.strace_argv(trace, ['-k', '-e', 'trace=futex,getppid']))
        calls = [c for c in tr.between_markers(nt.parse_strace(nt.parse_resumed(trace.read_text()))) if c['name'] == 'futex']
        base = os.path.basename(DEBUG)
        lines = tr.resolve_lines(DEBUG, [off for c in calls for obj, sym, off in tr.frames_of(c) if obj == base])
        sites = [tr.classify_futex(c, base, lines)['site'] for c in calls]
        if not sites:
            self.skipTest('no futex calls between markers in this short run')
        share = sum('ceval_gil.c' in s for s in sites) / len(sites)
        self.assertGreaterEqual(share, 0.8, sites[:20])
        self.assertTrue(any(s.startswith('Python/ceval_gil.c:376 ') for s in sites), 'no timed wait in take_gil')

    @need(DEBUG, 'gdb')
    def test_switch_number_rises_only_with_competing_threads(self):
        cmd = self.work / 'switch.gdb'
        cmd.write_text(tr.GDB_SWITCH)
        deltas = {}
        for threads in (1, 2):
            out = self.run_gil(DEBUG, threads, 0.005, 1_000_000, ['gdb', '-batch', '-nx', '-x', str(cmd), '--args'])
            values = [int(v) for v in re.findall(r'^SWITCH (\d+)', out, re.M)]
            self.assertGreaterEqual(len(values), 2, out[-500:])
            deltas[threads] = values[1] - values[0]
        self.assertLessEqual(deltas[1], 10, deltas)
        self.assertGreater(deltas[2], 2 * deltas[1], deltas)


class LiveStartupTests(LiveBase):
    @need(RELEASE, 'strace')
    def test_frozen_modules_and_site_order_the_syscall_counts(self):
        totals = {}
        for name, flags in (('default', []), ('frozen-off', ['-X', 'frozen_modules=off']), ('no-site', ['-S'])):
            trace = self.work / f'{name}.strace'
            code, out, err = nt.run(nt.strace_argv(trace, []) + [RELEASE, '-I', *flags, '-c', 'pass'], self.work, nt.minimal_env(self.work))
            self.assertEqual(code, 0, err[-500:])
            totals[name] = len(nt.parse_strace(nt.parse_resumed(trace.read_text())))
        self.assertLess(totals['no-site'], totals['default'], totals)
        self.assertLess(totals['default'], totals['frozen-off'], totals)


if __name__ == '__main__':
    unittest.main()
