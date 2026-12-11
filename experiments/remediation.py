"""Capture new review regressions without replacing any inherited evidence.

Run in a dedicated app environment:
  python experiments/remediation.py --output evidence/remediation/experiments.json
The output must be new. Child command argv/environment/output live in each build result.
"""
import argparse
from datetime import datetime, timezone
import dis
import importlib
import io
import json
import os
from pathlib import Path
import py_compile
import site
import sys
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from workbench.runner import build_case


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():parser.error('Choose a new output; captured evidence is not overwritten')
    records = []
    text = (ROOT / 'specimen/pyproject.toml').read_text()
    renamed = text.replace('name = "trace-probe-lab"', 'name = "renamed-audit-probe"')
    renamed = renamed.replace('[project.scripts]\ntrace-probe = "trace_probe.cli:main"\n', '')
    for ident, case, config in [('renamed-no-script', 'metadata-static', renamed),
                                ('native-loader-failure', 'native-extension', None)]:
        result = build_case(case, config)
        if case == 'native-extension':
            assert result['phase_exit_codes']['build wheel'] == 0
            assert result['phase_exit_codes']['import/application probe'] == 0
            assert result['observations'][-1]['missing_symbol_reported']
            assert result['observations'][-1]['actual_exit'] == 1
        else:assert all(c['exit_code'] == 0 for c in result['commands'])
        records.append({'id': ident, 'kind': 'In-process build_case invocation; actual child commands in result',
                        'case': case, 'passed': True, 'result': result})
    with tempfile.TemporaryDirectory(prefix='lab-external-sentinel-') as temporary:
        outside = Path(temporary) / 'outside'
        old = os.environ.get('PIP_TARGET')
        os.environ['PIP_TARGET'] = str(outside)
        try:result = build_case('metadata-static')
        finally:
            if old is None:os.environ.pop('PIP_TARGET', None)
            else:os.environ['PIP_TARGET'] = old
        assert not outside.exists()
        assert all(c['exit_code'] == 0 for c in result['commands'])
        records.append({'id': 'pip-target-contained', 'passed': True, 'outside_directory_created': False,
                        'kind': 'In-process build_case invocation; inherited PIP_TARGET ignored', 'result': result})

    def increment(x):return x + 1
    def assembly():
        stream = io.StringIO();dis.dis(increment, file=stream, adaptive=True, show_caches=True)
        return stream.getvalue()
    before = assembly()
    for _ in range(20000):increment(7)
    warmed = assembly()
    try:increment('7')
    except TypeError as error:failure = {'type': type(error).__name__, 'message': str(error)}
    else:raise AssertionError('String plus integer unexpectedly succeeded')
    records.append({'id': 'dispatch-after-type-error', 'passed': True,
                    'kind': 'In-process fixed-code observation; no native debugger tracing',
                    'before': before, 'after_warmup': warmed, 'error': failure, 'after_failure': assembly()})
    with tempfile.TemporaryDirectory(prefix='lab-zip-pth-') as temporary:
        root = Path(temporary);src = root / 'audit_leaf.py';src.write_text('VALUE="bytecode"\n')
        py_compile.compile(str(src), cfile=str(root/'audit_leaf.pyc'), invalidation_mode=py_compile.PycInvalidationMode.UNCHECKED_HASH)
        archive = root / 'lib.zip'
        with zipfile.ZipFile(archive, 'w') as z:
            z.write(root/'audit_leaf.pyc', 'audit_leaf.pyc');z.writestr('audit_leaf.py', 'VALUE="source"\n')
            z.writestr('audit_ns/child.py', 'VALUE=1\n')
        sys.path.insert(0, str(archive))
        try:
            module = importlib.import_module('audit_leaf');assert module.VALUE == 'bytecode'
            try:importlib.import_module('audit_ns.child')
            except ModuleNotFoundError:missing = True
            else:missing = False
            assert missing
            records.append({'id': 'zip-precedence-and-directory-entry', 'passed': True,
                            'origin': module.__file__, 'value': module.VALUE, 'namespace_without_entry_missing': missing})
        finally:sys.path.pop(0);sys.modules.pop('audit_leaf', None)
        folder = root / 'site';folder.mkdir();(root/'src').mkdir();(folder/'paths.pth').write_text('.\n../src\n../src/./\n')
        previous = list(sys.path)
        try:
            site.addsitedir(str(folder));added = [p for p in sys.path if p not in previous]
            assert added == [str(folder), str(root/'src')]
            records.append({'id': 'pth-relative-normalization', 'passed': True, 'paths_added': added})
        finally:sys.path[:] = previous
    output = {'schema': 1, 'captured_utc': datetime.now(timezone.utc).isoformat(),
              'invocation': [sys.executable, *sys.argv], 'version': sys.version,
              'evidence': 'ASSISTANT_RUN; new review regression captures',
              'limits': ['Current runtime, not an exact Ubuntu 3.12.3 rerun.',
                         'Build records contain actual subprocess commands; other records identify in-process observations.',
                         'No browser execution or native instruction timing is implied.'], 'records': records}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(output, indent=2) + '\n')
    print(json.dumps({'output': str(args.output), 'passed': [r['id'] for r in records]}))


if __name__ == '__main__':
    main()
