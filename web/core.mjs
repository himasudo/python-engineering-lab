/* Transparent, bounded teaching models. These do not execute CPython or pip. */
export function satisfies(version, expression) {
  if (!Number.isInteger(version)) throw Error('Catalog versions must be integers');
  if (typeof expression !== 'string') throw Error('Constraints must be strings');
  if (!expression.trim() || expression.trim() === '*') return true;
  return expression.split(',').every(part => {
    const m=part.trim().match(/^(>=|<=|==|!=|>|<)(\d+)$/);
    if (!m) throw Error('Supported syntax: integer bounds such as >=1,<3. This is not PEP 440.');
    const n=Number(m[2]);return ({'>=':version>=n,'<=':version<=n,'==':version===n,'!=':version!==n,'>':version>n,'<':version<n})[m[1]];
  });
}
export function resolve(catalog, roots) {
  const log=[];let visits=0;
  if (!catalog || typeof catalog !== 'object' || Array.isArray(catalog) || !roots || typeof roots !== 'object' || Array.isArray(roots)) throw Error('Catalog and roots must be objects');
  if(Object.keys(catalog).length>20)throw Error('At most 20 projects in this teaching model');
  for(const [name,versions] of Object.entries(catalog)) {
    if(!versions || typeof versions!=='object' || Array.isArray(versions))throw Error('Project versions must be objects');
    for(const [version,deps] of Object.entries(versions)){
      if(!/^\d+$/.test(version))throw Error('Integer versions only');
      if(!deps||typeof deps!=='object'||Array.isArray(deps))throw Error('Dependencies must be objects');
      for(const bound of Object.values(deps))satisfies(Number(version),bound);
    }
  }
  const initial=Object.fromEntries(Object.entries(roots).map(([n,r])=>[n,[r]]));
  const state=(message,chosen)=>log.push({message,selected:{...chosen}});
  function search(chosen,constraints) {
    if(++visits>4000)throw Error('Search stopped at 4000 states; shrink this illustrative graph.');
    for(const [name,version] of Object.entries(chosen)) {
      if(!(constraints[name]||[]).every(r=>satisfies(version,r))){state(`Reject ${name} ${version}: accumulated constraints ${constraints[name].join(' AND ')}`,chosen);return null;}
    }
    const name=Object.keys(constraints).find(n=>!Object.hasOwn(chosen,n));
    if(!name){state('All active constraints satisfied',chosen);return chosen;}
    const versions=Object.keys(catalog[name]||{}).map(Number).sort((a,b)=>b-a);
    for(const version of versions) {
      if(!constraints[name].every(r=>satisfies(version,r))){state(`Skip ${name} ${version}: outside ${constraints[name].join(' AND ')}`,chosen);continue;}
      const selected={...chosen,[name]:version};state(`Try ${name} ${version}`,selected);
      const next=Object.fromEntries(Object.entries(constraints).map(([n,c])=>[n,[...c]]));
      for(const [dep,bound] of Object.entries(catalog[name][version]))(next[dep]??=[]).push(bound);
      const result=search(selected,next);if(result)return result;
      state(`Backtrack from ${name} ${version}`,chosen);
    }
    state(`No candidate remains for ${name}`,chosen);return null;
  }
  const selected=search({},initial);return {selected,log,evidence:'Simplified simulation',visits};
}
export const CATALOG={app:{2:{codec:'>=3'},1:{codec:'<3'}},db:{2:{codec:'<3'},1:{codec:'>=1'}},codec:{3:{},2:{},1:{}}};
export const FILES={'/project/src/trace_probe/__init__.py':'','/project/src/trace_probe/cli.py':'','/site/trace_probe/__init__.py':'','/site/trace_probe/cli.py':'','/project/json.py':'','/stdlib/json/__init__.py':'','/a/acme/one.py':'','/b/acme/two.py':''};
const join=(a,b)=>(a.replace(/\/$/,'')+'/'+b).replace(/\/+/g,'/');
const normalizePath=p=>{const parts=[];for(const part of p.split('/')){if(!part||part==='.')continue;if(part==='..')parts.pop();else parts.push(part);}return '/'+parts.join('/');};
const dirname=p=>p.replace(/\/[^/]*$/,'')||'/';
/* Measured on Ubuntu python3.12 3.12.3-1ubuntu0.18 by experiments/import_machinery.py
   (evidence/import-machinery.json). tests/test_import_machinery.py checks these copies. */
export const UBUNTU_PY312={
  builtin:["_abc","_ast","_bisect","_blake2","_codecs","_collections","_csv","_datetime","_elementtree","_functools","_heapq","_imp","_io","_locale","_md5","_opcode","_operator","_pickle","_posixsubprocess","_random","_sha1","_sha2","_sha3","_signal","_socket","_sre","_stat","_statistics","_string","_struct","_symtable","_thread","_tokenize","_tracemalloc","_typing","_warnings","_weakref","array","atexit","binascii","builtins","cmath","errno","faulthandler","fcntl","gc","grp","itertools","marshal","math","posix","pwd","pyexpat","select","spwd","sys","syslog","time","unicodedata","zlib"],
  frozen:["_collections_abc","_frozen_importlib","_frozen_importlib_external","_sitebuiltins","abc","codecs","genericpath","importlib.machinery","importlib.util","io","ntpath","os","os.path","posixpath","runpy","site","stat","zipimport"],
  startupNoSite:["__main__","_abc","_codecs","_frozen_importlib","_frozen_importlib_external","_imp","_io","_signal","_thread","_warnings","_weakref","abc","builtins","codecs","encodings","encodings.aliases","encodings.utf_8","io","marshal","posix","sys","time","zipimport"],
  // added by site; _distutils_hack (python3-setuptools .pth) and the capture host's own .pth module are left out
  startupSite:["_collections_abc","_sitebuiltins","_stat","genericpath","os","os.path","posixpath","site","sitecustomize","stat"],
  stdlib:["/usr/lib/python312.zip","/usr/lib/python3.12","/usr/lib/python3.12/lib-dynload"],
  siteDirs:["/usr/local/lib/python3.12/dist-packages","/usr/lib/python3/dist-packages"],
  suffixes:{extension:[".cpython-312-x86_64-linux-gnu.so",".abi3.so",".so"],source:[".py"],bytecode:[".pyc"]}
};
const MARK=new Set(['DIR','ZIP']);
const isFile=(files,p)=>Object.hasOwn(files,p)&&!MARK.has(files[p]);
const isZip=(files,p)=>files[p]==='ZIP';
const isDir=(files,p)=>files[p]==='DIR'||(!Object.hasOwn(files,p)&&Object.keys(files).some(f=>f.startsWith(p+'/')));
function checkFiles(files){
  if(!files||Array.isArray(files)||typeof files!=='object')throw Error('Filesystem must be an object of absolute file paths');
  if(Object.keys(files).some(x=>!x.startsWith('/')||x.includes('..')||x.includes('//')))throw Error('Use normalized absolute virtual file paths');
  if(Object.keys(files).length>400)throw Error('At most 400 virtual paths in this model');
}
/* sys.path at startup: path[0], PYTHONPATH, stdlib entries, then site.addsitedir for each site
   directory with its .pth files (site.py addsitedir/addpackage). Values: 'DIR' marks an empty
   directory, 'ZIP' marks a zip archive whose members are listed under its path. */
export function startupPath({mode='c',script='',cwd='/project',isolated=false,safePath=false,noSite=false,pythonpath=[],files,stdlib=UBUNTU_PY312.stdlib,siteDirs=UBUNTU_PY312.siteDirs}={}){
  checkFiles(files);
  if(!['script','c','m','stdin'].includes(mode))throw Error('Launch mode must be script, c, m or stdin');
  if(!Array.isArray(pythonpath)||!pythonpath.every(p=>typeof p==='string'&&p.startsWith('/')))throw Error('PYTHONPATH entries must be absolute paths');
  const log=[],path=[];const safe=isolated||safePath;
  if(safe)log.push({stage:'path[0]',message:`${isolated?'-I':'-P'}: no directory is prepended (sys.flags.safe_path is true)`});
  else if(mode==='script'){if(!script.startsWith('/'))throw Error('Script path must be absolute');path.push(dirname(script));log.push({stage:'path[0]',message:`script: prepend the script's directory ${dirname(script)} (CPython resolves symlinks first; not modelled)`});}
  else if(mode==='m'){path.push(cwd);log.push({stage:'path[0]',message:`-m: prepend the absolute working directory ${cwd}`});}
  else {path.push('');log.push({stage:'path[0]',message:`${mode==='c'?'-c':'stdin'}: prepend '' (looked up as the working directory at import time)`});}
  if(isolated&&pythonpath.length)log.push({stage:'PYTHONPATH',message:'-I implies -E: PYTHONPATH ignored'});
  else for(const p of pythonpath){path.push(p);log.push({stage:'PYTHONPATH',message:`PYTHONPATH entry ${p}`});}
  for(const p of stdlib){path.push(p);log.push({stage:'stdlib',message:`Standard library entry ${p}${isFile(files,p)||isZip(files,p)||isDir(files,p)?'':' (does not exist; still on sys.path)'}`});}
  if(noSite){log.push({stage:'site',message:'-S: site is not imported, so no site directories and no .pth processing'});return {path,log};}
  log.push({stage:'site',message:isolated?'-I implies -s: user site directory skipped':'User site directory not modelled'});
  const known=new Set(path);
  for(const dir of siteDirs){
    if(!isDir(files,dir)){log.push({stage:'site',message:`Site directory ${dir} does not exist: not added`});continue;}
    if(!known.has(dir)){path.push(dir);known.add(dir);}
    log.push({stage:'site',message:`addsitedir ${dir}: appended`});
    const pths=Object.keys(files).filter(f=>dirname(f)===dir&&f.endsWith('.pth')&&!f.slice(dir.length+1).startsWith('.')).sort();
    for(const pth of pths){
      for(const raw of String(files[pth]).split('\n')){
        if(raw.startsWith('#')||raw.trim()==='')continue;
        if(raw.startsWith('import ')||raw.startsWith('import\t')){log.push({stage:'.pth',message:`${pth}: exec("${raw.slice(0,80)}") at startup (its effect is not modelled)`});continue;}
        const entry=raw.replace(/\s+$/,'');const target=normalizePath(entry.startsWith('/')?entry:join(dir,entry));
        if(known.has(target))log.push({stage:'.pth',message:`${pth}: ${target} already on sys.path`});
        else if(isDir(files,target)||isFile(files,target)||isZip(files,target)){path.push(target);known.add(target);log.push({stage:'.pth',message:`${pth}: append ${target}`});}
        else log.push({stage:'.pth',message:`${pth}: ${target} does not exist, skipped silently`});
      }
    }
  }
  return {path,log};
}
const SUFFIX_KIND=[...UBUNTU_PY312.suffixes.extension.map(s=>[s,'extension module','ExtensionFileLoader']),['.py','source module','SourceFileLoader'],['.pyc','sourceless module','SourcelessFileLoader']];
function pathHooks(entry,files){
  // A package's __path__ can refer to a directory inside an archive. Keep
  // using zipimporter there; it is not a normal filesystem directory.
  if(Object.keys(files).some(p=>isZip(files,p)&&(entry===p||entry.startsWith(p+'/'))))return 'zipimporter';
  if(isDir(files,entry))return 'FileFinder';
  return null;
}
/* One sys.path entry, in FileFinder.find_spec order (_bootstrap_external.py 3.12.3, line 1593). */
function findInEntry(entry,part,files,finder,log){
  const base=join(entry,part);let namespace=false;
  const zip=finder==='zipimporter';
  // CPython Lib/zipimport.py _zip_searchorder: package first, bytecode
  // before source. The model assumes supplied pyc entries are valid;
  // pyc header validation is deliberately not simulated.
  const order=zip?[['.pyc','bytecode module','zipimporter'],['.py','source module','zipimporter']]:SUFFIX_KIND;
  if(zip||isDir(files,base)){
    for(const [suf,,loader] of order){const init=join(base,'__init__'+suf);if(isFile(files,init))return {spec:{kind:'regular package',origin:init,loader:finder==='zipimporter'?'zipimporter':loader,path:[base]}};}
    namespace=zip?files[base]==='DIR':true;
    if(namespace)log.push({message:`${base} is a directory with no __init__: remember it as a namespace portion, but keep looking in this entry`});
  }
  for(const [suf,kind,loader] of order){if(isFile(files,base+suf))return {spec:{kind,origin:base+suf,loader:finder==='zipimporter'?'zipimporter':loader}};}
  return namespace?{portion:base}:{};
}
export function importTrace({name,paths,files,cache={},cwd='/project',editable='',finderCache={},startup=null,preloaded=false,metaPath=true}) {
  const statement=name.trim().match(/^import\s+([A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*)(?:\s+as\s+([A-Za-z_]\w*))?$/);
  let alias=null;
  if(statement){name=statement[1];alias=statement[2]||null;}
  if(!/^[A-Za-z_]\w*(\.[A-Za-z_]\w*)*$/.test(name))throw Error('Use a dotted name or import package.module [as alias]. from-import attribute execution and relative imports are outside this model.');
  checkFiles(files);
  let start=null;
  if(startup){start=startupPath({...startup,cwd,files});paths=start.path;}
  if(!Array.isArray(paths)||!paths.every(x=>typeof x==='string'))throw Error('sys.path must be an array of strings');
  const log=[],loaded={...cache},finders={...finderCache};
  if(preloaded)for(const m of [...UBUNTU_PY312.startupNoSite,...(startup?.noSite?[]:UBUNTU_PY312.startupSite)])if(!Object.hasOwn(loaded,m))loaded[m]={kind:'loaded at startup',origin:null};
  let search=[...paths],qualified='',result;
  if(editable)search.push(editable); // one explicit .pth path strategy, not every backend
  const parts=name.split('.');
  for(let index=0;index<parts.length;index++) {
    const part=parts[index];qualified=qualified?qualified+'.'+part:part;
    if(Object.hasOwn(loaded,qualified)){
      if(loaded[qualified]===null)return {log:[...log,{message:`sys.modules[${qualified}] is None: import blocked`}],error:'ModuleNotFoundError',loaded,finders,startup:start};
      result=loaded[qualified];log.push({message:`sys.modules hit for ${qualified}: no finder runs, no top-level code runs`});
    } else {
      result=null;
      if(metaPath){
        if(index===0&&UBUNTU_PY312.builtin.includes(qualified))result={kind:'built-in',origin:'built-in',loader:'BuiltinImporter'};
        log.push({message:`meta_path[0] BuiltinImporter: ${result?'compiled into the interpreter: found':'not built in'}`});
        if(!result){if(UBUNTU_PY312.frozen.includes(qualified))result={kind:'frozen',origin:'frozen',loader:'FrozenImporter'};log.push({message:`meta_path[1] FrozenImporter: ${result?'frozen into the interpreter: found before any sys.path entry is searched':'not frozen'}`});}
      }
      if(!result){
        log.push({message:`meta_path${metaPath?'[2]':''} PathFinder: search ${index===0?'sys.path':qualified.split('.').slice(0,-1).join('.')+'.__path__'}`,paths:[...search]});
        const portions=[];
        for(const entry of search) {
          const key=entry===''?cwd:entry;
          let finder;
          if(Object.hasOwn(finders,key)){finder=finders[key];log.push({message:`path_importer_cache[${JSON.stringify(key)}] reused: ${finder??'None (skip entry)'}`});}
          else{finder=pathHooks(key,files);finders[key]=finder;log.push({message:`path_importer_cache miss for ${JSON.stringify(key)}${entry===''?" ('' means the working directory)":''}: ${finder?`path hook made a ${finder}`:'zipimporter and FileFinder hooks both refuse; cache None'}`});}
          if(!finder)continue;
          const found=findInEntry(key,part,files,finder,log);
          if(found.spec){result=found.spec;log.push({message:`${finder} in ${key}: ${found.spec.kind} ${found.spec.origin}`});break;}
          if(found.portion)portions.push(found.portion);
          else log.push({message:`${finder} in ${key}: nothing named ${part}`});
        }
        if(!result&&portions.length)result={kind:'namespace package',origin:null,loader:'NamespaceLoader',path:portions};
      }
      if(!result)return {log:[...log,{message:`No finder returned a spec for ${qualified}`}],error:'ModuleNotFoundError',loaded,finders,startup:start};
      loaded[qualified]=result;
      log.push({message:`Create ${qualified}; insert into sys.modules before execution; ${result.kind}`,module:result});
      if(result.origin&&files[result.origin]==='RAISE'){
        delete loaded[qualified];return {log:[...log,{message:'Module body raises; remove failing entry (other side effects not modeled)'}],error:'RuntimeError',loaded,finders,startup:start};
      }
      log.push({message:result.kind==='namespace package'?'Aggregate namespace paths; no __init__ to execute':result.kind==='built-in'||result.kind==='frozen'?'Execute from the interpreter image; sys.path is never consulted':'Execute body once (contents not interpreted by this simulation)'});
    }
    if(index<parts.length-1&&!result.path){
      // _find_and_load looks up the full dotted name in sys.modules first, so a cached child (os.path) needs no parent __path__
      if(Object.hasOwn(loaded,qualified+'.'+parts[index+1])){search=[];continue;}
      return {log,error:`ModuleNotFoundError: ${qualified} is not a package`,loaded,finders,startup:start};
    }
    search=result.path||[];
  }
  const boundName=alias||name.split('.')[0];
  const boundModule=alias?name:name.split('.')[0];
  return {log,result,loaded,finders,startup:start,binding:statement?{name:boundName,module:boundModule}:null,evidence:'Simplified simulation built on measured Ubuntu python3.12 facts (evidence/import-machinery.json): meta_path order, path hooks, path_importer_cache, FileFinder suffix order, namespace portions, site .pth rules. No real code runs.'};
}
export function bytecodeTrace(x) {
  if(!Number.isInteger(x)||Math.abs(x)>1000000)throw Error('Use a small integer between -1000000 and 1000000');
  return [
    {instruction:'RESUME',stack:[],locals:{x},note:'Enter an interpreter frame; real 3.12 has caches and specialization.'},
    {instruction:'LOAD_FAST x',stack:[x],locals:{x},note:'Push a reference to the local argument object.'},
    {instruction:'LOAD_CONST 1',stack:[x,1],locals:{x},note:'Push a reference to the constant, not a native CPU immediate model.'},
    {instruction:'BINARY_OP +',stack:[x+1],locals:{x},note:'Pop operands and push the result; actual numeric slots/refcounts omitted.'},
    {instruction:'RETURN_VALUE',stack:[],locals:{x},returned:x+1,note:'Return a reference to the caller; this is a pedagogical operand stack.'}
  ];
}
