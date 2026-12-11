"""Add Ubuntu line numbers to source-walk steps whose file Ubuntu's python3.12 patches.

The walks cite upstream v3.12.3. For each step whose `path` is one of the retained patched files,
this finds the step's cited line text in the patched copy (the occurrence nearest the upstream line)
and records whether the step's excerpt is still present verbatim and, for a def or class line,
whether the whole definition is unchanged. The result goes into an
`ubuntu` field on the step; the UI shows it beside the upstream line.

    python3 tools/ubuntu_walk_lines.py          # rewrite content/*_walks.json
    python3 tools/ubuntu_walk_lines.py --check  # exit 1 if any field is missing or stale
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
UBUNTU = 'sources/ubuntu-python3.12-3.12.3-1ubuntu0.18'
PACKAGE = 'python3.12 3.12.3-1ubuntu0.18'
WALK_FILES = ['content/import_walks.json', 'content/execution_walks.json', 'content/packaging_walks.json']


def ubuntu_field(step: dict) -> dict | None:
    path = step.get('path') or ''
    patched = ROOT / UBUNTU / 'patched' / path
    upstream = ROOT / 'sources/cpython-3.12.3' / path
    if not path.startswith('Lib/') or not patched.is_file() or not upstream.is_file():
        return None
    up_lines = upstream.read_text().splitlines()
    target = up_lines[step['line'] - 1]
    pat_lines = patched.read_text().splitlines()
    candidates = [i + 1 for i, text in enumerate(pat_lines) if text == target]
    if not candidates:
        return dict(package=PACKAGE, file=f'{UBUNTU}/patched/{path}', line=None, excerpt_unchanged=False,
                    note='The cited line is not present in the Ubuntu file.')
    line = min(candidates, key=lambda n: abs(n - step['line']))
    excerpt = (step.get('excerpt') or '').strip('\n')
    unchanged = bool(excerpt) and excerpt in patched.read_text()
    field = dict(package=PACKAGE, file=f'{UBUNTU}/patched/{path}', line=line, offset=line - step['line'],
                 excerpt_unchanged=unchanged)
    if target.lstrip().startswith(('def ', 'class ')):
        field['definition_unchanged'] = _block(up_lines, step['line']) == _block(pat_lines, line)
    return field


def _block(lines: list[str], start: int) -> list[str]:
    """The def/class that starts at `start` (1-based), up to the next line at the same or lower indent."""
    head = lines[start - 1]
    indent = len(head) - len(head.lstrip())
    out = [head]
    for text in lines[start:]:
        if text.strip() and len(text) - len(text.lstrip()) <= indent and not text.lstrip().startswith((')', '"""')):
            break
        out.append(text)
    while out and not out[-1].strip():
        out.pop()
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    stale = []
    for rel in WALK_FILES:
        path = ROOT / rel
        data = json.loads(path.read_text())
        walks = data if isinstance(data, list) else data.get('walks', [])
        changed = False
        for walk in walks:
            for i, step in enumerate(walk['steps']):
                want = ubuntu_field(step)
                if step.get('ubuntu') != want:
                    stale.append(f"{walk['id']} step {i + 1}")
                    changed = True
                    if want is None:
                        step.pop('ubuntu', None)
                    else:
                        step['ubuntu'] = want
        if changed and not args.check:
            path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + '\n')
    if args.check:
        print('\n'.join(stale) or 'ubuntu line fields current')
        return 1 if stale else 0
    print(f'updated {len(stale)} steps')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
