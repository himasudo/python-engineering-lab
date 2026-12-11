"""Actual, disposable import/startup probes; never changes the host's site-packages."""
from __future__ import annotations
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import textwrap

ROOT = Path(__file__).resolve().parents[1]

def main() -> None:
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--python',default=sys.executable,help='Interpreter to measure, including a separately built CPython 3.12.3')
    parser.add_argument('--output',type=Path,default=ROOT/'evidence/imports-deep.json')
    args=parser.parse_args()
    python=os.path.abspath(shutil.which(args.python) or args.python)
    environment={k:v for k,v in os.environ.items() if k not in ('PYTHONPATH','PYTHONHOME','VIRTUAL_ENV','PYTHONSTARTUP')}
    records=[]
    def run(name,question,command,cwd,expected=0):
        p=subprocess.run(list(map(str,command)),cwd=cwd,env=environment,capture_output=True,text=True,timeout=90)
        record=dict(id=name,question=question,command=list(map(str,command)),cwd=str(cwd),stdout=p.stdout,stderr=p.stderr,exit_code=p.returncode,expected_exit=expected,passed=p.returncode==expected,evidence='Measured execution')
        records.append(record)
        if p.returncode!=expected:
            write()
            raise RuntimeError(json.dumps(record,indent=2))
        return p
    def write():
        args.output.parent.mkdir(parents=True,exist_ok=True)
        args.output.write_text(json.dumps(dict(interpreter=python,records=records,limits=['Temporary paths are retained as historical evidence and no longer exist after cleanup.','This is measured on the interpreter in the identity record; source walkthrough baseline remains v3.12.3.','Probe code uses controlled private examples, never learner course code.']),indent=2))
    with tempfile.TemporaryDirectory(prefix='fde-imports-deep-') as temporary:
        temporary=Path(temporary)
        run('identity','Which interpreter actually produced these observations?',[python,'-c','import json,sys,platform; print(json.dumps({"version":sys.version,"implementation":platform.python_implementation(),"executable":sys.executable,"prefix":sys.prefix,"base_prefix":sys.base_prefix}))'],temporary)
        def probe(name,question,source):
            folder=temporary/name;folder.mkdir()
            path=folder/'probe.py';path.write_text(textwrap.dedent(source))
            return run(name,question,[python,path],folder)
        probe('module-object','What is cached: a filename, a module object or a namespace?',r'''
            import importlib, json, pathlib, sys
            p=pathlib.Path('leaf.py');p.write_text('events = []\nvalue = 1\n')
            first=importlib.import_module('leaf');second=importlib.import_module('leaf')
            namespace=first.__dict__;first.events.append('mutated')
            assert first is second and namespace is vars(second)
            print(json.dumps({'same_object':first is second,'shared_namespace':namespace is vars(second),'value':namespace['value'],'events':second.events,'cache_is_object':sys.modules['leaf'] is first,'spec_origin':first.__spec__.origin}))
        ''')
        probe('meta-loader','When is a module cached relative to create_module and exec_module?',r'''
            import importlib, importlib.abc, importlib.util, json, sys
            events=[]
            class Loader(importlib.abc.Loader):
                def create_module(self,spec):
                    events.append(['create_module',spec.name,spec.name in sys.modules]);return None
                def exec_module(self,module):
                    events.append(['exec_module',module.__name__,sys.modules[module.__name__] is module,module.__spec__._initializing])
                    module.payload=len(events)
            class Finder(importlib.abc.MetaPathFinder):
                def find_spec(self,fullname,path=None,target=None):
                    if fullname!='lab_virtual':return None
                    events.append(['find_spec',fullname,path,target is None])
                    return importlib.util.spec_from_loader(fullname,Loader(),origin='controlled-memory')
            finder=Finder();sys.meta_path.insert(0,finder)
            try:
                one=importlib.import_module('lab_virtual');count=len(events)
                two=importlib.import_module('lab_virtual')
                assert one is two and len(events)==count and not one.__spec__._initializing
                del sys.modules['lab_virtual']
                three=importlib.import_module('lab_virtual')
                assert three is not one and one.payload!=three.payload
                print(json.dumps({'events':events,'second_import_did_not_query_finder':count==3,'new_object_after_cache_delete':three is not one,'old_reference_remains_live':one.payload,'spec_origin':three.__spec__.origin}))
            finally:sys.meta_path.remove(finder);sys.modules.pop('lab_virtual',None)
        ''')
        probe('path-hook','How do path hooks, path-entry cache and module cache differ?',r'''
            import importlib, importlib.abc, importlib.util, json, sys
            entry='lab-memory://registry';events=[]
            class Loader(importlib.abc.Loader):
                def create_module(self,spec):return None
                def exec_module(self,module):events.append(['execute',module.__name__]);module.answer=17
            class Finder(importlib.abc.PathEntryFinder):
                def find_spec(self,fullname,target=None):
                    events.append(['find_spec',fullname])
                    if fullname=='path_virtual':return importlib.util.spec_from_loader(fullname,Loader(),origin=entry)
                    return None
                def invalidate_caches(self):events.append(['finder_invalidated'])
            def hook(path):
                if path!=entry:raise ImportError('not my path')
                events.append(['hook_constructs_finder',path]);return Finder()
            sys.path_hooks.insert(0,hook);sys.path.insert(0,entry);sys.path_importer_cache.pop(entry,None)
            try:
                first=importlib.import_module('path_virtual');finder=sys.path_importer_cache[entry]
                sys.modules.pop('path_virtual');second=importlib.import_module('path_virtual')
                assert first is not second and sys.path_importer_cache[entry] is finder
                sys.modules.pop('path_virtual');sys.path_importer_cache[entry]=None
                try:importlib.import_module('path_virtual')
                except ModuleNotFoundError:events.append(['cached_none_declines_path'])
                else:raise AssertionError('None path finder should decline this path')
                importlib.invalidate_caches();third=importlib.import_module('path_virtual')
                assert third.answer==17
                print(json.dumps({'events':events,'path_finder_reused_between_module_executions':True,'none_path_entry_recovered_after_invalidation':True}))
            finally:
                sys.path.remove(entry);sys.path_hooks.remove(hook);sys.path_importer_cache.pop(entry,None);sys.modules.pop('path_virtual',None)
        ''')
        probe('partial-cleanup','Does import failure roll back dependency imports and side effects?',r'''
            import importlib, json, pathlib, sys
            pathlib.Path('helper.py').write_text('events = []\n')
            pathlib.Path('alpha.py').write_text('import helper\nhelper.events.append("alpha-started")\nfrom beta import value\nready=7\n')
            pathlib.Path('beta.py').write_text('from alpha import ready\nvalue=ready+1\n')
            try:importlib.import_module('alpha')
            except ImportError as error:
                print(json.dumps({'error_type':type(error).__name__,'error':str(error),'alpha_cached':'alpha' in sys.modules,'beta_cached':'beta' in sys.modules,'helper_cached':'helper' in sys.modules,'helper_events':sys.modules['helper'].events}))
                assert 'alpha' not in sys.modules and 'beta' not in sys.modules and sys.modules['helper'].events==['alpha-started']
            else:raise AssertionError('expected partial-initialization failure')
        ''')
        probe('namespace-precedence','Does a later regular package override an earlier namespace portion?',r'''
            import importlib,json,pathlib,sys
            a=pathlib.Path('a');b=pathlib.Path('b')
            for root in (a,b):(root/'acme').mkdir(parents=True)
            (a/'acme/one.py').write_text('origin="a"\n');(b/'acme/two.py').write_text('origin="b"\n')
            sys.path[:0]=[str(a.resolve()),str(b.resolve())]
            package=importlib.import_module('acme');child=importlib.import_module('acme.two')
            before={'kind':type(package.__loader__).__name__,'path':list(package.__path__),'child_origin':child.__file__}
            (b/'acme/__init__.py').write_text('kind="regular-b"\n')
            cached=importlib.import_module('acme');assert cached is package
            for name in list(sys.modules):
                if name=='acme' or name.startswith('acme.'):sys.modules.pop(name)
            importlib.invalidate_caches();regular=importlib.import_module('acme')
            assert regular.kind=='regular-b' and len(list(regular.__path__))==1
            try:importlib.import_module('acme.one')
            except ModuleNotFoundError:missing=True
            else:missing=False
            assert missing
            print(json.dumps({'before':before,'cache_held_original_after_filesystem_change':cached is package,'after':{'file':regular.__file__,'path':list(regular.__path__)},'earlier_namespace_child_no_longer_visible':missing}))
        ''')
        # Script entry and -m execute exactly the same file under distinct launch contexts.
        context=temporary/'launch-context';context.mkdir();package=context/'entrypkg';package.mkdir()
        (package/'__init__.py').write_text('')
        (package/'sibling.py').write_text('VALUE = 29\n')
        (package/'tool.py').write_text(textwrap.dedent('''
            import json,sys
            before=dict(name=__name__,package=__package__,spec_name=None if __spec__ is None else __spec__.name,file=__file__,path0=sys.path[0])
            try:
                from .sibling import VALUE
                before['relative_import']=VALUE
            except ImportError as error:before['relative_import_error']=str(error)
            print(json.dumps(before))
        '''))
        direct=run('direct-script','What package context does direct file execution supply?',[python,package/'tool.py'],context)
        module=run('module-entry','What package context does -m retain?',[python,'-m','entrypkg.tool'],context)
        assert 'relative_import_error' in json.loads(direct.stdout) and json.loads(module.stdout)['relative_import']==29
        # Timestamp and hash-based bytecode validation tested without mtime sleeps.
        probe('bytecode-modes','Can same-size source changes bypass timestamp validation, and what do hash policies change?',r'''
            import importlib.util,json,os,pathlib,py_compile,subprocess,sys
            source=pathlib.Path('cacheprobe.py');cases=[]
            for name,mode,policy,expected in [('timestamp',py_compile.PycInvalidationMode.TIMESTAMP,'default',1),('checked-hash',py_compile.PycInvalidationMode.CHECKED_HASH,'default',2),('unchecked-hash',py_compile.PycInvalidationMode.UNCHECKED_HASH,'default',1),('unchecked-forced',py_compile.PycInvalidationMode.UNCHECKED_HASH,'always',2),('checked-never',py_compile.PycInvalidationMode.CHECKED_HASH,'never',1)]:
                source.write_text('VALUE = 1\n');os.utime(source,(1700000000,1700000000))
                py_compile.compile(str(source),doraise=True,invalidation_mode=mode)
                source.write_text('VALUE = 2\n');os.utime(source,(1700000000,1700000000))
                command=[sys.executable,'--check-hash-based-pycs',policy,'-c','import cacheprobe; print(cacheprobe.VALUE)']
                p=subprocess.run(command,text=True,capture_output=True)
                observed=int(p.stdout.strip());assert p.returncode==0 and observed==expected,(name,p.stdout,p.stderr)
                raw=pathlib.Path(importlib.util.cache_from_source(str(source))).read_bytes()
                cases.append({'mode':name,'policy':policy,'observed':observed,'flags':int.from_bytes(raw[4:8],'little'),'command':command,'exit_code':p.returncode,'stderr':p.stderr})
            print(json.dumps(cases))
        ''')
        probe('invalidate-not-reload','Does invalidating finder caches replace an already-imported module?',r'''
            import importlib,json,pathlib,sys
            source=pathlib.Path('cacheleaf.py');source.write_text('value = 1\n')
            first=importlib.import_module('cacheleaf')
            source.write_text('value = 2222\n')
            importlib.invalidate_caches();second=importlib.import_module('cacheleaf')
            assert first is second and second.value==1
            importlib.reload(second);assert first is second and first.value==2222
            print(json.dumps({'same_object_after_invalidate':first is second,'reload_reexecutes_same_namespace':first.value,'cache_is_object':sys.modules['cacheleaf'] is first}))
        ''')
        probe('from-import-binding','What differs between a copied binding and a module attribute lookup?',r'''
            import importlib,json,pathlib
            pathlib.Path('binding.py').write_text('value=1\n')
            import binding
            from binding import value
            binding.value=2
            assert value==1 and binding.value==2
            print(json.dumps({'from_bound_name':value,'module_attribute':binding.value,'module_namespace':vars(binding)['value']}))
        ''')
        probe('blocked-module-cache','What does None in sys.modules mean, independently of path-importer None?',r'''
            import importlib,json,pathlib,sys
            pathlib.Path('blocked_leaf.py').write_text('VALUE=7\n')
            sys.modules['blocked_leaf']=None
            try:importlib.import_module('blocked_leaf')
            except ModuleNotFoundError as error:blocked=str(error)
            else:raise AssertionError('None must block the module import')
            del sys.modules['blocked_leaf'];loaded=importlib.import_module('blocked_leaf')
            assert loaded.VALUE==7
            print(json.dumps({'blocked_error':blocked,'after_removing_block':loaded.VALUE}))
        ''')
        probe('sourceless-cache-layout','Does an orphan tagged cache behave like an adjacent bytecode module?',r'''
            import importlib.util,json,pathlib,py_compile,subprocess,sys
            source=pathlib.Path('orphan.py');source.write_text('VALUE=53\n')
            py_compile.compile(str(source),doraise=True)
            cache=pathlib.Path(importlib.util.cache_from_source(str(source)));source.unlink()
            command=[sys.executable,'-c','import orphan; print(orphan.VALUE); print(type(orphan.__loader__).__name__)']
            absent=subprocess.run(command,text=True,capture_output=True)
            assert absent.returncode!=0 and 'ModuleNotFoundError' in absent.stderr
            cache.rename(pathlib.Path('orphan.pyc'))
            adjacent=subprocess.run(command,text=True,capture_output=True)
            assert adjacent.returncode==0 and '53' in adjacent.stdout and 'SourcelessFileLoader' in adjacent.stdout
            print(json.dumps({'orphan_tagged_cache':{'exit_code':absent.returncode,'stderr':absent.stderr},'adjacent_bytecode_module':{'exit_code':adjacent.returncode,'stdout':adjacent.stdout}}))
        ''')
        probe('dont-write-is-not-dont-read','Does -B prevent reading an existing otherwise acceptable cache?',r'''
            import importlib.util,json,os,pathlib,py_compile,subprocess,sys
            source=pathlib.Path('readcache.py');source.write_text('VALUE=1\n');os.utime(source,(1700000000,1700000000))
            py_compile.compile(str(source),doraise=True)
            cache=pathlib.Path(importlib.util.cache_from_source(str(source)));before=cache.read_bytes()
            source.write_text('VALUE=2\n');os.utime(source,(1700000000,1700000000))
            command=[sys.executable,'-B','-c','import readcache,sys; print(readcache.VALUE,sys.dont_write_bytecode)']
            p=subprocess.run(command,text=True,capture_output=True)
            assert p.returncode==0 and p.stdout.strip()=='1 True' and cache.read_bytes()==before
            print(json.dumps({'command':command,'stdout':p.stdout,'stderr':p.stderr,'cache_bytes_unchanged':True}))
        ''')
        probe('pth-line-error','Does a .pth line error undo preceding additions or terminate the whole interpreter?',r'''
            import json,pathlib,site,sys
            target=pathlib.Path('private-site').resolve();early=target/'early';late=target/'late'
            early.mkdir(parents=True);late.mkdir()
            (target/'broken.pth').write_text('early\nimport sys; sys._fde_partial_pth="set-before-error"\nimport missing_fde_controlled_module\nlate\n')
            assert str(early) not in sys.path and str(late) not in sys.path
            site.addsitedir(str(target))
            assert str(early) in sys.path and str(late) not in sys.path and sys._fde_partial_pth=='set-before-error'
            print(json.dumps({'earlier_path_retained':str(early) in sys.path,'later_path_skipped':str(late) not in sys.path,'earlier_side_effect_retained':sys._fde_partial_pth,'interpreter_continued':True}))
        ''')
        # Venv artifacts and startup .pth run only in a temporary environment.
        venv_path=temporary/'env-before'
        run('venv-create','Which artifacts does this selected interpreter create without pip?',[python,'-m','venv','--without-pip',venv_path],temporary)
        venv_python=venv_path/('Scripts/python.exe' if os.name=='nt' else 'bin/python')
        identity_code='import json,sys,sysconfig; print(json.dumps({"version":sys.version,"executable":sys.executable,"prefix":sys.prefix,"base_prefix":sys.base_prefix,"purelib":sysconfig.get_path("purelib"),"path":sys.path,"pth_marker":getattr(sys,"_fde_pth_marker",None)}))'
        env_identity=run('venv-identity','Which prefixes and executable does a directly invoked venv interpreter report?',[venv_python,'-c',identity_code],temporary)
        state=json.loads(env_identity.stdout);site=Path(state['purelib']);assert site.is_relative_to(venv_path)
        assert state['prefix']==str(venv_path) and state['base_prefix']!=str(venv_path)
        external=temporary/'extra-import-root';external.mkdir();(external/'pth_target.py').write_text('VALUE=41\n')
        site.mkdir(parents=True,exist_ok=True);(site/'fde_probe.pth').write_text(str(external)+'\nimport sys; sys._fde_pth_marker="startup-executed"\n')
        pth=run('pth-startup','Which .pth actions happen before a -c application begins?',[venv_python,'-c',identity_code],temporary)
        pth_state=json.loads(pth.stdout);assert pth_state['pth_marker']=='startup-executed' and str(external) in pth_state['path']
        no_site=run('pth-suppressed','Does -S suppress .pth and affect venv prefixes on the measured version?',[venv_python,'-S','-c',identity_code],temporary)
        no_site_state=json.loads(no_site.stdout);assert no_site_state['pth_marker'] is None and str(external) not in no_site_state['path']
        if state['version'].startswith('3.12.'):
            assert no_site_state['prefix']==no_site_state['base_prefix']
        isolated=run('pth-isolated','Does isolated mode still process the selected venv site?',[venv_python,'-I','-c',identity_code],temporary)
        isolated_state=json.loads(isolated.stdout)
        assert isolated_state['pth_marker']=='startup-executed' and str(external) in isolated_state['path'] and '' not in isolated_state['path']
        if os.name!='nt':
            activation=venv_path/'bin/activate';activation_text=activation.read_text()
            record=dict(id='venv-artifacts',question='What configuration and literal path artifacts were generated?',evidence='Measured filesystem inspection',configuration=(venv_path/'pyvenv.cfg').read_text(),python_is_symlink=venv_python.is_symlink(),python_resolved=str(venv_python.resolve()),activation_literal_lines=[line for line in activation_text.splitlines() if 'VIRTUAL_ENV=' in line],entries=sorted(str(p.relative_to(venv_path)) for p in venv_path.rglob('*') if p.is_file())[:80],passed=True)
            records.append(record)
            moved=temporary/'env-after';venv_path.rename(moved)
            run('relocated-direct','Can the relocated interpreter still work despite stale activation text?',[moved/'bin/python','-c',identity_code],temporary)
            shell='set +u\n. "$1/bin/activate"\nprintf "VIRTUAL_ENV=%s\\n" "$VIRTUAL_ENV"\ncommand -v python\npython -c "import sys; print(sys.executable,sys.prefix)"\n'
            run('relocated-activation','Which interpreter does stale activation select through PATH?',['bash','-c',shell,'fde-relocation',moved],temporary)
        write()
    print(json.dumps({'output':str(args.output),'records':len(records),'failed':sum(not r.get('passed',True) for r in records)},indent=2))

if __name__=='__main__':main()
