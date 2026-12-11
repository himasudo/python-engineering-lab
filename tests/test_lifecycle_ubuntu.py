"""The Ubuntu python3.12 lifecycle run and the wheel provenance check must say what they claim."""
import hashlib
import json
from pathlib import Path
import subprocess
import unittest
import zipfile

ROOT = Path(__file__).resolve().parents[1]
RUN = ROOT / 'evidence/lifecycle-python312'
LOG = json.loads((RUN / 'lifecycle.json').read_text())
SUMMARY = json.loads((RUN / 'summary.json').read_text())
PROVENANCE = {r['id']: r for r in json.loads((ROOT / 'evidence/wheel-provenance.json').read_text())['records']}


def find(fragment):
    return [r for r in LOG if fragment in ' '.join(r['command'])]


class LifecycleUbuntu(unittest.TestCase):
    def test_every_command_exited_as_expected(self):
        self.assertEqual(len(LOG), SUMMARY['commands_recorded'])
        self.assertEqual(SUMMARY['unexpected_failures'], 0)
        for record in LOG:
            self.assertEqual(record['exit_code'], record['expected_exit'], record['command'])

    def test_interpreter_and_frontend_are_ubuntu_python312_and_pip24(self):
        self.assertEqual(SUMMARY['interpreter']['executable'], '/usr/bin/python3.12')
        self.assertTrue(SUMMARY['interpreter']['version'].startswith('3.12.3'))
        self.assertEqual(SUMMARY['frontend_pip'], '24.0')
        system_pip, venv_pip = [r['stdout'] for r in find('-m pip --version')]
        self.assertIn('/usr/lib/python3/dist-packages/pip', system_pip)
        self.assertIn('/target/lib/python3.12/site-packages/pip', venv_pip)

    def test_direct_hooks_used_the_lab_setuptools_not_the_system_one(self):
        hooks = find('from setuptools import build_meta as b')
        self.assertEqual(len(hooks), 4)
        for record in hooks:
            self.assertIn('-I', record['command'])
            self.assertTrue(record['stdout'].startswith('84.2.1 /tmp/lab-setuptools-84.2.1-'))

    def test_isolated_pip_wheel_ran_the_hooks(self):
        (record,) = find('-m pip wheel')
        for line in ('Installing build dependencies: finished', 'Getting requirements to build wheel: finished',
                     'Preparing metadata (pyproject.toml): finished', 'Building wheel for trace-probe-lab (pyproject.toml): finished'):
            self.assertIn(line, record['stdout'])

    def test_regular_copy_ignores_edit_and_editable_install_follows_it(self):
        records = find('EDITED')
        regular, editable, restored = records[0], records[1], records[2]
        self.assertIn('site-packages/trace_probe/__init__.py', find('print(trace_probe.__file__); print(trace_probe.accepts')[0]['stdout'])
        self.assertNotIn('EDITED', regular['stdout'])
        self.assertIn('specimen/src/trace_probe/__init__.py', editable['stdout'])
        self.assertIn('EDITED SOURCE RESOURCE', editable['stdout'])
        self.assertNotIn('EDITED', restored['stdout'])
        (pth,) = find('glob("*.pth")')
        self.assertIn("__editable__.trace_probe_lab-0.1.0.pth '/tmp/", pth['stdout'])
        self.assertIn("specimen/src\\n'", pth['stdout'])
        self.assertIn('"dir_info": {"editable": true}', LOG[-1]['stdout'])

    def test_built_artifacts_are_recorded_with_their_hashes(self):
        wheels = json.loads((RUN / 'wheels.json').read_text())
        for entry in wheels:
            body = (RUN / entry['filename']).read_bytes()
            self.assertEqual(hashlib.sha256(body).hexdigest(), entry['sha256'])
        with zipfile.ZipFile(RUN / 'trace_probe_lab-0.1.0-0.editable-py3-none-any.whl') as z:
            self.assertIn('__editable__.trace_probe_lab-0.1.0.pth', z.namelist())

    def test_script_refuses_to_write_into_evidence_root(self):
        result = subprocess.run(['python3', str(ROOT / 'experiments/lifecycle.py'), '--output-dir', 'evidence'],
                                capture_output=True, text=True, timeout=120)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('Refusing to write into evidence/ itself', result.stderr)


class WheelProvenance(unittest.TestCase):
    def test_downloads_matched_pypi_digests(self):
        for record in PROVENANCE.values():
            self.assertTrue(record['download_matches_pypi'], record['id'])
            self.assertEqual(record['lab_sha256'], hashlib.sha256((ROOT / record['lab_file']).read_bytes()).hexdigest())

    def test_rebuilt_wheels_differ_only_in_install_metadata(self):
        self.assertTrue(PROVENANCE['pip']['identical_archive'])
        for name in ('setuptools', 'packaging'):
            record = PROVENANCE[name]
            self.assertFalse(record['identical_archive'])
            self.assertEqual(record['only_lab'], [])
            self.assertTrue(all(m.endswith('.dist-info/RECORD') for m in record['differing_members']), record['differing_members'])
            self.assertTrue(all(m.rsplit('/', 1)[1] in ('INSTALLER', 'RECORD', 'REQUESTED') for m in record['only_upstream']))
            self.assertGreater(record['identical_py_members'], 0)


if __name__ == '__main__':
    unittest.main()
