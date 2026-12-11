"""Compare the lab's wheels in artifacts/ with the files PyPI publishes for the same version.

Some wheels in artifacts/ were rebuilt by experiments/lifecycle.py from an installed distribution
(fixture()), not downloaded. This script downloads the upstream wheel named by PyPI's JSON API
into a temporary directory, checks its sha256 against the digest PyPI lists, and compares every
member byte for byte with the lab's copy. Nothing is installed or imported from the download.

Needs network access to pypi.org and files.pythonhosted.org.

    python3 experiments/wheel_provenance.py [--output evidence/wheel-provenance.json]
"""
from __future__ import annotations

import argparse
import datetime as _dt
import hashlib
import json
from pathlib import Path
import tempfile
import urllib.request
import zipfile

ROOT = Path(__file__).resolve().parents[1]
WHEELS = [('setuptools', '84.2.1'), ('packaging', '26.4'), ('pip', '26.2.2')]


def fetch(url: str) -> bytes:
    request = urllib.request.Request(url, headers={'User-Agent': 'python-engineering-lab-provenance'})
    with urllib.request.urlopen(request, timeout=60) as response:
        return response.read()


def compare(name: str, version: str, tmp: Path) -> dict:
    filename = f'{name}-{version}-py3-none-any.whl'
    lab = ROOT / 'artifacts' / filename
    api = f'https://pypi.org/pypi/{name}/{version}/json'
    entry = next(u for u in json.loads(fetch(api))['urls'] if u['filename'] == filename)
    body = fetch(entry['url'])
    digest = hashlib.sha256(body).hexdigest()
    (tmp / filename).write_bytes(body)
    with zipfile.ZipFile(tmp / filename) as up, zipfile.ZipFile(lab) as mine:
        upstream, local = set(up.namelist()), set(mine.namelist())
        differ = sorted(n for n in upstream & local if up.read(n) != mine.read(n))
        py_same = sum(1 for n in upstream & local if n.endswith('.py') and n not in differ)
    return {
        'id': name, 'version': version, 'lab_file': f'artifacts/{filename}',
        'lab_sha256': hashlib.sha256(lab.read_bytes()).hexdigest(),
        'pypi_json': api, 'upstream_url': entry['url'],
        'pypi_listed_sha256': entry['digests']['sha256'], 'downloaded_sha256': digest,
        'download_matches_pypi': digest == entry['digests']['sha256'],
        'identical_archive': digest == hashlib.sha256(lab.read_bytes()).hexdigest(),
        'members_upstream': len(upstream), 'members_lab': len(local),
        'only_upstream': sorted(upstream - local), 'only_lab': sorted(local - upstream),
        'differing_members': differ, 'identical_py_members': py_same,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', default='evidence/wheel-provenance.json')
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix='lab-provenance-') as tmp:
        records = [compare(n, v, Path(tmp)) for n, v in WHEELS]
    result = {
        'schema': 1, 'captured_utc': _dt.datetime.now(_dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),
        'evidence': 'Measured execution, ASSISTANT_RUN: download from PyPI and byte comparison',
        'limits': ['Compares archive members only; says nothing about how the lab copy was produced beyond what the differences show.',
                   'Upstream files were downloaded to a temporary directory and deleted; only digests are kept.'],
        'records': records,
    }
    out = ROOT / args.output
    out.write_text(json.dumps(result, indent=2) + '\n')
    for r in records:
        print(r['id'], r['version'], 'pypi-hash-ok' if r['download_matches_pypi'] else 'PYPI HASH MISMATCH',
              'identical' if r['identical_archive'] else f"differs: {len(r['differing_members'])} members, "
              f"{len(r['only_upstream'])} only upstream, {len(r['only_lab'])} only lab")


if __name__ == '__main__':
    main()
