"""The setuptools hook evidence must be internally consistent and agree with the retained source."""
import hashlib
import json
from pathlib import Path
import sys
import unittest
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import server  # noqa: E402

EVIDENCE = json.loads((ROOT / 'evidence/backend-internals.json').read_text())
RECORDS = {r['id']: r for r in EVIDENCE['records']}
WHEEL = ROOT / 'artifacts/setuptools-84.2.1-py3-none-any.whl'
RETAINED = ROOT / 'sources/setuptools-84.2.1'


def calls(record, name):
    return [c for c in RECORDS[record]['data']['calls'] if c['call'] == name]


class BackendInternals(unittest.TestCase):
    def test_every_record_ran_with_the_pinned_setuptools(self):
        self.assertEqual(len(RECORDS), 6)
        for record in RECORDS.values():
            with self.subTest(record=record['id']):
                self.assertEqual(record['exit_code'], record['expected_exit'])
                self.assertTrue(record['passed'])
                self.assertEqual(record['data']['setuptools_version'], '84.2.1')
        self.assertIn('3.12.3', EVIDENCE['version'])

    def test_retained_setuptools_files_are_the_wheel_members(self):
        with zipfile.ZipFile(WHEEL) as wheel:
            for path in sorted(RETAINED.rglob('*.py')):
                member = path.relative_to(RETAINED).as_posix()
                with self.subTest(member=member):
                    self.assertEqual(path.read_bytes(), wheel.read(member))

    def test_metadata_hook_writes_egg_info_first_and_keeps_it(self):
        record = RECORDS['metadata-egg-info-intermediate']['data']
        order = [c['call'] for c in record['calls']]
        self.assertEqual(order, ['egg_info.run', 'bdist_wheel.egg2dist', '_bubble_up_info_directory', '_bubble_up_info_directory'])
        self.assertEqual([c['suffix'] for c in record['calls'][2:]], ['.egg-info', '.dist-info'])
        before = record['calls'][1]['metadata_dir_before']
        self.assertTrue(any(p.startswith('trace_probe_lab.egg-info.__bkp__/') for p in before))
        self.assertFalse(any('.dist-info' in p for p in before))
        after = record['metadata_dir_after']
        self.assertFalse(any('__bkp__' in p for p in after))
        dist = sorted(p.split('/', 1)[1] for p in after if p.startswith('trace_probe_lab-0.1.0.dist-info/'))
        egg = sorted(p.split('/', 1)[1] for p in after if p.startswith('trace_probe_lab.egg-info/'))
        # egg2dist ignores PKG-INFO, requires.txt and SOURCES.txt and drops an empty dependency_links.txt.
        self.assertEqual(dist, ['METADATA', 'entry_points.txt', 'top_level.txt'])
        self.assertEqual(egg, ['PKG-INFO', 'SOURCES.txt', 'dependency_links.txt', 'entry_points.txt', 'requires.txt', 'top_level.txt'])
        files = record['calls'][1]['egg_info_files']
        self.assertEqual(files['dependency_links.txt'].strip(), '')
        self.assertEqual(record['returned'], 'trace_probe_lab-0.1.0.dist-info')

    def test_editable_strategy_matches_select_strategy_branches(self):
        expected = {
            'editable-src-default': (None, True, '_StaticPth'),
            'editable-src-compat': ('compat', True, '_StaticPth'),
            'editable-src-strict': ('strict', None, '_LinkTree'),
            'editable-flat-default': (None, False, '_TopLevelFinder'),
            'editable-flat-strict': ('strict', None, '_LinkTree'),
        }
        for ident, (mode, simple, strategy) in expected.items():
            with self.subTest(record=ident):
                select = calls(ident, '_select_strategy')
                self.assertEqual(len(select), 1)
                self.assertEqual(select[0]['mode'], mode)
                self.assertEqual(select[0]['returned'], strategy)
                layout = calls(ident, '_simple_layout')
                # Strict mode returns before _simple_layout is consulted (editable_wheel.py lines 377-382).
                self.assertEqual([c['returned'] for c in layout], [] if simple is None else [simple])

    def test_editable_outputs_follow_the_strategy(self):
        src = RECORDS['editable-src-default']
        (pth,) = src['pth_files'].values()
        self.assertTrue(pth.strip().endswith('/src'))
        self.assertEqual(src['finder_modules'], [])
        strict = RECORDS['editable-src-strict']
        (pth,) = strict['pth_files'].values()
        self.assertIn('/build/__editable__.trace_probe_lab-0.1.0-py3-none-any', pth)
        self.assertIn('build/__editable__.trace_probe_lab-0.1.0-py3-none-any/trace_probe/__init__.py', strict['project_build_symlinks'])
        flat = RECORDS['editable-flat-default']
        (pth,) = flat['pth_files'].values()
        self.assertTrue(pth.startswith('import __editable___trace_probe_flat_0_1_0_finder;'))
        self.assertEqual(flat['finder_modules'], ['__editable___trace_probe_flat_0_1_0_finder.py'])
        self.assertIn('__editable___trace_probe_flat_0_1_0_finder.py', flat['wheel_members'])
        self.assertIn("use either the 'strict' or the", RECORDS['editable-src-compat']['stderr_tail'])
        self.assertNotIn("use either the 'strict'", src['stderr_tail'])

    def test_cited_source_lines(self):
        build_meta = (RETAINED / 'setuptools/build_meta.py').read_text().splitlines()
        self.assertIn('def prepare_metadata_for_build_wheel(', build_meta[367])
        self.assertIn('"--keep-egg-info",', build_meta[376])
        self.assertIn('def _bubble_up_info_directory(', build_meta[339])
        dist_info = (RETAINED / 'setuptools/command/dist_info.py').read_text().splitlines()
        self.assertIn('def run(self) -> None:', dist_info[95])
        self.assertIn('bdist_wheel.egg2dist(egg_info_dir, self.dist_info_dir)', dist_info[106])
        bdist = (RETAINED / 'setuptools/command/bdist_wheel.py').read_text().splitlines()
        self.assertIn('def egg2dist(', bdist[613])
        self.assertIn('adios(egginfo_path)', bdist[673])

    def test_walk_observations_resolve_to_recorded_values(self):
        walks = {w['id']: w for w in server.source_walks()}
        seen = 0
        for ident in ('packaging-egg-info-to-dist-info', 'packaging-editable-strategies'):
            for step in walks[ident]['steps']:
                for item in step.get('observed', []):
                    seen += 1
                    self.assertIn(item['record'], RECORDS)
                    self.assertEqual(item['exit_code'], 0)
                    self.assertTrue(item['provenance'].startswith('Measured execution, ASSISTANT_RUN'))
        self.assertGreaterEqual(seen, 18)
        steps = walks['packaging-egg-info-to-dist-info']['steps']
        for step in steps:
            body = (ROOT / step['source_file']).read_bytes()
            self.assertEqual(hashlib.sha256(body).hexdigest(), step['sha256'])

    def test_experiment_is_listed(self):
        ids = [e['id'] for e in server.experiment_index()]
        self.assertIn('backend-internals', ids)


if __name__ == '__main__':
    unittest.main()
