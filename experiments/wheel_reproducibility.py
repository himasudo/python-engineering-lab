"""Why two builds of the same source give wheels with different SHA-256 values.

The lab already holds three builds of the unchanged specimen with the same size and three
different hashes (evidence/lifecycle-python312 and evidence/hook-exchange.json). This script
builds the specimen repeatedly with Ubuntu python3.12 + pip 24.0 (default build isolation,
setuptools from artifacts/, offline) and compares every member of every wheel: name, bytes
(CRC-32 and size) and the zip header's date_time.

Builds:
  plain-1, plain-2   same source copy, no SOURCE_DATE_EPOCH, at least 2 s apart
                     (zip timestamps have 2 s resolution)
  touched            a second copy whose __init__.py has the same bytes but a new mtime
  epoch-1, epoch-2   SOURCE_DATE_EPOCH=315532800 (1980-01-01T00:00:00Z), 2 s apart
  epoch-touched      the touched copy with SOURCE_DATE_EPOCH set
  epoch-edited       SOURCE_DATE_EPOCH set, message.txt bytes changed (control: content must show)

Then the retained lifecycle wheel is compared member by member with plain-1.

    python3 experiments/wheel_reproducibility.py [--python /usr/bin/python3.12] [--output evidence/wheel-reproducibility.json]
"""
from __future__ import annotations

import argparse
import datetime as _dt
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import time
import zipfile

ROOT = Path(__file__).resolve().parents[1]
ARTIFACTS = ROOT / 'artifacts'
RETAINED = ROOT / 'evidence/lifecycle-python312/trace_probe_lab-0.1.0-py3-none-any.whl'
EPOCH = '315532800'


def redact(text: str, tmp: Path) -> str:
    return text.replace(str(tmp), '<tmp>').replace(str(ROOT), '<lab>')


def members(path: Path) -> list[dict]:
    with zipfile.ZipFile(path) as z:
        return [{'name': i.filename, 'date_time': list(i.date_time), 'crc': f'{i.CRC:08x}', 'size': i.file_size} for i in z.infolist()]


def compare(a: list[dict], b: list[dict]) -> dict:
    by_a, by_b = {m['name']: m for m in a}, {m['name']: m for m in b}
    names = sorted(set(by_a) | set(by_b))
    return {
        'only_in_first': [n for n in names if n not in by_b],
        'only_in_second': [n for n in names if n not in by_a],
        'content_differs': [n for n in names if n in by_a and n in by_b and (by_a[n]['crc'], by_a[n]['size']) != (by_b[n]['crc'], by_b[n]['size'])],
        'date_time_differs': [n for n in names if n in by_a and n in by_b and by_a[n]['date_time'] != by_b[n]['date_time']],
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument('--python', default='/usr/bin/python3.12')
    parser.add_argument('--output', default=str(ROOT / 'evidence/wheel-reproducibility.json'))
    args = parser.parse_args()
    tmp = Path(tempfile.mkdtemp(prefix='wheel-repro-'))
    records, limits = [], []
    try:
        env = {k: v for k, v in os.environ.items() if k not in ('SOURCE_DATE_EPOCH', 'PYTHONPATH', 'PIP_CONFIG_FILE')}
        env.update({'HOME': str(tmp / 'home'), 'PIP_NO_CACHE_DIR': '1', 'PIP_DISABLE_PIP_VERSION_CHECK': '1', 'TZ': 'UTC'})
        (tmp / 'home').mkdir()
        subprocess.run([args.python, '-m', 'venv', str(tmp / 'venv')], check=True, env=env)
        python = tmp / 'venv/bin/python'
        pip_version = subprocess.run([str(python), '-m', 'pip', '--version'], capture_output=True, text=True, env=env).stdout.split()[1]
        shutil.copytree(ROOT / 'specimen', tmp / 'src-a', copy_function=shutil.copy2)
        shutil.copytree(ROOT / 'specimen', tmp / 'src-b', copy_function=shutil.copy2)
        shutil.copytree(ROOT / 'specimen', tmp / 'src-edit', copy_function=shutil.copy2)
        message = tmp / 'src-edit/src/trace_probe/message.txt'
        message.write_bytes(message.read_bytes() + b'edited\n')

        def build(ident: str, source: str, epoch: bool, note: str) -> dict:
            out = tmp / 'out' / ident
            run_env = dict(env, **({'SOURCE_DATE_EPOCH': EPOCH} if epoch else {}))
            command = [str(python), '-m', 'pip', 'wheel', '--no-deps', '--no-index', '--find-links', str(ARTIFACTS), '-w', str(out), './' + source]
            started = _dt.datetime.now(_dt.timezone.utc)
            proc = subprocess.run(command, cwd=tmp, env=run_env, capture_output=True, text=True)
            wheel = next(out.glob('*.whl'), None)
            record = {'id': ident, 'note': note, 'command': [redact(x, tmp) for x in command], 'cwd': '<tmp>',
                      'environment_overrides': {'SOURCE_DATE_EPOCH': EPOCH} if epoch else {}, 'started_utc': started.isoformat(timespec='seconds'),
                      'exit_code': proc.returncode, 'stdout_tail': redact(proc.stdout[-1500:], tmp), 'stderr_tail': redact(proc.stderr[-1500:], tmp)}
            if wheel:
                data = wheel.read_bytes()
                with zipfile.ZipFile(wheel) as z:
                    generator = next((line for line in z.read('trace_probe_lab-0.1.0.dist-info/WHEEL').decode().splitlines() if line.startswith('Generator:')), None)
                record.update({'wheel': wheel.name, 'sha256': hashlib.sha256(data).hexdigest(), 'size': len(data), 'generator': generator, 'members': members(wheel)})
            records.append(record)
            time.sleep(2.2)
            return record

        build('plain-1', 'src-a', False, 'first build, no SOURCE_DATE_EPOCH')
        build('plain-2', 'src-a', False, 'same source copy rebuilt later')
        os.utime(tmp / 'src-b/src/trace_probe/__init__.py')
        build('touched', 'src-b', False, '__init__.py has identical bytes and a new mtime')
        build('epoch-1', 'src-a', True, 'SOURCE_DATE_EPOCH set')
        build('epoch-2', 'src-a', True, 'SOURCE_DATE_EPOCH set, rebuilt later')
        build('epoch-touched', 'src-b', True, 'touched copy, SOURCE_DATE_EPOCH set')
        build('epoch-edited', 'src-edit', True, 'message.txt bytes changed, SOURCE_DATE_EPOCH set')
        by = {r['id']: r for r in records}
        pairs = [('plain-1', 'plain-2'), ('plain-1', 'touched'), ('epoch-1', 'epoch-2'), ('epoch-1', 'epoch-touched'), ('epoch-1', 'epoch-edited'), ('plain-1', 'epoch-1')]
        comparisons = [{'first': a, 'second': b, 'same_sha256': by[a]['sha256'] == by[b]['sha256'], **compare(by[a]['members'], by[b]['members'])} for a, b in pairs]
        retained = {'file': str(RETAINED.relative_to(ROOT)), 'sha256': hashlib.sha256(RETAINED.read_bytes()).hexdigest(), 'size': RETAINED.stat().st_size, 'members': members(RETAINED)}
        comparisons.append({'first': 'retained-lifecycle-wheel', 'second': 'plain-1', 'same_sha256': retained['sha256'] == by['plain-1']['sha256'], **compare(retained['members'], by['plain-1']['members'])})
        epoch_times = sorted({tuple(m['date_time']) for r in records if r['environment_overrides'] for m in r['members']})
        limits.append('Only setuptools (the version named in each record\'s generator line) via pip 24.0 on Ubuntu python3.12 was measured. Other backends and archive formats (sdists) can embed other varying data.')
        limits.append('The source copies keep the checkout\'s file mtimes (copy2), so source-member timestamps in plain builds reflect when this checkout was written, not when the build ran.')
        result = {'experiment': 'wheel-reproducibility', 'evidence': 'Measured execution, ASSISTANT_RUN', 'captured_utc': _dt.datetime.now(_dt.timezone.utc).isoformat(timespec='seconds'),
                  'python': args.python, 'pip_version': pip_version, 'source_date_epoch': EPOCH, 'records': records, 'comparisons': comparisons,
                  'retained': retained, 'epoch_member_date_times': [list(t) for t in epoch_times], 'limits': limits}
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    text = json.dumps(result, indent=2)
    assert '/home/' not in text and '/root/' not in text
    Path(args.output).write_text(text + '\n')
    print(json.dumps([{k: c[k] for k in ('first', 'second', 'same_sha256', 'content_differs', 'date_time_differs')} for c in comparisons], indent=1))
    return 0 if all(r['exit_code'] == 0 for r in records) else 1


if __name__ == '__main__':
    raise SystemExit(main())
