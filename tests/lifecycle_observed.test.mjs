import test from 'node:test';
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {readFileSync} from 'node:fs';
import {observedBlock} from '../web/deep_ui.mjs';

const root=new URL('..',import.meta.url).pathname;
const traces=JSON.parse(execFileSync('python3',['-c','import json,sys;sys.path.insert(0,".");import server;print(json.dumps(server.execution_traces()))'],{cwd:root,maxBuffer:64<<20}).toString());

test('the child-process step renders recorded hook values and links both runs by experiment id',()=>{
  const step=traces['pip install -e .'].find(s=>s.title==='Run each hook in a child process');
  const html=observedBlock(step.observed);
  assert.ok(html.includes('Observed in a measured run'));
  assert.ok(html.includes('_in_process.py'));
  assert.ok(html.includes('PEP517_BUILD_BACKEND'));
  assert.ok(html.includes('href="#experiments/hook-exchange"'));
  assert.equal((html.match(/Open the recorded run/g)||[]).length,1);
  assert.ok(!/undefined|\[object Object\]/.test(html));
});
test('a step that mixes two recorded runs links each run once',()=>{
  const step=traces['pip install -e .'].find(s=>s.title==='Install artifact');
  const html=observedBlock(step.observed);
  assert.ok(html.includes('href="#experiments/hook-exchange"'));
  assert.ok(html.includes('href="#experiments/lifecycle-python312"'));
  assert.equal((html.match(/Open the recorded run/g)||[]).length,2);
});
test('schematic steps with no recording render nothing extra',()=>{
  const step=traces['pip install .'].find(s=>s.title==='Select local project');
  assert.equal(observedBlock(step.observed),'');
});
test('the execution explorer places recorded values under the schematic state',()=>{
  const app=readFileSync(new URL('../web/app.mjs',import.meta.url),'utf8');
  assert.ok(app.includes("import {createDeepViews,observedBlock} from './deep_ui.mjs'"));
  assert.ok(/<\/div>\$\{observedBlock\(t\.observed\)\}<details><summary>Expand into implementation/.test(app));
});
