"""Capture fixed native/Python probes with complete command results."""
import json
import platform
import shutil
import subprocess
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
commands=[
 [sys.executable,'-c','import sys,sysconfig; print(sys.version); print(sys.executable); print(sys.prefix,sys.base_prefix); print(sys.path); print(sysconfig.get_paths())'],
 [sys.executable,str(ROOT/'experiments/runtime.py')],
 ['readelf','-l',str(Path(sys.executable).resolve())],
 ['objdump','-f',str(Path(sys.executable).resolve())],
 ['strace','-f','-e','trace=execve,openat,mmap',sys.executable,'-c','import json; print(json.dumps({"probe":1}))'],
 ['bash',str(ROOT/'experiments/relocate.sh')],
 [sys.executable,str(ROOT/'experiments/circular.py')],
]
results=[]
for command in commands:
 if not shutil.which(command[0]):
  results.append({'command':command,'evidence':'Unverified local experiment','limitation':'Tool not installed'});continue
 p=subprocess.run(command,cwd=ROOT,capture_output=True,text=True,timeout=60)
 results.append({'command':command,'exit_code':p.returncode,'stdout':p.stdout,'stderr':p.stderr,'evidence':'Measured execution'})
(ROOT/'evidence/runtime.json').write_text(json.dumps({'platform':platform.platform(),'results':results},indent=2))
print([(r['command'][0],r.get('exit_code'),len(r.get('stdout',''))+len(r.get('stderr',''))) for r in results])
