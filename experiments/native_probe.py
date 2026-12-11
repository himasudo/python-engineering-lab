"""Compile a tiny C specimen, inspect ELF/disassembly, retain exact output."""
from pathlib import Path
import json
import shutil
import subprocess
import tempfile
ROOT=Path(__file__).resolve().parents[1];records=[]
with tempfile.TemporaryDirectory(prefix='fde-native-') as d:
    exe=Path(d)/'native'
    commands=[['gcc','-O0','-g',str(ROOT/'experiments/native.c'),'-o',str(exe)],[str(exe)],['readelf','-l',str(exe)],['readelf','-S',str(exe)],['objdump','-d','--disassemble=main',str(exe)]]
    for command in commands:
        if not shutil.which(command[0]):
            records.append(dict(command=command,evidence='Unverified local experiment',limitation='Tool not installed'));break
        p=subprocess.run(command,capture_output=True,text=True,timeout=30)
        records.append(dict(command=command,exit_code=p.returncode,stdout=p.stdout,stderr=p.stderr,evidence='Measured execution'))
        if p.returncode:break
(ROOT/'evidence/native.json').write_text(json.dumps(records,indent=2))
print('Native probe:',[(x['command'][0],x.get('exit_code')) for x in records])
