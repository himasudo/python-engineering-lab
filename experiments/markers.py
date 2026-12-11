import json
from pathlib import Path
import subprocess
import sys
ROOT=Path(__file__).resolve().parents[1]
code='''from packaging.markers import Marker
from packaging.requirements import Requirement
from packaging.tags import sys_tags
m=Marker('python_version < "3.13" and sys_platform == "linux"')
for v in ['3.12','3.13']: print(v,m.evaluate({'python_version':v,'sys_platform':'linux'}))
r=Requirement('example[fast]>=2; python_version < "3.13"')
print(r.name,r.extras,r.specifier,r.marker)
print(list(sys_tags())[:5])
'''
p=subprocess.run([sys.executable,'-c',code],text=True,capture_output=True)
(ROOT/'evidence/markers.json').write_text(json.dumps(dict(command=[sys.executable,'-c',code],stdout=p.stdout,stderr=p.stderr,exit_code=p.returncode,evidence='Measured execution'),indent=2))
print(p.stdout,end='');raise SystemExit(p.returncode)
