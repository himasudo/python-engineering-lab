import test from 'node:test';
import assert from 'node:assert/strict';
import {importTrace,startupPath,UBUNTU_PY312} from '../web/core.mjs';
// Each case mirrors a record in evidence/import-machinery.json (measured on Ubuntu python3.12).
const ubuntu={'/usr/lib/python3.12/json/__init__.py':'','/usr/lib/python3.12/os.py':'','/usr/lib/python3.12/lib-dynload':'DIR','/usr/local/lib/python3.12/dist-packages':'DIR','/usr/lib/python3/dist-packages':'DIR'};

test('sys.path[0] depends on the launch mode (record startup-*, sys-path0 in ubuntu-env)',()=>{
  const files={...ubuntu,'/project/app/main.py':''};
  assert.equal(startupPath({mode:'script',script:'/project/app/main.py',files}).path[0],'/project/app');
  assert.equal(startupPath({mode:'c',files}).path[0],'');
  assert.equal(startupPath({mode:'m',cwd:'/work',files}).path[0],'/work');
  const iso=startupPath({mode:'m',isolated:true,pythonpath:['/extra'],files});
  assert.equal(iso.path[0],'/usr/lib/python312.zip');assert.ok(!iso.path.includes('/extra'));
  assert.deepEqual(startupPath({mode:'c',noSite:true,files}).path,['',...UBUNTU_PY312.stdlib]);
  assert.deepEqual(startupPath({mode:'c',files}).path.slice(-2),UBUNTU_PY312.siteDirs);
});
test('.pth lines: comment and blank skipped, missing path skipped, import executed, path appended (record pth-processing)',()=>{
  const files={...ubuntu,'/usr/local/lib/python3.12/dist-packages/lab.pth':'# comment\nreal\nmissing-dir\n\nimport sys; x=1\n/home/me/src\n','/usr/local/lib/python3.12/dist-packages/real/m.py':'','/home/me/src/pkg/__init__.py':''};
  const s=startupPath({mode:'c',files});
  const site='/usr/local/lib/python3.12/dist-packages';
  assert.deepEqual(s.path.slice(s.path.indexOf(site)),[site,site+'/real','/home/me/src','/usr/lib/python3/dist-packages']);
  assert.ok(s.log.some(l=>l.message.includes('missing-dir does not exist')));
  assert.ok(s.log.some(l=>l.message.includes('exec(')));
  const r=importTrace({name:'pkg',files,startup:{mode:'c'}});assert.equal(r.result.origin,'/home/me/src/pkg/__init__.py');
});
test('a script-directory json.py shadows json; os.py does not, because os is already imported (record shadow-script-dir-repr)',()=>{
  const files={...ubuntu,'/project/json.py':'','/project/os.py':'','/project/main.py':''};
  const startup={mode:'script',script:'/project/main.py'};
  assert.equal(importTrace({name:'json',files,startup,preloaded:true}).result.origin,'/project/json.py');
  const os=importTrace({name:'os',files,startup,preloaded:true});
  assert.equal(os.result.kind,'loaded at startup');assert.match(os.log[0].message,/sys.modules hit/);
  const noSite=importTrace({name:'os',files,startup:{...startup,noSite:true},preloaded:true});
  assert.equal(noSite.result.kind,'frozen');assert.ok(!noSite.log.some(l=>l.message.includes('PathFinder')));
  assert.equal(importTrace({name:'sys',files,paths:['/project']}).result.kind,'built-in');
  assert.equal(importTrace({name:'os.path',files,startup,preloaded:true}).result.kind,'loaded at startup');
});
test('precedence inside one entry and across entries (record precedence)',()=>{
  const files={'/A/pkgx':'DIR','/A/pkgx.py':'','/A/emptyns':'DIR','/A/nsx':'DIR','/B/nsx/__init__.py':'','/A/both.py':'','/A/both.pyc':'','/A/onlypyc.pyc':'','/A/fast.py':'','/A/fast.cpython-312-x86_64-linux-gnu.so':''};
  const t=n=>importTrace({name:n,paths:['/A','/B'],files}).result;
  assert.equal(t('pkgx').origin,'/A/pkgx.py');
  assert.deepEqual(t('emptyns'),{kind:'namespace package',origin:null,loader:'NamespaceLoader',path:['/A/emptyns']});
  assert.equal(t('nsx').origin,'/B/nsx/__init__.py');
  assert.equal(t('both').loader,'SourceFileLoader');
  assert.equal(t('onlypyc').loader,'SourcelessFileLoader');
  assert.equal(t('fast').loader,'ExtensionFileLoader');
});
test('path_importer_cache: None for a missing entry, cwd key for empty string, reuse on the next import (record finder-cache)',()=>{
  const files={'/work/a.py':''};
  const r=importTrace({name:'nothere',paths:['/nonexistent',''],cwd:'/work',files,metaPath:false});
  assert.equal(r.error,'ModuleNotFoundError');
  assert.deepEqual(r.finders,{'/nonexistent':null,'/work':'FileFinder'});
  const again=importTrace({name:'a',paths:['/nonexistent',''],cwd:'/work',files,finderCache:r.finders});
  assert.ok(again.log.some(l=>l.message.startsWith('path_importer_cache["/nonexistent"] reused')));
  assert.equal(again.result.origin,'/work/a.py');
});
test('a zip archive on sys.path gets a zipimporter; a missing one gets None',()=>{
  const files={'/opt/lib.zip':'ZIP','/opt/lib.zip/zpkg/__init__.py':''};
  const r=importTrace({name:'zpkg',paths:['/usr/lib/python312.zip','/opt/lib.zip'],files});
  assert.equal(r.result.loader,'zipimporter');assert.equal(r.finders['/usr/lib/python312.zip'],null);
});

test('ZIP bytecode precedes source and child paths retain zipimporter',()=>{
  const files={'/lib.zip':'ZIP','/lib.zip/pkg/__init__.py':'','/lib.zip/pkg/leaf.py':'','/lib.zip/pkg/leaf.pyc':''};
  const r=importTrace({name:'pkg.leaf',paths:['/lib.zip'],files});
  assert.equal(r.result.origin,'/lib.zip/pkg/leaf.pyc');
  assert.equal(r.result.loader,'zipimporter');
  assert.equal(r.finders['/lib.zip/pkg'],'zipimporter');
});
test('ZIP namespace portions require an explicit directory entry',()=>{
  const files={'/lib.zip':'ZIP','/lib.zip/ns/leaf.py':''};
  assert.equal(importTrace({name:'ns.leaf',paths:['/lib.zip'],files}).error,'ModuleNotFoundError');
  files['/lib.zip/ns']='DIR';
  const r=importTrace({name:'ns.leaf',paths:['/lib.zip'],files});
  assert.equal(r.result.origin,'/lib.zip/ns/leaf.py');assert.equal(r.result.loader,'zipimporter');
});
test('.pth normalizes dot and parent segments before existence and deduplication checks',()=>{
  const files={'/site':'DIR','/site/paths.pth':'.\n../src\n../src/./\n','/src/pkg/__init__.py':''};
  const r=startupPath({mode:'c',files,stdlib:[],siteDirs:['/site']});
  assert.deepEqual(r.path,['','/site','/src']);
  assert.ok(r.log.some(x=>x.message.includes('/src already on sys.path')));
});
