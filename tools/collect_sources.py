"""Fetch versioned primary implementation evidence, never fabricate excerpts."""
import concurrent.futures
import hashlib
import importlib.metadata
import importlib.util
import json
from pathlib import Path
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
CP = 'https://raw.githubusercontent.com/python/cpython/v3.12.3/'
SPECS = [
 ('executable', 'Programs/python.c', 'Py_BytesMain'),
 ('entry', 'Modules/main.c', 'pymain_run_python'),
 ('init', 'Python/pylifecycle.c', 'Py_InitializeFromConfig'),
 ('path', 'Modules/getpath.py', 'venv_prefix'),
 ('compile', 'Python/compile.c', 'PyAST_Compile'),
 ('eval', 'Python/ceval.c', '_PyEval_EvalFrameDefault'),
 ('bytecodes', 'Python/bytecodes.c', 'LOAD_FAST'),
 ('objects', 'Include/object.h', 'struct _object'),
 ('alloc', 'Objects/obmalloc.c', 'SMALL_REQUEST_THRESHOLD'),
 ('imports', 'Lib/importlib/_bootstrap.py', 'def _find_and_load_unlocked'),
 ('loaders', 'Lib/importlib/_bootstrap_external.py', 'class FileFinder'),
 ('site', 'Lib/site.py', 'def addpackage'),
 ('venv', 'Lib/venv/__init__.py', 'def create_configuration'),
 ('frames', 'Include/internal/pycore_frame.h', 'struct _PyInterpreterFrame'),
 ('gc', 'Modules/gcmodule.c', 'gc_collect_main'),
 ('refcount', 'Include/object.h', 'Py_INCREF'),
 ('runfile', 'Python/pythonrun.c', '_PyRun_SimpleFileObject'),
 ('tokenizer', 'Parser/tokenizer.c', '_PyTokenizer_Get'),
 ('parser', 'Parser/pegen.c', '_PyPegen_run_parser_from_file_pointer'),
 ('calls', 'Objects/call.c', '_PyFunction_Vectorcall'),
 ('integers', 'Objects/longobject.c', 'long_add'),
]

def fetch(spec):
 ident, path, symbol = spec
 url = CP + path
 target = ROOT / 'sources' / 'cpython-3.12.3' / path
 body = target.read_bytes() if target.exists() else urllib.request.urlopen(url, timeout=35).read()
 target.parent.mkdir(parents=True, exist_ok=True)
 target.write_bytes(body)
 lines = body.decode().splitlines()
 matches = [i for i, line in enumerate(lines) if symbol in line]
 if not matches:
  raise ValueError(f'Unresolved symbol {symbol} in {path}')
 # Preserve literal source with enough context to navigate; symbol matches may be callsites.
 start = max(0, matches[-1 if ident == 'entry' else 0] - 4)
 return dict(id=ident, project='CPython', version='v3.12.3', path=path,
             symbol=symbol, start=start + 1, excerpt='\n'.join(lines[start:start+36]),
             url='https://github.com/python/cpython/blob/v3.12.3/'+path+f'#L{start+1}',
             sha256=hashlib.sha256(body).hexdigest(), evidence='Source-code inspection')

def main():
 with concurrent.futures.ThreadPoolExecutor(max_workers=10) as pool:
  records = list(pool.map(fetch, SPECS))
 for name, relative, symbol in [
  ('pip','pip/_internal/build_env/base.py','class BuildEnvironment'),
  ('pip','pip/_internal/operations/build/wheel.py','def build_wheel_pep517'),
  ('pip','pip/_internal/operations/install/wheel.py','def _install_wheel'),
  ('setuptools','setuptools/build_meta.py','def build_editable'),
  ('setuptools','setuptools/command/editable_wheel.py','class _StaticPth'),
  ('setuptools','setuptools/discovery.py','class PEP420PackageFinder'),
 ]:
  d=importlib.metadata.distribution(name)
  package_root = Path(importlib.util.find_spec(name).origin).parent
  body=(package_root / Path(relative).relative_to(name)).read_bytes(); lines=body.decode().splitlines()
  matches=[i for i,s in enumerate(lines) if symbol in s]
  if not matches: raise ValueError(symbol)
  start=max(0,matches[0]-3)
  target=ROOT/'sources'/f'{name}-{d.version}'/relative
  target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(body)
  ident='pip-build-wheel' if relative=='pip/_internal/operations/build/wheel.py' else name+'-'+Path(relative).stem
  records.append(dict(id=ident,project=name,version=d.version,
     path=relative,symbol=symbol,start=start+1,excerpt='\n'.join(lines[start:start+36]),
     url=f'https://github.com/{"pypa/pip" if name=="pip" else "pypa/setuptools"}/blob/{d.version}/{relative}#L{start+1}',
     sha256=hashlib.sha256(body).hexdigest(),evidence='Source-code inspection (installed distribution; upstream tag link not independently verified)'))
 (ROOT/'content'/'sources.json').write_text(json.dumps(records,indent=2))
 for name in ['pip','setuptools']:
  distribution=importlib.metadata.distribution(name)
  prefix=name+'-'+distribution.version+'.dist-info/licenses/'
  for f in distribution.files or []:
   value=str(f)
   if value.startswith(prefix):
    source=Path(distribution.locate_file(f))
    if source.is_file():
     target=ROOT/'sources'/f'{name}-{distribution.version}'/'licenses'/value[len(prefix):]
     target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(source.read_bytes())
 print(f'Collected {len(records)} source records; full files retained with SHA-256.')

if __name__=='__main__': main()
