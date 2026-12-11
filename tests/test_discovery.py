"""Real setuptools discovery in the configuration inspector (workbench/discovery.py).

These run setuptools 84.2.1 from artifacts/ in a subprocess on fixed trees; each takes well under
a second. They pin the behaviours the old preview got wrong: automatic discovery applies a
src-layout and excludes tests, rather than listing src.* and tests.
"""
import sys
import tomllib
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import server  # noqa: E402
from workbench import discovery  # noqa: E402

SPECIMEN = (ROOT / 'specimen/pyproject.toml').read_text()
AUTO = SPECIMEN.split('[tool.setuptools.packages.find]')[0] + '[tool.setuptools.package-data]' + SPECIMEN.split('[tool.setuptools.package-data]')[1]


class RealDiscovery(unittest.TestCase):
    def test_automatic_discovery_uses_src_layout_not_root_scan(self):
        r = server.analyze_toml(AUTO)
        self.assertTrue(r['ok'], r['errors'])
        self.assertEqual(r['packages'], ['acme', 'acme.metrics', 'trace_probe'])
        self.assertEqual(r['setuptools']['discovery']['package_dir'], {'': 'src'})
        self.assertFalse(any(p.startswith(('src', 'tests')) for p in r['packages']))
        self.assertIn('automatic discovery', ' '.join(r['warnings']))
        self.assertIn('setuptools 84.2.1', r['discovery'])

    def test_specimen_find_config_and_wheel(self):
        r = server.analyze_toml(SPECIMEN, build_wheel=True)
        self.assertEqual(r['packages'], ['trace_probe'])
        wheel = r['setuptools']['wheel']
        self.assertEqual(wheel['filename'], 'trace_probe_lab-0.1.0-py3-none-any.whl')
        self.assertIn('trace_probe/banner.txt', wheel['entries'])
        self.assertNotIn('acme/metrics/core.py', wheel['entries'])
        self.assertIn('Requires-Dist: pytest>=8; extra == "dev"', wheel['METADATA'])
        self.assertEqual(wheel['top_level'], ['trace_probe'])

    def test_flat_layout_excludes_tests_and_docs(self):
        r = server.analyze_toml(AUTO, tree='flat-layout')
        self.assertEqual(r['packages'], ['trace_probe'])
        self.assertEqual(r['setuptools']['discovery']['package_dir'], {})

    def test_flat_layout_with_two_packages_is_refused(self):
        r = server.analyze_toml(AUTO, tree='flat-ambiguous')
        self.assertFalse(r['ok'])
        self.assertEqual(r['setuptools']['discovery_error']['type'], 'PackageDiscoveryError')
        self.assertIn("Multiple top-level packages discovered in a flat-layout: ['helpers', 'trace_probe']", r['setuptools']['discovery_error']['message'])

    def test_missing_init_depends_on_namespaces_setting(self):
        self.assertEqual(server.analyze_toml(AUTO, tree='src-missing-init')['packages'], ['trace_probe'])
        self.assertEqual(server.analyze_toml(SPECIMEN, tree='src-missing-init')['packages'], [])

    def test_code_importing_settings_are_not_passed_on(self):
        text = SPECIMEN + '\n[tool.setuptools.cmdclass]\nbuild_py = "os:system"\n[tool.setuptools.dynamic]\nreadme = {file = ["README.md"]}\n'
        r = server.analyze_toml(text)
        self.assertNotIn('cmdclass', r['setuptools']['pyproject_used'])
        self.assertNotIn('dynamic', r['setuptools']['pyproject_used'])
        self.assertEqual(len(r['setuptools']['notes']), 2)

    def test_paths_outside_tree_are_refused(self):
        for bad in ['[project]\nname="x"\nreadme="../../etc/passwd"\n',
                    '[project]\nname="x"\n[tool.setuptools.package-dir]\n"" = "/etc"\n',
                    '[project]\nname="x"\n[tool.setuptools.package-data]\ntrace_probe = ["../../*"]\n']:
            with self.subTest(bad), self.assertRaises(ValueError):
                discovery.run(tomllib.loads(bad))
        with self.assertRaises(ValueError):
            discovery.run({}, tree='/etc')

    def test_written_pyproject_round_trips(self):
        data = tomllib.loads(SPECIMEN)
        clean, _ = discovery.sanitise(data)
        self.assertEqual(tomllib.loads(discovery._toml(clean))['project'], data['project'])
        self.assertEqual(tomllib.loads(discovery._toml({'tool': {'setuptools': {'packages': {'find': {}}}}})), {'tool': {'setuptools': {'packages': {'find': {}}}}})


if __name__ == '__main__':
    unittest.main()
