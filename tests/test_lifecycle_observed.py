"""The two install traces in content/traces.json point at recorded runs; check every pointer resolves to what the step claims."""
import json,unittest
import server

class LifecycleObservedTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.traces=server.execution_traces()
    def step(self,trace,title):return next(s for s in self.traces[trace] if s['title']==title)
    def test_every_pointer_resolves_to_a_passing_record(self):
        hx={r['id']:r for r in json.loads((server.ROOT/'evidence/hook-exchange.json').read_text())['records']}
        count=0
        for name,steps in self.traces.items():
            for s in steps:
                for o in s.get('observed',[]):
                    count+=1
                    self.assertEqual(o['exit_code'],0,(name,s['title'],o['label']))
                    self.assertTrue(o['provenance'].startswith('Measured execution, ASSISTANT_RUN'),o['provenance'])
                    self.assertIn(o['experiment'],{'hook-exchange','lifecycle-python312'})
                    if o['experiment']=='hook-exchange':self.assertTrue(hx[o['record']]['passed'],o['record'])
                    self.assertNotIn('/home/',json.dumps(o['value']))
        self.assertEqual(count,20)
    def test_existing_steps_and_labels_are_kept(self):
        self.assertEqual([s['title'] for s in self.traces['pip install -e .']],['Launch frontend','Read build configuration','Provision build context','Run each hook in a child process','Load backend and metadata','Discover packages','Resolve candidates','Build editable wheel','Install artifact','Start fresh interpreter'])
        self.assertEqual([s['title'] for s in self.traces['pip install .']],['Select local project','Provision backend','Run each hook in a child process','Prepare metadata','Resolve runtime requirements','Build regular wheel','Install wheel','Import installed copy'])
        for steps in self.traces.values():
            for s in steps:self.assertEqual(s['evidence'],'Simplified simulation / schematic state')
    def test_child_process_step_shows_the_hook_runner_and_its_files(self):
        s=self.step('pip install -e .','Run each hook in a child process');v={o['label']:o['value'] for o in s['observed']}
        argv=next(x for k,x in v.items() if k.startswith('Child argv'))
        self.assertTrue(argv[1].endswith('pyproject_hooks/_in_process/_in_process.py'));self.assertEqual(argv[2],'_supported_features')
        self.assertIn('build_editable',str(v['output.json: the backend implements build_editable']))
        self.assertEqual(v['Environment pip added for the child'],{'PEP517_BUILD_BACKEND':'setuptools.build_meta'})
        self.assertEqual(sorted(v['Files in the control directory after the hook']),['input.json','output.json'])
    def test_regular_install_output_shows_selection_between_metadata_and_build(self):
        out=self.step('pip install .','Resolve runtime requirements')['observed'][0]['value']
        meta=out.index('Preparing metadata (pyproject.toml): finished');pick=out.index('Processing <lab>/artifacts/packaging-26.4');build=out.index('Building wheel for trace-probe-lab (pyproject.toml): started')
        self.assertLess(meta,pick);self.assertLess(pick,build)
        self.assertIn('trace_probe_lab-0.1.0-py3-none-any.whl',str(self.step('pip install .','Build regular wheel')['observed'][0]['value']))
    def test_editable_and_regular_imports_come_from_different_places(self):
        self.assertIn('/specimen/src/trace_probe/__init__.py',self.step('pip install -e .','Start fresh interpreter')['observed'][0]['value'])
        self.assertIn('/site-packages/trace_probe/__init__.py',self.step('pip install .','Import installed copy')['observed'][0]['value'])
        pth=next(o for o in self.step('pip install -e .','Install artifact')['observed'] if o['label'].startswith('.pth'))
        self.assertIn('__editable__.trace_probe_lab-0.1.0.pth',pth['value'])
    def test_traces_endpoint_serves_resolved_observations(self):
        import threading,urllib.request,http.server
        httpd=http.server.ThreadingHTTPServer(('127.0.0.1',0),server.Handler)
        threading.Thread(target=httpd.serve_forever,daemon=True).start()
        try:
            body=json.loads(urllib.request.urlopen(f'http://127.0.0.1:{httpd.server_address[1]}/api/traces',timeout=20).read())
        finally:httpd.shutdown();httpd.server_close()
        obs=body['pip install .'][2]['observed']
        self.assertEqual(obs[0]['experiment'],'hook-exchange');self.assertIn('value',obs[0])

if __name__=='__main__':unittest.main()
