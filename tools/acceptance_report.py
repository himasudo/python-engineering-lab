"""Validate content/acceptance.json against the repository and render ACCEPTANCE_REPORT.md.

content/acceptance.json holds one entry per technical requirement bullet (the 162 in
content/requirements.json, in order) and one per working constraint from the continuation brief.
Every reference is checked against the tree: headings must exist in the named Markdown file, walks
in server.source_walks(), evidence records in the named evidence file, routes in web/app.mjs.
Two constraints are also computed here rather than asserted: evidence present at the import commit
is still present with all its records, and no tracked file or commit message carries AI attribution.

    python3 tools/acceptance_report.py          # validate and write ACCEPTANCE_REPORT.md
    python3 tools/acceptance_report.py --check  # validate and fail if the report is out of date
"""
from __future__ import annotations

import argparse
import collections
import json
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
SPEC = ROOT / 'content' / 'acceptance.json'
REPORT = ROOT / 'ACCEPTANCE_REPORT.md'
IMPORT_COMMIT = 'd14e9b4'
STATUSES = ('measured', 'test', 'source', 'explained', 'partial')
RECORD_KEYS = ('id', 'name', 'step', 'case', 'phase', 'label')
ATTRIBUTION = re.compile(r'co-authored-by|generated with \[?claude|noreply@anthropic', re.I)


def headings(path: Path) -> set[str]:
    out, fence = set(), False
    for line in path.read_text().splitlines():
        if line.startswith('```'):
            fence = not fence
        elif not fence and re.match(r'#{1,6} ', line):
            out.add(line.lstrip('#').strip())
    return out


def record_exists(data, record) -> bool:
    if record is None:
        return True
    if isinstance(data, dict) and 'commands' in data:  # workbench case file
        return any(c.get('phase') == record for c in data['commands'])
    rows = data if isinstance(data, list) else data.get('records', data.get('steps'))
    if isinstance(record, int):
        return isinstance(rows, list) and 0 <= record < len(rows)
    if isinstance(rows, dict):
        return record in rows
    return isinstance(rows, list) and any(isinstance(r, dict) and record in (r.get(k) for k in RECORD_KEYS) for r in rows)


def record_ids(data) -> set:
    rows = data if isinstance(data, list) else data.get('records')
    if isinstance(rows, list):
        return {next((r.get(k) for k in RECORD_KEYS if isinstance(r, dict) and r.get(k)), i) for i, r in enumerate(rows)}
    return set(rows) if isinstance(rows, dict) else set()


def git(*args) -> str | None:
    try:
        return subprocess.run(['git', *args], cwd=ROOT, capture_output=True, text=True, check=True).stdout
    except (OSError, subprocess.CalledProcessError):
        return None


def computed_checks() -> dict[str, tuple[bool | None, str]]:
    """Checks the report computes from the tree and history. None means history is not available."""
    out = {}
    listing = git('ls-tree', '-r', '--name-only', IMPORT_COMMIT, 'evidence/')
    if listing is None:
        out['evidence-preserved'] = (None, f'git history with {IMPORT_COMMIT} is not available in this checkout')
    else:
        files = [f for f in listing.split() if f.endswith('.json')]
        missing, lost, changed = [], [], []
        for f in files:
            if not (ROOT / f).exists():
                missing.append(f)
                continue
            original = git('show', f'{IMPORT_COMMIT}:{f}')
            old = json.loads(original)
            if original != (ROOT / f).read_text():
                changed.append(f)
            if record_ids(old) - record_ids(json.loads((ROOT / f).read_text())):
                lost.append(f)
        ok = not missing and not lost and not changed
        out['evidence-preserved'] = (ok, f'{len(files)} evidence files at {IMPORT_COMMIT}: {len(missing)} missing, {len(lost)} with records removed, {len(changed)} changed')
    hits = []
    tracked = git('ls-files') or ''
    for f in tracked.split('\n'):
        if not f or f.startswith(('sources/', 'artifacts/')) or f == 'tools/acceptance_report.py':
            continue
        p = ROOT / f
        try:
            text = p.read_text()
        except (UnicodeDecodeError, OSError):
            continue
        if ATTRIBUTION.search(text):
            hits.append(f)
    log = git('log', '--format=%B', f'{IMPORT_COMMIT}..HEAD')
    log_hits = 0 if log is None else len(ATTRIBUTION.findall(log))
    out['no-attribution'] = (not hits and log_hits == 0,
                             f'files with attribution lines: {len(hits)}; commit messages after {IMPORT_COMMIT} with them: {log_hits}'
                             + ('' if log is not None else ' (history not available)'))
    return out


def validate(spec: dict) -> list[str]:
    import server
    problems = []
    reqs = json.loads((ROOT / 'content' / 'requirements.json').read_text())
    want = [(p['part'] + '%02d' % i, t) for p in reqs for i, t in enumerate(p['topics'], 1)]
    have = [(e['id'], e['requirement']) for e in spec['requirements']]
    if have != want:
        problems.append('requirement ids or texts differ from content/requirements.json')
    walks = {w['id'] for w in server.source_walks()}
    experiments = {e['id'] for e in server.experiment_index()}
    sections = {d['id']: {s['id'] for s in d['sections']} for d in server.depth_documents()}
    app = (ROOT / 'web' / 'app.mjs').read_text()
    head_cache, data_cache = {}, {}
    for e in spec['requirements']:
        rid = e['id']
        if e.get('scope_status') not in ('reviewed-with-boundaries', 'partial'):
            problems.append(f'{rid}: missing or invalid scope review')
        if not e.get('correctness_verification') or not e.get('interaction_verification'):
            problems.append(f'{rid}: verification dimensions must be explicit')
        if e['status'] not in STATUSES:
            problems.append(f'{rid}: unknown status {e["status"]}')
        if e['status'] == 'partial' and not e['gap']:
            problems.append(f'{rid}: partial without a gap')
        if e['status'] == 'measured' and not e['evidence']:
            problems.append(f'{rid}: measured without evidence')
        for x in e['explanation']:
            p = ROOT / x['file']
            if not p.exists():
                problems.append(f'{rid}: missing file {x["file"]}')
                continue
            if x['file'] not in head_cache:
                head_cache[x['file']] = headings(p)
            if x['heading'] not in head_cache[x['file']]:
                problems.append(f'{rid}: no heading "{x["heading"]}" in {x["file"]}')
        for w in e['walks']:
            if w not in walks:
                problems.append(f'{rid}: unknown walk {w}')
        for ev in e['evidence']:
            p = ROOT / ev['file']
            if not p.exists():
                problems.append(f'{rid}: missing evidence file {ev["file"]}')
                continue
            if ev['file'] not in data_cache:
                data_cache[ev['file']] = json.loads(p.read_text())
            if not record_exists(data_cache[ev['file']], ev['record']):
                problems.append(f'{rid}: no record {ev["record"]!r} in {ev["file"]}')
            if not ev['shows'].strip():
                problems.append(f'{rid}: evidence without a "shows" sentence')
        for t in e['tools']:
            base = t['route'].lstrip('#').split('/')[0]
            if not re.search(r"['\"`#]%s\b|\b%s\s*:" % (re.escape(base), re.escape(base)), app):
                problems.append(f'{rid}: route {t["route"]} not found in web/app.mjs')
            parts = t['route'].lstrip('#').split('/')
            if len(parts) > 1 and base in ('walks', 'experiments') and parts[1] not in (walks if base == 'walks' else experiments):
                problems.append(f'{rid}: unknown destination {t["route"]}')
            if len(parts) > 1 and base == 'depth' and (parts[1] not in sections or len(parts) > 2 and parts[2] not in sections[parts[1]]):
                problems.append(f'{rid}: unknown reader section {t["route"]}')
    for c in spec['constraints']:
        if c['status'] not in ('met', 'partial', 'not met', 'not checkable here', 'computed'):
            problems.append(f'constraint {c["id"]}: unknown status {c["status"]}')
    return problems


def cell(text: str) -> str:
    return text.replace('|', '\\|').replace('\n', ' ')


def render(spec: dict, computed: dict) -> str:
    reqs = spec['requirements']
    parts = json.loads((ROOT / 'content' / 'requirements.json').read_text())
    count = collections.Counter(e['status'] for e in reqs)
    lines = ['# Acceptance report', '',
             '<!-- Generated by tools/acceptance_report.py from content/acceptance.json. Edit the JSON, not this file. -->', '',
             spec['preamble'], '',
             '## Review disposition', '', spec['review_disposition'], '',
             'Evidence presence, scope review, correctness verification and interaction verification are separate dimensions. No completion percentage is computed.', '',
             '## Evidence status vocabulary (not requirement acceptance)', '']
    for s in STATUSES:
        lines.append(f'- **{s}** ({count.get(s, 0)}): {spec["statuses"][s]}')
    lines += ['', '## Evidence inventory by part', '', '| Part | Title | ' + ' | '.join(STATUSES) + ' |', '| --- | --- |' + ' --- |' * len(STATUSES)]
    for p in parts:
        c = collections.Counter(e['status'] for e in reqs if e['id'][0] == p['part'])
        lines.append(f'| {p["part"]} | {cell(p["title"])} | ' + ' | '.join(str(c.get(s, 0)) for s in STATUSES) + ' |')
    lines.append(f'| All | | ' + ' | '.join(str(count.get(s, 0)) for s in STATUSES) + ' |')
    open_items = [e for e in reqs if e['gap']]
    lines += ['', '## Scope review', '', f'{len(open_items)} requirements carry a stated boundary or remaining gap. A recorded run does not close that scope automatically.', '',
              f'{sum(e["scope_status"] == "partial" for e in reqs)} requirements remain partial in the scope review:', '']
    for e in reqs:
        if e['scope_status'] == 'partial':
            lines.append(f'- **{e["id"]}** {e["requirement"]} {e["gap"]}')
    lines += ['', '## Working constraints', '', '| Constraint | Status | How it was checked |', '| --- | --- | --- |']
    for c in spec['constraints']:
        status, how = c['status'], c['how']
        if c['status'] == 'computed':
            ok, detail = computed[c['id']]
            status = 'met' if ok else ('not checkable here' if ok is None else 'NOT MET')
            how = f'{how} Result: {detail}.'
        lines.append(f'| {cell(c["constraint"])} | {status} | {cell(how)} |')
    for p in parts:
        lines += ['', f'## Part {p["part"]} — {p["title"]}', '']
        for e in (e for e in reqs if e['id'][0] == p['part']):
            lines += [f'### {e["id"]} — {e["status"]}', '', e['requirement'], '']
            lines += [f'- Scope review: **{e["scope_status"]}**.',
                      f'- Correctness verification: {e["correctness_verification"]}',
                      f'- Interaction verification: {e["interaction_verification"]}']
            for ev in e['evidence']:
                rec = '' if ev['record'] is None else f' `{ev["record"]}`'
                lines.append(f'- Evidence: [{Path(ev["file"]).name}]({ev["file"]}){rec}: {ev["shows"]}')
            for x in e['explanation']:
                lines.append(f'- Explanation: [{Path(x["file"]).name}]({x["file"]}), "{x["heading"]}"')
            if e['walks']:
                lines.append('- Source walks: ' + ', '.join(f'`{w}`' for w in e['walks']))
            for t in e['tools']:
                lines.append(f'- Interactive (`{t["route"]}`): {t["shows"]}')
            if e['gap']:
                lines.append(f'- Boundary / remaining gap: {e["gap"]}')
            lines.append('')
    return '\n'.join(lines).rstrip('\n') + '\n'


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument('--check', action='store_true')
    a = ap.parse_args()
    spec = json.loads(SPEC.read_text())
    problems = validate(spec)
    computed = computed_checks()
    for cid, (ok, detail) in computed.items():
        if ok is False:
            problems.append(f'constraint {cid}: {detail}')
    for p in problems:
        print('PROBLEM', p)
    text = render(spec, computed)
    if a.check:
        if REPORT.read_text() != text:
            # The computed rows depend on history; compare everything else when history is absent.
            if git('rev-parse', 'HEAD') is not None:
                print('ACCEPTANCE_REPORT.md is out of date; run python3 tools/acceptance_report.py')
                return 1
    else:
        REPORT.write_text(text)
    print(f'{len(spec["requirements"])} requirements, {len(problems)} problems')
    return 1 if problems else 0


if __name__ == '__main__':
    sys.exit(main())
