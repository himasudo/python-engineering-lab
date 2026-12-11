"""Run real setuptools discovery (and optionally a real wheel build) on a fixed source tree.

The configuration inspector used to call `find_namespace_packages` on the tree root, which is not
what setuptools does when `[tool.setuptools.packages]` is absent: setuptools then runs automatic
discovery (`setuptools.discovery.ConfigDiscovery`), which recognises a src-layout, applies
`package_dir`, and excludes `tests`, `docs` and similar names in a flat layout. This module runs
the real code instead:

1. Copy one of the fixed trees in TREES into a temporary directory.
2. Write a sanitised pyproject.toml: only keys whose handling executes no project code are kept.
   `tool.setuptools.dynamic` and `cmdclass` are dropped because they import modules; file
   references must stay inside the tree.
3. In a subprocess (`python -I`, minimal environment, timeout) with setuptools 84.2.1 taken from
   artifacts/setuptools-84.2.1-py3-none-any.whl, call `Distribution.parse_config_files()` and
   `set_defaults()`, which is where setuptools runs discovery, and report `packages`,
   `package_dir` and `py_modules`.
4. If asked, also call `setuptools.build_meta.build_wheel` and report the wheel's entries,
   `METADATA` and `top_level.txt`.

Nothing the user types is executed as Python; the tree contents are fixed.
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import subprocess
import sys
import tempfile
import threading
import zipfile

ROOT = Path(__file__).resolve().parents[1]
WHEEL = ROOT / 'artifacts/setuptools-84.2.1-py3-none-any.whl'
_LOCK = threading.BoundedSemaphore(2)
_EXTRACT_LOCK = threading.Lock()

TREES: dict[str, dict] = {
    'src-layout': {
        'title': 'src layout (the specimen)',
        'files': {'README.md': 'Specimen\n', 'src/trace_probe/__init__.py': '', 'src/trace_probe/cli.py': 'def main():\n    return 0\n',
                  'src/trace_probe/banner.txt': 'hello\n', 'src/acme/metrics/core.py': '', 'tests/test_probe.py': ''},
        'question': 'Without [tool.setuptools.packages], does setuptools package src.trace_probe, trace_probe, or tests? Does the directory without __init__.py (acme) count?',
    },
    'flat-layout': {
        'title': 'flat layout with tests and docs',
        'files': {'README.md': 'Specimen\n', 'trace_probe/__init__.py': '', 'trace_probe/cli.py': 'def main():\n    return 0\n',
                  'tests/__init__.py': '', 'tests/test_probe.py': '', 'docs/conf.py': ''},
        'question': 'tests/ has an __init__.py. Is it packaged by automatic discovery?',
    },
    'flat-ambiguous': {
        'title': 'flat layout with two top-level packages',
        'files': {'README.md': 'Specimen\n', 'trace_probe/__init__.py': '', 'helpers/__init__.py': ''},
        'question': 'Two importable top-level packages and no configuration: does setuptools pick both, one, or refuse?',
    },
    'single-module': {
        'title': 'a single module, no package',
        'files': {'README.md': 'Specimen\n', 'trace_probe.py': 'def main():\n    return 0\n', 'setup_helpers.py': ''},
        'question': 'With no package directory, what goes in py_modules? Is setup_helpers.py included?',
    },
    'src-missing-init': {
        'title': 'src layout, package without __init__.py',
        'files': {'README.md': 'Specimen\n', 'src/trace_probe/cli.py': 'def main():\n    return 0\n', 'tests/test_probe.py': ''},
        'question': 'trace_probe has no __init__.py. Does automatic discovery find it? Does packages.find with namespaces = false?',
    },
}

ALLOWED_TOOL_KEYS = {'packages', 'package-dir', 'py-modules', 'package-data', 'exclude-package-data',
                     'include-package-data', 'zip-safe', 'platforms', 'license-files'}

_CHILD = r'''
import json, os, sys, zipfile, io, contextlib
SETUPTOOLS_DIR, DIST_DIR, MODE = sys.argv[1:4]  # build_meta rewrites sys.argv, so read it first
sys.path.insert(0, SETUPTOOLS_DIR)
out = {}
log = io.StringIO()
try:
    with contextlib.redirect_stdout(log), contextlib.redirect_stderr(log):
        import setuptools
        from setuptools.dist import Distribution
        out['setuptools'] = {'version': setuptools.__version__, 'file': setuptools.__file__}
        dist = Distribution({'script_name': 'setup.py'})
        dist.parse_config_files()
        dist.set_defaults()
        out['discovery'] = {'packages': sorted(dist.packages or []), 'package_dir': dist.package_dir or {},
                            'py_modules': sorted(dist.py_modules or []),
                            'package_data': {k: sorted(v) for k, v in (dist.package_data or {}).items()}}
except BaseException as exc:
    out['discovery_error'] = {'type': type(exc).__name__, 'message': str(exc)}
if MODE == 'build' and 'discovery' in out:
    try:
        with contextlib.redirect_stdout(log), contextlib.redirect_stderr(log):
            from setuptools import build_meta
            name = build_meta.build_wheel(DIST_DIR)
        with zipfile.ZipFile(os.path.join(DIST_DIR, name)) as z:
            entries = z.namelist()
            meta = next((n for n in entries if n.endswith('.dist-info/METADATA')), None)
            top = next((n for n in entries if n.endswith('.dist-info/top_level.txt')), None)
            out['wheel'] = {'filename': name, 'entries': entries,
                            'METADATA': z.read(meta).decode() if meta else None,
                            'top_level': z.read(top).decode().split() if top else None}
    except BaseException as exc:
        out['build_error'] = {'type': type(exc).__name__, 'message': str(exc)}
out['log_tail'] = log.getvalue()[-3000:]
print(json.dumps(out))
'''


def _setuptools_dir() -> Path:
    digest = hashlib.sha256(WHEEL.read_bytes()).hexdigest()[:12]
    target = Path(tempfile.gettempdir()) / f'lab-setuptools-84.2.1-{digest}'
    with _EXTRACT_LOCK:
        if not (target / 'setuptools/__init__.py').exists():
            tmp = Path(tempfile.mkdtemp(prefix='lab-setuptools-extract-'))
            with zipfile.ZipFile(WHEEL) as z:
                z.extractall(tmp)
            try:
                os.replace(tmp, target)
            except OSError:
                pass
    return target


def _local(value: str, what: str) -> None:
    p = PurePosixPath(value)
    if p.is_absolute() or '..' in p.parts or '\\' in value:
        raise ValueError(f'{what} must be a relative path inside the fixed tree')


def sanitise(data: dict) -> tuple[dict, list[str]]:
    """Keep only configuration whose processing runs no project code. Returns (data, notes)."""
    notes = []
    project = dict(data.get('project') or {})
    readme = project.get('readme')
    if isinstance(readme, str):
        _local(readme, 'project.readme')
    elif isinstance(readme, dict) and isinstance(readme.get('file'), str):
        _local(readme['file'], 'project.readme.file')
    lic = project.get('license')
    if isinstance(lic, dict) and isinstance(lic.get('file'), str):
        _local(lic['file'], 'project.license.file')
    tool = (data.get('tool') or {}).get('setuptools') or {}
    if not isinstance(tool, dict):
        raise ValueError('tool.setuptools must be a table')
    kept = {}
    for key, value in tool.items():
        if key in ALLOWED_TOOL_KEYS:
            kept[key] = value
        else:
            notes.append(f'tool.setuptools.{key} was not passed to setuptools: the inspector runs only configuration that executes no project code.')
    for value in (kept.get('package-dir') or {}).values():
        if isinstance(value, str):
            _local(value, 'tool.setuptools.package-dir values')
    for pattern in kept.get('license-files') or []:
        if isinstance(pattern, str):
            _local(pattern, 'tool.setuptools.license-files')
    for key in ('package-data', 'exclude-package-data'):
        for patterns in (kept.get(key) or {}).values() if isinstance(kept.get(key), dict) else []:
            for pattern in patterns if isinstance(patterns, list) else []:
                if isinstance(pattern, str):
                    _local(pattern, f'tool.setuptools.{key} patterns')
    find = (kept.get('packages') or {}).get('find') if isinstance(kept.get('packages'), dict) else None
    if isinstance(find, dict):
        for where in find.get('where', []) or []:
            if isinstance(where, str):
                _local(where, 'packages.find.where')
    clean = {'build-system': {'requires': [], 'build-backend': 'setuptools.build_meta'}}
    if project:
        clean['project'] = project
    if kept:
        clean['tool'] = {'setuptools': kept}
    return clean, notes


def _key(k: str) -> str:
    return k if k and all(c.isalnum() or c in '-_' for c in k) else json.dumps(k)


def _toml(value, prefix=()) -> str:
    """Minimal TOML writer for parsed pyproject data (tables, arrays, strings, numbers, booleans)."""
    def scalar(v):
        if isinstance(v, bool):
            return 'true' if v else 'false'
        if isinstance(v, (int, float)):
            return repr(v)
        if isinstance(v, str):
            return json.dumps(v)
        if isinstance(v, list):
            return '[' + ', '.join(scalar(x) for x in v) + ']'
        if isinstance(v, dict):
            return '{' + ', '.join(f'{_key(k)} = {scalar(x)}' for k, x in v.items()) + '}'
        raise ValueError(f'unsupported TOML value {type(v).__name__}')
    lines, tables = [], []
    for k, v in value.items():
        if isinstance(v, dict):
            tables.append((k, v))
        else:
            lines.append(f'{_key(k)} = {scalar(v)}')
    text = ''
    if lines or (prefix and not tables):
        if prefix:
            text += '[' + '.'.join(_key(p) for p in prefix) + ']\n'
        text += '\n'.join(lines) + '\n\n'
    for k, v in tables:
        text += _toml(v, prefix + (k,))
    return text


def run(data: dict, tree: str = 'src-layout', build: bool = False) -> dict:
    if tree not in TREES:
        raise ValueError('tree must be one of ' + ', '.join(TREES))
    clean, notes = sanitise(data)
    if not WHEEL.exists():
        return {'status': 'unavailable', 'reason': 'artifacts/setuptools-84.2.1-py3-none-any.whl is missing', 'notes': notes}
    if not _LOCK.acquire(timeout=20):
        raise ValueError('Two inspections are already running; try again')
    try:
        st = _setuptools_dir()
        with tempfile.TemporaryDirectory(prefix='lab-discovery-') as tmp:
            project = Path(tmp) / 'project'
            for rel, body in TREES[tree]['files'].items():
                f = project / rel
                f.parent.mkdir(parents=True, exist_ok=True)
                f.write_text(body)
            (project / 'pyproject.toml').write_text(_toml(clean))
            out = Path(tmp) / 'dist'
            out.mkdir()
            env = {'PATH': '/usr/bin:/bin', 'HOME': tmp, 'PYTHONDONTWRITEBYTECODE': '1', 'LC_ALL': 'C.UTF-8'}
            proc = subprocess.run([sys.executable, '-I', '-c', _CHILD, str(st), str(out), 'build' if build else 'discover'],
                                  cwd=project, env=env, capture_output=True, text=True, timeout=60)
            try:
                result = json.loads(proc.stdout.strip().splitlines()[-1])
            except (json.JSONDecodeError, IndexError):
                result = {'child_error': proc.stderr[-2000:]}
            result.update(exit_code=proc.returncode, tree=tree, tree_files=sorted(TREES[tree]['files']),
                          pyproject_used=_toml(clean), notes=notes,
                          interpreter=f'{sys.executable} {sys.version.split()[0]}',
                          evidence='Measured execution: setuptools ' + result.get('setuptools', {}).get('version', '?')
                          + (' discovery and build_meta.build_wheel' if build else ' discovery (Distribution.parse_config_files + set_defaults)')
                          + f' on the fixed {tree} tree')
            return result
    finally:
        _LOCK.release()
