import test from 'node:test';
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {readFileSync} from 'node:fs';
import {createDeepViews,describeTraceEvent,traceRounds,traceAgreement} from '../web/deep_ui.mjs';

const root=new URL('..',import.meta.url).pathname;
const experiments=JSON.parse(execFileSync('python3',['-c','import json,sys;sys.path.insert(0,".");import server;print(json.dumps([e for e in server.experiment_index() if e["id"]=="resolver-trace"]))'],{cwd:root,maxBuffer:64<<20}).toString());
const dependencyExamples=JSON.parse(readFileSync(root+'content/dependency_examples.json','utf8'));
const views=createDeepViews({experiments,dependencyExamples},{toast:()=>{},rerender:()=>{}});
const records=experiments[0].data.records;

test('every recorded event kind has its own description',()=>{
  const kinds=new Set(records.filter(r=>!r.skipped).flatMap(r=>r.trace.events.map(e=>e.event)));
  for(const kind of kinds){const e=records.flatMap(r=>r.trace?.events||[]).find(x=>x.event===kind);assert.notEqual(describeTraceEvent(e),kind,kind);}
  for(const kind of ['pinning','rejecting_candidate','resolving_conflicts','backjump_enter','backjump_exit','save_state','rollback_states','narrow_requirement_selection'])assert.ok(kinds.has(kind),kind);
});
test('rounds are grouped as recorded',()=>{
  for(const r of records.filter(r=>!r.skipped))assert.equal(traceRounds(r.trace.events).length,r.summary.rounds+1,r.id);
});
test('the conflict example shows both versions, the rollback and the agreement verdict',()=>{
  const html=views.measuredTrace('conflict');
  assert.ok(html.includes('Ubuntu pip 24.0'));assert.ok(html.includes('pip 26.2.2 (resolvelib 1.2.1)'));
  assert.ok(html.includes('conflicts in rounds 3, 6, 10'));assert.ok(html.includes('conflicts in rounds 2'));
  assert.ok(html.includes('exit 1'));assert.ok(html.includes('ResolutionImpossible'));
  assert.ok(html.includes('Every measured pip run and the teaching search found no consistent assignment.'));
  assert.ok(!/undefined|\[object Object\]/.test(html));
});
test('stepping to round 3 of pip 26 shows the failed optimistic backjump',()=>{
  const rounds=traceRounds(records.find(r=>r.id==='conflict-pip26').trace.events);
  const text=rounds[4].events.map(describeTraceEvent).join('\n');
  assert.equal(rounds[4].label,'Round 3');
  assert.ok(text.includes('Optimistic backjump failed: saved stack restored, ratio now 0.'));
  assert.ok(text.includes('Rejected fde-db 2.0.0'));
});
test('a target this host cannot run shows the reason instead of a trace',()=>{
  const html=views.measuredTrace('marker313win');
  assert.ok(html.includes('pip evaluates markers for the interpreter it runs in'));
  assert.ok(!html.includes('Previous round'));
});
test('agreement verdict reports a disagreement',()=>{
  const fake=[{frontend:'pip24',agrees_with_model:true,selected:{a:'1'}},{frontend:'pip26',agrees_with_model:false,selected:{a:'2'}}];
  const v=traceAgreement(fake);assert.equal(v.same,false);assert.equal(v.sameAcross,false);assert.ok(v.text.includes('pip26'));
});
test('the resolver view includes the measured trace for the chosen example only',()=>{
  assert.ok(!views.resolver().includes('Measured pip trace'));
});
