"""Ask real pip to accept/reject one actual native wheel for explicit target tags."""
from pathlib import Path
import json,os,subprocess,sys,tempfile
ROOT=Path(__file__).resolve().parents[1]
wheel=next((ROOT/'artifacts/workbench/native-extension').glob('*.whl'))
records=[]
with tempfile.TemporaryDirectory(prefix='fde-native-tags-') as d:
 base=Path(d)
 for name,platform,version,abi,expected in [('matching-linux312','linux_x86_64','3.12','cp312',0),('wrong-platform','win_amd64','3.12','cp312','nonzero'),('wrong-python-abi','linux_x86_64','3.13','cp313','nonzero')]:
  dest=base/name;dest.mkdir();command=[sys.executable,'-m','pip','--disable-pip-version-check','download','--no-index','--no-deps','--only-binary',':all:','--platform',platform,'--python-version',version,'--implementation','cp','--abi',abi,'--dest',str(dest),str(wheel)]
  env={k:v for k,v in os.environ.items() if k not in ('PYTHONPATH','PYTHONHOME')};env['PIP_CONFIG_FILE']=os.devnull
  p=subprocess.run(command,cwd=base,env=env,text=True,capture_output=True,timeout=60)
  passed=p.returncode==0 if expected==0 else p.returncode!=0
  records.append({'id':name,'command':command,'cwd':str(base),'stdout':p.stdout,'stderr':p.stderr,'exit_code':p.returncode,'expected_exit':expected,'passed':passed})
 result={'evidence':'Measured execution: actual pip compatibility checking','wheel':str(wheel.relative_to(ROOT)),'records':records,'limitations':['Foreign-target checks are download/candidate validation only. No Windows or Python3.13 native binary was executed.','The actual original C-extension wheel is unchanged; no native binary is renamed to fake compatibility.']}
 (ROOT/'evidence/native-tags.json').write_text(json.dumps(result,indent=2))
 if not all(r['passed'] for r in records):raise RuntimeError('Compatibility expectations failed; inspect evidence/native-tags.json')
print(json.dumps({'cases':len(records),'all_passed':True},indent=2))
