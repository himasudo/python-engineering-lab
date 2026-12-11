"""What pip sends to the build backend and gets back, captured inside pip.

pip never imports the backend. For each hook it writes input.json into a temporary directory,
starts `<python> <pyproject_hooks>/_in_process/_in_process.py <hook> <dir>` with
PEP517_BUILD_BACKEND in the environment, and reads output.json afterwards. This script runs pip in
a driver process that wraps, without changing them:

- pyproject_hooks' BuildBackendHookCaller._call_hook, write_json and read_json (hook name,
  kwargs, the exact input.json and output.json, the files left in the exchange directory);
- the subprocess runner pip hands to pyproject_hooks (argv, cwd, extra_environ, and PATH,
  PYTHONPATH and PYTHONNOUSERSITE as they are when the hook starts);
- pip's call_subprocess (the nested pip that installs build requirements).

At each hook call a separate probe process is started with the same interpreter, cwd and
environment, and reports sys.path, sys.prefix and where `setuptools` would be imported from. The
probe is a second process given identical inputs; it is not the hook process itself.

Cases (all offline from artifacts/, temporary HOME, pip cache off, nothing installed into the
system interpreter):

  pip24-wheel          Ubuntu python3.12 + Ubuntu pip 24.0: pip wheel (default isolation)
  pip26-wheel          python3.12 + pip 26.2.2 from artifacts/: pip wheel (default isolation)
  pip26-wheel-venviso  same with --use-feature venv-isolation
  pip24-editable       venv (pip 24.0 from ensurepip): pip install -e (default isolation)
  pip24-editable-noiso venv with setuptools 84.2.1: pip install -e --no-build-isolation
  pip24-wheel-no-build-system  pip wheel on a copy whose pyproject.toml has no [build-system] table
  pip24-install        separate fresh venv (pip 24.0 from ensurepip): regular pip install . with its
                       runtime dependency (default isolation)

--only id[,id] reruns just those cases and keeps every other record of --output unchanged; rerun
records carry record_captured_utc and a limit note names them.

    python3 experiments/hook_exchange.py [--python /usr/bin/python3.12] [--output evidence/hook-exchange.json] [--only pip24-install]
"""
from __future__ import annotations

import argparse
import datetime as _dt
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
ARTIFACTS = ROOT / 'artifacts'
PIP26 = ARTIFACTS / 'pip-26.2.2-py3-none-any.whl'

DRIVER = r'''
import json, os, subprocess, sys
pip_path, out_path = sys.argv[1], sys.argv[2]
pip_args = sys.argv[3:]
if pip_path:
    sys.path.insert(0, pip_path)
import pip
from pip._vendor.pyproject_hooks import _impl
import pip._internal.utils.subprocess as pip_subprocess
import pip._internal.build_env as build_env_pkg
log = {'pip_version': pip.__version__, 'pip_file': pip.__file__, 'hooks': [], 'nested': []}
current = []

PROBE = """import json, site, sys, importlib.util, importlib.metadata as md
spec = importlib.util.find_spec('setuptools')
try:
    version = md.version('setuptools')
except Exception as e:
    version = repr(e)
print(json.dumps({'executable': sys.executable, 'prefix': sys.prefix, 'base_prefix': sys.base_prefix,
                  'no_user_site': sys.flags.no_user_site, 'enable_user_site': site.ENABLE_USER_SITE, 'path': sys.path,
                  'setuptools_origin': spec.origin if spec else None, 'setuptools_version': version,
                  'sitecustomize': getattr(sys.modules.get('sitecustomize'), '__file__', None)}))"""

def env_view(extra):
    env = dict(os.environ)
    env.update(extra or {})
    return env

original_write, original_read = _impl.write_json, _impl.read_json
def write_json(obj, path, **kw):
    if current:
        current[-1]['input_json'] = obj
    return original_write(obj, path, **kw)
def read_json(path):
    data = original_read(path)
    if current:
        current[-1]['output_json'] = data
        current[-1]['exchange_dir_files'] = sorted(os.listdir(os.path.dirname(path)))
    return data
_impl.write_json, _impl.read_json = write_json, read_json

original_call_hook = _impl.BuildBackendHookCaller._call_hook
def call_hook(self, hook_name, kwargs):
    entry = {'hook': hook_name, 'build_backend': self.build_backend, 'backend_path': self.backend_path,
             'python_executable': self.python_executable, 'source_dir': self.source_dir}
    current.append(entry)
    runner = self._subprocess_runner
    def observed_runner(cmd, cwd=None, extra_environ=None):
        env = env_view(extra_environ)
        entry['argv'] = list(cmd)
        entry['cwd'] = cwd
        entry['extra_environ'] = dict(extra_environ or {})
        entry['environ'] = {k: env.get(k) for k in ('PATH', 'PYTHONPATH', 'PYTHONNOUSERSITE', 'PEP517_BUILD_BACKEND', 'PEP517_BACKEND_PATH')}
        entry['runner'] = getattr(runner, '__qualname__', repr(runner))
        pythonpath = env.get('PYTHONPATH') or ''
        for d in filter(None, pythonpath.split(os.pathsep)):
            site = os.path.join(d, 'sitecustomize.py')
            if os.path.isfile(site):
                entry['sitecustomize_py'] = open(site).read()
        probe = subprocess.run([cmd[0], '-c', PROBE], cwd=cwd, env=env, capture_output=True, text=True)
        entry['probe'] = json.loads(probe.stdout) if probe.returncode == 0 else {'error': probe.stderr[-2000:]}
        return runner(cmd, cwd=cwd, extra_environ=extra_environ)
    self._subprocess_runner = observed_runner
    try:
        result = original_call_hook(self, hook_name, kwargs)
        entry['returned'] = result
        return result
    except Exception as e:
        entry['raised'] = repr(e)
        raise
    finally:
        self._subprocess_runner = runner
        log['hooks'].append(current.pop())
_impl.BuildBackendHookCaller._call_hook = call_hook

original_call_subprocess = pip_subprocess.call_subprocess
def call_subprocess(cmd, *args, **kwargs):
    log['nested'].append({'argv': [str(c) for c in cmd], 'kind': kwargs.get('kind'),
                          'command_desc': kwargs.get('command_desc'),
                          'extra_environ': kwargs.get('extra_environ')})
    return original_call_subprocess(cmd, *args, **kwargs)
pip_subprocess.call_subprocess = call_subprocess
for name, module in list(sys.modules.items()):
    if name.startswith('pip._internal') and getattr(module, 'call_subprocess', None) is original_call_subprocess:
        module.call_subprocess = call_subprocess

from pip._internal.cli.main import main
try:
    code = main(pip_args)
finally:
    with open(out_path, 'w') as f:
        json.dump(log, f, indent=2)
sys.exit(code)
'''


INHERITED_PATH = os.environ.get('PATH', '')


def lab(text: str) -> str:
    text = text.replace(str(ROOT), '<lab>')
    return text.replace(INHERITED_PATH, '<inherited PATH>') if INHERITED_PATH else text


def scrub(value, tmp: str):
    """Replace the checkout and the temporary root with fixed names, recursively."""
    if isinstance(value, str):
        return lab(value).replace(tmp, '<tmp>')
    if isinstance(value, list):
        return [scrub(v, tmp) for v in value]
    if isinstance(value, dict):
        return {k: scrub(v, tmp) for k, v in value.items()}
    return value


def run(argv, cwd, home):
    env = {k: v for k, v in os.environ.items() if not k.startswith(('PYTHON', 'PIP_'))}
    env.update(HOME=str(home), PIP_NO_CACHE_DIR='1', PIP_DISABLE_PIP_VERSION_CHECK='1')
    return subprocess.run([str(a) for a in argv], cwd=cwd, env=env, capture_output=True, text=True, timeout=600)


def tail(text: str, lines: int = 25) -> str:
    return '\n'.join(text.splitlines()[-lines:])


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument('--python', default='/usr/bin/python3.12')
    parser.add_argument('--output', default='evidence/hook-exchange.json')
    parser.add_argument('--only', default='', help='comma-separated case ids; rerun these and keep every other record of --output unchanged')
    args = parser.parse_args()
    only = [x for x in args.only.split(',') if x]
    records = []
    with tempfile.TemporaryDirectory(prefix='lab-hooks-') as tmp_name:
        tmp = Path(tmp_name)
        home = tmp / 'home'
        home.mkdir()
        project = tmp / 'specimen'
        shutil.copytree(ROOT / 'specimen', project, ignore=shutil.ignore_patterns('build', 'dist', '*.egg-info', '__pycache__'))
        # pyproject.toml without its [build-system] table: pip must choose the backend itself.
        no_table = tmp / 'no-build-system'
        shutil.copytree(project, no_table)
        text = (no_table / 'pyproject.toml').read_text()
        table = '[build-system]\nrequires = ["setuptools>=77"]\nbuild-backend = "setuptools.build_meta"\n\n'
        assert table in text
        (no_table / 'pyproject.toml').write_text(text.replace(table, '', 1))
        broken = tmp / 'broken-backend'
        shutil.copytree(project, broken)
        text = (broken / 'pyproject.toml').read_text()
        (broken / 'pyproject.toml').write_text(text.replace('build-backend = "setuptools.build_meta"', 'build-backend = "setuptools.build_meta_missing"', 1))
        venv = tmp / 'venv'
        made = run([args.python, '-m', 'venv', venv], tmp, home)
        if made.returncode:
            raise SystemExit(made.stderr)
        vpy = venv / 'bin/python'
        # pip install . gets its own fresh venv, so it does not depend on the order of the other cases.
        venv_regular = tmp / 'venv-regular'
        made = run([args.python, '-m', 'venv', venv_regular], tmp, home)
        if made.returncode:
            raise SystemExit(made.stderr)
        find = ['--no-index', '--find-links', str(ARTIFACTS)]
        cases = [
            ('pip24-wheel', args.python, '', ['wheel', *find, '--no-deps', '--wheel-dir', str(tmp / 'w24'), str(project)]),
            ('pip26-wheel', args.python, str(PIP26), ['wheel', *find, '--no-deps', '--wheel-dir', str(tmp / 'w26'), str(project)]),
            ('pip26-wheel-venviso', args.python, str(PIP26), ['wheel', *find, '--no-deps', '--use-feature', 'venv-isolation', '--wheel-dir', str(tmp / 'w26v'), str(project)]),
            ('pip24-editable', vpy, '', ['install', *find, '--editable', str(project)]),
            ('pip24-editable-noiso', vpy, '', ['install', *find, '--no-deps', '--no-build-isolation', '--editable', str(project)]),
            # A regular install of the local project: build through the hooks, resolve the runtime requirement, install.
            ('pip24-install', venv_regular / 'bin/python', '', ['install', *find, str(project)]),
            # No [build-system] table: pip's own fallback requirements and backend.
            ('pip24-wheel-no-build-system', args.python, '', ['wheel', *find, '--no-deps', '--wheel-dir', str(tmp / 'wn24'), str(no_table)]),
            # Counterexamples: the backend named in pyproject.toml cannot be imported.
            ('pip24-wheel-missing-backend', args.python, '', ['wheel', *find, '--no-deps', '--wheel-dir', str(tmp / 'wb24'), str(broken)]),
            ('pip26-wheel-missing-backend', args.python, str(PIP26), ['wheel', *find, '--no-deps', '--wheel-dir', str(tmp / 'wb26'), str(broken)]),
        ]
        for ident, python, pip_path, pip_args in cases:
            if only and ident not in only:
                continue
            # BackendUnavailable is not a pip error class, so the command's catch-all
            # handler returns UNKNOWN_ERROR (2): cli/base_command.py in both versions.
            expected = 2 if ident.endswith('missing-backend') else 0
            if ident == 'pip24-editable-noiso':
                prep = run([vpy, '-m', 'pip', 'install', *find, 'setuptools==84.2.1'], tmp, home)
                if prep.returncode:
                    raise SystemExit(prep.stdout + prep.stderr)
            out = tmp / f'{ident}.json'
            argv = [python, '-I', '-c', DRIVER, pip_path, out, *pip_args]
            p = run(argv, tmp, home)
            captured = json.loads(out.read_text()) if out.exists() else {}
            shown = [str(python), '-I', '-c', '<DRIVER in experiments/hook_exchange.py>', lab(pip_path), '<out>', *pip_args]
            records.append(scrub({
                'id': ident, 'command': shown, 'exit_code': p.returncode, 'expected_exit': expected,
                'passed': p.returncode == expected and bool(captured.get('hooks')),
                'stdout_tail': tail(p.stdout), 'stderr_tail': tail(p.stderr),
                'data': captured, 'evidence': 'Measured execution, ASSISTANT_RUN',
                **({'record_captured_utc': _dt.datetime.now(_dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')} if only else {}),
            }, tmp_name))
            print(ident, p.returncode, [h['hook'] for h in captured.get('hooks', [])], len(captured.get('nested', [])))
    identity = subprocess.run([args.python, '-I', '-c', 'import sys; print(sys.version)'], capture_output=True, text=True).stdout.strip()
    result = {
        'schema': 1, 'captured_utc': _dt.datetime.now(_dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),
        'interpreter': args.python, 'version': identity,
        'limits': ['Wrappers in the driver observe pip; they do not change arguments, environment or results.',
                   'The probe is a separate process started with the same interpreter, cwd and environment as the hook; it is not the hook process.',
                   'The cases share one venv in order: pip24-editable-noiso runs after pip24-editable installed the project editable, so its sys.path includes the specimen src directory from that install\'s .pth file.',
                   'pip 26.2.2 is imported from its wheel file, which changes the script path (a temporary copy of _in_process.py) and the nested pip command (the archive path instead of __pip-runner__.py). An installed pip 26.2.2 was not measured.',
                   'Temporary paths are written as <tmp> and the checkout as <lab>; they no longer exist. The PATH inherited from the container is written as <inherited PATH>, so only the entries pip prepends are shown.'],
        'records': records,
    }
    if only:
        # Keep the earlier capture: replace or append only the rerun records.
        previous = json.loads((ROOT / args.output).read_text())
        kept = [r for r in previous['records'] if r['id'] not in only]
        previous['records'] = kept + records
        # One note per later run, rebuilt from the records themselves, plus the base capture time.
        later = {}
        for r in previous['records']:
            if r.get('record_captured_utc'):
                later.setdefault(r['record_captured_utc'], []).append(r['id'])
        notes = [f"Records {', '.join(ids)} were captured in a later run ({when}, record_captured_utc) with the same script."
                 for when, ids in sorted(later.items())]
        notes.append(f"Records without record_captured_utc are from {previous['captured_utc']}.")
        previous['limits'] = [x for x in previous['limits'] if not (x.startswith('Records ') and ('later run' in x or 'without record_captured_utc' in x))] + notes
        result = previous
    (ROOT / args.output).write_text(json.dumps(result, indent=2) + '\n')


if __name__ == '__main__':
    main()
