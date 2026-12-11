"""Type-check the assistant's original specimen under the recorded development tool."""
from pathlib import Path
import json,os,subprocess,sys,tempfile,venv
ROOT=Path(__file__).resolve().parents[1]
records=[]
with tempfile.TemporaryDirectory(prefix='fde-specimen-types-') as d:
 env=Path(d)/'tools';venv.EnvBuilder(with_pip=True).create(env);python=env/'bin/python'
 context={k:v for k,v in os.environ.items() if k not in ('PYTHONPATH','PYTHONHOME')};context['PIP_NO_INDEX']='1';context['PIP_DISABLE_PIP_VERSION_CHECK']='1'
 for label,command in [('provision',[python,'-m','pip','install','--no-index','--find-links',ROOT/'artifacts','--find-links',ROOT/'artifacts/research-tools','mypy','packaging']),('tool identity',[python,'-c','import sys,importlib.metadata as m;print(sys.version);print(m.version("mypy"));print(m.version("packaging"))']),('strict specimen sources',[python,'-m','mypy','--strict',ROOT/'specimen/src'])]:
  p=subprocess.run(list(map(str,command)),cwd=ROOT,env=context,text=True,capture_output=True,timeout=90)
  records.append({'id':label,'command':list(map(str,command)),'cwd':str(ROOT),'stdout':p.stdout,'stderr':p.stderr,'exit_code':p.returncode})
  (ROOT/'evidence/specimen-types.json').write_text(json.dumps({'evidence':'Measured execution on original companion specimen, not learner work','records':records},indent=2))
  if p.returncode:raise RuntimeError(p.stdout+p.stderr)
print('Strict type check passed for original specimen source.')
