"""Measured probes for requirements the acceptance audit found only explained or modelled.

Each record names the requirement bullets it covers (REQUIREMENT_MATRIX.md ids), the exact command,
its cwd and environment overrides, the exit code and the expected exit code. Everything runs in a
temporary directory with a temporary HOME; nothing is installed into the system interpreter. All
cases are offline except `public-pypi-download`, which downloads one wheel from pypi.org.

  import-cwd-*            B21  the same import from two working directories; script vs -m
  shell-exec              A01-A03  bash looks python3.12 up on PATH, forks, and execve()s it (strace)
  process-maps            A07/A08  one CPython process's mappings and where five probe addresses fall
  disassemble-number-add  A10  machine code of CPython's PyNumber_Add in the release binary (gdb)
  sdist-*                 F22  pip given only an sdist builds it; given a wheel too it does not; --only-binary refuses
  pip-config-*            F08  a pip config file, an environment variable overriding it, a CLI option overriding both
  pip-start-*             F06  the venv's generated pip script and the modules `python -m pip` imports first
  lock-*                  G16  installing from pip's pylock.toml and uv.lock as recorded and after rewriting locations
  discovery-empty-root    D13/E17  [tool.setuptools.packages.find] where names an empty directory
  thread-states           A12  thread-state and interpreter ids through the C API
  omit-build-requires     E28  [build-system] without requires; omit-packages-find: no find table
  omit-version            E28  [project] without version and without dynamic = ["version"]
  public-pypi-download    D06  pip against the public PyPI Simple API, hash compared with the lab's wheelhouse
  namespaces-*            C14/C15  what a venv process shares with the host: kernel namespaces, user, environment

    python3 experiments/gap_probes.py [--python /usr/bin/python3.12] [--output evidence/gap-probes.json] [--offline]
"""
from __future__ import annotations

import argparse
import datetime as _dt
import hashlib
import json
import os
import re
from pathlib import Path
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
ARTIFACTS = ROOT / 'artifacts'
DEPLAB = ARTIFACTS / 'dependency-lab'
RECORDED_DEPLAB = '/workspace/scratch/5a3e55b3ac94/python-engineering-lab/artifacts/dependency-lab'


class Recorder:
    def __init__(self, tmp: Path, base_env: dict):
        self.tmp, self.base_env, self.records = tmp, base_env, []

    def redact(self, text: str) -> str:
        text = text.replace(str(self.tmp), '<tmp>').replace(str(ROOT), '<lab>').replace(os.environ.get('PATH', '\0'), '<inherited PATH>')
        return re.sub(r'/tmp/pip-[a-z-]+-[a-z0-9_]{8}', '<pip-temp>', text.replace(str(Path.home()), '<home>'))

    def run(self, ident, bullets, argv, cwd, expected=0, env=None, note='', observe=None, expect=None, timeout=300):
        """expect: observation values the probe must show; other observations are recorded only."""
        env_over = env or {}
        p = subprocess.run([str(a) for a in argv], cwd=cwd, env={**self.base_env, **env_over}, capture_output=True, text=True, timeout=timeout)
        record = {'id': ident, 'bullets': bullets, 'note': note,
                  'command': [self.redact(str(a)) for a in argv], 'cwd': self.redact(str(cwd)),
                  'environment_overrides': {k: self.redact(v) for k, v in env_over.items()},
                  'exit_code': p.returncode, 'expected_exit': expected, 'expected_observations': expect or {},
                  'stdout': self.redact(p.stdout[-6000:]), 'stderr': self.redact(p.stderr[-4000:])}
        record['observations'] = observe(p, record) if observe else {}
        record['passed'] = p.returncode == expected and all(record['observations'].get(k) == v for k, v in (expect or {}).items())
        self.records.append(record)
        print(ident, p.returncode, 'ok' if record['passed'] else 'FAILED')
        return p


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument('--python', default='/usr/bin/python3.12')
    parser.add_argument('--output', default=str(ROOT / 'evidence/gap-probes.json'))
    parser.add_argument('--offline', action='store_true', help='skip public-pypi-download')
    args = parser.parse_args()
    py = args.python
    tmp = Path(tempfile.mkdtemp(prefix='gap-probes-'))
    try:
        (tmp / 'home').mkdir()
        base_env = {k: v for k, v in os.environ.items() if not k.startswith(('PIP_', 'PYTHON', 'VIRTUAL_ENV', 'UV_'))}
        base_env.update({'HOME': str(tmp / 'home'), 'PIP_CONFIG_FILE': os.devnull, 'PIP_DISABLE_PIP_VERSION_CHECK': '1',
                         'PIP_NO_CACHE_DIR': '1', 'UV_CACHE_DIR': str(tmp / 'uv-cache'), 'UV_PYTHON_DOWNLOADS': 'never', 'UV_NO_PROGRESS': '1'})
        rec = Recorder(tmp, base_env)
        venv = tmp / 'venv'
        subprocess.run([py, '-m', 'venv', str(venv)], check=True, env=base_env, capture_output=True)
        vpy = venv / 'bin/python'

        # B21: one import, two working directories.
        proj = tmp / 'proj'
        proj.mkdir()
        (proj / 'helper.py').write_text('VALUE = 42\n')
        (proj / 'app.py').write_text('import sys\nprint("sys.path[0] =", repr(sys.path[0]))\nimport helper\nprint("helper from", helper.__file__)\n')
        probe = 'import sys; print("sys.path[0] =", repr(sys.path[0])); import helper; print("helper from", helper.__file__)'
        def path0(p, r):
            return {'sys_path_0': next((l.split('= ', 1)[1] for l in r['stdout'].splitlines() if l.startswith('sys.path[0]')), None),
                    'helper_found': 'helper from' in p.stdout, 'error': (p.stderr.strip().splitlines() or [''])[-1]}
        rec.run('import-cwd-inside', ['B21'], [py, '-c', probe], proj, 0, note='-c: sys.path[0] is the empty string, so the working directory is searched', observe=path0, expect={'sys_path_0': "''", 'helper_found': True})
        rec.run('import-cwd-outside', ['B21'], [py, '-c', probe], tmp, 1, note='same command one directory up', observe=path0, expect={'helper_found': False, 'error': "ModuleNotFoundError: No module named 'helper'"})
        rec.run('import-script-outside', ['B21'], [py, 'proj/app.py'], tmp, 0, note='a script: sys.path[0] is the script\'s directory, wherever the cwd is', observe=path0, expect={'sys_path_0': "'<tmp>/proj'", 'helper_found': True})
        rec.run('import-m-outside', ['B21'], [py, '-m', 'app'], tmp, 1, note='-m: sys.path[0] is the cwd, so app is not found', observe=path0, expect={'error': '/usr/bin/python3.12: No module named app'})
        rec.run('import-m-inside', ['B21'], [py, '-m', 'app'], proj, 0, note='-m from the project directory; sys.path[0] is the absolute cwd', observe=path0,
                expect={'sys_path_0': "'<tmp>/proj'", 'helper_found': True})

        # A01-A03: the shell's PATH lookup, fork and exec.
        (tmp / 'script.py').write_text('print("script ran")\n')
        trace = tmp / 'shell.strace'
        def shell_obs(p, r):
            lines = [rec.redact(l) for l in trace.read_text().splitlines()] if trace.exists() else []
            keep = [l for l in lines if ('python3.12' in l and ('newfstatat' in l or 'execve' in l)) or 'clone' in l or 'execve("/usr/bin/bash"' in l][:14]
            r['trace_excerpt'] = keep
            return {'nonexistent_dir_tried_first': any('/nonexistent/python3.12' in l and 'ENOENT' in l for l in keep),
                    'clone_then_execve': any('clone' in l for l in keep) and any('execve("/usr/bin/python3.12"' in l for l in keep)}
        rec.run('shell-exec', ['A01', 'A02', 'A03'],
                ['strace', '-f', '-qq', '-e', 'trace=execve,clone,clone3,vfork,newfstatat', '-o', trace, 'bash', '-c', 'python3.12 script.py; true'],
                tmp, 0, env={'PATH': '/nonexistent:/usr/bin:/bin'}, note='strace adds a ptrace stop per call; no timings are recorded', observe=shell_obs,
                expect={'nonexistent_dir_tried_first': True, 'clone_then_execve': True})

        # A07/A08: mappings of one process and where probe addresses fall.
        maps_probe = r'''
import ctypes, json, sys
def regions():
    out = []
    for line in open('/proc/self/maps'):
        parts = line.split(maxsplit=5)
        lo, hi = (int(x, 16) for x in parts[0].split('-'))
        out.append((lo, hi, parts[1], parts[5].strip() if len(parts) > 5 else ''))
    return out
small = object(); big = bytearray(8 * 1024 * 1024); local = ctypes.c_int(7)
stack = int(open('/proc/self/stat').read().rsplit(')', 1)[1].split()[25])
probes = {'small object id()': id(small), '8 MiB bytearray buffer': ctypes.addressof((ctypes.c_char * 1).from_buffer(big)),
          'PyNumber_Add (C function)': ctypes.cast(ctypes.pythonapi.PyNumber_Add, ctypes.c_void_p).value,
          'libc printf': ctypes.cast(ctypes.CDLL(None).printf, ctypes.c_void_p).value, 'start of the main stack (/proc/self/stat)': stack}
maps = regions()
def where(addr):
    for lo, hi, perm, name in maps:
        if lo <= addr < hi: return {'perm': perm, 'name': name or '(anonymous)', 'size_kib': (hi - lo) // 1024}
summary = {}
for lo, hi, perm, name in maps:
    key = name if name.startswith('[') or not name else name.rsplit('/', 1)[-1]
    key = key or '(anonymous)'
    s = summary.setdefault(key, {'mappings': 0, 'kib': 0, 'perms': set()}); s['mappings'] += 1; s['kib'] += (hi - lo) // 1024; s['perms'].add(perm)
print(json.dumps({'executable': sys.executable, 'mapping_count': len(maps), 'probes': {k: where(v) for k, v in probes.items()},
                  'by_name': {k: {**v, 'perms': sorted(v['perms'])} for k, v in sorted(summary.items())}}, indent=1))
'''
        def maps_obs(p, r):
            data = json.loads(p.stdout)
            pr = data['probes']
            return {'small_object_in': pr['small object id()']['name'], 'large_buffer_in': pr['8 MiB bytearray buffer']['name'],
                    'c_function_in': pr['PyNumber_Add (C function)']['name'], 'libc_in': pr['libc printf']['name'],
                    'stack_in': pr['start of the main stack (/proc/self/stat)']['name'],
                    'function_is_executable': 'x' in pr['PyNumber_Add (C function)']['perm'], 'stack_named': pr['start of the main stack (/proc/self/stat)']['name'] == '[stack]'}
        rec.run('process-maps', ['A07', 'A08'], [py, '-c', maps_probe], tmp, 0, note='addresses vary per run (ASLR); region names and permissions are the observation', observe=maps_obs,
                expect={'function_is_executable': True, 'stack_named': True})

        # A10: CPython's own machine code.
        def dis_obs(p, r):
            body = [l for l in p.stdout.splitlines() if l.strip().startswith('0x')]
            r['first_instructions'] = body[:24]
            return {'instruction_count': len(body), 'loads_ob_type_at_offset_8': any('0x8(%rdi)' in l for l in body[:24])}
        rec.run('disassemble-number-add', ['A10'], ['gdb', '-batch', '-ex', 'disassemble /r PyNumber_Add', py], tmp, 0,
                note='release binary, dynamic symbol table only; no debug info', observe=dis_obs, expect={'loads_ob_type_at_offset_8': True})

        # A12: interpreter and thread states, read through the C API.
        thread_probe = "import ctypes, json, os, sys, threading\napi = ctypes.pythonapi\napi.PyThreadState_Get.restype = ctypes.c_void_p\napi.PyThreadState_GetID.argtypes = [ctypes.c_void_p]; api.PyThreadState_GetID.restype = ctypes.c_uint64\napi.PyThreadState_GetInterpreter.argtypes = [ctypes.c_void_p]; api.PyThreadState_GetInterpreter.restype = ctypes.c_void_p\napi.PyInterpreterState_GetID.argtypes = [ctypes.c_void_p]; api.PyInterpreterState_GetID.restype = ctypes.c_int64\napi.PyInterpreterState_Main.restype = ctypes.c_void_p\ndef me():\n    ts = api.PyThreadState_Get(); interp = api.PyThreadState_GetInterpreter(ts)\n    return {'tstate_id': api.PyThreadState_GetID(ts), 'interp_id': api.PyInterpreterState_GetID(interp),\n            'interp_is_main': interp == api.PyInterpreterState_Main(), 'get_ident': threading.get_ident(),\n            'native_id': threading.get_native_id(), 'in_proc_task': str(threading.get_native_id()) in os.listdir('/proc/self/task')}\nrows = {'main': me()}\nfor name in ('worker-1', 'worker-2'):\n    t = threading.Thread(target=lambda n=name: rows.__setitem__(n, me())); t.start(); t.join()\nrows['recursion_limit'] = sys.getrecursionlimit(); rows['pid'] = os.getpid()\ntry:\n    import _xxsubinterpreters as sub\n    sid = sub.create(); rows['subinterpreter_id'] = int(sid); sub.destroy(sid)\nexcept Exception as e:\n    rows['subinterpreter_error'] = repr(e)\nprint(json.dumps(rows, indent=1))\n"
        def ts_obs(p, r):
            d = json.loads(p.stdout)
            r['states'] = d
            return {'main_tstate_id': d['main']['tstate_id'], 'worker_tstate_ids': [d['worker-1']['tstate_id'], d['worker-2']['tstate_id']],
                    'one_interpreter': {d[k]['interp_id'] for k in ('main', 'worker-1', 'worker-2')} == {0},
                    'main_native_id_is_pid': d['main']['native_id'] == d['pid'],
                    'native_ids_distinct': len({d[k]['native_id'] for k in ('main', 'worker-1', 'worker-2')}) == 3,
                    'subinterpreter_id': d.get('subinterpreter_id')}
        rec.run('thread-states', ['A12'], [py, '-c', thread_probe], tmp, 0,
                note='three threads one after another, then one subinterpreter created and destroyed; ids from PyThreadState_GetID and PyInterpreterState_GetID',
                observe=ts_obs, expect={'main_tstate_id': 1, 'worker_tstate_ids': [2, 3], 'one_interpreter': True, 'main_native_id_is_pid': True,
                                        'native_ids_distinct': True, 'subinterpreter_id': 1})

        # F22: sdist fallback.
        only_sdist, with_wheel, deps = tmp / 'only-sdist', tmp / 'with-wheel', tmp / 'deps'
        for d in (only_sdist, with_wheel, deps):
            d.mkdir()
        shutil.copy2(ARTIFACTS / 'trace_probe_lab-0.1.0.tar.gz', only_sdist)
        shutil.copy2(ARTIFACTS / 'trace_probe_lab-0.1.0.tar.gz', with_wheel)
        shutil.copy2(ARTIFACTS / 'trace_probe_lab-0.1.0-py3-none-any.whl', with_wheel)
        for name in ('setuptools-84.2.1-py3-none-any.whl', 'packaging-26.4-py3-none-any.whl'):
            shutil.copy2(ARTIFACTS / name, deps)
        def sdist_obs(p, r):
            return {'built_from_sdist': 'Building wheel for trace-probe-lab' in p.stdout, 'installed': 'Successfully installed' in p.stdout}
        for ident, links, extra, expected, note, want in [
                ('sdist-only', only_sdist, [], 0, 'only an sdist of trace-probe-lab is available', {'built_from_sdist': True, 'installed': True}),
                ('sdist-and-wheel', with_wheel, [], 0, 'the sdist and the wheel are both available', {'built_from_sdist': False, 'installed': True}),
                ('sdist-only-binary', only_sdist, ['--only-binary', ':all:'], 1, 'only an sdist, and sdists are refused', {'built_from_sdist': False, 'installed': False})]:
            target = tmp / ('t-' + ident)
            subprocess.run([py, '-m', 'venv', str(target)], check=True, env=base_env, capture_output=True)
            rec.run(ident, ['F22'], [target / 'bin/python', '-m', 'pip', 'install', '--no-index', '--find-links', links, '--find-links', deps, *extra, 'trace-probe-lab'],
                    tmp, expected, note=note, observe=sdist_obs, expect=want)

        # F08: pip's own configuration and its precedence.
        cfg = tmp / 'pip.conf'
        cfg.write_text(f'[global]\nno-index = true\nfind-links = {DEPLAB / "wheelhouse"}\n')
        empty = tmp / 'empty-links'
        empty.mkdir()
        dry = [vpy, '-m', 'pip', 'install', '--dry-run', '--quiet', '--report', '-', 'fde-app>=1']
        def picked(p, r):
            try:
                return {'selected': sorted(i['metadata']['name'] + '==' + i['metadata']['version'] for i in json.loads(p.stdout)['install'])}
            except Exception:
                return {'selected': None}
        # pip resolves 'fde-app>=1' to the newest fde-app in the wheelhouse; the point is which links directory it read.
        rec.run('pip-config-debug', ['F08'], [vpy, '-m', 'pip', 'config', 'debug'], tmp, 0, env={'PIP_CONFIG_FILE': str(cfg)},
                note='which files and environment variables pip reads, in order')
        rec.run('pip-config-file', ['F08'], dry, tmp, 0, env={'PIP_CONFIG_FILE': str(cfg)}, note='find-links comes from the config file', observe=picked,
                expect={'selected': ['fde-app==2.0.0', 'fde-codec==3.2.0']})
        rec.run('pip-config-env-overrides', ['F08'], dry, tmp, 1, env={'PIP_CONFIG_FILE': str(cfg), 'PIP_FIND_LINKS': str(empty)},
                note='PIP_FIND_LINKS points at an empty directory and replaces the file\'s value')
        rec.run('pip-config-cli-overrides', ['F08'], [*dry[:4], '--find-links', DEPLAB / 'wheelhouse', *dry[4:]], tmp, 0,
                env={'PIP_CONFIG_FILE': str(cfg), 'PIP_FIND_LINKS': str(empty)}, note='the command-line option replaces the environment variable', observe=picked,
                expect={'selected': ['fde-app==2.0.0', 'fde-codec==3.2.0']})

        # F06: how pip starts.
        def script_obs(p, r):
            text = (venv / 'bin/pip').read_text()
            r['bin_pip'] = rec.redact(text)
            return {'shebang_is_venv_python': text.startswith('#!' + str(venv / 'bin/python'))}
        rec.run('pip-start-script', ['F06', 'C12'], [venv / 'bin/pip', '--version'], tmp, 0, note='the console script the venv generated for pip', observe=script_obs, expect={'shebang_is_venv_python': True})
        def importtime_obs(p, r):
            rows = [l for l in p.stderr.splitlines() if 'import time:' in l and ('pip' in l or 'runpy' in l)]
            r['stderr'] = ''
            r['import_rows'] = rows[:40]
            names = [l.rsplit('|', 1)[-1].strip() for l in rows]
            return {'imports_runpy': 'runpy' in names, 'imports_cli_main': 'pip._internal.cli.main' in names,
                    'pip_module_count': sum(1 for n in names if n.startswith('pip'))}
        rec.run('pip-start-module', ['F06'], [vpy, '-X', 'importtime', '-m', 'pip', '--version'], tmp, 0,
                note='-X importtime lists modules as they are imported; pip/__main__.py itself is run by runpy as __main__, not imported, so it has no row',
                observe=importtime_obs, expect={'imports_cli_main': True})

        # G16: installing from lock files.
        def installed(target):
            def obs(p, r):
                q = subprocess.run([str(target), '-c', 'import importlib.metadata as m; print(sorted(d.metadata["Name"] + "==" + d.version for d in m.distributions() if d.metadata["Name"].startswith("fde")))'],
                                   capture_output=True, text=True)
                return {'installed': q.stdout.strip()}
            return obs
        uv = 'uv' if shutil.which('uv') else None
        if uv:
            rec.run('uv-version', ['G16'], [uv, '--version'], tmp, 0)
            pins = "['fde-app==1.5.0', 'fde-codec==2.5.1', 'fde-db==2.0.0']"
            for ident, mutate, expected, note, want in [
                    ('lock-pylock-as-recorded', None, 1, 'pip\'s pylock.toml as committed: its wheel URLs are absolute paths on the machine that wrote it', {'installed': '[]'}),
                    ('lock-pylock-relocated', 'relocate', 0, 'the same lock with the URLs rewritten to this checkout\'s wheelhouse', {'installed': pins}),
                    ('lock-pylock-wrong-hash', 'tamper', 1, 'relocated, with one sha256 changed', {'installed': '[]'})]:
                lock = (DEPLAB / 'pylock.pip.toml').read_text()
                if mutate:
                    lock = lock.replace(RECORDED_DEPLAB, str(DEPLAB))
                if mutate == 'tamper':
                    lock = lock.replace('508c4f5eb815823508fb4351cc175c929eaa1bc8741276bfa534a7e28d657198', '0' * 64)
                (tmp / ident).mkdir()
                lock_file = tmp / ident / 'pylock.toml'
                lock_file.write_text(lock)
                target = tmp / ('t-' + ident)
                subprocess.run([py, '-m', 'venv', str(target)], check=True, env=base_env, capture_output=True)
                rec.run(ident, ['G16', 'G17'], [uv, 'pip', 'install', '--preview-features', 'pylock', '--python', target / 'bin/python', '--offline', '--no-index', '-r', lock_file],
                        tmp, expected, note=note, observe=installed(target / 'bin/python'), expect=want)
            project = tmp / 'uv-project'
            shutil.copytree(DEPLAB / 'uv-project', project, ignore=shutil.ignore_patterns('.venv'))
            rec.run('lock-uv-sync-frozen', ['G16'], [uv, 'sync', '--frozen', '--offline', '--python', py], project, 1,
                    note='uv.lock as committed: registry and wheel paths are absolute on the machine that wrote it')
        # D13/E17: a discovery root that exists but holds no package.
        empty_root = tmp / 'empty-root'
        shutil.copytree(ROOT / 'specimen', empty_root, ignore=shutil.ignore_patterns('build', 'dist', '*.egg-info', '__pycache__'))
        text = (empty_root / 'pyproject.toml').read_text()
        assert 'where = ["src"]' in text
        (empty_root / 'pyproject.toml').write_text(text.replace('where = ["src"]', 'where = ["lib"]', 1))
        (empty_root / 'lib').mkdir()
        def wheel_members(p, r):
            import zipfile
            wheel = next((tmp / 'er').glob('*.whl'), None)
            names = zipfile.ZipFile(wheel).namelist() if wheel else []
            r['wheel_members'] = names
            return {'wheel_built': wheel is not None, 'only_metadata': bool(names) and all('.dist-info/' in n for n in names)}
        rec.run('discovery-empty-root', ['D13', 'E17', 'F17'], [vpy, '-m', 'pip', 'wheel', '--no-index', '--find-links', ARTIFACTS, '--no-deps', '-w', tmp / 'er', empty_root],
                tmp, 0, note='where = ["lib"] names an empty directory; workbench wrong-root names one that does not exist, which stops the build',
                observe=wheel_members, expect={'wheel_built': True, 'only_metadata': True})
        # E28: build-system fields left out.
        for ident, old, new, expected, note, want in [
                ('omit-build-requires', 'requires = ["setuptools>=77"]\n', '', 1, '[build-system] keeps build-backend but has no requires', {'mentions_requires': True}),
                ('omit-packages-find', '[tool.setuptools.packages.find]\nwhere = ["src"]\nnamespaces = false\n', '', 0,
                 'no [tool.setuptools.packages.find]: setuptools discovers the src layout by itself', {'package_in_wheel': True})]:
            project = tmp / ident
            shutil.copytree(ROOT / 'specimen', project, ignore=shutil.ignore_patterns('build', 'dist', '*.egg-info', '__pycache__'))
            text = (project / 'pyproject.toml').read_text()
            assert old in text, old
            (project / 'pyproject.toml').write_text(text.replace(old, new, 1))
            out = tmp / ('w-' + ident)
            def omit_obs(p, r, out=out):
                import zipfile
                wheel = next(out.glob('*.whl'), None) if out.exists() else None
                names = zipfile.ZipFile(wheel).namelist() if wheel else []
                r['wheel_members'] = names
                return {'mentions_requires': "'requires'" in p.stderr or 'requires' in p.stderr.lower(), 'package_in_wheel': 'trace_probe/__init__.py' in names}
            rec.run(ident, ['E28'], [vpy, '-m', 'pip', 'wheel', '--no-index', '--find-links', ARTIFACTS, '--no-deps', '-w', out, project],
                    tmp, expected, note=note, observe=omit_obs, expect=want)

        # E28: a required field left out.
        no_version = tmp / 'no-version'
        shutil.copytree(ROOT / 'specimen', no_version, ignore=shutil.ignore_patterns('build', 'dist', '*.egg-info', '__pycache__'))
        text = (no_version / 'pyproject.toml').read_text()
        assert 'version = "0.1.0"\n' in text
        (no_version / 'pyproject.toml').write_text(text.replace('version = "0.1.0"\n', '', 1))
        rec.run('omit-version', ['E28', 'E07'], [vpy, '-m', 'pip', 'wheel', '--no-index', '--find-links', ARTIFACTS, '--no-deps', '-w', tmp / 'nv', no_version],
                tmp, 1, note='[project] has no version and does not list it in dynamic', expect={'mentions_version': True},
                observe=lambda p, r: {'mentions_version': 'version' in (p.stdout + p.stderr).lower()})
        # D06: the public index.
        if not args.offline:
            def pypi_obs(p, r):
                wheel = next((tmp / 'pypi').glob('*.whl'), None)
                rows = [l for l in p.stdout.splitlines() if 'pypi.org' in l or 'files.pythonhosted.org' in l]
                r['index_lines'] = [rec.redact(l) for l in rows[:12]]
                sha = hashlib.sha256(wheel.read_bytes()).hexdigest() if wheel else None
                lab = hashlib.sha256((ARTIFACTS / 'packaging-26.4-py3-none-any.whl').read_bytes()).hexdigest()
                return {'downloaded_sha256': sha, 'lab_wheelhouse_sha256': lab, 'same_bytes_as_lab_wheel': sha == lab}
            rec.run('public-pypi-download', ['D06', 'D07', 'G20'], [vpy, '-m', 'pip', 'download', '-v', '--no-deps', '--index-url', 'https://pypi.org/simple/', 'packaging==26.4', '-d', tmp / 'pypi'],
                    tmp, 0, env={'PIP_CERT': os.environ['PIP_CERT']} if os.environ.get('PIP_CERT') else None,
                    note='reads the public index; the lab\'s packaging wheel is a local rebuild (see wheel-provenance.json), so its bytes are expected to differ',
                    observe=pypi_obs, expect={'same_bytes_as_lab_wheel': False})
        # C14/C15: what the venv shares with the host.
        ns_probe = 'import os, sys, json; print(json.dumps({"prefix": sys.prefix, "uid": os.getuid(), "ns": {n: os.readlink("/proc/self/ns/" + n) for n in ("pid", "mnt", "net", "uts", "user", "ipc", "cgroup")}, "cgroup": open("/proc/self/cgroup").read().strip(), "PYTHONPATH_on_sys_path": "/tmp/injected-by-env" in sys.path}))'
        host = subprocess.run([py, '-c', ns_probe], capture_output=True, text=True, env={**base_env, 'PYTHONPATH': '/tmp/injected-by-env'})
        def ns_obs(p, r):
            v, h = json.loads(p.stdout), json.loads(host.stdout)
            r['host'] = {**h, 'prefix': rec.redact(h['prefix'])}
            r['stdout'] = rec.redact(json.dumps({**v, 'prefix': rec.redact(v['prefix'])}))
            return {'same_namespaces_as_host': v['ns'] == h['ns'], 'same_uid': v['uid'] == h['uid'], 'same_cgroup': v['cgroup'] == h['cgroup'],
                    'environment_reaches_venv': v['PYTHONPATH_on_sys_path'], 'different_prefix': v['prefix'] != h['prefix']}
        rec.run('namespaces-venv-vs-host', ['C14', 'C15'], [vpy, '-c', ns_probe], tmp, 0, env={'PYTHONPATH': '/tmp/injected-by-env'},
                note='a venv interpreter and the base interpreter, started the same way', observe=ns_obs,
                expect={'same_namespaces_as_host': True, 'same_uid': True, 'same_cgroup': True, 'environment_reaches_venv': True, 'different_prefix': True})
        result = {'schema': 1, 'experiment': 'gap-probes', 'evidence': 'Measured execution, ASSISTANT_RUN',
                  'captured_utc': _dt.datetime.now(_dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'), 'interpreter': py,
                  'version': subprocess.run([py, '-c', 'import sys; print(sys.version)'], capture_output=True, text=True).stdout.strip(),
                  'limits': ['Each probe measures one variant named in its note; it is not a survey of every configuration.',
                             'uv is the version in record uv-version, which differs from the uv used for the committed lock files (see dependencies-deep.json).',
                             'public-pypi-download needs network access; with --offline it is skipped.',
                             'Temporary paths are written as <tmp> and the checkout as <lab>; they no longer exist.'],
                  'records': rec.records}
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    text = json.dumps(result, indent=2)
    bad=[l for l in text.splitlines() if '/home/' in l or '/root/' in l]
    if bad:
        raise SystemExit('unredacted path: ' + bad[0])
    Path(args.output).write_text(text + '\n')
    return 0 if all(r['passed'] for r in result['records']) else 1


if __name__ == '__main__':
    raise SystemExit(main())
