"""Execute real builds: editor identity and inherited configuration must not falsify results."""
import os
import shlex
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import server
from workbench.runner import ROOT, build_case, native_toolchain

SPECIMEN = (ROOT / 'specimen/pyproject.toml').read_text()


class BuildRegressions(unittest.TestCase):
    def test_host_pip_target_and_configuration_cannot_redirect_writes(self):
        with tempfile.TemporaryDirectory() as temporary:
            base = Path(temporary)
            outside = base / 'outside'
            home = base / 'home'
            home.mkdir()
            (home / 'pip.conf').write_text('[global]\ntarget = ' + str(outside) + '\n')
            poison = {'PIP_TARGET': str(outside), 'PIP_PREFIX': str(outside), 'PIP_USER': '1',
                      'PIP_CONFIG_FILE': str(home / 'pip.conf'), 'HOME': str(home),
                      'PYTHONPATH': str(outside), 'PYTHONHOME': str(outside),
                      'CC': 'missing-audit-compiler'}
            with patch.dict(os.environ, poison):
                result = build_case('metadata-static')
            self.assertFalse(outside.exists(), 'pip wrote outside the run directory')
            self.assertEqual(Path(result['target_identity']['prefix']), Path(result['commands'][0]['command'][-1]))
            self.assertTrue(all(c['exit_code'] == 0 for c in result['commands']), result['phase_exit_codes'])
            for command in result['commands']:
                env = command['environment']
                self.assertNotIn('environment_overrides', command)
                self.assertEqual(env['PIP_CONFIG_FILE'], os.devnull)
                self.assertNotIn('PIP_TARGET', env)
                self.assertNotEqual(env['HOME'], str(home))

    def test_distribution_rename_and_omitted_script_are_supported_edits(self):
        text = SPECIMEN.replace('name = "trace-probe-lab"', 'name = "renamed-audit-probe"')
        text = text.replace('[project.scripts]\ntrace-probe = "trace_probe.cli:main"\n', '')
        result = build_case('metadata-static', text)
        self.assertTrue(all(c['exit_code'] == 0 for c in result['commands']), result['phase_exit_codes'])
        self.assertIn('Name: renamed-audit-probe', result['installed_metadata']['METADATA'])
        self.assertNotIn('generated console wrapper', result['phase_exit_codes'])
        self.assertIn({'console_wrapper_declared': False, 'console_wrapper_exists': False}, result['observations'])

    def test_missing_root_reports_failed_build_without_predicting_an_artifact(self):
        result = server.analyze_toml(SPECIMEN.replace('where = ["src"]', 'where = ["lib"]'), build_wheel=True)
        self.assertFalse(result['ok'])
        self.assertEqual(result['stages']['parse'], 'passed')
        self.assertEqual(result['stages']['checks'], 'passed')
        self.assertEqual(result['stages']['discovery'], 'passed')
        self.assertEqual(result['stages']['build'], 'failed')
        self.assertNotIn('wheel', result['setuptools'])
        self.assertIn('egg_base', ' '.join(result['errors']))
        self.assertNotIn('would hold metadata', ' '.join(result['warnings']))

    def test_native_compiler_outside_default_path_builds_without_host_flags(self):
        gcc, gxx = shutil.which('gcc'), shutil.which('g++')
        if not gcc or not gxx:
            self.skipTest('GCC and G++ required for the nonstandard toolchain regression')
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary) / 'compiler tools'
            directory.mkdir()
            (directory/'gcc').symlink_to(gcc)
            (directory/'g++').symlink_to(gxx)
            with patch.dict(os.environ, {'PATH':str(directory), 'CC':'missing-compiler', 'CFLAGS':'--invalid-host-flag'}):
                tools = native_toolchain()
                self.assertEqual(shlex.split(tools['CC']), [str(directory/'gcc')])
                result = build_case('native-extension')
            self.assertEqual(result['phase_exit_codes']['build wheel'], 0)
            self.assertEqual(result['phase_exit_codes']['import/application probe'], 0)
            self.assertEqual(result['phase_exit_codes']['native wrong initialization symbol (expected failure)'], 1)
            for command in result['commands']:
                self.assertEqual(command['environment']['CC'], tools['CC'])
                self.assertNotIn('CFLAGS', command['environment'])
