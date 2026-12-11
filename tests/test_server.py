import json
from pathlib import Path
import threading
import unittest
from urllib.error import HTTPError
from urllib.request import Request, urlopen
import zipfile
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import server

class ContentTests(unittest.TestCase):
    def test_fenced_comment_does_not_become_heading(self):
        chapters=server.chapters()
        self.assertEqual([c['letter'] for c in chapters],list('ABCDEFGH'))
        articles=[a for c in chapters for a in c['articles']]
        self.assertGreaterEqual(len(articles),28)
        self.assertEqual(len({a['id'] for a in articles}),len(articles))
        self.assertTrue(all(len(a['body'])>700 for a in articles))
        partial=next(a for a in articles if a['id']=='partial')
        self.assertIn('# Put in a disposable package',partial['body'])
    def test_source_hashes_are_real(self):
        import hashlib
        records=json.loads((server.ROOT/'content/sources.json').read_text())
        self.assertGreaterEqual(len(records),21)
        for r in records:
            path=server.ROOT/r['retained_file'] if 'retained_file' in r else server.ROOT/'sources'/('cpython-3.12.3' if r['project']=='CPython' else f"{r['project']}-{r['version']}")/r['path']
            self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(),r['sha256'])
            self.assertIn(r['excerpt'],path.read_text())
    def test_wheel_records_match_archive_bytes(self):
        records=json.loads((server.ROOT/'evidence/wheels.json').read_text())
        for r in records:
            path=server.ROOT/'artifacts'/r['filename']
            with zipfile.ZipFile(path) as z:
                self.assertEqual(z.namelist(),[f['path'] for f in r['files']])
                for f in r['files']:self.assertEqual(z.read(f['path']).decode(),f['text'])
    def test_artifact_contains_resource_and_entrypoint(self):
        wheels=json.loads((server.ROOT/'evidence/wheels.json').read_text())
        regular=next(w for w in wheels if w['kind']=='regular')
        paths=[f['path'] for f in regular['files']]
        self.assertIn('trace_probe/message.txt',paths)
        self.assertTrue(any(x.endswith('/entry_points.txt') for x in paths))
        editable=next(w for w in wheels if w['kind']=='editable')
        self.assertTrue(any(f['path'].endswith('.pth') for f in editable['files']))
    def test_trace_source_targets_exist_or_explicit_native_explanation(self):
        ids={s['id'] for s in json.loads((server.ROOT/'content/sources.json').read_text())}
        traces=json.loads((server.ROOT/'content/traces.json').read_text())
        for trace in traces.values():
            for step in trace:self.assertIn(step['source'],ids|{'memory'})

class TomlTests(unittest.TestCase):
    def test_parse_actual_specimen(self):
        self.result=server.analyze_toml((server.ROOT/'specimen/pyproject.toml').read_text())
        self.assertTrue(self.result['ok']);self.assertEqual(self.result['packages'],['trace_probe'])
    def test_parse_error_is_not_schema_error(self):
        r=server.analyze_toml('[project\nname=7');self.assertFalse(r['ok']);self.assertIn('parse_error',r)
    def test_wrong_root_and_namespace(self):
        text=(server.ROOT/'specimen/pyproject.toml').read_text()
        self.assertEqual(server.analyze_toml(text.replace('where = ["src"]','where = ["lib"]'))['packages'],[])
        r=server.analyze_toml(text.replace('namespaces = false','namespaces = true'))
        self.assertIn('acme.metrics',r['packages'])
    def test_exclude_changes_packages(self):
        text='[build-system]\nrequires=[]\nbuild-backend="setuptools.build_meta"\n[tool.setuptools.packages.find]\nwhere=["src"]\nexclude=["trace_probe*"]\nnamespaces=false\n'
        self.assertEqual(server.analyze_toml(text)['packages'],[])
    def test_refuses_arbitrary_paths(self):
        text='[build-system]\nrequires=[]\nbuild-backend="setuptools.build_meta"\n[tool.setuptools.packages.find]\nwhere=["/etc"]'
        with self.assertRaises(ValueError):server.analyze_toml(text)
    def test_dynamic_conflict_and_backend_path(self):
        r=server.analyze_toml('[project]\nversion="1"\ndynamic=["version"]\n[build-system]\nrequires=[]\nbackend-path=["../x"]')
        self.assertFalse(r['ok']);self.assertEqual(len(r['errors']),2)
    def test_unknown_backend_is_not_loaded(self):
        r=server.analyze_toml('[build-system]\nrequires=[]\nbuild-backend="os:system"')
        self.assertEqual(r['discovery'],'not run');self.assertTrue(r['warnings'])
    def test_handles_structural_errors(self):
        for text in ['project=7','[tool]\nsetuptools=7\n[build-system]\nrequires=[]\nbuild-backend="setuptools.build_meta"']:
            with self.assertRaises(ValueError):server.analyze_toml(text)
        r=server.analyze_toml('[build-system]\nrequires=7');self.assertFalse(r['ok'])
    def test_missing_build_table_tool_only_is_valid(self):
        r=server.analyze_toml('[tool.mypy]\nstrict=true');self.assertTrue(r['ok']);self.assertTrue(r['warnings'])

class HTTPTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.http=server.ThreadingHTTPServer(('127.0.0.1',0),server.Handler)
        cls.thread=threading.Thread(target=cls.http.serve_forever,daemon=True);cls.thread.start()
        cls.base='http://127.0.0.1:'+str(cls.http.server_port)
    @classmethod
    def tearDownClass(cls):cls.http.shutdown();cls.http.server_close();cls.thread.join()
    def test_all_data_and_static_routes(self):
        for path in ['/','/app.mjs','/core.mjs','/style.css','/api/chapters','/api/runtime','/api/sources','/api/fields','/api/failures','/api/traces','/api/references','/api/wheels','/api/evidence']:
            with self.subTest(path=path),urlopen(self.base+path) as r:
                self.assertEqual(r.status,200);self.assertGreater(len(r.read()),10)
    def post(self,body,headers=None):
        return urlopen(Request(self.base+'/api/toml',data=body,headers=headers or {'Content-Type':'application/json'}))
    def test_post_actual_parser(self):
        with self.post(json.dumps({'text':'[project]\nname="sample"'}).encode()) as r:
            self.assertEqual(json.load(r)['parsed']['project']['name'],'sample')
    def test_rejects_cross_origin_and_bad_content(self):
        for headers,status in [({'Content-Type':'application/json','Origin':'https://unrelated.invalid'},403),({'Content-Type':'text/plain'},415)]:
            with self.assertRaises(HTTPError) as ctx:self.post(b'{"text":""}',headers)
            self.assertEqual(ctx.exception.code,status)
    def test_bounded_and_malformed_requests(self):
        for data in [b'x',b'[]',b'{"text":7}',b'x'*65537]:
            with self.assertRaises(HTTPError) as ctx:self.post(data)
            self.assertEqual(ctx.exception.code,400)
    def test_json_dates_serializable(self):
        with self.post(b'{"text":"[project]\\ncreated=2026-12-10"}') as r:
            self.assertEqual(json.load(r)['parsed']['project']['created'],'2026-12-10')

if __name__=='__main__':unittest.main(verbosity=2)
