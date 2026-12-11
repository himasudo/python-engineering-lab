"""Measured import-system state for the import simulator.

The browser import simulator (web/core.mjs importTrace) is a teaching model. This script records
the facts it is built on, from the real interpreter, so the model's constants and rules can be
checked against measurement (tests/test_import_machinery.py):

* startup state under -I -S, -I and a plain -c: sys.meta_path, sys.path_hooks,
  sys.path_importer_cache, sys.path, the modules already in sys.modules, frozen and built-in names;
* which .pth files the site directories hold and which Debian package owns each;
* precedence inside one sys.path entry (module file vs. namespace directory, source vs. sourceless
  bytecode, an empty directory) and across entries (namespace portion vs. a later regular package);
* shadowing: a script directory json.py wins, an os.py does not, because os is already imported;
* the path finder cache: None for a missing entry, '' cached under the absolute cwd;
* site.addsitedir processing a .pth file: path lines, a missing path, a comment, an import line.

Everything runs in temporary directories; nothing outside them is written.

    python3 experiments/import_machinery.py [--python /usr/bin/python3.12] [--output evidence/import-machinery.json]
"""
from __future__ import annotations

import argparse
import datetime as _dt
import json
import os
from pathlib import Path
import platform
import py_compile
import shutil
import subprocess
import sys
import tempfile
import textwrap

ROOT = Path(__file__).resolve().parents[1]

STATE = r'''
import sys
modules_at_start = sorted(sys.modules)  # before this probe imports anything
import json
out = dict(
    meta_path=[getattr(f, '__module__', '?') + '.' + (f.__name__ if isinstance(f, type) else type(f).__name__) for f in sys.meta_path],
    path_hooks=[getattr(h, '__module__', '?') + '.' + getattr(h, '__qualname__', type(h).__name__) for h in sys.path_hooks],
    path_importer_cache={k: (None if v is None else type(v).__name__) for k, v in sys.path_importer_cache.items()},
    path=sys.path,
    modules=modules_at_start,
    flags=dict(isolated=sys.flags.isolated, no_site=sys.flags.no_site, safe_path=sys.flags.safe_path, no_user_site=sys.flags.no_user_site),
    builtin_module_names=list(sys.builtin_module_names),
)
import _imp
out['frozen_module_names'] = sorted(_imp._frozen_module_names())
import importlib.machinery as m
out['suffixes'] = dict(extension=m.EXTENSION_SUFFIXES, source=m.SOURCE_SUFFIXES, bytecode=m.BYTECODE_SUFFIXES)
import os
out['os_origin'] = os.__spec__.origin
print(json.dumps(out))
'''


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--python', default='/usr/bin/python3.12')
    parser.add_argument('--output', type=Path, default=ROOT / 'evidence/import-machinery.json')
    args = parser.parse_args()
    python = shutil.which(args.python) or args.python
    records: list[dict] = []
    tmp = Path(tempfile.mkdtemp(prefix='lab-import-'))
    env = {k: v for k, v in os.environ.items() if not k.startswith('PYTHON') and k != 'VIRTUAL_ENV'}
    env['HOME'] = str(tmp / 'home')  # no user site-packages from the capture account
    (tmp / 'home').mkdir()

    def run(rid, question, command, *, cwd=None, expected=0, note=None):
        cmd = [str(c) for c in command]
        p = subprocess.run(cmd, cwd=cwd or tmp, env=env, capture_output=True, text=True, timeout=60)
        rec = dict(id=rid, question=question, command=cmd, cwd=str(cwd or tmp), exit_code=p.returncode,
                   expected_exit=expected, passed=p.returncode == expected, stdout=p.stdout, stderr=p.stderr,
                   evidence='Measured execution')
        try:
            rec['data'] = json.loads(p.stdout)
        except json.JSONDecodeError:
            rec['data'] = None
        if note:
            rec['note'] = note
        records.append(rec)
        return rec

    try:
        ident = subprocess.run([python, '-c', 'import sys;print(sys.version)'], capture_output=True, text=True).stdout.strip()
        for rid, flags in (('startup-isolated-nosite', ['-I', '-S']), ('startup-isolated', ['-I']), ('startup-plain', ['-s'])):
            run(rid, f'Import-system state right after startup with {" ".join(flags)} -c', [python, *flags, '-c', STATE])

        # .pth files present in the site directories, and who installed them
        site_dirs = next((r['data']['path'] for r in records if r['id'] == 'startup-isolated' and r['data']), [])
        pth = []
        for d in site_dirs:
            p = Path(d)
            if not p.is_dir() or 'dist-packages' not in d and 'site-packages' not in d:
                continue
            for f in sorted(p.glob('*.pth')):
                owner = None
                if shutil.which('dpkg'):
                    q = subprocess.run(['dpkg', '-S', str(f)], capture_output=True, text=True)
                    owner = q.stdout.split(':', 1)[0] if q.returncode == 0 else None
                lines = f.read_text(errors='replace').splitlines()
                pth.append(dict(file=str(f), site_dir=d, debian_package=owner,
                                lines=[dict(kind='import' if l.startswith(('import ', 'import\t')) else
                                            'comment' if l.startswith('#') else 'blank' if not l.strip() else 'path',
                                            text=l[:160]) for l in lines]))
        records.append(dict(id='pth-files', question='Which .pth files do the site directories hold, and which package installed each?',
                            data=pth, evidence='Measured execution',
                            note='Files without a Debian owner were added to this capture host, not by Ubuntu packages.'))

        # precedence within and across entries
        a, b = tmp / 'entryA', tmp / 'entryB'
        for d in (a, b):
            d.mkdir()
        (a / 'pkgx').mkdir()                      # directory without __init__.py ...
        (a / 'pkgx.py').write_text('')           # ... and a module of the same name, same entry
        (a / 'emptyns').mkdir()                  # empty directory: still a namespace portion
        (a / 'nsx').mkdir()                      # namespace portion in A ...
        (b / 'nsx').mkdir()
        (b / 'nsx' / '__init__.py').write_text('')  # ... regular package in the later entry B
        (a / 'both.py').write_text('SOURCE = True\n')
        src = tmp / 'compiled_src.py'
        src.write_text('SOURCE = False\n')
        py_compile.compile(str(src), cfile=str(a / 'both.pyc'))  # sourceless bytecode beside the source
        (a / 'onlypyc_src.py').write_text('ONLY = "pyc"\n')
        py_compile.compile(str(a / 'onlypyc_src.py'), cfile=str(a / 'onlypyc.pyc'))
        (a / 'onlypyc_src.py').unlink()
        probe = textwrap.dedent(f'''
            import sys, json, importlib.util
            sys.path[:0] = [{str(a)!r}, {str(b)!r}]
            out = {{}}
            for n in ('pkgx', 'emptyns', 'nsx', 'both', 'onlypyc'):
                s = importlib.util.find_spec(n)
                out[n] = dict(origin=s.origin, loader=type(s.loader).__name__ if s.loader else None,
                              search_locations=list(s.submodule_search_locations) if s.submodule_search_locations is not None else None)
            import both
            out['both_SOURCE'] = both.SOURCE
            print(json.dumps(out))
        ''')
        run('precedence', 'Which candidate wins inside one sys.path entry, and across entries?', [python, '-I', '-c', probe])

        # shadowing: script directory json.py vs os.py
        sd = tmp / 'shadow'
        sd.mkdir()
        (sd / 'json.py').write_text('SHADOW = True\n')
        (sd / 'os.py').write_text('SHADOW = True\n')
        (sd / 'main.py').write_text(textwrap.dedent('''
            import sys
            before = {n: n in sys.modules for n in ('os', 'json')}
            import json, os
            import json as j
            print(j.dumps(dict(path0=sys.path[0], already_imported_before_main=before,
                               json_file=json.__file__, os_origin=os.__spec__.origin,
                               json_is_shadow=hasattr(json, 'SHADOW'), os_is_shadow=hasattr(os, 'SHADOW'))))
        '''))
        run('shadow-script-dir', 'A script directory holds json.py and os.py. Which one shadows the standard library?',
            [python, '-s', str(sd / 'main.py')], expected=1,
            note='Expected to fail: main.py imports json, gets the shadow module, which has no dumps.')
        (sd / 'main.py').write_text(textwrap.dedent('''
            import sys
            before = {n: n in sys.modules for n in ('os', 'json')}
            import json, os
            sys.stdout.write(repr(dict(path0=sys.path[0], already_imported_before_main=before,
                                       json_file=json.__file__, os_origin=os.__spec__.origin,
                                       json_is_shadow=hasattr(json, 'SHADOW'), os_is_shadow=hasattr(os, 'SHADOW'))))
        '''))
        rec = run('shadow-script-dir-repr', 'Same, printing with repr so the shadowed json is not needed', [python, '-s', str(sd / 'main.py')])
        try:
            import ast
            rec['data'] = ast.literal_eval(rec['stdout'])
        except (ValueError, SyntaxError):
            pass

        # path finder cache: missing entry and ''
        cache_probe = textwrap.dedent('''
            import sys, json, os
            sys.path[:0] = ['/nonexistent-lab-entry', '']
            try:
                import lab_no_such_module
            except ModuleNotFoundError as e:
                err = str(e)
            c = sys.path_importer_cache
            print(json.dumps(dict(error=err, missing_entry=repr(c.get('/nonexistent-lab-entry', 'absent')),
                                  empty_string_key=repr(c.get('', 'absent')), cwd=os.getcwd(),
                                  cwd_key=type(c.get(os.getcwd())).__name__ if os.getcwd() in c else 'absent')))
        ''')
        run('finder-cache', 'What does PathFinder cache for a missing entry and for the empty string?', [python, '-I', '-c', cache_probe])

        # site.addsitedir processing a .pth file
        sitedir = tmp / 'sitedir'
        (sitedir / 'real').mkdir(parents=True)
        (sitedir / 'lab.pth').write_text('# a comment\nreal\nmissing-dir\n\nimport sys; sys.lab_pth_ran = True\n')
        pth_probe = textwrap.dedent(f'''
            import sys, json, site
            before = list(sys.path)
            site.addsitedir({str(sitedir)!r})
            print(json.dumps(dict(added=[p for p in sys.path if p not in before], import_line_ran=getattr(sys, 'lab_pth_ran', False))))
        ''')
        run('pth-processing', 'What does site.addsitedir do with each kind of .pth line?', [python, '-I', '-c', pth_probe])
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    result = dict(schema=1, captured_utc=_dt.datetime.now(_dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),
                  interpreter=python, version=ident, host=dict(platform=platform.platform()), records=records,
                  limits=['Captured on Ubuntu 24.04 (container) with Ubuntu python3.12. Not captured on Linux Mint.',
                          'Site directories of the capture host can hold .pth files that a learner machine does not; pth-files names the owning package where dpkg knows one.',
                          'Temporary paths in the records no longer exist.'])
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + '\n')
    failed = [r['id'] for r in records if r.get('passed') is False]
    print(json.dumps(dict(records=len(records), failed=failed, output=str(args.output))))
    sys.exit(1 if failed else 0)


if __name__ == '__main__':
    main()
