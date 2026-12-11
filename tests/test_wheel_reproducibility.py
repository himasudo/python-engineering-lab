"""Invariants of evidence/wheel-reproducibility.json; they hold only if the recorded builds show them."""
import hashlib,json,unittest,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]

class WheelReproducibilityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d=json.loads((ROOT/'evidence/wheel-reproducibility.json').read_text())
        cls.by={r['id']:r for r in cls.d['records']};cls.cmp={(c['first'],c['second']):c for c in cls.d['comparisons']}
    def test_every_build_succeeded_with_the_recorded_tools(self):
        self.assertEqual(self.d['pip_version'],'24.0')
        for r in self.d['records']:
            self.assertEqual(r['exit_code'],0,r['id']);self.assertEqual(r['generator'],'Generator: setuptools (84.2.1)')
        self.assertNotIn('/home/',json.dumps(self.d))
    def test_without_source_date_epoch_only_timestamps_change(self):
        for pair in [('plain-1','plain-2'),('plain-1','touched')]:
            c=self.cmp[pair];self.assertFalse(c['same_sha256']);self.assertEqual(c['content_differs'],[]);self.assertTrue(c['date_time_differs'])
            self.assertTrue(all(n.startswith('trace_probe_lab-0.1.0.dist-info/') for n in self.cmp[('plain-1','plain-2')]['date_time_differs']))
        self.assertIn('trace_probe/__init__.py',self.cmp[('plain-1','touched')]['date_time_differs'])
        self.assertEqual(len({self.by[i]['size'] for i in ('plain-1','plain-2','touched')}),1)
    def test_source_date_epoch_gives_identical_bytes_and_still_shows_content_changes(self):
        self.assertTrue(self.cmp[('epoch-1','epoch-2')]['same_sha256']);self.assertTrue(self.cmp[('epoch-1','epoch-touched')]['same_sha256'])
        self.assertEqual(self.d['epoch_member_date_times'],[[1980,1,1,0,0,0]])
        edited=self.cmp[('epoch-1','epoch-edited')]
        self.assertFalse(edited['same_sha256']);self.assertEqual(edited['content_differs'],['trace_probe/message.txt','trace_probe_lab-0.1.0.dist-info/RECORD'])
    def test_retained_lifecycle_wheel_has_the_same_member_bytes(self):
        retained=ROOT/self.d['retained']['file']
        self.assertEqual(hashlib.sha256(retained.read_bytes()).hexdigest(),self.d['retained']['sha256'])
        with zipfile.ZipFile(retained) as z:self.assertEqual([i.filename for i in z.infolist()],[m['name'] for m in self.d['retained']['members']])
        c=self.cmp[('retained-lifecycle-wheel','plain-1')];self.assertEqual(c['content_differs'],[]);self.assertFalse(c['same_sha256'])

if __name__=='__main__':unittest.main()
