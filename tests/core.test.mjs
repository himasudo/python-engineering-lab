import test from 'node:test';import assert from 'node:assert/strict';
import {satisfies,resolve,CATALOG,FILES,importTrace,bytecodeTrace} from '../web/core.mjs';
test('integer constraints intersect; unsupported grammar is rejected',()=>{
 assert(satisfies(2,'>=1,<3'));assert(!satisfies(3,'>=1,<3'));assert(satisfies(2,'!=1'));
 assert.throws(()=>satisfies(2,'^2'));assert.throws(()=>satisfies(2,'~=2.0'));
});
test('resolver backtracks and respects retroactive constraints',()=>{
 const r=resolve(CATALOG,{app:'>=1',db:'>=2'});assert.deepEqual(r.selected,{app:1,db:2,codec:2});
 assert(r.log.some(x=>x.message.includes('Backtrack')));
});
test('resolver cannot silently accept an unsatisfiable graph',()=>assert.equal(resolve(CATALOG,{app:'==2',db:'>=2'}).selected,null));
test('consistent dependency cycle terminates',()=>{
 assert.deepEqual(resolve({a:{1:{b:'==1'}},b:{1:{a:'==1'}}},{a:'==1'}).selected,{a:1,b:1});
});
test('inconsistent cycle is rejected',()=>assert.equal(resolve({a:{1:{b:'==1'}},b:{1:{a:'==2'}}},{a:'==1'}).selected,null));
test('missing project has no candidate',()=>assert.equal(resolve({}, {missing:'>=1'}).selected,null));
test('source module shadowing depends on ordered paths',()=>{
 const r=importTrace({name:'json',paths:['/project','/stdlib'],files:FILES});assert.equal(r.result.origin,'/project/json.py');
 assert.equal(importTrace({name:'json',paths:['/stdlib','/project'],files:FILES}).result.origin,'/stdlib/json/__init__.py');
});
test('cache takes precedence over changed filesystem',()=>{
 const r=importTrace({name:'json',paths:['/project','/stdlib'],files:FILES});
 const next=importTrace({name:'json',paths:['/stdlib'],files:FILES,cache:r.loaded});assert.equal(next.result.origin,'/project/json.py');
 assert.equal(next.log.length,1);
});
test('src layout needs source exposure when installed copy absent',()=>{
 assert.equal(importTrace({name:'trace_probe',paths:['/project'],files:FILES}).error,'ModuleNotFoundError');
 assert.equal(importTrace({name:'trace_probe.cli',paths:['/project'],editable:'/project/src',files:FILES}).result.origin,'/project/src/trace_probe/cli.py');
});
test('namespace portions aggregate and resolve child',()=>{
 const r=importTrace({name:'acme.two',paths:['/a','/b'],files:FILES});assert.equal(r.result.origin,'/b/acme/two.py');
 assert.deepEqual(r.loaded.acme.path,['/a/acme','/b/acme']);
});
test('regular package wins over earlier namespace portion',()=>{
 const f={...FILES,'/b/acme/__init__.py':''};const r=importTrace({name:'acme.one',paths:['/a','/b'],files:f});assert.equal(r.error,'ModuleNotFoundError');
 assert.equal(r.loaded.acme.origin,'/b/acme/__init__.py');
});
test('failing module is removed; successfully loaded parent remains',()=>{
 const f={...FILES,'/site/trace_probe/cli.py':'RAISE'};const r=importTrace({name:'trace_probe.cli',paths:['/site'],files:f});
 assert.equal(r.error,'RuntimeError');assert(r.loaded.trace_probe);assert(!Object.hasOwn(r.loaded,'trace_probe.cli'));
});
test('cache None blocks import',()=>assert.equal(importTrace({name:'json',paths:['/stdlib'],files:FILES,cache:{json:null}}).error,'ModuleNotFoundError'));
test('module cannot act as parent package',()=>assert.match(importTrace({name:'json.child',paths:['/project'],files:FILES}).error,/not a package/));
test('empty search path entry follows virtual cwd',()=>assert.equal(importTrace({name:'json',paths:[''],cwd:'/project',files:FILES}).result.origin,'/project/json.py'));
test('bytecode stack changes and return are consistent',()=>{
 const t=bytecodeTrace(-2);assert.deepEqual(t[2].stack,[-2,1]);assert.deepEqual(t[3].stack,[-1]);assert.equal(t.at(-1).returned,-1);assert.deepEqual(t.at(-1).stack,[]);
 assert.throws(()=>bytecodeTrace(1.5));
});
test('import statement binds top-level package; alias binds requested leaf',()=>{
 const r=importTrace({name:'import trace_probe.cli',paths:['/site'],files:FILES});assert.deepEqual(r.binding,{name:'trace_probe',module:'trace_probe'});
 const a=importTrace({name:'import trace_probe.cli as cli',paths:['/site'],files:FILES});assert.deepEqual(a.binding,{name:'cli',module:'trace_probe.cli'});
 assert.throws(()=>importTrace({name:'from trace_probe import cli',paths:['/site'],files:FILES}),/outside this model/);
});
