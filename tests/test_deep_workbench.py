import hashlib,json,unittest
from pathlib import Path
from urllib.request import Request,urlopen
from urllib.error import HTTPError
import threading
from unittest.mock import patch
import server
from workbench.runner import validate_override,CASES
from workbench.resolution import solve,inspect_requirement
ROOT=Path(__file__).resolve().parents[1]

class TargetResolutionTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):cls.examples=json.loads((ROOT/'content/dependency_examples.json').read_text())
 def test_all_target_presets_match_their_declared_assignments(self):
  for e in self.examples['examples']:
   with self.subTest(case=e['id']):self.assertEqual(solve({**e,'candidates':self.examples['candidates']})['selected'],e['expected'])
 def test_real_version_ordering_is_not_lexical(self):
  r=solve({'candidates':[{'name':'pkg','version':'2.9'},{'name':'pkg','version':'2.10'}],'requirements':['pkg>=2']});self.assertEqual(r['selected'],{'pkg':'2.10'})
 def test_prerelease_policy_is_explicit(self):
  data={'candidates':self.examples['candidates'],'requirements':['fde-codec<2.5']}
  self.assertEqual(solve(data)['selected']['fde-codec'],'2.3.0');self.assertEqual(solve({**data,'prereleases':'allow'})['selected']['fde-codec'],'2.4.0rc1')
 def test_extras_added_by_later_requirement_reach_fixed_point(self):
  catalog=[{'name':'root','version':'1','requires_dist':['feature==1','other==1']},{'name':'feature','version':'1','requires_dist':['helper==1; extra == "fast"']},{'name':'other','version':'1','requires_dist':['feature[fast]==1']},{'name':'helper','version':'1'}]
  self.assertEqual(solve({'candidates':catalog,'requirements':['root']})['selected']['helper'],'1')
 def test_constraint_does_not_add_unrequested_distribution(self):
  self.assertEqual(solve({'candidates':[{'name':'a','version':'1'}],'requirements':['a'],'constraints':['unrequested==9']})['selected'],{'a':'1'})
 def test_inconsistent_cycle_terminates_without_assignment(self):
  data={'candidates':[{'name':'a','version':'1','requires_dist':['b==1']},{'name':'b','version':'1','requires_dist':['a==2']}],'requirements':['a']}
  self.assertIsNone(solve(data)['selected'])
 def test_wheel_compatibility_is_supplied_target_contract(self):
  c=[{'name':'pkg','version':'1','wheel_tags':['cp312-cp312-linux_x86_64']}]
  self.assertIsNone(solve({'candidates':c,'requirements':['pkg']})['selected'])
  self.assertEqual(solve({'candidates':c,'requirements':['pkg'],'supported_tags':['cp312-cp312-linux_x86_64']})['selected'],{'pkg':'1'})
 def test_requirement_parser_reports_names_and_marker_target(self):
  r=inspect_requirement('My_Project[fast]>=1; python_version < "3.13"',{'python_version':'3.13','python_full_version':'3.13.0'});self.assertEqual(r['normalized_name'],'my-project');self.assertFalse(r['active_for_base']);self.assertEqual(r['extras'],['fast'])
 def test_direct_urls_and_duplicate_candidates_rejected(self):
  with self.assertRaises(ValueError):solve({'candidates':[],'requirements':['pkg @ https://example.invalid/a.whl']})
  with self.assertRaises(ValueError):solve({'candidates':[{'name':'a','version':'1'},{'name':'a','version':'1.0'}],'requirements':['a']})

class BoundedConfigurationTests(unittest.TestCase):
 def setUp(self):self.text=(ROOT/'specimen/pyproject.toml').read_text()
 def test_fixed_specimen_accepts_metadata_and_discovery_edits(self):
  self.assertEqual(validate_override(self.text.replace('where = ["src"]','where = ["lib"]'))['tool']['setuptools']['packages']['find']['where'],['lib'])
 def test_executable_backend_selection_is_not_editor_input(self):
  with self.assertRaises(ValueError):validate_override(self.text.replace('setuptools.build_meta','os:system'))
 def test_external_files_and_requirements_not_read_or_installed(self):
  for text in [self.text.replace('readme = "README.md"','readme = "/etc/passwd"'),self.text.replace('packaging>=24','other @ https://example.invalid/x.whl'),self.text+'\n[tool.setuptools.cmdclass]\nbuild_py="os:system"\n',self.text.replace('where = ["src"]','where = ["../../"]')]:
   with self.subTest(text=text),self.assertRaises(ValueError):validate_override(text)
 def test_dynamic_metadata_uses_only_fixed_attribute(self):
  valid=self.text.replace('version = "0.1.0"','dynamic = ["version"]')+'\n[tool.setuptools.dynamic]\nversion={attr="trace_probe.__version__"}\n'
  validate_override(valid)
  with self.assertRaises(ValueError):validate_override(valid.replace('trace_probe.__version__','os.environ'))

class RetainedEvidenceTests(unittest.TestCase):
 def test_every_deep_document_has_navigable_unique_sections(self):
  docs=server.depth_documents();self.assertEqual({d['id'] for d in docs},{'execution','imports','packaging','dependencies','integration'})
  for d in docs:
   self.assertTrue(d['sections']);self.assertEqual(len({s['id'] for s in d['sections']}),len(d['sections']));self.assertTrue(all(s['body'].strip() for s in d['sections']))
 def test_walk_excerpts_and_symbols_match_retained_bytes(self):
  for walk in server.source_walks():
   for step in walk['steps']:
    relative=step.get('path',step.get('source_path',walk.get('path',walk.get('source_path'))))
    path=ROOT/walk['source_file'] if 'source_file' in walk else ROOT/'sources/cpython-3.12.3'/relative
    with self.subTest(walk=walk['id'],symbol=step.get('symbol',step.get('callable'))):
     text=path.read_text();self.assertIn(step['excerpt'],text)
     digest=step.get('file_sha256',step.get('sha256',walk.get('sha256')))
     if digest:self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(),digest)
     line=text.splitlines()[step['line']-1];symbol=step.get('symbol',step.get('callable'))
     self.assertIn(symbol,line)
 def test_deep_probe_expectations_pass(self):
  for name in ('execution','imports'):
   r=json.loads((ROOT/f'evidence/{name}-deep.json').read_text())
   for item in r['records']:
    if 'exit_code' in item:self.assertEqual(item['exit_code'],item.get('expected_exit',0))
    if 'passed' in item:self.assertTrue(item['passed'])
  for filename in ('dependencies-deep.json','packaging-matrix.json'):
   r=json.loads((ROOT/'evidence'/filename).read_text());self.assertTrue(all(x['passed'] for x in r['assertions']))
 def test_all_packaging_case_evidence_has_target_identity(self):
  r=json.loads((ROOT/'evidence/workbench/verification.json').read_text());self.assertTrue(r['all_passed']);self.assertEqual(r['cases'],len(CASES))
  for case in CASES:
   r=json.loads((ROOT/f'evidence/workbench/{case}.json').read_text());self.assertEqual(r['status'],'captured');self.assertIn('pip',r['target_identity']['versions'])

class DeepHTTPTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.server=server.ThreadingHTTPServer(('127.0.0.1',0),server.Handler);cls.thread=threading.Thread(target=cls.server.serve_forever,daemon=True);cls.thread.start();cls.base='http://127.0.0.1:'+str(cls.server.server_port)
 @classmethod
 def tearDownClass(cls):cls.server.shutdown();cls.server.server_close();cls.thread.join()
 def post(self,route,data):return urlopen(Request(self.base+route,data=json.dumps(data).encode(),headers={'Content-Type':'application/json'}))
 def test_new_read_routes_and_retained_file_access(self):
  for path in ['/api/depth','/api/walks','/api/experiments','/api/field-labs','/api/workbench','/api/dependency-examples','/files/content/deep_execution.md']:
   with self.subTest(path=path),urlopen(self.base+path) as r:self.assertEqual(r.status,200);self.assertGreater(len(r.read()),20)
 def test_private_build_tree_not_exposed_by_traversal(self):
  for path in ['/files/.research/Python-3.12.3/python','/files/sources/../.research/Python-3.12.3/python','/files/../../etc/passwd']:
   with self.subTest(path=path),self.assertRaises(HTTPError) as e:urlopen(self.base+path)
   self.assertEqual(e.exception.code,404)
 def test_invalid_experiment_fails_before_execution(self):
  with self.assertRaises(HTTPError) as e:self.post('/api/workbench',{'case':'unknown'})
  self.assertEqual(e.exception.code,400)
  with self.assertRaises(HTTPError):self.post('/api/workbench',{'case':'metadata-static','text':'[build-system]\nrequires=[]\nbuild-backend="os:system"'})
 def test_real_requirement_and_target_resolution_routes(self):
  with self.post('/api/requirement',{'text':'pkg>=1'}) as r:self.assertEqual(json.load(r)['name'],'pkg')
  with self.post('/api/resolve',{'candidates':[{'name':'pkg','version':'1'}],'requirements':['pkg>=1']}) as r:self.assertEqual(json.load(r)['selected'],{'pkg':'1'})

if __name__=='__main__':unittest.main(verbosity=2)
