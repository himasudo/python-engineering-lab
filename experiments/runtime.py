import ast
import dis
import gc
import importlib.util
import inspect
import json
import os
import resource
import sys
import tracemalloc

def increment(x):return x+1
print('RUNTIME',sys.version)
print('AST',ast.dump(ast.parse('x + 1')))
print('BYTECODE');dis.dis(increment,show_caches=True,adaptive=True)
print('FRAME',inspect.currentframe().f_code.co_name)
print('MODULE SPEC',importlib.util.find_spec('json'))
print('NAMESPACE KEYS',sorted(json.__dict__)[:15])
tracemalloc.start();a=[];b=a;a.append(a)
print('ALIAS',a is b,'TRACKED',gc.is_tracked(a),'SHALLOW SIZE',sys.getsizeof(a))
del a,b
print('COLLECTION RESULT',gc.collect(),'TRACED',tracemalloc.get_traced_memory())
print('USAGE',resource.getrusage(resource.RUSAGE_SELF))
if os.path.exists('/proc/self/maps'):
 print('ACTUAL MAPS');print(open('/proc/self/maps').read())
