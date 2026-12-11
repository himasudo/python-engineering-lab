import test from 'node:test';
import assert from 'node:assert/strict';
import {createImportView} from '../web/import_ui.mjs';
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const view=createImportView({$:()=>null,esc,pretty:x=>JSON.stringify(x,null,2),code:s=>`<pre>${esc(s)}</pre>`,title:(a,b,c)=>`<h1>${esc(b)}</h1>`,tag:s=>`<span>${esc(s)}</span>`,toast:()=>{},rerender:()=>{}});

test('every preset traces and renders its state panels',()=>{
  for(const key of Object.keys(view.presets)){
    const r=view.run({preset:key});view.setResult(r);const html=view.render();
    assert.ok(html.includes('sys.path_importer_cache after this trace'),key);
    assert.ok(html.includes('sys.modules after this trace'),key);
    assert.ok(!/undefined|\[object Object\]/.test(html),key);
  }
});
test('the Ubuntu shadow preset shows startup sys.path and the startup-module hit for os',()=>{
  const r=view.run({preset:'ubshadow'});view.setResult(r);const html=view.render();
  assert.equal(r.result.kind,'loaded at startup');
  assert.ok(html.includes('sys.path built at startup'));
  assert.match(html,/Plus \d+ modules imported at interpreter startup/);
  const json=view.run({preset:'ubshadow',name:'json'});assert.equal(json.result.origin,'/project/json.py');
  const noSite=view.run({preset:'ubshadow',noSite:true});assert.equal(noSite.result.kind,'frozen');
});
test('the .pth preset loads the package from the path line and reports the skipped and executed lines',()=>{
  const r=view.run({preset:'ubpth'});
  assert.equal(r.result.origin,'/home/me/trace-probe/src/trace_probe/cli.py');
  const msgs=r.startup.log.map(l=>l.message).join('\n');
  assert.match(msgs,/missing-dir does not exist/);assert.match(msgs,/exec\("import sys"\)/);
});
test('the missing-entry preset caches None for python312.zip',()=>{
  const r=view.run({preset:'ubmissing'});
  assert.equal(r.error,'ModuleNotFoundError');assert.equal(r.finders['/usr/lib/python312.zip'],null);
});
