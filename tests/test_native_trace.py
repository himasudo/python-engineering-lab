"""Checks on the retained native-trace evidence and the sections that cite it.

These tests do not rerun strace or GDB. They check that the retained record is complete,
carries no workspace paths, and that the relations the explanations rely on hold between
records (for example, the measured address step equals the pymalloc size class predicted
from sys.getsizeof). A rerun on another machine changes counts, not these relations.
"""
import json
import re
import unittest
from pathlib import Path

import server

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / 'evidence' / 'native-trace.json'
POOL_SIZE, POOL_HEADER, ALIGNMENT, SMALL_LIMIT = 16384, 48, 16, 512
DEBUG_EXTRA = 3 * 8  # PYMEM_DEBUG_EXTRA_BYTES without PYMEM_DEBUG_SERIALNO on 64-bit


def block_size(request):
    return (((request - 1) // ALIGNMENT) + 1) * ALIGNMENT


class NativeTraceEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = json.loads(EVIDENCE.read_text())
        cls.records = {r['id']: r for r in cls.doc['records']}

    def rec(self, ident):
        self.assertIn(ident, self.records)
        return self.records[ident]

    def test_every_record_is_complete_and_succeeded(self):
        self.assertEqual(self.doc['schema'], 'python-lab-native-trace-v1')
        self.assertEqual(len(self.records), len(self.doc['records']), 'duplicate record ids')
        for r in self.doc['records']:
            with self.subTest(record=r['id']):
                self.assertIn(r['evidence'], ('Measured execution (ASSISTANT_RUN)', 'Measured file inspection (ASSISTANT_RUN)'))
                self.assertNotEqual(r.get('status'), 'skipped')
                self.assertIsInstance(r['command'], list)
                self.assertEqual(r['exit_code'], r['expected_exit'])
                self.assertTrue(r.get('limits') or r['id'].startswith(('identity', 'elf', 'dynamic-linker')))
                if 'raw_trace' in r:
                    self.assertTrue((ROOT / r['raw_trace']).is_file(), r['raw_trace'])

    def test_no_workspace_or_home_paths_are_retained(self):
        texts = [EVIDENCE.read_text()] + [p.read_text() for p in (ROOT / 'evidence' / 'native-trace').glob('*.txt')]
        for text in texts:
            self.assertNotRegex(text, r'/tmp/native-trace-|/home/[a-z]')

    def test_interpreters_are_the_same_source_release_and_debug(self):
        release, debug = self.rec('identity-release')['observations'], self.rec('identity-debug')['observations']
        self.assertTrue(release['python']['version'].startswith('3.12.3'))
        self.assertEqual(release['python']['version'], debug['python']['version'])
        self.assertEqual((release['python']['config']['Py_DEBUG'], debug['python']['config']['Py_DEBUG']), (0, 1))

    def test_frozen_modules_and_site_change_only_file_backed_imports(self):
        pyc = {v: set(self.rec(f'startup-strace-{v}')['observations']['pyc_opened']) for v in ('default', 'frozen-off', 'no-site')}
        self.assertLess(pyc['default'], pyc['frozen-off'])
        self.assertLess(pyc['no-site'], pyc['default'])
        self.assertIn('site.cpython-312.pyc', pyc['frozen-off'] - pyc['default'])

    def test_checked_hash_pycs_explain_the_source_reads(self):
        headers = self.rec('pyc-header-flags')['observations']['headers']
        self.assertTrue(all(h['hash_based'] and h['check_source'] and h['source_hash_matches'] for h in headers))
        self.assertTrue(self.rec('pyc-check-mode-default')['observations']['py_sources_opened'])
        self.assertEqual(self.rec('pyc-check-mode-never')['observations']['py_sources_opened'], [])
        self.assertEqual(self.rec('pyc-check-mode-default')['observations']['pyc_opened'],
                         self.rec('pyc-check-mode-never')['observations']['pyc_opened'])

    def test_import_cache_states(self):
        cold, warm = self.rec('import-strace-cold')['observations'], self.rec('import-strace-warm')['observations']
        touched, nowrite = self.rec('import-strace-source-touched')['observations'], self.rec('import-strace-cold-dont-write')['observations']
        self.assertTrue(cold['source_opened'] and cold['pyc_temp_created'])
        self.assertFalse(warm['source_opened'] or warm['pyc_temp_created'])
        self.assertTrue(touched['source_opened'] and len(touched['renamed_into_place']) == 1)
        self.assertFalse(nowrite['pyc_temp_created'])
        self.assertLess(warm['syscalls_touching_tree'], cold['syscalls_touching_tree'])

    def test_evaluator_reentry_only_through_c(self):
        for source in ('gdb-eval-frames', 'strace-k-release'):
            with self.subTest(source=source):
                self.assertEqual(self.rec(f'{source}-inline')['observations']['evaluator_invocations'], 1)
                self.assertEqual(self.rec(f'{source}-native-reentry')['observations']['evaluator_invocations'], 2)
        values = self.rec('gdb-eval-frames-native-reentry')['observations']['gdb_values']
        self.assertIn("'<interpreter trampoline>'", values)
        self.assertEqual(values[values.index("'<interpreter trampoline>'") + 1].split()[0], '3')  # FRAME_OWNED_BY_CSTACK

    def test_first_arena_is_requested_by_the_object_allocator(self):
        obs = self.rec('arena-origin-strace-k')['observations']
        self.assertGreaterEqual(obs['arena_sized_anonymous_mmaps'], 1)
        self.assertTrue(obs['via_PyObject_Malloc'][0])

    def test_allocator_tiers_match_pymalloc_arithmetic(self):
        expected = {'allocator-bridge-release': 0, 'allocator-bridge-debug-hooks': DEBUG_EXTRA}
        for ident, extra in expected.items():
            with self.subTest(record=ident):
                o = self.rec(ident)['observations']
                small, medium = o['sys_getsizeof']['small'], o['sys_getsizeof']['medium']
                self.assertLessEqual(small + extra, SMALL_LIMIT)
                self.assertGreater(medium, SMALL_LIMIT)
                stride = block_size(small + extra)
                self.assertEqual(max(o['stride_counts'], key=o['stride_counts'].get), str(stride))
                self.assertEqual(o['max_small_objects_per_16k_aligned_window'], (POOL_SIZE - POOL_HEADER) // stride)
                self.assertEqual(o['small_regions'], {'[anonymous]': o['small_object_count']})
                self.assertEqual(o['small_objects_inside_any_traced_arena'], o['small_object_count'])
                self.assertEqual(set(o['medium_regions']), {'[heap]'})
                self.assertGreater(o['arena_mmaps_during_small_phase'], 0)
        off = self.rec('allocator-bridge-release-pymalloc-off')['observations']
        self.assertEqual(off['arena_mmaps_during_small_phase'], 0)
        self.assertEqual(set(off['small_regions']), {'[heap]'})

    def test_debug_hooks_add_one_header_per_hooked_domain_to_large_objects(self):
        release = self.rec('allocator-bridge-release')['observations']['large_id_minus_mapping_start']
        debug = self.rec('allocator-bridge-debug-hooks')['observations']['large_id_minus_mapping_start']
        self.assertEqual(debug - release, 2 * 16)

    def test_gdb_pool_header_agrees_with_measured_stride(self):
        for ident, stride in (('gdb-pool-header-pymalloc', 'allocator-bridge-release'), ('gdb-pool-header-debug-hooks', 'allocator-bridge-debug-hooks')):
            with self.subTest(record=ident):
                values = self.rec(ident)['observations']['gdb_values']
                header_size, szidx, block = int(values[0]), int(values[4]), int(values[5])
                self.assertEqual(header_size, POOL_HEADER)
                self.assertEqual(block, (szidx + 1) * ALIGNMENT)
                strides = self.rec(stride)['observations']['stride_counts']
                self.assertEqual(str(block), max(strides, key=strides.get))
                self.assertIn(f'maxnextoffset = {POOL_SIZE - block}', values[3])

    def test_gil_handoffs_scale_with_threads_and_interval(self):
        futex = {v: self.rec(f'gil-handoff-{v}')['observations']['futex_total_during_work'] for v in ('1-thread', '2-threads', '2-threads-0.5ms')}
        self.assertLess(futex['1-thread'], futex['2-threads'])
        self.assertLess(futex['2-threads'], futex['2-threads-0.5ms'])
        for v in ('2-threads', '2-threads-0.5ms'):
            ratio = self.rec(f'gil-handoff-{v}')['observations']['untraced_timing']['cpu_over_wall']
            self.assertLess(ratio, 1.5, 'two CPU-bound threads should not use two CPUs under the GIL')
        self.assertEqual(self.rec('gdb-gil-state')['observations']['gdb_values'][0], '500')


class NativeTraceContentTests(unittest.TestCase):
    def test_new_sections_exist_and_cite_the_evidence(self):
        text = (ROOT / 'content' / 'deep_execution.md').read_text()
        for number in range(18, 23):
            self.assertRegex(text, rf'(?m)^### A{number} — ')
        self.assertIn('native-trace.json', text)
        self.assertIn('Memory Systems Lab', text)

    def test_memory_systems_lab_routes_are_named_consistently(self):
        audit = (ROOT / 'AUDIT_2026-12-11.md').read_text()
        self.assertIn('d336063c826703d6550d64098499ff29f9e65ee1', audit)
        routes = set(re.findall(r'`#([a-z]+(?:-[a-z]+)?)`', audit))
        self.assertTrue({'vm-space', 'vm-demand', 'vm-cost', 'cpu-code'} <= routes)

    def test_server_lists_the_collection(self):
        ids = [e['id'] for e in server.experiment_index()]
        self.assertIn('native-trace', ids)


if __name__ == '__main__':
    unittest.main()
