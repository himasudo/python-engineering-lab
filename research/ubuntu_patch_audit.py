"""Which upstream CPython 3.12.3 files does Ubuntu's python3.12 source package change?

The lab's implementation claims cite upstream v3.12.3 files in sources/cpython-3.12.3. The
learner runs Ubuntu/Linux Mint's build, which is upstream 3.12.3 plus Debian/Ubuntu patches.
This script applies the package's patch series to the upstream tree and records every file
that differs, so a claim can be checked against the patched file when its file is listed.

Inputs: a directory holding the source package (`apt-get source --download-only
python3.12=3.12.3-1ubuntu0.18` with a deb-src line for noble enabled), i.e. the .dsc, the
.orig.tar.xz and the .debian.tar.xz. Nothing is built or installed.

    python3 research/ubuntu_patch_audit.py --srcdir /path/to/download

Output: sources/ubuntu-python3.12-<version>/patch-impact.json, copies of the patches that
change files cited by the lab (Lib/site.py, sysconfig, venv, ensurepip, importlib) and the
patched versions of those files under patched/.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tarfile
import tempfile

ROOT = Path(__file__).resolve().parents[1]
WATCHED = ['Python/ceval_gil.c', 'Python/condvar.h', 'Python/thread_pthread.h', 'Include/internal/pycore_gil.h',
           'Python/ceval.c', 'Python/ceval_macros.h', 'Python/bytecodes.c', 'Objects/obmalloc.c', 'Include/internal/pycore_obmalloc.h',
           'Python/pystate.c', 'Python/pylifecycle.c', 'Modules/main.c', 'Modules/getpath.py', 'Modules/getpath.c',
           'Python/import.c', 'Lib/importlib/_bootstrap.py', 'Lib/importlib/_bootstrap_external.py', 'Lib/site.py',
           'Lib/sysconfig.py', 'Lib/venv/__init__.py', 'Lib/venv/scripts/common/activate', 'Lib/ensurepip/__init__.py',
           'Python/compile.c', 'Objects/call.c', 'Modules/gcmodule.c']
KEEP_PATCHES_FOR = ['Lib/site.py', 'Lib/sysconfig.py', 'Lib/venv/__init__.py', 'Lib/venv/scripts/common/activate',
                    'Lib/ensurepip/__init__.py', 'Lib/importlib/_bootstrap_external.py']


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--srcdir', required=True)
    args = parser.parse_args()
    src = Path(args.srcdir).resolve()
    dsc = next(src.glob('python3.12_*.dsc'))
    version = dsc.stem.split('_', 1)[1]
    orig = next(src.glob('python3.12_*.orig.tar.xz'))
    debian = next(src.glob('python3.12_*.debian.tar.xz'))
    expected = {f['path']: f['sha256'] for f in json.loads((ROOT / 'research/omitted-downloads.json').read_text())['files']}
    python_org = expected.get('artifacts/python-sources/Python-3.12.3.tar.xz')
    out_dir = ROOT / 'sources' / f'ubuntu-python3.12-{version}'
    with tempfile.TemporaryDirectory(prefix='ubuntu-patch-audit-') as tmp:
        tmp = Path(tmp)
        with tarfile.open(orig) as t:
            t.extractall(tmp / 'up', filter='data')
        with tarfile.open(debian) as t:
            t.extractall(tmp / 'deb', filter='data')
        upstream = next((tmp / 'up').iterdir())
        patched = tmp / 'patched'
        shutil.copytree(upstream, patched, symlinks=True)
        series = [line.split('#', 1)[0].strip() for line in (tmp / 'deb/debian/patches/series').read_text().splitlines()]
        series = [s for s in series if s]
        applied, touched_by = [], {}
        for name in series:
            patch = tmp / 'deb/debian/patches' / name
            proc = subprocess.run(['patch', '-p1', '-s', '--no-backup-if-mismatch', '-i', str(patch)], cwd=patched, capture_output=True, text=True)
            applied.append({'patch': name, 'exit': proc.returncode})
            for line in patch.read_text(errors='replace').splitlines():
                if line.startswith('+++ '):
                    target = line[4:].split('\t')[0].strip()
                    target = target.split('/', 1)[1] if '/' in target else target
                    touched_by.setdefault(target, []).append(name)
        changed, added = [], []
        for path in sorted(p for p in patched.rglob('*') if p.is_file()):
            rel = path.relative_to(patched).as_posix()
            base = upstream / rel
            if not base.exists():
                added.append(rel)
            elif base.read_bytes() != path.read_bytes():
                changed.append(rel)
        watched = {w: {'changed_by_ubuntu': w in changed, 'patches': touched_by.get(w, []),
                       'upstream_sha256': sha256(upstream / w) if (upstream / w).exists() else None,
                       'ubuntu_sha256': sha256(patched / w) if (patched / w).exists() else None} for w in WATCHED}
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / 'patches').mkdir(exist_ok=True)
        kept = sorted({p for f in KEEP_PATCHES_FOR for p in touched_by.get(f, [])})
        for name in kept:
            shutil.copy2(tmp / 'deb/debian/patches' / name, out_dir / 'patches' / name)
        shutil.copy2(tmp / 'deb/debian/copyright', out_dir / 'copyright')
        for rel in KEEP_PATCHES_FOR:
            target = out_dir / 'patched' / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(patched / rel, target)
        record = {
            'schema': 'python-lab-ubuntu-patch-impact-v1', 'evidence': 'Source-code inspection (ASSISTANT_RUN patch application)',
            'source_package': f'python3.12 {version}', 'dsc': dsc.name, 'dsc_sha256': sha256(dsc),
            'orig_tarball': {'name': orig.name, 'sha256': sha256(orig), 'bytes': orig.stat().st_size,
                             'equals_python_org_Python-3.12.3.tar.xz': sha256(orig) == python_org},
            'debian_tarball': {'name': debian.name, 'sha256': sha256(debian)},
            'series_entries': len(series), 'patches_failed': [a for a in applied if a['exit'] != 0],
            'files_changed': len(changed), 'files_added': added,
            'changed_files': {f: touched_by.get(f, []) for f in changed},
            'watched_files': watched, 'patches_retained': kept,
            'patched_files_retained': ['patched/' + rel for rel in KEEP_PATCHES_FOR],
            'interpretation': 'A file listed under changed_files differs between upstream v3.12.3 and the source the Ubuntu binaries were built from. A watched file with changed_by_ubuntu false is byte-identical to the upstream file in sources/cpython-3.12.3, so upstream line numbers apply to the Ubuntu build.',
            'limits': ['Built binaries can also differ through configure options and compiler flags (debian/rules), which this record does not compare.',
                       'Only the patch series in debian/patches is applied; no build-time code generation is run.'],
        }
        (out_dir / 'patch-impact.json').write_text(json.dumps(record, indent=1) + '\n')
    print(out_dir / 'patch-impact.json')


if __name__ == '__main__':
    main()
