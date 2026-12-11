"""Real sdist/package-data matrix and actual pytest/mypy/Ruff configuration consumers."""
from pathlib import Path
import json,os,shutil,subprocess,sys,tarfile,tempfile,venv,zipfile
ROOT=Path(__file__).resolve().parents[1]
records=[];checks=[];observations=[]
OUT=ROOT/'evidence/packaging-matrix.json'
def save():OUT.write_text(json.dumps({'evidence':'Measured execution','records':records,'assertions':checks,'observations':observations,'limitations':['Fixed original specimens, local retained wheels. Tool versions and platform recorded; no learner code is tested or modified.','GUI launcher metadata is inspected elsewhere; Windows GUI process behavior is not measured.']},indent=2))
def run(label,args,cwd,expected=0):
 env={k:v for k,v in os.environ.items() if k not in ('PYTHONPATH','PYTHONHOME')};env.update(PIP_NO_INDEX='1',PIP_DISABLE_PIP_VERSION_CHECK='1')
 p=subprocess.run(list(map(str,args)),cwd=cwd,env=env,capture_output=True,text=True,timeout=120)
 records.append({'id':label,'command':list(map(str,args)),'cwd':str(cwd),'stdout':p.stdout,'stderr':p.stderr,'exit_code':p.returncode,'expected_exit':expected});save()
 if expected is not None and p.returncode!=expected:raise RuntimeError(label+'\n'+p.stdout+'\n'+p.stderr)
 return p

def check(label,value):
 checks.append({'check':label,'passed':bool(value)});save()
 if not value:raise AssertionError(label)

with tempfile.TemporaryDirectory(prefix='fde-packaging-matrix-') as d:
 base=Path(d);target=base/'tools';venv.EnvBuilder(with_pip=True).create(target);python=target/'bin/python'
 run('provision fixed tool environment',[python,'-m','pip','install','--no-index','--find-links',ROOT/'artifacts','--find-links',ROOT/'artifacts/research-tools','setuptools','packaging','pytest','mypy','ruff'],base)
 run('exact tool identity',[python,'-c','import json,sys,importlib.metadata as m; print(json.dumps({"python":sys.version,"executable":sys.executable,"versions":{n:m.version(n) for n in ["pip","setuptools","packaging","pytest","mypy","ruff"]}}))'],base)
 for name,include,manifest in [('manifest-on-data-on',True,True),('manifest-on-data-off',False,True),('manifest-off-data-on',True,False)]:
  project=base/name;shutil.copytree(ROOT/'specimen',project,ignore=shutil.ignore_patterns('build','*.egg-info','dist','__pycache__'))
  config=(project/'pyproject.toml').read_text();start=config.index('[tool.setuptools.package-data]');end=config.index('[tool.pytest.ini_options]',start)
  config=config[:start]+'[tool.setuptools]\ninclude-package-data = '+str(include).lower()+'\n\n'+config[end:]
  (project/'pyproject.toml').write_text(config)
  if manifest:(project/'MANIFEST.in').write_text('include src/trace_probe/message.txt\n')
  out=base/(name+'-out');out.mkdir()
  run(name+' source archive',[python,'-c',f'from setuptools import build_meta as b; print(b.build_sdist({str(out)!r}))'],project)
  archive=next(out.glob('*.tar.gz'));unpack=base/(name+'-unpack');unpack.mkdir()
  with tarfile.open(archive) as t:
   members=t.getnames();t.extractall(unpack,filter='data')
  sdist_root=next(unpack.iterdir());run(name+' wheel from source archive',[python,'-c',f'from setuptools import build_meta as b; print(b.build_wheel({str(out)!r}))'],sdist_root)
  wheel=next(out.glob('*.whl'))
  with zipfile.ZipFile(wheel) as z:wheel_members=z.namelist()
  source_has=any(p.endswith('/trace_probe/message.txt') for p in members);wheel_has='trace_probe/message.txt' in wheel_members
  observations.append({'case':name,'include_package_data':include,'manifest':manifest,'sdist_contains_resource':source_has,'wheel_contains_resource':wheel_has,'sdist_members':members,'wheel_members':wheel_members})
  check(name+' source selection',source_has==manifest);check(name+' wheel selection',wheel_has==(manifest and include))
 controls=base/'consumers';controls.mkdir();(controls/'checks').mkdir()
 (controls/'app.py').write_text('import os\n\ndef twice(value):\n    return value * 2\n')
 (controls/'checks/test_app.py').write_text('from app import twice\n\ndef test_twice():\n    assert twice(3) == 6\n')
 config='''[tool.pytest.ini_options]
testpaths = ["checks"]
addopts = "-q"
[tool.mypy]
strict = true
files = ["app.py"]
[tool.ruff]
target-version = "py312"
[tool.ruff.lint]
select = ["F401"]
'''
 (controls/'pyproject.toml').write_text(config)
 run('CPython does not enforce mypy/Ruff settings',[python,'app.py'],controls)
 pytest=run('pytest consumes testpaths and addopts',[python,'-m','pytest'],controls);check('pytest finds configured test','1 passed' in pytest.stdout)
 strict=run('mypy consumes strict configuration',[python,'-m','mypy'],controls,1);check('mypy catches untyped definition','no-untyped-def' in strict.stdout)
 lint=run('Ruff consumes selected rule',[python,'-m','ruff','check','app.py'],controls,1);check('Ruff selected F401 triggers','F401' in lint.stdout)
 (controls/'pyproject.toml').write_text(config.replace('strict = true','strict = false').replace('select = ["F401"]','select = []'))
 run('mypy changed config changes diagnosis',[python,'-m','mypy'],controls)
 run('Ruff changed config changes diagnosis',[python,'-m','ruff','check','app.py'],controls)
 (controls/'pyproject.toml').write_text(config.replace('testpaths = ["checks"]','testpaths = ["absent-tests"]'))
 # pytest may fall back to recursive discovery if testpaths has no files; capture actual behavior rather than invent an exit.
 fallback=run('pytest no matching configured testpaths',[python,'-m','pytest'],controls,None)
 observations.append({'case':'pytest-missing-testpaths','exit_code':fallback.returncode,'meaning':'Actual installed pytest behavior; missing configured paths can trigger fallback discovery and warnings.'})
 save()
print(json.dumps({'records':len(records),'checks':len(checks),'all_passed':all(x['passed'] for x in checks)},indent=2))
