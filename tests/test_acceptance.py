"""ACCEPTANCE_REPORT.md: every reference in content/acceptance.json resolves and the report is current."""
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import acceptance_report as ar  # noqa: E402


class Acceptance(unittest.TestCase):
    def setUp(self):
        self.spec = json.loads(ar.SPEC.read_text())

    def test_every_reference_resolves(self):
        self.assertEqual(ar.validate(self.spec), [])

    def test_computed_constraints_hold(self):
        for cid, (ok, detail) in ar.computed_checks().items():
            self.assertIsNot(ok, False, f'{cid}: {detail}')

    def test_report_is_current(self):
        if ar.git('rev-parse', 'HEAD') is None:
            self.skipTest('the computed constraint rows need git history')
        self.assertEqual(ar.REPORT.read_text(), ar.render(self.spec, ar.computed_checks()))

    def test_one_entry_per_requirement_and_partial_entries_state_a_gap(self):
        self.assertEqual(len(self.spec['requirements']), 162)
        for e in self.spec['requirements']:
            if e['status'] in ('partial', 'test'):
                self.assertTrue(e['gap'], e['id'])

    def test_validator_reports_a_broken_reference(self):
        broken = json.loads(json.dumps(self.spec))
        broken['requirements'][0]['explanation'][0]['heading'] += ' (renamed)'
        broken['requirements'][0]['evidence'][0]['record'] = 'no-such-record'
        problems = ar.validate(broken)
        self.assertTrue(any('no heading' in p for p in problems))
        self.assertTrue(any('no record' in p for p in problems))


if __name__ == '__main__':
    unittest.main()
