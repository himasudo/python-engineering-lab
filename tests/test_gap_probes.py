"""Invariants of evidence/gap-probes.json; each holds only because the recorded run showed it."""
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
DATA = json.loads((ROOT / 'evidence/gap-probes.json').read_text())
R = {r['id']: r for r in DATA['records']}


class GapProbes(unittest.TestCase):
    def test_every_probe_ended_as_expected(self):
        self.assertEqual(len(R), 29)
        for r in DATA['records']:
            with self.subTest(r['id']):
                self.assertEqual(r['exit_code'], r['expected_exit'])
                for key, value in r['expected_observations'].items():
                    self.assertEqual(r['observations'][key], value)
                self.assertTrue(r['passed'])
        self.assertIn('3.12.3', DATA['version'])
        text = json.dumps(DATA)
        for leak in ('/home/', '/root/'):
            self.assertNotIn(leak, text)

    def test_import_search_path_depends_on_how_python_was_started(self):
        self.assertEqual(R['import-cwd-inside']['observations']['sys_path_0'], "''")
        self.assertIn("No module named 'helper'", R['import-cwd-outside']['stderr'])
        self.assertEqual(R['import-script-outside']['cwd'], '<tmp>')
        self.assertEqual(R['import-script-outside']['observations']['sys_path_0'], "'<tmp>/proj'")
        self.assertIn('No module named app', R['import-m-outside']['stderr'])
        self.assertEqual(R['import-m-inside']['observations']['sys_path_0'], "'<tmp>/proj'")

    def test_shell_searches_path_then_forks_and_execs(self):
        r = R['shell-exec']
        self.assertEqual(r['environment_overrides']['PATH'], '/nonexistent:/usr/bin:/bin')
        lines = r['trace_excerpt']
        miss = next(i for i, l in enumerate(lines) if '/nonexistent/python3.12' in l and 'ENOENT' in l)
        clone = next(i for i, l in enumerate(lines) if 'clone(' in l)
        execve = next(i for i, l in enumerate(lines) if 'execve("/usr/bin/python3.12"' in l)
        self.assertLess(miss, clone)
        self.assertLess(clone, execve)
        self.assertNotEqual(lines[clone].split()[0], lines[execve].split()[0])  # the child pid runs execve

    def test_memory_map_places_each_probe(self):
        o = R['process-maps']['observations']
        self.assertEqual(o['c_function_in'], '/usr/bin/python3.12')
        self.assertTrue(o['libc_in'].endswith('libc.so.6'))
        self.assertEqual(o['stack_in'], '[stack]')
        maps = json.loads(R['process-maps']['stdout'])
        self.assertIn('r-xp', maps['probes']['PyNumber_Add (C function)']['perm'])
        self.assertIn('[heap]', maps['by_name'])

    def test_number_add_reads_the_type_pointer(self):
        first = R['disassemble-number-add']['first_instructions']
        self.assertIn('endbr64', first[0])
        self.assertTrue(any('48 8b 77 08' in l and 'mov    0x8(%rdi),%rsi' in l for l in first))

    def test_sdist_fallback(self):
        self.assertIn('Building wheel for trace-probe-lab', R['sdist-only']['stdout'])
        self.assertIn('Processing ./with-wheel/trace_probe_lab-0.1.0-py3-none-any.whl', R['sdist-and-wheel']['stdout'])
        self.assertNotIn('Building wheel', R['sdist-and-wheel']['stdout'])
        self.assertIn('No matching distribution found for trace-probe-lab', R['sdist-only-binary']['stderr'])

    def test_pip_option_precedence(self):
        self.assertIn('global.find-links: <lab>/artifacts/dependency-lab/wheelhouse', R['pip-config-debug']['stdout'])
        self.assertEqual(R['pip-config-file']['observations']['selected'], R['pip-config-cli-overrides']['observations']['selected'])
        self.assertIn('No matching distribution found for fde-app', R['pip-config-env-overrides']['stderr'])
        self.assertIn('--find-links', R['pip-config-cli-overrides']['command'])

    def test_how_pip_starts(self):
        script = R['pip-start-script']['bin_pip']
        self.assertTrue(script.startswith('#!<tmp>/venv/bin/python3.12\n'))
        self.assertIn('from pip._internal.cli.main import main', script)
        self.assertTrue(R['pip-start-module']['observations']['imports_runpy'])

    def test_lock_files_hold_paths_of_the_machine_that_wrote_them(self):
        self.assertIn('No such file or directory', R['lock-pylock-as-recorded']['stderr'])
        self.assertEqual(R['lock-pylock-relocated']['observations']['installed'], "['fde-app==1.5.0', 'fde-codec==2.5.1', 'fde-db==2.0.0']")
        self.assertIn('Hash mismatch for `fde-app==1.5.0`', R['lock-pylock-wrong-hash']['stderr'])
        self.assertIn('No such file or directory', R['lock-uv-sync-frozen']['stderr'])
        self.assertTrue(R['uv-version']['stdout'].startswith('uv '))

    def test_missing_version_is_rejected_by_the_backend(self):
        self.assertIn("`project` must contain ['version'] properties", R['omit-version']['stderr'])
        self.assertIn('Getting requirements to build wheel did not run successfully', R['omit-version']['stderr'])

    def test_public_index_download(self):
        r = R['public-pypi-download']
        self.assertIn('https://pypi.org/simple/', r['command'])
        self.assertEqual(r['observations']['downloaded_sha256'], '81383611a09c1bc0b08b76e0fd5829d7c6824c65b27a6aee339da133f4233ea2')
        provenance = json.loads((ROOT / 'evidence/wheel-provenance.json').read_text())
        self.assertIn(r['observations']['downloaded_sha256'], json.dumps(provenance))

    def test_empty_discovery_root_builds_a_wheel_without_code(self):
        r = R['discovery-empty-root']
        self.assertEqual(r['exit_code'], 0)
        self.assertEqual({n.split('/')[0] for n in r['wheel_members']}, {'trace_probe_lab-0.1.0.dist-info'})

    def test_venv_is_not_a_sandbox(self):
        o = R['namespaces-venv-vs-host']['observations']
        self.assertEqual((o['same_namespaces_as_host'], o['same_uid'], o['same_cgroup'], o['environment_reaches_venv']), (True, True, True, True))
        self.assertIn('cgroup', R['namespaces-venv-vs-host']['host']['ns'])

    def test_thread_and_interpreter_ids(self):
        s = R['thread-states']['states']
        self.assertEqual([s[k]['tstate_id'] for k in ('main', 'worker-1', 'worker-2')], [1, 2, 3])
        self.assertEqual({s[k]['interp_id'] for k in ('main', 'worker-1', 'worker-2')}, {0})
        self.assertEqual(s['main']['native_id'], s['pid'])
        self.assertEqual(s['subinterpreter_id'], 1)
        self.assertEqual(s['recursion_limit'], 1000)
        walk = next(w for w in json.loads((ROOT / 'content/execution_walks.json').read_text())['walks'] if w['id'] == 'thread-state')
        self.assertIn('thread-states', walk['context'])

    def test_omitted_build_fields(self):
        self.assertIn('missing-pyproject-build-system-requires', R['omit-build-requires']['stderr'])
        self.assertEqual(R['omit-build-requires']['wheel_members'], [])
        self.assertIn('trace_probe/__init__.py', R['omit-packages-find']['wheel_members'])


if __name__ == '__main__':
    unittest.main()
