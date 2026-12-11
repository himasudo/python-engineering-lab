"""Original structured teaching content. No private curriculum text is embedded."""
import json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def save(name,data):(ROOT/'content'/name).write_text(json.dumps(data,indent=2))
fields=[]
def field(name,owner,phase,meaning,omitted,failure,verify):
 fields.append(dict(name=name,owner=owner,phase=phase,meaning=meaning,omitted=omitted,failure=failure,verify=verify))
field('build-system.requires','PyPA build-system specification; frontend','Build provisioning','Array of Python requirement strings needed to run the backend. Not the application runtime dependencies.','A present build-system table must include requires. Absence of the entire table is a distinct fallback/tool-only case.','Wrong type or unsatisfiable requirement can fail before backend import.','Run pip with -v in a disposable project; inspect build dependency installation separately from target packages.')
field('build-system.build-backend','PEP 517 / PyPA; frontend','Backend loading','Module or module:object reference implementing build hooks, such as setuptools.build_meta.','Fallback behavior depends on the frontend and project; not necessarily an invalid TOML file.','Import error if backend cannot be loaded in its build context.','Compare an invalid module with a valid backend whose requirements are intentionally impossible; preserve stderr.')
field('build-system.backend-path','PEP 517; frontend','Backend loading','List of source-tree-relative paths for an in-tree backend; paths must resolve inside the source tree.','Backend loads from the normal build context.','Escaping source tree or no backend at declared paths violates the contract.','Inspect verbose backend loading; do not mistake it for application package-dir or runtime PYTHONPATH.')
for name,meaning,omitted,failure,verify in [
 ('name','Distribution identity, independent of import package and CLI names.','Required for standardized project metadata.','Invalid/missing name fails metadata validation.','Inspect Name in wheel METADATA and compare importlib.metadata.version with import trace_probe.'),
 ('version','Static PEP 440 version or a dynamic field supplied by backend.','Must be supplied dynamically when not static.','Invalid version, absent version, or static+dynamic conflict.','Compare Version in METADATA to project config; edit source without reinstalling to observe stale metadata.'),
 ('description','Short project summary stored as metadata.','No short description supplied.','Wrong value type is invalid.','Open Summary in METADATA.'),
 ('readme','Long description from a file or a text/file table with content type.','No long description declared.','setuptools 84.2.1 only warns when the file is missing ("cannot be found") and builds a wheel with no description body (workbench readme-missing); other backends may reject it. A text/file table with both keys is invalid.','Build from sdist and inspect Description-Content-Type and body in METADATA.'),
 ('requires-python','Specifier describing supported Python interpreters; does not choose an interpreter.','No declared interpreter restriction.','Unsupported interpreter is rejected by installer; invalid specifier fails validation.','Inspect Requires-Python; compare with python --version and attempt a controlled unsupported bound.'),
 ('dependencies','Array of runtime distribution requirement strings.','No dependencies declared.','Invalid syntax or incompatible constraints.','Inspect Requires-Dist, then run pip check in the installed environment.'),
 ('optional-dependencies','Extra-name tables containing additional published runtime requirements.','No extras.','Malformed requirement or invalid structure; named extra may not exist.','Inspect Provides-Extra and conditional Requires-Dist; install a quoted .[dev] in a disposable venv.'),
 ('dynamic','Names of metadata fields delegated to the backend.','All required fields must be static.','A field also set statically cannot be dynamic; backend must provide required values.','Compare generated metadata across backend inputs and check errors for duplicate ownership.'),
 ('scripts','Console command → module:callable mapping, consumed by installer through entry-point metadata.','No console wrappers generated.','Invalid reference or a missing callable may fail at configuration or execution.','Inspect entry_points.txt and installed bin/trace-probe; edit config and compare before/after reinstall.'),
 ('gui-scripts','Entry-point mapping for GUI command wrappers; platform behavior differs.','No GUI wrappers.','Bad object reference or platform-specific launcher behavior.','Inspect entry-point group and generated launcher on the actual target OS.'),
 ('entry-points','Nested plugin-group mappings read by consumers through metadata APIs.','No plugin advertisements.','Conflicting reserved groups or bad references.','Query importlib.metadata.entry_points; loading an entry point executes imports, so inspect before loading.'),
]:field('project.'+name,'PyPA standardized project metadata; backend, then installer/consumer','Metadata generation / install',meaning,omitted,failure,verify)
for name,meaning,omitted,failure,verify in [
 ('package-dir','Mapping of package names to source directories; empty-string key can set a common source root.','Discovery/layout defaults apply.','Wrong mapping can search the wrong directory or omit intended files.','Build real wheel and inspect its package paths; explorer parses but does not apply arbitrary mappings.'),
 ('packages.find.where','Roots where setuptools package discovery searches.','Common explicit finder default is project root; auto-discovery can behave differently.','In setuptools 84.2.1 a root that does not exist stops the build ("\'egg_base\' option: \'lib\' does not exist", workbench wrong-root); a root that exists but holds no package builds a wheel with only dist-info files (gap-probes discovery-empty-root), which installs while the import fails.','Compare actual finder output and wheel archive paths; test import outside checkout.'),
 ('packages.find.include','Glob-style package-name inclusion patterns; subpackages may need their own match.','All eligible discovered packages included.','A narrow pattern can unintentionally exclude subpackages.','Set include=["trace_probe*"] versus an unrelated name and inspect discovery.'),
 ('packages.find.exclude','Glob-style package-name exclusion patterns, not filesystem delete instructions.','No explicit exclusions.','Overbroad pattern can exclude application packages.','Set exclude=["trace_probe*"] and inspect wheel contents.'),
 ('packages.find.namespaces','Whether implicit namespace discovery considers directories without __init__.py.','True for the pyproject find configuration used here.','Unexpected nonpackage directories can be included when discovery is too broad.','Toggle the field and inspect acme.metrics in the fixed discovery tree.'),
 ('package-data','Mapping from package names to non-code file patterns.','Other defaults and sdist inclusion may still add data; do not assume no data ever.','A resource can work in checkout yet disappear from built wheel.','Inspect message.txt in the wheel and execute importlib.resources from a clean install.'),
 ('include-package-data','Include package data according to backend selection/manifest rules.','For pyproject-based setuptools configurations, defaults differ from older setup.py behavior; inspect actual backend.','Missing sdist inputs can make downstream wheel builds incomplete.','Compare sdist members and wheel members rather than source checkout alone.'),
 ('exclude-package-data','Explicit patterns excluding package data after other selection rules.','No explicit data exclusions.','An exclusion can remove a resource the application expects.','Add message.txt exclusion in disposable copy and run installed-resource test.'),
]:field('tool.setuptools.'+name,'Setuptools-specific configuration; backend','Discovery / artifact construction',meaning,omitted,failure,verify)
field('tool.pytest.ini_options','pytest-specific configuration; pytest','Test collection and execution','Settings such as testpaths and addopts; no package installation takes place.','pytest default collection behavior applies.','Bad paths can collect nothing; tests can import a checkout and mask wheel failures.','Compare collection and module origins in clean installed-wheel environment.')
field('tool.mypy','mypy-specific configuration; mypy','Static analysis','Settings such as strict and files; no runtime type enforcement.','mypy defaults apply.','Wrong config path or unsupported keys can prevent expected checks.','Run python -m mypy --strict src and retain exit status; pass deliberately invalid typed code separately.')
field('tool.ruff','Ruff-specific configuration; Ruff','Lint/format analysis','Tool-defined options, including nested lint settings; requires-python can inform tool defaults where supported.','Ruff defaults apply.','Tool schema evolves; invalid keys can fail configuration.','Record ruff --version and inspect ruff check output for this project.')
field('dependency-groups','PyPA dependency groups specification; supporting workflow tools','Local environment provisioning','Named lists of development/workflow requirements, distinct from published extras.','No local groups declared.','Tool/version may not support requested group syntax.','Inspect exact tool help and compare published METADATA: groups are not automatically Provides-Extra.')
save('fields.json',fields)

# content/failures.json is maintained directly since milestone 3 (recorded-run links and the Ubuntu cases);
# it is no longer generated here. The original 12 entries were generated by this script up to commit 39915d3.

# content/traces.json is maintained directly since milestone 7 (hook-process steps and `observed` values
# from recorded runs); it is no longer generated here. The original traces were generated by this script up to commit d14e9b4.
refs=[
 ('CPython 3.12.3 implementation','https://github.com/python/cpython/tree/v3.12.3','Exact tag; full selected source files and file hashes included.'),
 ('CPython import reference','https://docs.python.org/3.12/reference/import.html','3.12 branch documentation can reflect later patch updates; implementation excerpts pinned separately.'),
 ('CPython venv','https://docs.python.org/3.12/library/venv.html','3.12 branch; verify patch-level source for fine details.'),
 ('Path initialization changes','https://docs.python.org/3/library/sys_path_init.html','Current documentation: explicitly identifies 3.14 prefix behavior change.'),
 ('PyObject C API','https://docs.python.org/3.12/c-api/structures.html','Language C API structures; source shows implementation details.'),
 ('Memory management','https://docs.python.org/3.12/c-api/memory.html','Allocator domains; versioned documentation.'),
 ('PEP 517 hooks','https://peps.python.org/pep-0517/','Standardized frontend/backend interface.'),
 ('PEP 518','https://peps.python.org/pep-0518/','Build-system requirements.'),
 ('PEP 660','https://peps.python.org/pep-0660/','Editable hooks and wheel communication artifact.'),
 ('Pyproject specification','https://packaging.python.org/en/latest/specifications/pyproject-toml/','Living specification; checked 2026-12-10, not a pinned tool version.'),
 ('Wheel specification','https://packaging.python.org/en/latest/specifications/binary-distribution-format/','Archive and metadata rules.'),
 ('Version specifiers','https://packaging.python.org/en/latest/specifications/version-specifiers/','Real semantics are broader than browser integer resolver.'),
 ('Dependency groups','https://packaging.python.org/en/latest/specifications/dependency-groups/','Local workflow groups, separate from published extras.'),
 ('Pylock specification','https://packaging.python.org/en/latest/specifications/pylock-toml/','Living standard originating in PEP 751; tool support varies.'),
 ('Setuptools discovery','https://setuptools.pypa.io/en/latest/userguide/package_discovery.html','Living guide; measured finder version recorded in app.'),
 ('Setuptools editable behavior','https://setuptools.pypa.io/en/latest/userguide/development_mode.html','No single editable strategy guaranteed.'),
 ('Pip build-system interface','https://pip.pypa.io/en/stable/reference/build-system/','Living docs; installed pip source separately pinned.'),
 ('Pip repeatable installs','https://pip.pypa.io/en/stable/topics/repeatable-installs/','Hash checking, pins and wheelhouses.'),
 ('uv resolution','https://docs.astral.sh/uv/concepts/resolution/','Official living documentation; uv not measured in this build.'),
 ('uv lock and sync','https://docs.astral.sh/uv/concepts/projects/sync/','Official workflow documentation; support must be checked by installed version.'),
 ('Linux execve','https://man7.org/linux/man-pages/man2/execve.2.html','Linux man-pages primary documentation.'),
 ('Linux mmap','https://man7.org/linux/man-pages/man2/mmap.2.html','Mappings are not equivalent to committed physical pages.'),
 ('Linux process maps','https://man7.org/linux/man-pages/man5/proc_pid_maps.5.html','Meaning of proc mapping fields.'),
 ('System V ABI ELF','https://www.sco.com/developers/gabi/latest/contents.html','Sections versus segments and program loading.'),
]
save('references.json',[dict(title=a,url=b,scope=c,checked='2026-12-10 for source set; not every link independently opened') for a,b,c in refs])
print('Built field reference and primary-source index.')
