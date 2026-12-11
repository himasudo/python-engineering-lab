import test from 'node:test';
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {createDeepViews} from '../web/deep_ui.mjs';

const root=new URL('..',import.meta.url).pathname;
const walks=JSON.parse(execFileSync('python3',['-c','import json,sys;sys.path.insert(0,".");import server;print(json.dumps(server.source_walks()))'],{cwd:root,maxBuffer:64<<20}).toString());
const views=createDeepViews({walks},{toast:()=>{},rerender:()=>{}});

test('the egg-info walk renders recorded values with provenance on its first step',()=>{
  const html=views.walks('packaging-egg-info-to-dist-info');
  assert.ok(html.includes('Observed in a measured run'));
  assert.ok(html.includes('trace_probe_lab-0.1.0.dist-info'));
  assert.ok(html.includes('Measured execution, ASSISTANT_RUN (evidence/backend-internals.json)'));
  assert.ok(html.includes('href="#experiments/backend-internals"'));
  assert.ok(html.includes('/files/sources/setuptools-84.2.1/setuptools/build_meta.py'));
  assert.ok(!/undefined|\[object Object\]/.test(html));
});
test('the editable strategy walk shows every measured strategy at the selection step',()=>{
  const html=views.walks('packaging-editable-strategies');
  for(const name of ['_StaticPth','_LinkTree','_TopLevelFinder'])assert.ok(html.includes(name),name);
  assert.ok(html.includes('editable-flat-default: strategy chosen'));
});
test('a walk without observations renders no observed panel',()=>{
  const html=views.walks('packaging-project-input');
  assert.ok(!html.includes('Observed in a measured run'));
});
