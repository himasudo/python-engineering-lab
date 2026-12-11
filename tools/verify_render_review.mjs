// Node render/handler inspection only; this does not run a browser or layout engine.
// node tools/verify_render_review.mjs <API snapshot JSON> <new output JSON>
import fs from 'node:fs';
import {gunzipSync} from 'node:zlib';
import {createDeepViews} from '../web/deep_ui.mjs';
import {createStateViews} from '../web/state_ui.mjs';
import {renderMarkdown} from '../web/markdown.mjs';
const input=fs.readFileSync(process.argv[2]);
const api=JSON.parse(input[0]===0x1f&&input[1]===0x8b?gunzipSync(input):input);
const data=Object.fromEntries(Object.entries(api).map(([k,v])=>[k,v.data]));
data.dependencyExamples=data['dependency-examples'];data.fieldLabs=data['field-labs'];
const elements={};globalThis.document={querySelector:s=>(elements[s]??={}),querySelectorAll:s=>[]};
globalThis.location={hash:'#depth/execution'};
let errors=[],count=0,links=new Set(),anchors=[];
function record(label,fn){try{let html=fn();count++;for(const m of html.matchAll(/href="([^"]*)"/g))links.add(m[1]);if(!html.length)throw Error('empty HTML');}catch(e){errors.push({label,error:String(e),stack:e.stack});}}
const views=createDeepViews(data,{toast:()=>{},rerender:()=>{}});
for(const m of data.depth)for(const s of m.sections){
 record('reader/'+m.id+'/'+s.id,()=>views.reader(m.id,s.id));
 const r=renderMarkdown(s.body,{base:'#depth/'+m.id});
 for(const h of r.headings)anchors.push({module:m.id,section:s.id,anchor:h.id});
}
for(const w of data.walks){
 for(let i=0;i<w.steps.length;i++){
  record('walk/'+w.id+'/'+i,()=>views.walks(w.id));views.wireWalks();if(i<w.steps.length-1)elements['#walk-next'].onclick();
 }
}
for(const e of data.experiments){
 let d=e.data,records=Array.isArray(d)?d:(d.records||d.commands||d.results||d.steps||[]);
 for(let i=0;i<Math.max(records.length,1);i++){
  views.wireExperiments();elements['#experiment-record'].onchange({target:{value:String(i)}});
  record('experiment/'+e.id+'/'+i,()=>views.experiments(e.id));
 }
}
for(const c of data.workbench)record('workbench/'+c.id,()=>views.workbench(c.id));
record('resolver',()=>views.resolver());record('state',()=>createStateViews(data,()=>{}).render());
let hashErrors=[];
for(const l of links){
 if(l.startsWith('#depth/')){
  let [route,mod,section]=l.slice(1).split('/');let m=data.depth.find(m=>m.id===mod);
  if(!m||section&&!m.sections.some(s=>s.id===section.split('?')[0]))hashErrors.push(l);
 }else if(l.startsWith('#experiments/')&&!data.experiments.some(x=>x.id===l.split('/')[1]))hashErrors.push(l);
 else if(l.startsWith('#walks/')&&!data.walks.some(x=>x.id===l.split('/')[1]))hashErrors.push(l);
}
let out={kind:'ASSISTANT_RUN Node render-function inspection; no browser or layout engine',count,errors,hashErrors,links:[...links],anchors};
fs.writeFileSync(process.argv[3],JSON.stringify(out,null,2));
console.log(JSON.stringify({count,errors,hashErrors,links:links.size},null,2));
