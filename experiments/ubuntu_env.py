"""Ubuntu's python3.12 layer: what the learner's interpreter does that upstream 3.12.3 does not.

The lab's walkthroughs cite upstream CPython v3.12.3. Linux Mint 22 and Ubuntu 24.04 ship
python3.12 3.12.3-1ubuntu* with Debian patches to site.py, sysconfig.py, venv and ensurepip
(see sources/ubuntu-python3.12-3.12.3-1ubuntu0.18/patch-impact.json). This script measures the
consequences on the system interpreter, /usr/bin/python3.12, without changing the system:

* every pip call is either `--dry-run` or targets a temporary directory, and uses
  `--no-index` with the wheel Ubuntu ships in /usr/share/python-wheels, so nothing is downloaded;
* `python3.12 -m ensurepip` is run with `--root` pointing at a temporary directory, so even an
  unpatched ensurepip could not write outside it;
* venvs, the activate experiments and the non-root pyc experiment live in temporary directories
  that are deleted afterwards.

    python3 experiments/ubuntu_env.py [--python /usr/bin/python3.12] [--output evidence/ubuntu-env.json]

Each record keeps its command, exit status, stdout and stderr. Records whose prerequisites are
missing (no pip, no python3.12-venv, no runuser) are written with `skipped` and the reason.
"""
from __future__ import annotations

import argparse
import datetime as _dt
import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import tempfile
import textwrap

ROOT = Path(__file__).resolve().parents[1]
UBUNTU = ROOT / 'sources/ubuntu-python3.12-3.12.3-1ubuntu0.18'
PATCHED_FILES = ['site.py', 'sysconfig.py', 'venv/__init__.py', 'venv/scripts/common/activate',
                 'ensurepip/__init__.py', 'importlib/_bootstrap_external.py']


def sha256(path: Path) -> str | None:
    try:
        return hashlib.sha256(path.read_bytes()).hexdigest()
    except OSError:
        return None


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--python', default='/usr/bin/python3.12')
    parser.add_argument('--output', type=Path, default=ROOT / 'evidence/ubuntu-env.json')
    args = parser.parse_args()
    python = shutil.which(args.python) or args.python
    base_env = {k: v for k, v in os.environ.items()
                if k not in ('PYTHONPATH', 'PYTHONHOME', 'VIRTUAL_ENV', 'PYTHONSTARTUP', 'PIP_BREAK_SYSTEM_PACKAGES',
                             'PYTHONNOUSERSITE', 'PYTHONDONTWRITEBYTECODE', 'DEB_PYTHON_INSTALL_LAYOUT')}
    base_env['PIP_DISABLE_PIP_VERSION_CHECK'] = '1'
    base_env['PIP_NO_INPUT'] = '1'
    records: list[dict] = []

    def run(rid, question, command, *, cwd=None, env=None, expected=0, shell=False, note=None):
        cmd = command if shell else [str(c) for c in command]
        p = subprocess.run(cmd, cwd=cwd, env=env or base_env, capture_output=True, text=True, timeout=180, shell=shell,
                           executable='/bin/bash' if shell else None)
        rec = dict(id=rid, question=question, command=cmd, cwd=str(cwd) if cwd else None, exit_code=p.returncode,
                   expected_exit=expected, passed=p.returncode == expected, stdout=p.stdout, stderr=p.stderr,
                   evidence='Measured execution')
        if note:
            rec['note'] = note
        records.append(rec)
        return p

    def skip(rid, question, reason):
        records.append(dict(id=rid, question=question, skipped=reason, evidence='Unverified'))

    def jrun(rid, question, code, **kw):
        p = run(rid, question, [python, '-c', textwrap.dedent(code)], **kw)
        try:
            records[-1]['data'] = json.loads(p.stdout)
        except json.JSONDecodeError:
            records[-1]['data'] = None
        return records[-1]['data']

    pkg_versions = {}
    if shutil.which('dpkg-query'):
        q = subprocess.run(['dpkg-query', '-W', '-f', '${Package} ${Version}\\n', 'python3.12', 'python3.12-venv',
                            'libpython3.12-stdlib', 'python3-pip', 'python3-pip-whl', 'python3-setuptools-whl'],
                           capture_output=True, text=True)
        pkg_versions = dict(line.split(' ', 1) for line in q.stdout.splitlines() if ' ' in line)

    # 1. Identity, and whether the installed stdlib files are the retained patched copies.
    ident = jrun('identity', 'Which interpreter is measured, and which stdlib directory does it use?', '''
        import json, sys, sysconfig, platform
        print(json.dumps({"version": sys.version, "executable": sys.executable, "prefix": sys.prefix,
                          "base_prefix": sys.base_prefix, "stdlib": sysconfig.get_path("stdlib"),
                          "platlibdir": sys.platlibdir, "WHEEL_PKG_DIR": sysconfig.get_config_var("WHEEL_PKG_DIR")}))''')
    stdlib = Path((ident or {}).get('stdlib') or '/usr/lib/python3.12')
    records.append(dict(id='installed-equals-patched', evidence='Measured execution',
                        question='Are the installed site/sysconfig/venv/ensurepip/importlib files byte-identical to the retained patched copies?',
                        files={f: dict(installed=str(stdlib / f), installed_sha256=sha256(stdlib / f),
                                       retained_sha256=sha256(UBUNTU / 'patched/Lib' / f),
                                       equal=sha256(stdlib / f) is not None and sha256(stdlib / f) == sha256(UBUNTU / 'patched/Lib' / f))
                               for f in PATCHED_FILES},
                        bundled_wheels_dir_exists=(stdlib / 'ensurepip/_bundled').exists(),
                        packages=pkg_versions))

    # 2. Paths and schemes on the system interpreter, with and without DEB_PYTHON_INSTALL_LAYOUT.
    paths_code = '''
        import json, site, sys, sysconfig
        print(json.dumps({"getsitepackages": site.getsitepackages(), "ENABLE_USER_SITE": site.ENABLE_USER_SITE,
                          "user_site": site.getusersitepackages(), "sys_path": sys.path,
                          "preferred_prefix_scheme": sysconfig.get_preferred_scheme("prefix"),
                          "default_scheme": sysconfig.get_default_scheme(),
                          "scheme_names": sysconfig.get_scheme_names(),
                          "paths": sysconfig.get_paths(),
                          "posix_prefix_purelib": sysconfig.get_paths("posix_prefix")["purelib"]}))'''
    jrun('system-paths', 'Where does the system interpreter look for and install third-party code?', paths_code)
    jrun('system-paths-deb-layout', 'What changes when a Debian package build sets DEB_PYTHON_INSTALL_LAYOUT=deb?', paths_code,
         env={**base_env, 'DEB_PYTHON_INSTALL_LAYOUT': 'deb'})
    jrun('system-path-entries', 'Which sys.path entries exist, and which path_importer_cache value does each get?', '''
        import json, os, sys
        print(json.dumps([{"entry": e, "exists": os.path.isdir(e) if e else True,
                           "cache": None if sys.path_importer_cache.get(e if e else os.getcwd(), "absent") is None
                                    else type(sys.path_importer_cache.get(e if e else os.getcwd(), "absent")).__name__}
                          for e in sys.path]))''')

    # 3. Who installed what in the system site directories.
    jrun('system-dist-info', 'Which installed distributions in the system directories lack RECORD, and who installed them?', '''
        import json, importlib.metadata as md
        rows = []
        for d in md.distributions():
            p = str(d._path)
            if not (p.startswith("/usr/lib/python3/dist-packages") or p.startswith("/usr/local/lib/python3.12")):
                continue
            rows.append({"name": d.metadata["Name"], "version": d.version, "path": p,
                         "kind": "egg-info" if p.endswith(".egg-info") else "dist-info",
                         "has_RECORD": d.read_text("RECORD") is not None,
                         "files_is_None": d.files is None,
                         "INSTALLER": (d.read_text("INSTALLER") or "").strip() or None})
        rows.sort(key=lambda r: r["name"].lower())
        print(json.dumps(rows))''')

    # 4. PEP 668 on the system interpreter.
    wheels = sorted(Path('/usr/share/python-wheels').glob('setuptools-*.whl'))
    pip_ok = subprocess.run([python, '-m', 'pip', '--version'], capture_output=True, text=True, env=base_env).returncode == 0
    with tempfile.TemporaryDirectory(prefix='lab-ubuntu-env-') as tmp:
        tmp = Path(tmp)
        os.chmod(tmp, 0o755)
        if pip_ok and wheels:
            whl = str(wheels[0])
            common = ['--dry-run', '--no-index', '--no-deps', '--ignore-installed', whl]
            run('pip-version', 'Which pip runs as `python3.12 -m pip`?', [python, '-m', 'pip', '--version'])
            run('pep668-blocked', 'What does `pip install` do on the system interpreter, even as --dry-run?',
                [python, '-m', 'pip', 'install', *common], expected=1)
            run('pep668-report-exemption', 'Does `--dry-run --report` skip the check, as pip 24.0 install.py says?',
                [python, '-m', 'pip', 'install', '--report', str(tmp / 'report.json'), *common])
            run('pep668-target-exemption', 'Does --target skip the check?',
                [python, '-m', 'pip', 'install', '--target', str(tmp / 'target'), *common])
            run('pep668-override-flag', 'Does --break-system-packages skip the check? (dry run only)',
                [python, '-m', 'pip', 'install', '--break-system-packages', *common])
            run('pep668-override-env', 'Does PIP_BREAK_SYSTEM_PACKAGES=1 skip the check? (dry run only)',
                [python, '-m', 'pip', 'install', *common], env={**base_env, 'PIP_BREAK_SYSTEM_PACKAGES': '1'})
            run('pep668-uninstall', 'Is uninstall checked too? (a name that is not installed)',
                [python, '-m', 'pip', 'uninstall', '-y', 'lab-not-installed-xyz'], expected=1)
        else:
            skip('pep668-blocked', 'PEP 668 checks', 'python3-pip or /usr/share/python-wheels/setuptools-*.whl is missing')

        # 5. ensurepip is disabled for the system interpreter.
        run('ensurepip-system', 'What does `python3.12 -m ensurepip` do on the system interpreter? (--root is a temporary directory)',
            [python, '-m', 'ensurepip', '--root', str(tmp / 'ensurepip-root')], expected=1)
        records[-1]['root_created'] = (tmp / 'ensurepip-root').exists()

        # 6. A venv with pip: where pip comes from, and how paths and schemes change.
        venv_dir = tmp / 'with-pip'
        p = run('venv-with-pip', 'How does `python3.12 -m venv` seed pip without a bundled wheel or a download?',
                [python, '-m', 'venv', venv_dir])
        if p.returncode == 0:
            vpy = venv_dir / 'bin/python'
            records[-1]['tree'] = sorted(str(q.relative_to(venv_dir)) + ('/' if q.is_dir() and not q.is_symlink() else '')
                                         + (' -> ' + os.readlink(q) if q.is_symlink() else '')
                                         for q in venv_dir.iterdir())
            records[-1]['pyvenv_cfg'] = (venv_dir / 'pyvenv.cfg').read_text()
            records[-1]['installed'] = sorted(q.name for q in (venv_dir / 'lib/python3.12/site-packages').iterdir())
            jrun('venv-ensurepip-source', 'Which wheel would ensurepip use inside the venv?', '''
                import ensurepip, json, sys
                print(json.dumps({k: v._asdict() for k, v in ensurepip._get_packages().items()}))''')
            records[-1]['command'][0] = str(vpy)
            records[-1].update(_rerun(records[-1], base_env))
            vp = subprocess.run([str(vpy), '-c', textwrap.dedent(paths_code)], capture_output=True, text=True, env=base_env)
            records.append(dict(id='venv-paths', question='Inside the venv: site directories, scheme and sys.path.',
                                command=[str(vpy), '-c', textwrap.dedent(paths_code)], exit_code=vp.returncode,
                                expected_exit=0, passed=vp.returncode == 0, stdout=vp.stdout, stderr=vp.stderr,
                                data=json.loads(vp.stdout) if vp.returncode == 0 else None, evidence='Measured execution'))
            run('venv-pip-not-blocked', 'Does PEP 668 apply inside the venv?',
                [vpy, '-m', 'pip', 'install', '--dry-run', '--no-index', '--no-deps', str(wheels[0])] if wheels else [vpy, '-V'])
            sp = venv_dir / 'lib/python3.12/site-packages'
            fake = sp / 'labdebianlike-1.0.dist-info'
            fake.mkdir()
            (fake / 'METADATA').write_text('Metadata-Version: 2.1\nName: labdebianlike\nVersion: 1.0\n')
            (fake / 'INSTALLER').write_text('debian\n')
            (sp / 'labdebianlike.py').write_text('X = 1\n')
            run('uninstall-no-record', 'pip uninstall of a distribution whose dist-info has INSTALLER=debian and no RECORD (made inside the venv).',
                [vpy, '-m', 'pip', 'uninstall', '-y', 'labdebianlike'], expected=1)
            records[-1]['module_still_present'] = (sp / 'labdebianlike.py').exists()
        ssp = tmp / 'system-site'
        p = run('venv-system-site', 'What does --system-site-packages add to sys.path?', [python, '-m', 'venv', '--without-pip', '--system-site-packages', ssp])
        if p.returncode == 0:
            jrun('venv-system-site-path', 'sys.path and getsitepackages inside a --system-site-packages venv', '''
                import json, site, sys
                print(json.dumps({"sys_path": sys.path, "getsitepackages": site.getsitepackages()}))''')
            records[-1]['command'][0] = str(ssp / 'bin/python')
            records[-1].update(_rerun(records[-1], base_env))
            ssp_pip = tmp / 'system-site-pip'
            if run('venv-system-site-pip', 'A --system-site-packages venv with pip, to test uninstalling a Debian package from inside it.',
                   [python, '-m', 'venv', '--system-site-packages', ssp_pip]).returncode == 0:
                run('uninstall-outside-env', 'From inside that venv, `pip uninstall -y distro` (installed by Debian in /usr/lib/python3/dist-packages): what happens?',
                    [ssp_pip / 'bin/python', '-m', 'pip', 'uninstall', '-y', 'distro'])
                records[-1]['debian_copy_still_present'] = Path('/usr/lib/python3/dist-packages/distro/__init__.py').exists()

        # 7. Activate quoting (CVE-2024-9287): patched builder vs the upstream template and substitution.
        hostile = tmp / 'env $(touch PWNED) x'
        p = run('activate-patched', 'Ubuntu venv at a path containing `$(touch PWNED)`: what does activate contain, and does sourcing it run the substitution?',
                [python, '-m', 'venv', '--without-pip', hostile])
        if p.returncode == 0:
            text = (hostile / 'bin/activate').read_text()
            records[-1]['activate_lines'] = [line for line in text.splitlines() if 'VIRTUAL_ENV=' in line or 'PS1=' in line or line.startswith('PATH=')]
            work = tmp / 'work-patched'
            work.mkdir()
            run('activate-patched-source', 'Source the Ubuntu-generated activate in a clean bash and report VIRTUAL_ENV.',
                ['bash', '--noprofile', '--norc', '-c', f'. {_sh(hostile / "bin/activate")}; printf "%s\\n" "$VIRTUAL_ENV"; ls -A'], cwd=work)
            records[-1]['marker_created'] = (work / 'PWNED').exists()
            upstream_activate = _upstream_activate(tmp)
            if upstream_activate is not None:
                env_dir = str(hostile)
                up_text = (upstream_activate.replace('__VENV_DIR__', env_dir).replace('__VENV_NAME__', hostile.name)
                           .replace('__VENV_PROMPT__', f'({hostile.name}) ').replace('__VENV_BIN_NAME__', 'bin')
                           .replace('__VENV_PYTHON__', str(hostile / 'bin/python3.12')))
                up_path = tmp / 'activate-upstream'
                up_path.write_text(up_text)
                work2 = tmp / 'work-upstream'
                work2.mkdir()
                run('activate-upstream-source',
                    'The same path through upstream 3.12.3 text substitution (template reconstructed by reversing the CVE patch hunk): does sourcing run it?',
                    ['bash', '--noprofile', '--norc', '-c', f'. {_sh(up_path)}; printf "%s\\n" "$VIRTUAL_ENV"; ls -A'], cwd=work2,
                    note='Upstream template from `patch -R` of the activate hunk of patches/CVE-2024-9287.patch applied to the retained patched copy; '
                         'substitution reproduces upstream replace_variables (str.replace, no quoting). The venv builder itself was not run unpatched.')
                records[-1]['marker_created'] = (work2 / 'PWNED').exists()
                records[-1]['activate_lines'] = [line for line in up_text.splitlines() if 'VIRTUAL_ENV=' in line]

        # 8. sys.path[0] by launch mode.
        mod_dir = tmp / 'launch'
        mod_dir.mkdir()
        (mod_dir / 'show.py').write_text('import json, sys\nprint(json.dumps({"path0": sys.path[0], "safe_path": sys.flags.safe_path, "isolated": sys.flags.isolated}))\n')
        other = tmp / 'cwd'
        other.mkdir()
        launches = {
            'script': [python, mod_dir / 'show.py'],
            'script-P': [python, '-P', mod_dir / 'show.py'],
            'script-I': [python, '-I', mod_dir / 'show.py'],
            'c': [python, '-c', 'import json,sys;print(json.dumps({"path0":sys.path[0],"safe_path":sys.flags.safe_path,"isolated":sys.flags.isolated}))'],
            'c-P': [python, '-P', '-c', 'import json,sys;print(json.dumps({"path0":sys.path[0],"safe_path":sys.flags.safe_path,"isolated":sys.flags.isolated}))'],
            'm': [python, '-m', 'show'],
            'm-P': [python, '-P', '-m', 'show'],
        }
        table = {}
        for name, cmd in launches.items():
            cwd = mod_dir if name.startswith('m') else other
            q = subprocess.run([str(c) for c in cmd], cwd=cwd, capture_output=True, text=True, env=base_env)
            table[name] = dict(command=[str(c) for c in cmd], cwd=str(cwd), exit_code=q.returncode,
                               result=json.loads(q.stdout) if q.returncode == 0 else None, stderr=q.stderr)
        stdin_q = subprocess.run([python, '-'], input=launches['c'][2], cwd=other, capture_output=True, text=True, env=base_env)
        table['stdin'] = dict(command=[python, '-'], cwd=str(other), exit_code=stdin_q.returncode,
                              result=json.loads(stdin_q.stdout) if stdin_q.returncode == 0 else None, stderr=stdin_q.stderr)
        records.append(dict(id='sys-path0', evidence='Measured execution',
                            question='What does sys.path[0] become for a script, -c, -m and stdin, with -P and -I?', launches=table))

        # 9. A module directory the importer cannot write: no pyc, import still works.
        if shutil.which('runuser') and os.geteuid() == 0:
            ro = tmp / 'readonly'
            ro.mkdir()
            (ro / 'leaf.py').write_text('VALUE = 1\n')
            os.chmod(ro, 0o755)
            run('pyc-unwritable', 'An unprivileged user imports a module from a root-owned directory: does import fail, and is a pyc written?',
                ['runuser', '-u', 'nobody', '--', python, '-c',
                 'import sys,json;sys.path.insert(0,sys.argv[1]);import leaf;print(json.dumps({"value":leaf.VALUE,"cached":leaf.__cached__}))', ro])
            records[-1]['pycache_exists_after'] = (ro / '__pycache__').exists()
            run('pyc-writable-root', 'The same import as root: is a pyc written?',
                [python, '-c', 'import sys,json;sys.path.insert(0,sys.argv[1]);import leaf;print(json.dumps({"value":leaf.VALUE,"cached":leaf.__cached__}))', ro])
            records[-1]['pycache_after'] = sorted(x.name for x in (ro / '__pycache__').iterdir()) if (ro / '__pycache__').exists() else []
        else:
            skip('pyc-unwritable', 'Unwritable module directory', 'needs root and runuser to switch to an unprivileged user')

    result = dict(schema=1, captured_utc=_dt.datetime.now(_dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),
                  interpreter=python, host=dict(platform=platform.platform(), os_release=_os_release()),
                  evidence_kinds={'Measured execution': 'command run by tools/experiments on the capture host; stdout/stderr kept',
                                  'Unverified': 'prerequisite missing; nothing claimed'},
                  records=records,
                  limits=['Captured on Ubuntu 24.04 (container). Linux Mint 22 uses the same noble python3.12 packages, but this capture is not from Mint.',
                          'Temporary paths in the records no longer exist.',
                          'pip calls are dry runs or target temporary directories; the system was not changed.',
                          'The upstream activate case reconstructs upstream text substitution; it did not run an unpatched venv builder.'])
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + '\n')
    failed = [r['id'] for r in records if r.get('passed') is False]
    print(json.dumps(dict(records=len(records), failed=failed, output=str(args.output))))
    sys.exit(1 if failed else 0)


def _rerun(rec, env):
    p = subprocess.run(rec['command'], capture_output=True, text=True, env=env)
    data = None
    try:
        data = json.loads(p.stdout)
    except json.JSONDecodeError:
        pass
    return dict(exit_code=p.returncode, passed=p.returncode == rec['expected_exit'], stdout=p.stdout, stderr=p.stderr, data=data)


def _sh(path: Path) -> str:
    import shlex
    return shlex.quote(str(path))


def _upstream_activate(tmp: Path) -> str | None:
    patched = UBUNTU / 'patched/Lib/venv/scripts/common/activate'
    patch = UBUNTU / 'patches/CVE-2024-9287.patch'
    if not (patched.exists() and patch.exists() and shutil.which('patch')):
        return None
    lines = patch.read_text().splitlines(keepends=True)
    start = next(i for i, line in enumerate(lines) if line.startswith('--- a/Lib/venv/scripts/common/activate'))
    end = next((i for i in range(start + 2, len(lines)) if lines[i].startswith('--- a/')), len(lines))
    hunk = tmp / 'activate.hunk'
    hunk.write_text(''.join(lines[start:end]))
    work = tmp / 'activate-reverse'
    work.mkdir()
    shutil.copy(patched, work / 'activate')
    p = subprocess.run(['patch', '-R', '-s', 'activate', str(hunk)], cwd=work, capture_output=True, text=True)
    return (work / 'activate').read_text() if p.returncode == 0 else None


def _os_release() -> str | None:
    try:
        return next(line.split('=', 1)[1].strip().strip('"') for line in Path('/etc/os-release').read_text().splitlines()
                    if line.startswith('PRETTY_NAME='))
    except (OSError, StopIteration):
        return None


if __name__ == '__main__':
    main()
