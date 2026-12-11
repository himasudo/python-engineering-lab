// Execute the real app handlers against a minimal DOM; this is not browser QA.
import test from 'node:test';
import assert from 'node:assert/strict';

test('skip handler preserves the current view/hash and theme updates its accessible label',async()=>{
 const nodes=new Map();
 const element=key=>{if(!nodes.has(key))nodes.set(key,{id:key.replace(/^#/,''),innerHTML:'',value:'',textContent:'',hidden:false,
   addEventListener(){},querySelectorAll:()=>[],focus(){document.activeElement=this;}});return nodes.get(key);};
 globalThis.document={querySelector:element,querySelectorAll:()=>[],getElementById:id=>element('#'+id),
   documentElement:{dataset:{theme:'dark'}},activeElement:null,addEventListener(){}};
 const events={};
 globalThis.window={addEventListener(name,handler){events[name]=handler;},scrollTo(){}};
 globalThis.location={hash:'#depth/execution'};
 globalThis.localStorage={getItem:()=>null,setItem(){}};
 const fixture={chapters:[],sources:[],fields:[],failures:[],traces:{},references:[],runtime:{},specimen:{toml:'',trees:{}},
   wheels:[],evidence:{},depth:[{id:'execution',title:'Execution',parts:'A',sections:[{id:'first',title:'Original view',body:'Observed content.'}]}],
   walks:[],experiments:[],workbench:[],'dependency-examples':{candidates:[],examples:[]},'field-labs':[]};
 globalThis.fetch=async url=>({ok:true,json:async()=>fixture[url.replace('/api/','')]});
 await import('../web/app.mjs');
 for(let i=0;i<20&&!element('#view').innerHTML.includes('Original view');i++)await new Promise(resolve=>setImmediate(resolve));
 const before=element('#view').innerHTML;assert.match(before,/Original view/);
 assert.equal(document.activeElement,null,'initial render must leave the skip link first in native tab order');
 assert.match(element('#navigation').innerHTML,/<span class="letter">A<\/span><span class="group-label">Execution<\/span>/);
 let prevented=false;element('.skip').onclick({preventDefault(){prevented=true;}});
 assert.equal(prevented,true);assert.equal(location.hash,'#depth/execution');
 assert.equal(element('#view').innerHTML,before);assert.equal(document.activeElement,element('#main'));
 element('#theme').onclick();assert.equal(document.documentElement.dataset.theme,'light');assert.equal(element('#theme').textContent,'Dark theme');
 location.hash='#toml';events.hashchange({type:'hashchange'});
 assert.equal(document.activeElement,element('#main'),'subsequent route navigation focuses main');
 globalThis.fetch=async()=>({ok:true,json:async()=>({ok:false,parsed:{},packages:[],errors:[],warnings:[],
   setuptools:{exit_code:0,build_error:{type:'DistutilsFileError',message:"egg_base 'lib' does not exist"}}})});
 await element('#parse-toml').onclick();
 assert.match(element('#toml-output').innerHTML,/Inspector process exit: 0/);
 assert.match(element('#toml-output').innerHTML,/Backend wheel build failed; the inspector caught and reported that error above/);
});
