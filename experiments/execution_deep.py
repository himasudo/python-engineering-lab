"""Fixed, isolated execution probes; no ptrace, no arbitrary editor code.

Run with --python /path/to/CPython-3.12.3/python --cpython-source its/source/root
for exact baseline measurement. The runner itself can use another Python version.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
PROBES = {
'identity': r'''
import json,platform,struct,sys,sysconfig
print(json.dumps({'python':sys.version,'executable':sys.executable,'implementation':platform.python_implementation(),'platform':platform.platform(),'pointer_bits':struct.calcsize('P')*8,'prefix':sys.prefix,'base_prefix':sys.base_prefix,'flags':str(sys.flags),'config':{k:sysconfig.get_config_var(k) for k in ['CONFIG_ARGS','Py_DEBUG','Py_TRACE_REFS','WITH_PYMALLOC','SOABI','EXT_SUFFIX','CC']}}))
''',
'compile_stages': r'''
import ast,dis,io,json,tokenize,types
source='factor = 3\ndef scale(x):\n    return x * factor\n'
tokens=[{'kind':tokenize.tok_name[t.type],'text':t.string,'start':t.start} for t in tokenize.generate_tokens(io.StringIO(source).readline)]
module_code=compile(source,'<lab-compilation>','exec')
function_code=next(c for c in module_code.co_consts if isinstance(c,types.CodeType))
namespace={};exec(module_code,namespace)
f=namespace['scale'];before=f(7);namespace['factor']=5;after=f(7)
a=types.FunctionType(function_code,{'factor':2});b=types.FunctionType(function_code,{'factor':9})
out=io.StringIO();dis.dis(f,file=out,adaptive=True,show_caches=True)
print(json.dumps({'source':source,'tokens':tokens,'ast':ast.dump(ast.parse(source),indent=2),'module_names':module_code.co_names,'function_names':function_code.co_names,'function_locals':function_code.co_varnames,'function_consts':function_code.co_consts,'same_nested_code_object':f.__code__ is function_code,'same_globals_mapping':f.__globals__ is namespace,'before_after_rebinding':[before,after],'shared_code_distinct_globals':[a(7),b(7)],'bytecode':out.getvalue()}))
assert [before,after]==[21,35] and [a(7),b(7)]==[14,63]
''',
'failure_phases': r'''
import json
cases=[('token_or_grammar','def f(x)\n    return x\n','SyntaxError'),('scope_compilation','def f():\n    nonlocal absent\n','SyntaxError'),('runtime_operation','def f(x):\n    return x+1\nf("7")','TypeError'),('runtime_unbound_local','value=10\ndef f():\n    result=value\n    value=20\n    return result\nf()','UnboundLocalError')]
rows=[]
for name,source,expected in cases:
 phase='compile'
 try:
  code=compile(source,'<lab-failure-'+name+'>','exec');phase='execute';exec(code,{})
 except Exception as error:
  rows.append({'case':name,'phase':phase,'exception':type(error).__name__,'message':str(error)})
  assert type(error).__name__==expected
 else:raise AssertionError('Expected controlled failure')
print(json.dumps(rows))
''',
'audit_and_profile': r'''
import json,sys
records=[]
def audit(event,args):
 if event in ('compile','exec'):
  records.append({'layer':'audit','event':event,'argument_types':[type(a).__name__ for a in args]})
sys.addaudithook(audit)
source='def observed(x):\n    size = len([x])\n    return x + size\nanswer=observed(7)\n'
code=compile(source,'<lab-fixed-profile>','exec')
def profile(frame,event,arg):
 if frame.f_code.co_filename=='<lab-fixed-profile>' and event in ('call','return','c_call','c_return','c_exception'):
  records.append({'layer':'profile','event':event,'function':frame.f_code.co_name,'native_callable':getattr(arg,'__name__',None) if event.startswith('c_') else None})
sys.setprofile(profile)
try:namespace={};exec(code,namespace)
finally:sys.setprofile(None)
print(json.dumps({'answer':namespace['answer'],'events':records,'limitation':'Python audit/profile events are not native stacks or syscall traces. The observer changes execution.'}))
assert namespace['answer']==8
''',
'frames': r'''
import inspect,json
observations=[]
def inner(x):
 frame=inspect.currentframe()
 try:
  observations.append({'name':frame.f_code.co_name,'caller':frame.f_back.f_code.co_name,'x':frame.f_locals['x'],'code_identity':id(frame.f_code)})
 finally:del frame
 return x+1
def outer():return inner(7)+inner(11)
result=outer()
print(json.dumps({'result':result,'observations':observations,'same_code_different_locals':observations[0]['code_identity']==observations[1]['code_identity'] and observations[0]['x']!=observations[1]['x']}))
assert result==20
''',
'refcounts_and_cycles': r'''
import gc,json,sys,weakref
obj=object();first=sys.getrefcount(obj);alias=obj;second=sys.getrefcount(obj);del alias;third=sys.getrefcount(obj)
assert second-first==1 and third==first
was_enabled=gc.isenabled();gc.disable()
class Node:pass
def make_cycle():
 a=Node();b=Node();a.peer=b;b.peer=a
 return weakref.ref(a),weakref.ref(b),gc.is_tracked(a),gc.is_tracked(b)
try:
 gc.collect();wa,wb,ta,tb=make_cycle();alive_before=[wa() is not None,wb() is not None]
 collected=gc.collect();alive_after=[wa() is not None,wb() is not None]
finally:
 if was_enabled:gc.enable()
print(json.dumps({'mortal_getrefcount':[first,second,third],'delta_contract':'same probe, alias adds one owned reference','tracked':[ta,tb],'cycle_alive_before':alive_before,'cycle_alive_after':alive_after,'collection_count':collected,'immortal_values_not_used_for_delta':True}))
assert alive_before==[True,True] and alive_after==[False,False]
''',
'allocation_and_pages': r'''
import gc,json,os,resource,sys,tracemalloc
page=os.sysconf('SC_PAGE_SIZE')
def usage():
 r=resource.getrusage(resource.RUSAGE_SELF)
 return {'minor_faults':r.ru_minflt,'major_faults':r.ru_majflt,'max_rss_native_units':r.ru_maxrss}
before=usage();block=bytearray(16*1024*1024);after_allocate=usage()
for index in range(0,len(block),page):block[index]=1
after_touch=usage()
tracemalloc.start();start=tracemalloc.get_traced_memory();objects=[bytearray(64) for _ in range(20000)];live=tracemalloc.get_traced_memory();del objects;gc.collect();released=tracemalloc.get_traced_memory()
inner=bytearray(1_000_000);outer=[inner];copy=list(outer)
print(json.dumps({'page_size':page,'large_buffer_bytes':len(block),'resource_before':before,'resource_after_allocate':after_allocate,'resource_after_touch':after_touch,'tracemalloc_start_live_released':[start,live,released],'shallow_sizes':{'outer':sys.getsizeof(outer),'inner':sys.getsizeof(inner)},'outer_distinct':outer is not copy,'inner_shared':outer[0] is copy[0],'limitations':['getrusage.maxrss is a peak, with OS-dependent units','bytearray allocation may already touch/zero pages','tracemalloc bytes are not RSS','debug allocator overhead differs from release']}))
assert live[0]>released[0] and outer is not copy and outer[0] is copy[0]
''',
'allocator_statistics': r'''
import json,sys,sysconfig
print(json.dumps({'python':sys.version,'Py_DEBUG':sysconfig.get_config_var('Py_DEBUG'),'allocator_statistics_available':hasattr(sys,'_debugmallocstats')}))
if hasattr(sys,'_debugmallocstats'):sys._debugmallocstats()
''',
'specialization': r'''
import dis,io,json

def increment(x):return x+1
before=io.StringIO();dis.dis(increment,file=before,adaptive=True,show_caches=True)
for _ in range(20000):increment(7)
after=io.StringIO();dis.dis(increment,file=after,adaptive=True,show_caches=True)
try:increment('7')
except TypeError as error:error_type=type(error).__name__
print(json.dumps({'before':before.getvalue(),'after_compatible_warmup':after.getvalue(),'changed_type_error':error_type,'large_int_result':str(increment(10**100)),'limitation':'Warm-up count is a controlled input, not a universal specialization threshold.'}))
''',
}

LAYOUT_C = r'''
#define Py_BUILD_CORE
#include "Python.h"
#include "internal/pycore_frame.h"
#include "internal/pycore_gc.h"
#include "internal/pycore_obmalloc.h"
#include <stddef.h>
static PyObject *layout(PyObject *self, PyObject *args) {
    return Py_BuildValue("{s:n,s:n,s:n,s:n,s:n,s:n,s:n,s:n,s:n,s:n,s:n,s:n}",
      "sizeof_PyObject",(Py_ssize_t)sizeof(PyObject),
      "sizeof_PyVarObject",(Py_ssize_t)sizeof(PyVarObject),
      "sizeof_PyListObject",(Py_ssize_t)sizeof(PyListObject),
      "sizeof_PyGC_Head",(Py_ssize_t)sizeof(PyGC_Head),
      "sizeof_InterpreterFrame_header_with_one_slot",(Py_ssize_t)sizeof(_PyInterpreterFrame),
      "offset_ob_type",(Py_ssize_t)offsetof(PyObject,ob_type),
      "offset_list_ob_item",(Py_ssize_t)offsetof(PyListObject,ob_item),
      "offset_frame_localsplus",(Py_ssize_t)offsetof(_PyInterpreterFrame,localsplus),
      "allocator_alignment",(Py_ssize_t)ALIGNMENT,
      "allocator_small_request_threshold",(Py_ssize_t)SMALL_REQUEST_THRESHOLD,
      "allocator_pool_size",(Py_ssize_t)POOL_SIZE,
      "allocator_arena_size",(Py_ssize_t)ARENA_SIZE);
}
static PyMethodDef methods[]={{"layout",layout,METH_NOARGS,"Report build-specific C sizes/offsets; no arbitrary memory reads."},{NULL,NULL,0,NULL}};
static struct PyModuleDef definition={PyModuleDef_HEAD_INIT,"_layout_probe",NULL,-1,methods};
PyMODINIT_FUNC PyInit__layout_probe(void) {return PyModule_Create(&definition);}
'''

def main():
 parser=argparse.ArgumentParser(description=__doc__)
 parser.add_argument('--python',default=sys.executable)
 parser.add_argument('--cpython-source',type=Path)
 args=parser.parse_args()
 args.python=os.path.abspath(shutil.which(args.python) or args.python)
 env=os.environ.copy()
 removed={key:env.pop(key) for key in ['PYTHONPATH','PYTHONHOME','PYTHONSTARTUP'] if key in env}
 records=[]
 def run(label,command,cwd=None,expected=0):
  result=subprocess.run(list(map(str,command)),cwd=cwd or ROOT,env=env,capture_output=True,text=True,timeout=60)
  row={'id':label,'command':list(map(str,command)),'cwd':str(cwd or ROOT),'stdout':result.stdout,'stderr':result.stderr,'exit_code':result.returncode,'expected_exit':expected,'evidence':'Measured execution'}
  try:row['observations']=json.loads(result.stdout)
  except (ValueError,TypeError):pass
  records.append(row)
  (ROOT/'evidence/execution-deep.json').write_text(json.dumps({'schema':'python-lab-execution-evidence-v1','requested_interpreter':args.python,'removed_python_environment_keys':sorted(removed),'records':records},indent=2))
  if expected is not None and result.returncode!=expected:raise RuntimeError(json.dumps(row,indent=2))
  return result
 for label,source in PROBES.items():run(label,[args.python,'-c',source])
 for flags in [[],['-E'],['-S'],['-I']]:
  run('startup-'+('normal' if not flags else flags[0][1:]),[args.python,*flags,'-c','import json,sys; print(json.dumps({"flags":str(sys.flags),"prefix":sys.prefix,"base_prefix":sys.base_prefix,"path":sys.path,"site_imported":"site" in sys.modules}))'])
 with tempfile.TemporaryDirectory(prefix='cpython-layout-') as temp:
  tmp=Path(temp)
  if args.cpython_source and shutil.which('gcc'):
   build=args.cpython_source.resolve()
   suffix=run('extension-suffix',[args.python,'-c','import sysconfig;print(sysconfig.get_config_var("EXT_SUFFIX"))']).stdout.strip()
   source=tmp/'layout.c';source.write_text(LAYOUT_C)
   run('compile-fixed-layout-extension',['gcc','-shared','-fPIC','-O0','-g','-I'+str(build),'-I'+str(build/'Include'),source,'-o',tmp/('_layout_probe'+suffix)])
   run('inspect-build-layout',[args.python,'-c','import json,_layout_probe;print(json.dumps(_layout_probe.layout()))'],cwd=tmp)
  else:
   records.append({'id':'inspect-build-layout','evidence':'Unverified local experiment','limitation':'Requires --cpython-source for matching configured headers and gcc.'})
  environment=tmp/'venv'
  run('make-exact-venv',[args.python,'-m','venv','--without-pip',environment])
  py=environment/('Scripts/python.exe' if os.name=='nt' else 'bin/python')
  for flags in [[],['-S']]:
   run('venv-prefix-'+('normal' if not flags else 'no-site'),[py,*flags,'-c','import json,sys;print(json.dumps({"python":sys.version,"executable":sys.executable,"prefix":sys.prefix,"base_prefix":sys.base_prefix,"site_imported":"site" in sys.modules,"path":sys.path}))'])
 (ROOT/'evidence/execution-deep.json').write_text(json.dumps({'schema':'python-lab-execution-evidence-v1','requested_interpreter':args.python,'removed_python_environment_keys':sorted(removed),'records':records},indent=2))
 print(json.dumps({'records':len(records),'exit_codes':[r.get('exit_code') for r in records],'evidence_file':'evidence/execution-deep.json'},indent=2))

if __name__=='__main__':main()
