"""The failure lab's recorded runs must resolve, and their labels must match where they came from."""
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import server  # noqa: E402

FAILURES = server.failures_with_evidence()


class FailureLab(unittest.TestCase):
    def test_every_link_resolves(self):
        for f in FAILURES:
            self.assertEqual(len(f.get('measured_runs', [])), len(f.get('measured', [])), f['title'])
            for r in f.get('measured_runs', []):
                self.assertNotIn('error', r, (f['title'], r))
                self.assertTrue(r['command'])

    def test_labels_follow_the_source(self):
        for f in FAILURES:
            self.assertTrue(f['evidence'].startswith('Recipe to run in a disposable copy'), f['title'])
            self.assertEqual('measured run' in f['evidence'], bool(f.get('measured')), f['title'])
            for r in f.get('measured_runs', []):
                own = r['file'] in server.ASSISTANT_RUN_FILES
                self.assertEqual(r['provenance'].startswith('Measured execution, ASSISTANT_RUN'), own, r)
                self.assertEqual(r['provenance'].startswith('Captured historical evidence, inherited'), not own, r)

    def test_the_failure_runs_actually_failed(self):
        contrast = {'venv-pip-not-blocked', 'venv-ensurepip-source', 'uninstall-outside-env', 'relocated-direct',
                    'relocated-activation', 'shadow-script-dir-repr',
                    'discovery-empty-root'}  # the build succeeds; the failure is the missing package, shown by its wheel members
        for f in FAILURES:
            for r in f.get('measured_runs', []):
                if r['record'] in contrast:
                    self.assertEqual(r['exit_code'], 0, r['record'])
                else:
                    self.assertNotEqual(r['exit_code'], 0, (f['title'], r['record']))

    def test_ubuntu_failures_present_with_their_messages(self):
        by = {f['title']: f for f in FAILURES}
        self.assertIn('externally-managed-environment', by['Externally managed system Python (PEP 668)']['measured_runs'][0]['stderr_tail'])
        self.assertIn('RECORD file not found', by['pip cannot uninstall a Debian-installed package']['measured_runs'][0]['stderr_tail'])
        self.assertIn('not a supported wheel', by['Wrong wheel ABI or platform']['measured_runs'][0]['stderr_tail'])
        self.assertNotIn('No incompatible native wheel', by['Wrong wheel ABI or platform']['limitation'])


if __name__ == '__main__':
    unittest.main()
