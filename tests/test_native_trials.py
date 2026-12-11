"""Checks on the retained repeated-trial evidence (evidence/native-trials.json), the GIL
execution walk and the Ubuntu patch audit.

Kind: retained-evidence tests. They read files in the repository and do not run strace, GDB
or the interpreter; tests/test_native_live.py runs the experiments on the current machine.
"""
import hashlib
import json
import re
import unittest
from pathlib import Path

import server

ROOT = Path(__file__).resolve().parents[1]
TRIALS = ROOT / 'evidence' / 'native-trials.json'
GIL_C = ROOT / 'sources' / 'cpython-3.12.3' / 'Python' / 'ceval_gil.c'
UBUNTU = ROOT / 'sources' / 'ubuntu-python3.12-3.12.3-1ubuntu0.18'


class NativeTrialsEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = json.loads(TRIALS.read_text())
        cls.records = {r['id']: r for r in cls.doc['records']}

    def rec(self, ident):
        self.assertIn(ident, self.records)
        return self.records[ident]

    def test_records_are_complete(self):
        self.assertEqual(self.doc['schema'], 'python-lab-native-trials-v1')
        self.assertEqual(len(self.records), len(self.doc['records']))
        expected = {'gil-timing-trials', 'gil-release-futex-trials', 'startup-syscalls-repeat', 'allocator-repeat',
                    'gil-futex-attribution-2-threads', 'gil-futex-attribution-2-threads-0.5ms',
                    'gil-switch-number-trials', 'gil-futex-parser-check'}
        self.assertEqual(set(self.records), expected)
        for r in self.doc['records']:
            with self.subTest(record=r['id']):
                self.assertEqual(r['evidence'], 'Measured execution (ASSISTANT_RUN)')
                self.assertNotEqual(r.get('status'), 'skipped')
                self.assertTrue(r.get('limits'))
                if 'raw_trace' in r:
                    self.assertTrue((ROOT / r['raw_trace']).is_file())
        self.assertNotRegex(TRIALS.read_text(), r'/tmp/native-trials-|/home/[a-z]')

    def test_trials_keep_every_run_and_consistent_summaries(self):
        per = self.rec('gil-timing-trials')
        self.assertGreaterEqual(per['trials_per_config'], 10)
        for label, runs in per['observations']['trials'].items():
            with self.subTest(config=label):
                walls = sorted(r['wall_s'] for r in runs)
                stats = per['observations']['per_config'][label]['wall_s']
                self.assertEqual(stats['n'], len(runs))
                self.assertEqual((stats['min'], stats['max']), (walls[0], walls[-1]))
                self.assertLessEqual(stats['p25'], stats['median'])
                self.assertLessEqual(stats['median'], stats['p75'])

    def test_no_multithread_speedup_and_cpu_near_one(self):
        cfg = self.rec('gil-timing-trials')['observations']['per_config']
        one = cfg['1-thread']['wall_s']['median']
        for label in ('2-threads', '2-threads-0.5ms', '4-threads'):
            with self.subTest(config=label):
                self.assertGreater(cfg[label]['wall_s']['median'], one * 0.8)
                self.assertLess(cfg[label]['cpu_over_wall']['median'], 1.5)
        self.assertGreater(cfg['2-threads-0.5ms']['voluntary_ctx_switches']['median'],
                           3 * cfg['2-threads']['voluntary_ctx_switches']['median'])

    def test_section_reports_the_measured_medians(self):
        text = (ROOT / 'content' / 'deep_execution.md').read_text()
        cfg = self.rec('gil-timing-trials')['observations']['per_config']
        for label in ('1-thread', '2-threads', '2-threads-0.5ms', '4-threads'):
            self.assertTrue(f"{cfg[label]['wall_s']['median']:.3f} (" in text, label)
        sw = self.rec('gil-switch-number-trials')['observations']['per_config']
        self.assertTrue(f"{sw['2-threads']['switches_during_work']['median']} (" in text)
        self.assertNotIn('two threads took 39 % longer than one)', text.replace('"two threads took 39 % longer than one"', ''))

    def test_futex_calls_are_attributed_to_ceval_gil_lines(self):
        gil_lines = GIL_C.read_text().splitlines()
        for label in ('2-threads', '2-threads-0.5ms'):
            with self.subTest(config=label):
                obs = self.rec(f'gil-futex-attribution-{label}')['observations']
                self.assertGreaterEqual(obs['futex_calls_from_ceval_gil_c'] / obs['futex_calls_between_markers'], 0.95)
                self.assertGreater(obs['take_gil_timed_waits_that_timed_out'], 0)
                for row in obs['by_caller']:
                    m = re.match(r'Python/ceval_gil\.c:(\d+) (\w+)$', row['source_site'])
                    if not m:
                        self.assertTrue(row['source_site'].startswith('Python/thread_pthread.h:'), row['source_site'])
                        continue
                    line = gil_lines[int(m[1]) - 1]
                    # The cited line must be the call that reaches the libc function named.
                    wanted = {'pthread_cond_timedwait': 'COND_TIMED_WAIT', 'pthread_cond_wait': 'COND_WAIT',
                              'pthread_cond_signal': 'COND_SIGNAL', 'pthread_mutex_lock': 'MUTEX_LOCK',
                              '__pthread_mutex_unlock': 'MUTEX_UNLOCK'}[row['libc_function_called']]
                    self.assertIn(wanted, line, f'{row["source_site"]}: {line.strip()}')
                timeouts = [r for r in obs['by_caller'] if r['result'] == 'ETIMEDOUT']
                self.assertTrue(all(r['source_site'] == 'Python/ceval_gil.c:376 take_gil' for r in timeouts))

    def test_switch_number_tracks_intervals_at_5_ms(self):
        cfg = self.rec('gil-switch-number-trials')['observations']['per_config']
        self.assertLessEqual(cfg['1-thread']['switches_during_work']['max'], 10)
        ratio = cfg['2-threads']['switches_during_work']['median'] / cfg['2-threads']['interval_count_in_wall_time']['median']
        self.assertTrue(0.7 < ratio < 1.3, ratio)
        self.assertGreater(cfg['2-threads-0.5ms']['switches_during_work']['median'], 4 * cfg['2-threads']['switches_during_work']['median'])

    def test_parser_check_explains_the_first_capture_undercount(self):
        obs = self.rec('gil-futex-parser-check')['observations']
        self.assertGreater(obs['futex_between_markers_unfinished_and_resumed_joined'], 3 * obs['futex_between_markers_complete_lines_only'])
        repeated = self.rec('gil-release-futex-trials')['observations']['per_config']['2-threads']['total']
        self.assertLessEqual(repeated['min'] * 0.9, obs['futex_between_markers_unfinished_and_resumed_joined'])

    def test_startup_and_allocator_repeat(self):
        st = self.rec('startup-syscalls-repeat')['observations']['per_variant']
        self.assertLess(st['no-site']['syscalls']['max'], st['default']['syscalls']['min'])
        self.assertLess(st['default']['syscalls']['max'], st['frozen-off']['syscalls']['min'])
        al = self.rec('allocator-repeat')['observations']['summary']
        self.assertEqual((al['most_common_stride']['min'], al['most_common_stride']['max']), (144, 144))
        self.assertEqual(al['max_per_16k_window']['median'], (16384 - 48) // 144)

    def test_server_lists_the_collection(self):
        ids = [e['id'] for e in server.experiment_index()]
        self.assertIn('native-trials', ids)


class GilWalkTests(unittest.TestCase):
    def test_walk_steps_point_at_the_code_they_describe(self):
        walks = json.loads((ROOT / 'content' / 'execution_walks.json').read_text())
        walk = next(w for w in walks['walks'] if w['id'] == 'gil-handoff')
        self.assertEqual(len(walk['steps']), 13)
        expect = {'pycore_gil.h': 'struct _gil_runtime_state', 'condvar.h': 'pthread_cond_timedwait',
                  'thread_pthread.h': 'CLOCK_MONOTONIC', 'ceval_macros.h': 'eval_breaker'}
        for step in walk['steps']:
            with self.subTest(step=step['callable']):
                path = ROOT / 'sources' / 'cpython-3.12.3' / step['source_path']
                self.assertTrue(path.is_file(), step['source_path'])
                data = path.read_bytes()
                self.assertEqual(hashlib.sha256(data).hexdigest(), step['file_sha256'])
                lines = data.decode().splitlines()
                line = lines[step['line'] - 1]
                start = step['excerpt_start'] - 1
                self.assertEqual('\n'.join(lines[start:start + step['excerpt'].count('\n') + 1]), step['excerpt'])
                name = Path(step['source_path']).name
                if name in expect:
                    self.assertIn(expect[name], line)


class UbuntuPatchAuditTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.impact = json.loads((UBUNTU / 'patch-impact.json').read_text())

    def test_orig_tarball_is_upstream_and_all_patches_apply(self):
        self.assertTrue(self.impact['orig_tarball']['equals_python_org_Python-3.12.3.tar.xz'])
        self.assertEqual(self.impact['patches_failed'], [])
        self.assertGreater(self.impact['series_entries'], 50)

    def test_gil_and_evaluator_sources_are_unpatched(self):
        watched = self.impact['watched_files']
        for rel in ('Python/ceval_gil.c', 'Python/condvar.h', 'Python/thread_pthread.h', 'Python/ceval.c',
                    'Python/ceval_macros.h', 'Python/bytecodes.c', 'Include/internal/pycore_gil.h', 'Objects/obmalloc.c'):
            with self.subTest(file=rel):
                self.assertFalse(watched[rel]['changed_by_ubuntu'])
                retained = ROOT / 'sources' / 'cpython-3.12.3' / rel
                if retained.is_file():
                    self.assertEqual(hashlib.sha256(retained.read_bytes()).hexdigest(), watched[rel]['upstream_sha256'])

    def test_patched_files_are_retained_with_their_patches(self):
        watched = self.impact['watched_files']
        for rel in ('Lib/site.py', 'Lib/sysconfig.py', 'Lib/venv/__init__.py', 'Lib/ensurepip/__init__.py'):
            with self.subTest(file=rel):
                self.assertTrue(watched[rel]['changed_by_ubuntu'])
                self.assertTrue(watched[rel]['patches'])
                path = UBUNTU / 'patched' / rel
                self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), watched[rel]['ubuntu_sha256'])
        self.assertIn('dist-packages', (UBUNTU / 'patched' / 'Lib' / 'site.py').read_text())


if __name__ == '__main__':
    unittest.main()
