"""What setuptools 84.2.1 does inside the PEP 517/660 hooks, observed from inside the hook.

Two questions from Part E:

1. prepare_metadata_for_build_wheel: setuptools first writes an .egg-info directory (egg_info
   command), converts it with bdist_wheel.egg2dist, and only then moves a .dist-info directory to
   the top of metadata_directory (_bubble_up_info_directory). The child wraps those three
   functions and lists metadata_directory at each call.
2. build_editable: which strategy (_StaticPth, _TopLevelFinder, _LinkTree) is chosen for the
   specimen's src layout and for a flat layout, in the default, "compat" and "strict" modes, what
   _simple_layout returned, and what the editable wheel contains.

Hooks are called in a separate `python3.12 -I -S` process with the pinned setuptools wheel
(artifacts/setuptools-84.2.1-py3-none-any.whl) first on sys.path, on a temporary copy of the
specimen; nothing is installed. -S keeps Ubuntu's system setuptools 68.1.2 out of the process.

    python3 experiments/backend_internals.py [--python /usr/bin/python3.12] [--output evidence/backend-internals.json]
"""
from __future__ import annotations

import argparse
import datetime as _dt
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from workbench.discovery import TREES, WHEEL, _setuptools_dir  # noqa: E402

CHILD = r'''
import json, os, sys
setuptools_dir, mode, out_dir, settings = sys.argv[1], sys.argv[2], sys.argv[3], json.loads(sys.argv[4])
sys.path.insert(0, setuptools_dir)
import setuptools, setuptools.build_meta as bm
from setuptools.command import bdist_wheel as bw, editable_wheel as ew, egg_info as ei
calls = []

def tree(root):
    rows = []
    for parent, dirs, files in os.walk(root):
        dirs.sort()
        rel = os.path.relpath(parent, root)
        for f in sorted(files):
            rows.append(os.path.normpath(os.path.join(rel, f)))
        for d in dirs:
            if not os.listdir(os.path.join(parent, d)):
                rows.append(os.path.normpath(os.path.join(rel, d)) + '/')
    return rows

def wrap(owner, name, record):
    original = getattr(owner, name)
    def wrapper(*args, **kwargs):
        entry = record(*args, **kwargs)
        result = original(*args, **kwargs)
        entry['returned'] = result if isinstance(result, (str, bool, type(None))) else type(result).__name__
        calls.append(entry)
        return result
    setattr(owner, name, wrapper)

wrap(ei.egg_info, 'run', lambda self: {'call': 'egg_info.run', 'egg_info_dir': os.path.relpath(self.egg_info, out_dir) if self.egg_info.startswith(out_dir) else self.egg_info})
wrap(bw.bdist_wheel, 'egg2dist', lambda self, egginfo, distinfo: {'call': 'bdist_wheel.egg2dist', 'egginfo_path': os.path.relpath(egginfo, out_dir), 'distinfo_path': os.path.relpath(distinfo, out_dir), 'metadata_dir_before': tree(out_dir), 'egg_info_files': {f: open(os.path.join(egginfo, f)).read() for f in sorted(os.listdir(egginfo)) if os.path.isfile(os.path.join(egginfo, f))}})
wrap(bm._BuildMetaBackend, '_bubble_up_info_directory', lambda self, md, suffix: {'call': '_bubble_up_info_directory', 'suffix': suffix, 'metadata_dir_before': tree(md)})
def simple_layout(packages, package_dir, project_dir):
    return {'call': '_simple_layout', 'packages': sorted(packages), 'package_dir': dict(package_dir), 'project_dir': os.path.basename(project_dir)}
wrap(ew, '_simple_layout', simple_layout)
wrap(ew.editable_wheel, '_select_strategy', lambda self, name, tag, build_lib: {'call': '_select_strategy', 'mode': self.mode, 'name': name})

result = {'setuptools_version': setuptools.__version__, 'setuptools_file': setuptools.__file__}
if mode == 'metadata':
    result['returned'] = bm.prepare_metadata_for_build_wheel(out_dir, settings or None)
    result['metadata_dir_after'] = tree(out_dir)
else:
    result['returned'] = bm.build_editable(out_dir, settings or None)
result['calls'] = calls
print('@@RESULT@@' + json.dumps(result))
'''

FLAT_TOML = '''[build-system]
requires = ["setuptools>=77"]
build-backend = "setuptools.build_meta"

[project]
name = "trace-probe-flat"
version = "0.1.0"
'''


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--python', default='/usr/bin/python3.12')
    parser.add_argument('--output', type=Path, default=ROOT / 'evidence/backend-internals.json')
    args = parser.parse_args()
    python = shutil.which(args.python) or args.python
    setuptools_dir = _setuptools_dir()
    env = {'PATH': '/usr/bin:/bin', 'LANG': 'C.UTF-8', 'HOME': tempfile.gettempdir()}
    records = []
    tmp = Path(tempfile.mkdtemp(prefix='lab-backend-'))
    try:
        def project(kind: str) -> Path:
            dest = tmp / f'project-{kind}-{len(records)}'
            if kind == 'specimen':
                shutil.copytree(ROOT / 'specimen', dest, ignore=shutil.ignore_patterns('__pycache__', '*.egg-info', 'build', 'dist'))
            else:
                for rel, text in TREES['flat-layout']['files'].items():
                    (dest / rel).parent.mkdir(parents=True, exist_ok=True)
                    (dest / rel).write_text(text)
                (dest / 'pyproject.toml').write_text(FLAT_TOML)
            return dest

        def hook(rid, question, kind, mode, settings=None):
            cwd = project(kind)
            out = tmp / f'out-{rid}'
            out.mkdir()
            cmd = [python, '-I', '-S', '-c', CHILD, str(setuptools_dir), mode, str(out), json.dumps(settings or {})]
            p = subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, text=True, timeout=120)
            line = next((l for l in p.stdout.splitlines() if l.startswith('@@RESULT@@')), None)
            data = json.loads(line[len('@@RESULT@@'):]) if line else None
            rec = dict(id=rid, question=question, project=kind, hook=mode, config_settings=settings or {},
                       command=[python, '-I', '-S', '-c', '<CHILD in experiments/backend_internals.py>', '<setuptools 84.2.1 dir>', mode, '<out>', json.dumps(settings or {})],
                       exit_code=p.returncode, expected_exit=0, passed=p.returncode == 0 and data is not None,
                       stdout_tail='\n'.join([l for l in p.stdout.splitlines() if not l.startswith('@@RESULT@@')][-15:]),
                       stderr_tail='\n'.join(p.stderr.splitlines()[-15:]), data=data, evidence='Measured execution')
            if data and mode == 'editable':
                whl = out / data['returned']
                with zipfile.ZipFile(whl) as z:
                    rec['wheel_members'] = sorted(z.namelist())
                    rec['pth_files'] = {n: z.read(n).decode()[:600] for n in z.namelist() if n.endswith('.pth')}
                    rec['finder_modules'] = sorted(n for n in z.namelist() if n.startswith('__editable___') and n.endswith('.py'))
                link_tree = sorted(str(p.relative_to(cwd)) for p in (cwd / 'build').rglob('*') if p.is_symlink()) if (cwd / 'build').exists() else []
                rec['project_build_symlinks'] = link_tree
            records.append(rec)

        hook('metadata-egg-info-intermediate', 'What does prepare_metadata_for_build_wheel write before the .dist-info directory exists?', 'specimen', 'metadata')
        for mode in (None, 'compat', 'strict'):
            hook(f'editable-src-{mode or "default"}', f'Which editable strategy does the src-layout specimen get in {mode or "the default"} mode?', 'specimen', 'editable', {'editable_mode': mode} if mode else None)
        for mode in (None, 'strict'):
            hook(f'editable-flat-{mode or "default"}', f'Which editable strategy does a flat layout get in {mode or "the default"} mode?', 'flat', 'editable', {'editable_mode': mode} if mode else None)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    version = subprocess.run([python, '-c', 'import sys;print(sys.version)'], capture_output=True, text=True).stdout.strip()
    result = dict(schema=1, captured_utc=_dt.datetime.now(_dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'), interpreter=python,
                  version=version, setuptools_wheel=str(WHEEL.relative_to(ROOT)), records=records,
                  limits=['Hooks are called directly in one process, not through pip or pyproject_hooks; build requirements are not provisioned.',
                          'Wrappers observe calls; they do not change arguments or results.',
                          'Temporary paths no longer exist.'])
    args.output.write_text(json.dumps(result, indent=2) + '\n')
    failed = [r['id'] for r in records if not r['passed']]
    print(json.dumps(dict(records=len(records), failed=failed, output=str(args.output))))
    sys.exit(1 if failed else 0)


if __name__ == '__main__':
    main()
