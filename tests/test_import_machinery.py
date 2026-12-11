"""The import simulator's constants and cited lines must match the measurement and the retained source."""
import json
from pathlib import Path
import re
import shutil
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = json.loads((ROOT / 'evidence/import-machinery.json').read_text())
RECORDS = {r['id']: r for r in EVIDENCE['records']}
CORE = (ROOT / 'web/core.mjs').read_text()
BOOT = (ROOT / 'sources/cpython-3.12.3/Lib/importlib/_bootstrap_external.py').read_text().splitlines()
SITE = (ROOT / 'sources/ubuntu-python3.12-3.12.3-1ubuntu0.18/patched/Lib/site.py').read_text().splitlines()


def js_list(key):
    m = re.search(rf'\b{key}:(\[[^\]]*\])', CORE)
    assert m, key
    return json.loads(m.group(1))


class ImportMachinery(unittest.TestCase):
    def test_all_records_passed(self):
        self.assertEqual([r['id'] for r in EVIDENCE['records'] if r.get('passed') is False], [])
        self.assertIn('3.12.3', EVIDENCE['version'])

    def test_builtin_and_frozen_names_match_measurement(self):
        data = RECORDS['startup-isolated']['data']
        self.assertEqual(js_list('builtin'), data['builtin_module_names'])
        self.assertEqual(js_list('frozen'), [n for n in data['frozen_module_names'] if 'hello' not in n])

    def test_startup_modules_match_measurement(self):
        nosite = RECORDS['startup-isolated-nosite']['data']['modules']
        site = RECORDS['startup-isolated']['data']['modules']
        self.assertEqual(js_list('startupNoSite'), nosite)
        added = sorted(set(site) - set(nosite))
        host_only = {'_distutils_hack', '_tarfile_data_filter_default'}  # from .pth files, see pth-files record
        self.assertEqual(js_list('startupSite'), [m for m in added if m not in host_only])

    def test_paths_and_suffixes_match_measurement(self):
        data = RECORDS['startup-isolated']['data']
        self.assertEqual(js_list('stdlib'), RECORDS['startup-isolated-nosite']['data']['path'])
        self.assertEqual(js_list('siteDirs'), data['path'][3:])
        self.assertEqual(js_list('extension'), data['suffixes']['extension'])
        self.assertEqual(data['meta_path'][-3:], ['_frozen_importlib.BuiltinImporter', '_frozen_importlib.FrozenImporter',
                                                 '_frozen_importlib_external.PathFinder'])
        self.assertEqual(RECORDS['startup-isolated-nosite']['data']['meta_path'], data['meta_path'][-3:])
        self.assertIsNone(data['path_importer_cache']['/usr/lib/python312.zip'])

    def test_measured_rules_the_model_encodes(self):
        p = RECORDS['precedence']['data']
        self.assertTrue(p['pkgx']['origin'].endswith('entryA/pkgx.py'))
        self.assertIsNone(p['emptyns']['origin'])
        self.assertTrue(p['nsx']['origin'].endswith('entryB/nsx/__init__.py'))
        self.assertEqual(p['both']['loader'], 'SourceFileLoader')
        self.assertEqual(p['onlypyc']['loader'], 'SourcelessFileLoader')
        s = RECORDS['shadow-script-dir-repr']['data']
        self.assertEqual((s['json_is_shadow'], s['os_is_shadow'], s['os_origin']), (True, False, 'frozen'))
        self.assertEqual(s['already_imported_before_main'], {'os': True, 'json': False})
        c = RECORDS['finder-cache']['data']
        self.assertEqual((c['missing_entry'], c['empty_string_key'], c['cwd_key']), ('None', "'absent'", 'FileFinder'))
        self.assertTrue(RECORDS['pth-processing']['data']['import_line_ran'])
        self.assertEqual(len(RECORDS['pth-processing']['data']['added']), 2)  # site dir + 'real'; missing-dir skipped

    def test_cited_source_lines(self):
        self.assertIn('FileFinder.find_spec order (_bootstrap_external.py 3.12.3, line 1593)', CORE)
        self.assertTrue(BOOT[1592].lstrip().startswith('def find_spec(self, fullname, target=None):'))
        self.assertIn("raise ImportError('only directories are supported'", BOOT[1687])
        self.assertTrue(any('is_namespace = _path_isdir(base_path)' in l for l in BOOT[1620:1630]))
        self.assertTrue(any(l.strip().startswith('if line.startswith(("import ", "import\\t")):') for l in SITE[195:205]))
        self.assertTrue(any('if name.endswith(".pth") and not name.startswith(".")' in l for l in SITE[235:245]))

    @unittest.skipUnless(shutil.which('node'), 'node not installed')
    def test_node_model_tests(self):
        p = subprocess.run(['node', '--test', 'tests/import_model.test.mjs', 'tests/import_ui.test.mjs'], cwd=ROOT,
                           capture_output=True, text=True, timeout=120)
        self.assertEqual(p.returncode, 0, p.stdout[-2000:] + p.stderr[-2000:])


if __name__ == '__main__':
    unittest.main()
