"""Which schema the build backend checks each pyproject.toml field against, measured (E23, E24).

For every field in content/field_labs.json this script gives setuptools 84.2.1's own bundled
validator (setuptools/config/_validate_pyproject, from artifacts/setuptools-84.2.1-py3-none-any.whl,
unpacked into a temporary directory) a pyproject document that is valid except for that one field,
which carries a value of the wrong type. The child process reports whether the document was rejected,
the validator's message, the description the schema gives the field, and which compiled schema
function rejected it. fastjsonschema names each compiled function after the schema's `$id`; the
script maps the name back to the URL that appears literally in the compiled module. A field the
validator never examines is accepted: that is what "tool-specific, not checked by the backend" means
in practice.

Three counterexamples add an unknown key to `[project]`, `[tool.setuptools]` and `[tool.pytest]`.

Offline. Nothing is installed; the wheel is only unpacked and imported with `python -I`.

    python3 experiments/field_owners.py [--python /usr/bin/python3.12] [--output evidence/field-owners.json]
"""
from __future__ import annotations

import argparse
import datetime as _dt
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
WHEEL = ROOT / 'artifacts' / 'setuptools-84.2.1-py3-none-any.whl'

# field -> (path inside the document, wrong-typed value)
FIELDS = {
    'build-system.requires': (['build-system', 'requires'], 5),
    'build-system.build-backend': (['build-system', 'build-backend'], 5),
    'build-system.backend-path': (['build-system', 'backend-path'], 5),
    'project.name': (['project', 'name'], 5),
    'project.version': (['project', 'version'], 5),
    'project.description': (['project', 'description'], 5),
    'project.readme': (['project', 'readme'], 5),
    'project.requires-python': (['project', 'requires-python'], 5),
    'project.dependencies': (['project', 'dependencies'], 5),
    'project.optional-dependencies': (['project', 'optional-dependencies'], 5),
    'project.dynamic': (['project', 'dynamic'], 5),
    'project.scripts': (['project', 'scripts'], 5),
    'project.gui-scripts': (['project', 'gui-scripts'], 5),
    'project.entry-points': (['project', 'entry-points', 'group'], 5),
    'tool.setuptools.package-dir': (['tool', 'setuptools', 'package-dir'], 5),
    'tool.setuptools.packages': (['tool', 'setuptools', 'packages'], 5),
    'tool.setuptools.packages.find.where': (['tool', 'setuptools', 'packages', 'find', 'where'], 5),
    'tool.setuptools.packages.find.include': (['tool', 'setuptools', 'packages', 'find', 'include'], 5),
    'tool.setuptools.packages.find.exclude': (['tool', 'setuptools', 'packages', 'find', 'exclude'], 5),
    'tool.setuptools.packages.find.namespaces': (['tool', 'setuptools', 'packages', 'find', 'namespaces'], 5),
    'tool.setuptools.package-data': (['tool', 'setuptools', 'package-data'], 5),
    'tool.setuptools.include-package-data': (['tool', 'setuptools', 'include-package-data'], 5),
    'tool.setuptools.exclude-package-data': (['tool', 'setuptools', 'exclude-package-data'], 5),
    'tool.setuptools.dynamic.version': (['tool', 'setuptools', 'dynamic', 'version'], 5),
    'tool.pytest.ini_options': (['tool', 'pytest', 'ini_options'], 5),
    'tool.mypy': (['tool', 'mypy', 'strict'], 5),
    'tool.ruff': (['tool', 'ruff', 'line-length'], 'wide'),
    'dependency-groups': (['dependency-groups', 'test'], 5),
}
UNKNOWN = {
    'unknown-key-project': ['project', 'not-a-field'],
    'unknown-key-tool-setuptools': ['tool', 'setuptools', 'not-a-field'],
    'unknown-key-tool-pytest': ['tool', 'pytest', 'not-a-field'],
}

CHILD = r'''
import json, re, sys, traceback
sys.path.insert(0, sys.argv[1])
import setuptools.config._validate_pyproject as vp
from setuptools.config._validate_pyproject import fastjsonschema_validations as compiled
from setuptools.config._validate_pyproject.fastjsonschema_exceptions import JsonSchemaValueException
path, value = json.loads(sys.argv[2]), json.loads(sys.argv[3])
doc = {"build-system": {"requires": ["setuptools"], "build-backend": "setuptools.build_meta"},
       "project": {"name": "probe", "version": "1"}}
cur = doc
for part in path[:-1]:
    cur = cur.setdefault(part, {})
cur[path[-1]] = value
src = open(compiled.__file__).read()
urls = {re.sub(r"[^a-zA-Z0-9]", "_", u.rstrip("/")): u for u in set(re.findall(r"https?://[a-zA-Z0-9./#_-]+", src))}
def schema_url(fn):
    base = re.split(r"__+definitions_", fn)[0][len("validate_"):].rstrip("_")
    return urls.get(base)
out = {}
try:
    compiled.validate(doc, custom_formats=vp.FORMAT_FUNCTIONS)
    out.update(result="accepted")
except JsonSchemaValueException as e:
    fns = [f.name for f in traceback.extract_tb(e.__traceback__) if f.name.startswith("validate_https")]
    d = e.definition if isinstance(e.definition, dict) else {}
    out.update(result="rejected", message=e.message, rejected_in=fns[-1], schema_url=schema_url(fns[-1]),
               field_description=(d.get("description") or " ".join(d.get("$$description", [])))[:300])
out["document"] = doc
print(json.dumps(out))
'''


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument('--python', default='/usr/bin/python3.12')
    ap.add_argument('--output', default=str(ROOT / 'evidence' / 'field-owners.json'))
    a = ap.parse_args()
    records = []
    with tempfile.TemporaryDirectory(prefix='field-owners-') as tmp:
        unpacked = Path(tmp) / 'setuptools-84.2.1'
        with zipfile.ZipFile(WHEEL) as z:
            z.extractall(unpacked)
        child = Path(tmp) / 'probe_child.py'
        child.write_text(CHILD)
        env = {'PATH': '/usr/bin:/bin', 'HOME': tmp, 'LANG': 'C.UTF-8'}
        cases = [(f'owner-{f}', f, p, v) for f, (p, v) in FIELDS.items()] + [(i, None, p, 'x') for i, p in UNKNOWN.items()]
        for ident, field, path, value in cases:
            argv = [a.python, '-I', str(child), str(unpacked), json.dumps(path), json.dumps(value)]
            p = subprocess.run(argv, cwd=tmp, env=env, capture_output=True, text=True, timeout=60)
            red = lambda s: s.replace(tmp, '<tmp>').replace(str(ROOT), '<lab>')
            rec = {'id': ident, 'field': field, 'bullets': ['E23', 'E24'], 'command': [red(x) for x in argv],
                   'exit_code': p.returncode, 'stdout': red(p.stdout), 'stderr': red(p.stderr[-2000:])}
            if p.returncode == 0:
                rec['observations'] = json.loads(p.stdout)
            records.append(rec)
            obs = rec.get('observations', {})
            print(ident, p.returncode, obs.get('result'), obs.get('schema_url'))
    version = subprocess.run([a.python, '-c', 'import sys;print(sys.version)'], capture_output=True, text=True).stdout.strip()
    doc = {'schema': 1, 'experiment': 'field-owners', 'evidence': 'Measured execution, ASSISTANT_RUN',
           'captured_utc': _dt.datetime.now(_dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),
           'interpreter': a.python, 'version': version,
           'validator': 'setuptools 84.2.1 setuptools/config/_validate_pyproject (vendored validate-pyproject, compiled by fastjsonschema)',
           'limits': ['Shows which schema setuptools 84.2.1 checks a field against, and that it does not check tool tables of other tools. It does not show what the specification documents say: their sites are not reachable from this environment and are not retained.',
                      'schema_url is the $id the compiled function is named after, matched to a URL found literally in the compiled module; it is not fetched.',
                      'Each field gets one wrong-typed value; other malformed values may be caught by other rules. For packages.find.* the message names the enclosing packages key, because packages accepts either a list or a find directive.',
                      'Under -I the validator cannot import a standalone packaging and says so on stderr; it then falls back to simpler format checks (license expressions, requirement strings). Every value here fails on type first, so no result depends on that.',
                      'A real build runs this validator from setuptools.config.pyprojecttoml; this probe calls it directly, so it does not show build-time messages or warnings.'],
           'records': records}
    text = json.dumps(doc, indent=2) + '\n'
    if '/home/' in text or '/root/' in text:
        raise SystemExit('unredacted path in output')
    Path(a.output).write_text(text)
    return 0 if all(r['exit_code'] == 0 for r in records) else 1


if __name__ == '__main__':
    sys.exit(main())
