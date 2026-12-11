"""The recorded pip hook exchange must agree with itself and with the retained pip sources."""
import hashlib
import json
from pathlib import Path
import sys
import unittest
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import server  # noqa: E402

EVIDENCE = json.loads((ROOT / 'evidence/hook-exchange.json').read_text())
RECORDS = {r['id']: r for r in EVIDENCE['records']}
PIP26 = ROOT / 'artifacts/pip-26.2.2-py3-none-any.whl'
RETAINED26 = ROOT / 'sources/pip-26.2.2'
RETAINED24 = ROOT / 'sources/pip-24.0-debian'
SUCCESS = ['pip24-wheel', 'pip26-wheel', 'pip26-wheel-venviso', 'pip24-editable', 'pip24-editable-noiso', 'pip24-install',
           'pip24-wheel-no-build-system']


def hook(record, name):
    return next(h for h in RECORDS[record]['data']['hooks'] if h['hook'] == name)


class HookExchange(unittest.TestCase):
    def test_every_case_ended_as_expected(self):
        self.assertEqual(set(RECORDS), set(SUCCESS) | {'pip24-wheel-missing-backend', 'pip26-wheel-missing-backend'})
        for record in RECORDS.values():
            with self.subTest(record=record['id']):
                self.assertEqual(record['exit_code'], record['expected_exit'])
                self.assertTrue(record['passed'])
        self.assertIn('3.12.3', EVIDENCE['version'])
        self.assertEqual(RECORDS['pip24-wheel']['data']['pip_version'], '24.0')
        self.assertEqual(RECORDS['pip26-wheel']['data']['pip_version'], '26.2.2')

    def test_hook_sequences(self):
        wheel = ['get_requires_for_build_wheel', 'prepare_metadata_for_build_wheel', 'build_wheel']
        for ident in ('pip24-wheel', 'pip26-wheel', 'pip26-wheel-venviso'):
            self.assertEqual([h['hook'] for h in RECORDS[ident]['data']['hooks']], wheel)
        self.assertEqual([h['hook'] for h in RECORDS['pip24-editable']['data']['hooks']],
                         ['_supported_features', 'get_requires_for_build_editable', 'prepare_metadata_for_build_editable', 'build_editable'])
        # Without isolation pip asks for no build requirements at all.
        self.assertEqual([h['hook'] for h in RECORDS['pip24-editable-noiso']['data']['hooks']],
                         ['_supported_features', 'prepare_metadata_for_build_editable', 'build_editable'])
        self.assertEqual(hook('pip24-editable', '_supported_features')['output_json']['return_val'], ['build_editable'])

    def test_every_successful_exchange_is_a_json_round_trip(self):
        for ident in SUCCESS:
            for h in RECORDS[ident]['data']['hooks']:
                with self.subTest(record=ident, hook=h['hook']):
                    self.assertEqual(h['exchange_dir_files'], ['input.json', 'output.json'])
                    self.assertEqual(set(h['input_json']), {'kwargs'})
                    self.assertFalse(h['output_json']['unsupported'])
                    self.assertEqual(h['output_json']['return_val'], h['returned'])
                    self.assertEqual(h['argv'][2], h['hook'])
                    self.assertTrue(h['argv'][1].endswith('_in_process.py'))
                    self.assertEqual(h['argv'][3:], h['argv'][3:4])
        self.assertEqual(hook('pip26-wheel', 'build_wheel')['returned'], 'trace_probe_lab-0.1.0-py3-none-any.whl')
        self.assertEqual(hook('pip24-editable', 'build_editable')['returned'], 'trace_probe_lab-0.1.0-0.editable-py3-none-any.whl')
        meta = hook('pip26-wheel', 'prepare_metadata_for_build_wheel')
        built = hook('pip26-wheel', 'build_wheel')
        self.assertEqual(built['input_json']['kwargs']['metadata_directory'],
                         meta['input_json']['kwargs']['metadata_directory'] + '/' + meta['returned'])

    def test_backend_variable_was_renamed_between_vendored_versions(self):
        self.assertEqual(hook('pip24-wheel', 'build_wheel')['extra_environ'], {'PEP517_BUILD_BACKEND': 'setuptools.build_meta'})
        self.assertEqual(hook('pip26-wheel', 'build_wheel')['extra_environ'], {'_PYPROJECT_HOOKS_BUILD_BACKEND': 'setuptools.build_meta'})
        text24 = (RETAINED24 / 'pip/_vendor/pyproject_hooks/_in_process/_in_process.py').read_text()
        text26 = (RETAINED26 / 'pip/_vendor/pyproject_hooks/_in_process/_in_process.py').read_text()
        self.assertIn("os.environ['PEP517_BUILD_BACKEND']", text24)
        self.assertIn('os.environ["_PYPROJECT_HOOKS_BUILD_BACKEND"]', text26)

    def test_script_path_depends_on_how_pip_is_imported(self):
        self.assertTrue(RECORDS['pip26-wheel']['data']['pip_file'].startswith('<lab>/artifacts/pip-26.2.2-py3-none-any.whl/'))
        for h in RECORDS['pip26-wheel']['data']['hooks']:
            self.assertRegex(h['argv'][1], r'^/tmp/tmp[^/]+_in_process\.py$')
        for h in RECORDS['pip24-wheel']['data']['hooks']:
            self.assertEqual(h['argv'][1], '/usr/lib/python3/dist-packages/pip/_vendor/pyproject_hooks/_in_process/_in_process.py')

    def test_virtual_isolation_uses_sitecustomize_and_pythonpath(self):
        for ident in ('pip24-wheel', 'pip26-wheel', 'pip24-editable'):
            h = hook(ident, RECORDS[ident]['data']['hooks'][-1]['hook'])
            site_dir = h['environ']['PYTHONPATH']
            with self.subTest(record=ident):
                self.assertTrue(site_dir.endswith('/site'))
                self.assertEqual(h['environ']['PYTHONNOUSERSITE'], '1')
                self.assertEqual(h['probe']['sitecustomize'], site_dir + '/sitecustomize.py')
                self.assertEqual(h['probe']['path'][1], site_dir)
                self.assertIn('site.addsitedir(path)', h['sitecustomize_py'])
                self.assertTrue(h['probe']['setuptools_origin'].startswith(site_dir[:-len('site')] + 'overlay/'))
                self.assertEqual(h['probe']['setuptools_version'], '84.2.1')
                self.assertTrue(h['environ']['PATH'].endswith(':<inherited PATH>'))
        # Debian's local scheme on the system interpreter; plain site-packages inside a venv.
        self.assertIn('/overlay/local/lib/python3.12/dist-packages/', hook('pip24-wheel', 'build_wheel')['probe']['setuptools_origin'])
        self.assertIn('/overlay/lib/python3.12/site-packages/', hook('pip24-editable', 'build_editable')['probe']['setuptools_origin'])

    def test_venv_isolation_uses_a_real_venv(self):
        h = hook('pip26-wheel-venviso', 'build_wheel')
        env_dir = h['probe']['prefix']
        self.assertTrue(env_dir.startswith('/tmp/pip-build-env-'))
        self.assertEqual(h['argv'][0], env_dir + '/bin/python3.12')
        self.assertEqual(h['probe']['base_prefix'], '/usr')
        self.assertEqual(h['environ']['PYTHONPATH'], '')
        self.assertIsNone(h['environ']['PYTHONNOUSERSITE'])
        self.assertFalse(h['probe']['enable_user_site'])
        self.assertNotIn('pip-build-env', h['probe']['sitecustomize'] or '')
        self.assertEqual(h['probe']['setuptools_origin'], env_dir + '/lib/python3.12/site-packages/setuptools/__init__.py')
        self.assertEqual(h['environ']['PATH'], env_dir + '/bin:<inherited PATH>')

    def test_no_isolation_builds_with_what_the_venv_has(self):
        for h in RECORDS['pip24-editable-noiso']['data']['hooks']:
            self.assertIsNone(h['environ']['PYTHONPATH'])
            self.assertEqual(h['environ']['PATH'], '<inherited PATH>')
            self.assertEqual(h['probe']['setuptools_origin'], '<tmp>/venv/lib/python3.12/site-packages/setuptools/__init__.py')
        self.assertEqual(RECORDS['pip24-editable-noiso']['data']['nested'][0]['argv'][2], '_supported_features')

    def test_nested_build_dependency_install(self):
        nested24 = RECORDS['pip24-wheel']['data']['nested'][0]['argv']
        self.assertEqual(nested24[1], '/usr/lib/python3/dist-packages/pip/__pip-runner__.py')
        for flag in ('--ignore-installed', '--no-user', '--prefix', '--no-index', '--find-links'):
            self.assertIn(flag, nested24)
        self.assertEqual(nested24[-2:], ['--', 'setuptools>=77'])
        nested26 = RECORDS['pip26-wheel']['data']['nested'][0]['argv']
        self.assertEqual(nested26[1], '<lab>/artifacts/pip-26.2.2-py3-none-any.whl/pip')
        self.assertEqual(nested26[nested26.index('--target') + 1], '')
        self.assertIn('--ignore-installed', nested26)
        venv26 = RECORDS['pip26-wheel-venviso']['data']['nested'][0]['argv']
        self.assertNotIn('--ignore-installed', venv26)
        self.assertTrue(venv26[0].endswith('/bin/python3.12'))

    def test_missing_backend_is_reported_through_output_json(self):
        for ident, line in (('pip24-wheel-missing-backend', 321), ('pip26-wheel-missing-backend', 402)):
            record = RECORDS[ident]
            out = record['data']['hooks'][0]['output_json']
            with self.subTest(record=ident):
                self.assertEqual(record['exit_code'], 2)
                self.assertTrue(out['no_backend'])
                self.assertIsNone(out['return_val'])
                self.assertIn("No module named 'setuptools.build_meta_missing'", out['traceback'])
                self.assertIn(f'line {line}, in _call_hook', record['stderr_tail'])
                self.assertEqual(len(record['data']['hooks']), 1)
        self.assertEqual(RECORDS['pip26-wheel-missing-backend']['data']['hooks'][0]['output_json']['backend_error'],
                         "Cannot import 'setuptools.build_meta_missing'")
        self.assertNotIn('backend_error', RECORDS['pip24-wheel-missing-backend']['data']['hooks'][0]['output_json'])

    def test_regular_install_builds_through_the_wheel_hooks_then_installs(self):
        record = RECORDS['pip24-install']
        self.assertEqual(record['command'][-1], '<tmp>/specimen')
        self.assertNotIn('--no-deps', record['command'])
        self.assertEqual([h['hook'] for h in record['data']['hooks']],
                         ['get_requires_for_build_wheel', 'prepare_metadata_for_build_wheel', 'build_wheel'])
        self.assertEqual([n['command_desc'] for n in record['data']['nested']],
                         ['pip subprocess to install build dependencies', 'Getting requirements to build wheel',
                          'Preparing metadata (pyproject.toml)', 'Building wheel for trace-probe-lab (pyproject.toml)'])
        self.assertIn('Successfully installed packaging-26.4 trace-probe-lab-0.1.0', record['stdout_tail'])
        self.assertEqual(hook('pip24-install', 'build_wheel')['returned'], 'trace_probe_lab-0.1.0-py3-none-any.whl')
        # Captured later with --only; the earlier records keep their own capture.
        self.assertIn('record_captured_utc', record)
        self.assertTrue(any(x.startswith('Records pip24-install were captured in a later run') for x in EVIDENCE['limits']))
        self.assertNotIn('record_captured_utc', RECORDS['pip24-wheel'])

    def test_project_without_build_system_table_uses_the_legacy_backend(self):
        record = RECORDS['pip24-wheel-no-build-system']
        self.assertEqual(record['command'][-1], '<tmp>/no-build-system')
        self.assertEqual({h['build_backend'] for h in record['data']['hooks']}, {'setuptools.build_meta:__legacy__'})
        self.assertEqual([h['hook'] for h in record['data']['hooks']],
                         ['get_requires_for_build_wheel', 'prepare_metadata_for_build_wheel', 'build_wheel'])
        self.assertEqual(record['data']['nested'][0]['argv'][-2:], ['--', 'setuptools>=40.8.0'])
        self.assertEqual(hook('pip24-wheel-no-build-system', 'build_wheel')['returned'], 'trace_probe_lab-0.1.0-py3-none-any.whl')
        self.assertTrue(any(x.startswith('Records pip24-wheel-no-build-system were captured in a later run') for x in EVIDENCE['limits']))

    def test_retained_pip26_files_are_wheel_members(self):
        with zipfile.ZipFile(PIP26) as wheel:
            for rel in ('pip/_vendor/pyproject_hooks/_impl.py', 'pip/_vendor/pyproject_hooks/_in_process/_in_process.py',
                        'pip/_vendor/pyproject_hooks/_in_process/__init__.py', 'pip/_internal/build_env/installer.py',
                        'pip/_internal/utils/subprocess.py', 'pip/_internal/cli/base_command.py', 'pip/_internal/cli/status_codes.py'):
                with self.subTest(member=rel):
                    self.assertEqual((RETAINED26 / rel).read_bytes(), wheel.read(rel))

    def test_retained_ubuntu_files_match_their_recorded_hashes(self):
        meta = json.loads((RETAINED24 / 'SOURCE.json').read_text())
        for rel, entry in meta['files'].items():
            with self.subTest(file=rel):
                self.assertEqual(hashlib.sha256((RETAINED24 / rel).read_bytes()).hexdigest(), entry['sha256'])

    def test_cited_lines(self):
        def line(root, rel, number):
            return (root / rel).read_text().splitlines()[number - 1]
        self.assertIn('def _call_hook', line(RETAINED26, 'pip/_vendor/pyproject_hooks/_impl.py', 378))
        self.assertIn('raise BackendUnavailable(', line(RETAINED26, 'pip/_vendor/pyproject_hooks/_impl.py', 402))
        self.assertIn('raise BackendUnavailable(', line(RETAINED24, 'pip/_vendor/pyproject_hooks/_impl.py', 321))
        self.assertIn('return UNKNOWN_ERROR', line(RETAINED26, 'pip/_internal/cli/base_command.py', 167))
        self.assertIn('return UNKNOWN_ERROR', line(RETAINED24, 'pip/_internal/cli/base_command.py', 224))
        self.assertIn('UNKNOWN_ERROR = 2', (RETAINED26 / 'pip/_internal/cli/status_codes.py').read_text())

    def test_walk_observations_resolve(self):
        walks = {w['id']: w for w in server.source_walks()}
        for ident in ('packaging-hook-exchange', 'packaging-build-env-ubuntu-pip24'):
            for step in walks[ident]['steps']:
                with self.subTest(walk=ident, line=step['line']):
                    self.assertTrue(step['observed'])
                    for obs in step['observed']:
                        self.assertEqual(obs['provenance'], 'Measured execution, ASSISTANT_RUN (evidence/hook-exchange.json)')
        self.assertIn('hook-exchange', [e['id'] for e in server.experiment_index()])

    def test_no_container_paths(self):
        text = (ROOT / 'evidence/hook-exchange.json').read_text()
        self.assertNotIn('/home/', text)
        self.assertNotIn('/root/', text)


if __name__ == '__main__':
    unittest.main()
