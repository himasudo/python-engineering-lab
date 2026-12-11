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
export function importTrace({name,paths,files,cache={},cwd='/project',editable=''}) {
  const statement=name.trim().match(/^import\s+([A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*)(?:\s+as\s+([A-Za-z_]\w*))?$/);
  let alias=null;
  if(statement){name=statement[1];alias=statement[2]||null;}
  if(!/^[A-Za-z_]\w*(\.[A-Za-z_]\w*)*$/.test(name))throw Error('Use a dotted name or import package.module [as alias]. from-import attribute execution and relative imports are outside this model.');
  if(!Array.isArray(paths)||!paths.every(x=>typeof x==='string'))throw Error('sys.path must be an array of strings');
  if(!files||Array.isArray(files)||typeof files!=='object')throw Error('Filesystem must be an object of absolute file paths');
  if(Object.keys(files).some(x=>!x.startsWith('/')||x.includes('..')))throw Error('Use normalized absolute virtual file paths');
  const log=[],loaded={...cache};let search=paths.map(p=>p===''?cwd:p),qualified='',result;
  if(editable)search.push(editable); // one explicit .pth path strategy, not every backend
  const parts=name.split('.');
  for(let index=0;index<parts.length;index++) {
    const part=parts[index];qualified=qualified?qualified+'.'+part:part;
    if(Object.hasOwn(loaded,qualified)){
      if(loaded[qualified]===null)return {log:[...log,{message:`sys.modules[${qualified}] is None: import blocked`}],error:'ModuleNotFoundError',loaded};
      result=loaded[qualified];log.push({message:`Cache hit ${qualified}; no top-level execution`});
    } else {
      log.push({message:`Cache miss ${qualified}; simplified PathFinder search`,paths:[...search]});
      const portions=[];result=null;
      for(const root of search) {
        const base=join(root,part),init=join(base,'__init__.py');
        log.push({message:`Probe ${init}, then ${base}.py, then namespace directory`});
        if(Object.hasOwn(files,init)){result={kind:'regular package',origin:init,path:[base]};break;}
        if(Object.hasOwn(files,base+'.py')){result={kind:'source module',origin:base+'.py'};break;}
        if(Object.keys(files).some(f=>f.startsWith(base+'/')))portions.push(base);
      }
      if(!result&&portions.length)result={kind:'namespace package',origin:null,path:portions};
      if(!result)return {log:[...log,{message:`No candidate for ${qualified}`}],error:'ModuleNotFoundError',loaded};
      loaded[qualified]=result;
      log.push({message:`Create ${qualified}; cache before execution; ${result.kind}`,module:result});
      if(result.origin&&files[result.origin]==='RAISE'){
        delete loaded[qualified];return {log:[...log,{message:'Module body raises; remove failing entry (other side effects not modeled)'}],error:'RuntimeError',loaded};
      }
      log.push({message:result.kind==='namespace package'?'Aggregate namespace paths; no __init__.py to execute':'Execute body once (contents not interpreted by this simulation)'});
    }
    if(index<parts.length-1&&!result.path)return {log,error:`ModuleNotFoundError: ${qualified} is not a package`,loaded};
    search=result.path||[];
  }
  const boundName=alias||name.split('.')[0];
  const boundModule=alias?name:name.split('.')[0];
  return {log,result,loaded,binding:statement?{name:boundName,module:boundModule}:null,evidence:'Simplified simulation: path-based Python sources and implicit namespaces only'};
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
