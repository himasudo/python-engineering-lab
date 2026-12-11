"""Build official CPython 3.12.3 privately for source-correlated observations."""
from pathlib import Path
import hashlib,json,os,subprocess,tarfile,urllib.request
ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/'.research';BASE.mkdir(exist_ok=True)
URL='https://www.python.org/ftp/python/3.12.3/Python-3.12.3.tar.xz'
archive=BASE/'Python-3.12.3.tar.xz';records=[]
if not archive.exists() and (ROOT/'artifacts/python-sources/Python-3.12.3.tar.xz').exists():
    import shutil
    shutil.copy2(ROOT/'artifacts/python-sources/Python-3.12.3.tar.xz',archive)
if not archive.exists():
    with urllib.request.urlopen(URL,timeout=90) as response:archive.write_bytes(response.read())
record={'source_url':URL,'sha256':hashlib.sha256(archive.read_bytes()).hexdigest(),'bytes':archive.stat().st_size,'label':'Official source archive fetched; digest records bytes, not independent signature verification'}
source=BASE/'Python-3.12.3'
if not source.exists():
    with tarfile.open(archive) as t:t.extractall(BASE,filter='data')
for command in [['./configure','--with-pydebug','--without-ensurepip'],['make','-j6'],[str(source/'python'),'-c','import sys,sysconfig,json; print(json.dumps({"version":sys.version,"executable":sys.executable,"Py_DEBUG":sysconfig.get_config_var("Py_DEBUG"),"CONFIG_ARGS":sysconfig.get_config_var("CONFIG_ARGS")}))']]:
    logfile=ROOT/'evidence'/('cpython-configure.log' if command[0]=='./configure' else 'cpython-make.log' if command[0]=='make' else 'cpython-identity.log')
    with logfile.open('w') as f:
        p=subprocess.run(command,cwd=source,stdout=f,stderr=subprocess.STDOUT)
    records.append({'command':command,'cwd':str(source),'exit_code':p.returncode,'log':str(logfile.relative_to(ROOT))})
    (ROOT/'evidence/cpython-build.json').write_text(json.dumps({'archive':record,'steps':records},indent=2))
    if p.returncode:raise SystemExit('Build step failed: '+str(logfile))
print('Built exact CPython:',source/'python',flush=True)
