import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import {createDeepViews,readerEvidenceLinks} from '../web/deep_ui.mjs';

const walks=JSON.parse(fs.readFileSync(new URL('../content/packaging_walks.json',import.meta.url)));
const data={walks,experiments:[{id:'lifecycle-python312'},{id:'hook-exchange'},{id:'wheel-reproducibility'}]};
test('command evidence distinguishes effective environment from legacy overrides',()=>{
 const views=createDeepViews({experiments:[
  {id:'current',data:{commands:[{command:['python'],exit_code:0,environment:{PATH:'/tools'}}]}},
  {id:'legacy',data:{commands:[{command:['python'],exit_code:0,environment_overrides:{CC:'gcc'}}]}}
 ]},{toast:()=>{},rerender:()=>{}});
 assert.match(views.experiments('current'),/effective isolated environment:/);
 assert.match(views.experiments('legacy'),/recorded environment overrides \(legacy capture\):/);
});
test('integration reader links resolve to relevant catalogue entries',()=>{
 const links=readerEvidenceLinks('integration',data);
 assert.equal(links.length,5);
 assert.ok(links.some(x=>x.route==='#experiments/lifecycle-python312'));
 for(const {route} of links){const [type,id]=route.slice(1).split('/');assert.ok(data[type].some(x=>x.id===id),route);}
 const views=createDeepViews(data,{toast:()=>{},rerender:()=>{}});
 assert.match(views.walks('nonexistent-walk'),/No source walkthrough/);
 assert.match(views.experiments('nonexistent-collection'),/unavailable/);
});
test('all field investigations have a visible field-reference entry with distinct ownership',()=>{
 const fields=JSON.parse(fs.readFileSync(new URL('../content/fields.json',import.meta.url)));
 const labs=JSON.parse(fs.readFileSync(new URL('../content/field_labs.json',import.meta.url)));
 for(const lab of labs){const field=fields.find(x=>x.name===lab.field);assert.ok(field,lab.field);assert.ok(field.defined_by);assert.ok(field.read_by);}
});
test('resolver submits edited supported wheel tags to the API',async()=>{
 const saved={document:globalThis.document,fetch:globalThis.fetch,location:globalThis.location};
 const elements=Object.fromEntries(['pep-example','pep-catalog','pep-roots','pep-constraints','pep-environment','pep-prereleases','pep-tags','pep-solve','inspect-requirement'].map(id=>[id,{value:''}]));
 elements['pep-catalog'].value='[]';elements['pep-roots'].value='native==1';
 elements['pep-environment'].value='{}';elements['pep-prereleases'].value='allow';
 elements['pep-tags'].value='["cp312-cp312-linux_x86_64"]';
 let payload;
 try{
  globalThis.document={querySelector:selector=>elements[selector.slice(1)]||null,querySelectorAll:()=>[]};
  globalThis.location={hash:'#other'};
  globalThis.fetch=async(url,options)=>{assert.equal(url,'/api/resolve');payload=JSON.parse(options.body);return {ok:true,json:async()=>({})};};
  const views=createDeepViews({dependencyExamples:{candidates:[],examples:[]},experiments:[]},{toast:message=>assert.fail(message),rerender:()=>{}});
  assert.match(views.resolver(),/id="pep-tags"/);
  views.wireResolver();await elements['pep-solve'].onclick();
  assert.deepEqual(payload.supported_tags,['cp312-cp312-linux_x86_64']);
 }finally{Object.assign(globalThis,saved);}
});
