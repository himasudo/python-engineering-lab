import copy
import hashlib
import json
from pathlib import Path
import unittest
import server
from tools import acceptance_report as ar

ROOT = Path(__file__).resolve().parents[1]


class ReviewMetadata(unittest.TestCase):
    def test_current_inventory_and_historical_capture_are_distinct(self):
        summary = server.evidence_summary()
        actual = summary['current']['deep_material']
        self.assertEqual(actual['sections'], sum(len(d['sections']) for d in server.depth_documents()))
        self.assertEqual(actual['walks'], len(server.source_walks()))
        self.assertEqual(summary['historical']['baseline_commit'], 'd14e9b4')
        self.assertEqual(summary['historical']['data'], json.loads((ROOT/'evidence/summary.json').read_text()))
        self.assertNotIn('application_tests', summary['current'], 'inventory must not invent test outcomes')
        latest = ROOT/'evidence/review-followup/verification.json'
        if latest.exists():
            self.assertEqual(summary['current']['recorded_verification'], json.loads(latest.read_text()))

    def test_acceptance_rejects_missing_review_dimensions_and_wrong_destinations(self):
        spec = json.loads(ar.SPEC.read_text())
        broken = copy.deepcopy(spec)
        broken['requirements'][0].pop('scope_status')
        broken['requirements'][0]['tools'] = [{'route':'#experiments/integration','shows':'incorrect destination'}]
        errors = ar.validate(broken)
        self.assertTrue(any('scope review' in e for e in errors))
        self.assertTrue(any('unknown destination' in e for e in errors))
        report = ar.render(spec, ar.computed_checks())
        self.assertIn('No completion percentage is computed', report)
        self.assertIn('Browser-unverified', report)

    def test_new_source_provenance_and_literal_walks_match(self):
        for row in json.loads((ROOT/'sources/remediation-provenance.json').read_text()):
            raw = (ROOT/row['path']).read_bytes()
            self.assertEqual(hashlib.sha256(raw).hexdigest(), row['sha256'])
            self.assertTrue((ROOT/row['license']).is_file())
            if 'upstream_blob' in row:
                self.assertEqual(hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest(), row['upstream_blob'])
