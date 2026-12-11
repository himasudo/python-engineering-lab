# Imports and virtual environments: execution, state and failure boundaries

This module develops the import and environment mechanisms behind the packaging work. It is original supplementary material. Implementation walkthroughs use the retained **CPython v3.12.3** sources. Captured experiments identify the interpreter that actually ran; a source tag alone does not establish a measured runtime version. Run `python experiments/imports_deep.py` to reproduce the controlled probe set. Use `--python /absolute/path/to/python` to select a separately built interpreter. Every generated file and environment lives below a temporary directory.

## 1. Identify the runtime object before discussing a file

The expression `import ledger` does not bind a pathname to the name ledger. Its result is normally a module object. The object owns a namespace represented by a dictionary, and that dictionary holds names bound by executing the module body. A source file is one possible input for constructing and populating that runtime object. Builtin, frozen and extension modules use other loading mechanisms. A distribution is a separately managed release/install unit with metadata. These identities are related but do not coincide.

Consider a file containing `value = 1` and `events = []`. On its first ordinary import in a fresh process, the import machinery finds an implementation, creates a module object, installs import-related attributes and executes the file in its dictionary. `ledger.value`, `vars(ledger)['value']` and `ledger.__dict__['value']` refer to the same namespace entry. Another module can bind the returned module object to its own local name. Mutating ledger.events changes the shared list; rebinding ledger.value changes an entry in ledger's namespace. Neither action edits the source file or distribution metadata.

The interpreter-specific module cache, `sys.modules`, maps fully qualified import names to module objects participating in import. Two ordinary imports of the same fully initialized cached name generally return the same object. That statement includes the cache key: loading the same file under two different names can create two module objects with separate globals. This is one reason executing a package file as `__main__` and also importing it by its package name can produce surprising duplicate state.

| Entity | Example | Owner and lifetime | Observation |
| --- | --- | --- | --- |
| Source artifact | `src/ledger/__init__.py` | Filesystem, until edited/deleted | Read file bytes or build archive |
| Module object | result of importing ledger | Referenced runtime object | `id(ledger)`, `type(ledger)` |
| Namespace | ledger.__dict__ | Associated with that module object | `vars(ledger)` |
| Cache binding | sys.modules['ledger'] | Mutable interpreter import state | Compare with the imported object |
| Distribution | `ledger-tools` version 0.1 | Installed dist-info metadata | importlib.metadata APIs |

The module-object experiment checks identity and namespace sharing with assertions. It does not assume a one-to-one mapping between distribution and import names. A distribution can install multiple top-level packages, a namespace can have portions supplied by different distributions, and an installed dist-info directory can exist while a wrongly built wheel lacks its intended package. Inspect metadata and importability separately.

A module's `__file__` is an origin-related attribute where applicable, not a universal existence requirement. Builtins can lack it; implicit namespace packages in the inspected version have a namespace loader and a None location. Code that blindly treats every module.__file__ as a real directory breaks for legitimate modules and non-filesystem loaders.

## 2. The load lifecycle: publish the object before running its body

The central import ordering is visible in `_load_unlocked` in `Lib/importlib/_bootstrap.py` at v3.12.3. The function obtains a module from `module_from_spec`, marks the spec as initializing, puts the object into sys.modules, and only then calls the loader's `exec_module`. This ordering permits recursive imports to find the object that is currently being initialized. It also means presence in the cache is weaker than successful completion.

`module_from_spec` offers a loader's `create_module` method an opportunity to supply the object. Returning None delegates ordinary object creation to importlib. `_init_module_attrs` then supplies attributes such as `__name__`, `__loader__`, `__package__`, `__spec__`, an appropriate package `__path__`, and location/cache information when the spec has a location. A loader that implements exec_module but omits the required create_module participation is rejected by this inspected implementation's protocol checks; inheriting the abstract loader's default method is the common minimal route.

The controlled meta-loader probe records the actual boundary ordering. Its finder recognizes only a private synthetic module name and declines all other names. Its create_module logs whether the name is cached, returns None, and its exec_module logs whether its object is already cached and whether the spec is initializing. On the captured run, create_module saw no entry and exec_module saw its own object with initialization in progress. A second import made no additional finder or execution calls. After deleting the cache entry, a third import created a different object while an earlier reference remained live.

| Phase | sys.modules[name] | Module namespace | What may fail |
| --- | --- | --- | --- |
| Before discovery | Absent | No new module object | Finder returns no spec or raises |
| After creation, before insertion | Absent | Import attributes initialized | create_module or attribute setup |
| During exec_module | New object present | Partially populated | Any module top-level operation |
| Successful completion | Initialized object | Body's resulting namespace | Later application operations |
| Failed new load | Failing entry normally removed | Old references/side effects can remain | Exception propagates to importer |

On an exception from execution, `_load_unlocked` tries to delete the failing module's cache entry and re-raises. Its finally block clears the initializing flag. That cleanup is not a transaction over all imports or side effects. A dependency loaded successfully before the failure may remain cached, and a file/network operation performed during initialization is not automatically undone.

The partial-cleanup experiment makes this visible without external services. Alpha imports a helper and appends a marker to its events list, then imports beta. Beta asks alpha for a name alpha has not yet bound. The resulting import error removes the unsuccessful alpha/beta loads, but helper remains cached with its marker. Retrying the import can repeat side effects. This is why top-level initialization should be deliberate, and why a failed import should not be treated as an operation that left the process unchanged.

This lifecycle is distinct from reloading. `importlib.reload(existing_module)` normally re-executes into the existing module's namespace. Old references, names not overwritten by the new execution and state held elsewhere may survive. Reload is useful in controlled development but does not reconstruct a process from a clean installation. The experiment establishes narrow namespace behavior rather than presenting reload as a general deployment or reset mechanism.

## 3. Discovery is a protocol with multiple delegation levels

A finder answers how a name could be loaded; a loader creates/executes the module. Their connecting data is a ModuleSpec. A spec identifies the name, loader, origin and package search locations, among other loading state. A filesystem pathname alone does not express all those decisions.

For an uncached top-level name, `_find_spec` iterates `sys.meta_path` and invokes a participating finder's find_spec(name, path, target). The top-level path argument is normally None. For a submodule, `_find_and_load_unlocked` first ensures the parent is imported, obtains the parent's `__path__`, and supplies that as the search context. A module without a package path cannot normally act as a dotted-name parent. Parent initialization can itself import the desired child, which is why the source rechecks the child cache after loading the parent.

`PathFinder` is the meta-path participant that handles path-based search. For top-level names it uses sys.path; for children it uses the parent's package path. For each string entry, it consults sys.path_importer_cache. A cache miss triggers sys.path_hooks, a sequence of callables that can accept or decline that path. A hook signals decline by raising ImportError. The first accepting hook returns a path-entry finder. If none accepts, PathFinder stores None for that path entry.

`FileFinder` is one common path-entry finder, not a synonym for all import machinery. It keeps directory-content state and configured suffix/loader associations. The retained implementation examines package initialization candidates, ordinary module suffixes and possible namespace directories. Native extension suffixes, source suffixes and bytecode suffixes can be associated with different loader implementations. Zip import and custom importers supply other paths; scanning for `.py` filenames is therefore an incomplete account of real import.

The custom path-hook probe installs a private `lab-memory://registry` entry and a hook that recognizes only that string. The returned finder supplies a spec for one private module, and a loader populates its answer. Re-importing after removing only the module cache entry executes the module again using the same cached path finder. Replacing the path-importer cache entry with None makes that path decline the name. Calling invalidate_caches removes relevant cache entries and allows the hook to be consulted again.

An observer may log imports caused by the observation machinery itself. In v3.12.3, PathFinder.invalidate_caches also imports MetadataPathFinder to invalidate its caches. A log containing csv or email queries during that step does not prove the user's target module depends on those modules; the instrumentation has an execution context too. Preserve the actual log instead of trimming it into a fictitious universal sequence.

### Source walkthrough: a dotted child import

1. `_find_and_load` checks the module cache and initialization state, using module locking when loading remains necessary.
2. `_find_and_load_unlocked` derives the parent name, imports the parent if needed, and gets the parent's package path.
3. `_find_spec` asks meta-path finders for a spec.
4. `PathFinder.find_spec` delegates through `_get_spec` over the chosen search path.
5. `PathFinder._path_importer_cache` reuses or constructs a path-entry finder using `_path_hooks`.
6. `FileFinder.find_spec` examines candidates and returns a loader-bearing spec or a provisional namespace portion.
7. `_load_unlocked` constructs, caches and executes the child.
8. `_find_and_load_unlocked` sets the successfully loaded child as an attribute of the parent.

The outline describes these located functions, not an assertion that every import passes through FileFinder. Builtin/frozen or custom meta-path finders can return a spec earlier. Hooks can execute arbitrary Python under the process's permissions; they are executable extension points, not passive configuration.

## 4. Four caches with different invalidation rules

A recurring debugging mistake is treating all import state as one cache. Use the cache's owner and key to identify which observation it can influence.

| State | Key | What it stores | What clearing it does not do |
| --- | --- | --- | --- |
| sys.modules | Fully qualified module name | Module object, or special None blocking entry | Does not erase other references or undo side effects |
| sys.path_importer_cache | Path entry | Path-entry finder, or None | Does not unload a module already returned from sys.modules |
| FileFinder directory cache | Candidate names within one directory | Directory entries and modification state | Does not replace already-created module objects |
| Source bytecode cache | Tagged filesystem `.pyc` path | Header and serialized code | Does not preserve live namespace values |

`sys.modules[name] = None` deliberately halts importing that name with ModuleNotFoundError in the inspected code. None in sys.path_importer_cache has a different meaning: that path currently has no accepting finder, so search can continue elsewhere. Removing a path entry's cached finder and removing a module's cached object are different operations with different consequences.

`importlib.invalidate_caches()` asks finders to refresh discovery-related state. It is appropriate when a program creates new importable files while retaining an interpreter. It does not mean “reload all Python code.” The invalidate-not-reload probe imports value 1, rewrites the source, invalidates finder caches and imports again. The same cached object still exposes 1. A subsequent explicit reload re-executes the source into that object and changes the value. A fresh process would instead start with no such module object.

Avoid a diagnostic that simultaneously deletes every pycache file, edits sys.path, removes sys.modules entries and reinstalls the project. It may appear to fix the symptom while leaving the cause unknown. First identify whether the wrong thing is an origin, a discovery result, a code object or live namespace state. Then change one owning layer and predict what should be affected.

Concurrency adds module locks and initialization coordination. An ordinary single-thread import cache diagram omits these. The pinned `_find_and_load` implementation uses `_ModuleLockManager` and an initialization check; simply adding a dictionary entry is not a complete custom concurrent import implementation. This companion's filesystem simulator intentionally models a narrower subset. Actual hook/load lifecycle experiments supply evidence of real execution without pretending to emulate every lock or race.

## 5. Regular and namespace packages: search candidates have different strength

A package is a module with a child-search path. A regular package is usually established by an initializer such as `__init__.py`. An implicit namespace package can aggregate portions from multiple path roots without an initializer. Treating every directory without __init__.py as unimportable loses this mechanism; treating it immediately as the winning package loses precedence behavior.

Suppose two search roots contain a/acme/one.py and b/acme/two.py, with no acme initializer in either. A path-based top-level search accumulates both acme directory portions. PathFinder constructs a namespace spec with no ordinary loader and dynamic namespace path machinery. Importing acme.two subsequently searches the aggregated portions and finds b's module.

Now put `b/acme/__init__.py` in the second root. The later regular package's loader-bearing spec wins over namespace portions collected from the earlier root. Its package path normally contains b/acme, so a/acme/one.py is not automatically a child of this regular package. The first namespace directory was a provisional portion, not a final winner that prevented further search.

The measured namespace-precedence probe records the initial NamespaceLoader, both portions and the child origin. It then creates b's initializer and demonstrates that an ordinary repeated import still returns the cached namespace object. Only after clearing this controlled package's cache entries and invalidating discovery caches does a new import choose the regular package. Attempting acme.one then fails because the regular package's path excludes a's portion.

This combines three separate principles: namespace aggregation, regular-package precedence and runtime cache lifetime. Keep them separated while testing. If the source tree changes but the interpreter still uses an old package object, the disk tree alone does not tell you how the next child import will resolve.

A regular package can execute code that mutates its __path__, and custom finders can synthesize packages unrelated to directories. Namespace paths can also respond to parent-path changes. Those mechanisms require inspecting the actual object/spec and runtime state. The browser simulator states its narrower path-based rules, while this module's probes operate through real importlib.

## 6. Absolute names, relative resolution and from-import bindings

An absolute import identifies a module name beginning at the import system's top level. It does not mean an absolute filesystem pathname. A relative import expresses a package-relative module name and a level. Its prerequisite is package context, usually derived from __package__ and __spec__.parent. The text `from .sibling import value` cannot be resolved merely by knowing which directory contains the script.

In v3.12.3, `_resolve_name(name, package, level)` splits the package context by the requested level and forms an absolute module name. `_sanity_check` rejects relative requests without a known parent package or with invalid argument types. A request beyond the package root fails before filesystem discovery can satisfy it. These are name-resolution errors, distinct from a resolved absolute name that simply has no candidate.

`import pkg.tool` loads the requested hierarchy and binds the top-level name pkg in the importing namespace unless an alias changes the statement's binding. `import pkg.tool as tool` binds the requested module object under tool. `from pkg import tool` first obtains pkg, then can use its existing attribute or attempt a submodule import through from-list handling. `from pkg.tool import value` binds the value currently obtained from the module; it does not install a live forwarding expression to the module attribute.

The from-import-binding probe demonstrates this precisely. After importing binding and separately binding its value into the caller, rebinding binding.value leaves the caller's earlier value binding unchanged. If the original value were a mutable list and both names still referred to that list, mutations would be shared. Rebinding a namespace entry and mutating a referenced object are different operations even when import is how the reference was obtained.

Star imports add __all__ and namespace-copying behavior and are intentionally excluded from the small browser import model. `_handle_fromlist` in the pinned source handles missing attributes, possible child imports, __all__ recursion and selected ModuleNotFoundError cases. Its control flow explains why a from-import cannot be modeled accurately as “always append the requested name and import that file.” An existing nonmodule attribute may already satisfy the request.

### Controlled prediction

Before running the launch-context experiment, predict which metadata value lets `from .sibling import VALUE` resolve. Then change only the launch mode: run the same file directly and with `-m`. Do not “fix” it by patching sys.path first. The point is to distinguish package-name context from search locations, then decide which launch interface the application should support.

## 7. Direct script execution and `-m` establish different module context

When a file is executed directly as a script, its execution namespace is normally __main__, __spec__ is normally None, and package context is absent. The script's containing directory is normally the first search location unless safe/isolated launch settings change this. A file physically inside a package directory can still lack package execution context when launched this way.

`python -m entrypkg.tool` asks import machinery to locate a module by name, then executes its code as __main__ while preserving the located module's spec/package context. The package initializer can run as part of locating the target. The package context supports relative imports. Execution under __main__ does not imply that every import cache binding or duplicate-import scenario behaves exactly like a normal import under entrypkg.tool.

| Observed field in the controlled example | Direct path | `-m entrypkg.tool` |
| --- | --- | --- |
| __name__ | __main__ | __main__ |
| __package__ | None | entrypkg |
| __spec__.name | No spec | entrypkg.tool |
| sys.path[0] | entrypkg directory | launch working directory |
| Relative sibling import | Fails for absent package context | Resolves to sibling value |

This table summarizes the specific measured pair. Exact paths and Python version remain in the command record. A frozen executable, embedded interpreter or special runner can establish different context, so the ordinary CLI example is not a universal statement about all ways Python code can execute.

There is an engineering decision here: provide a supported command, a module entry point or an installed console script, and test that interface from outside the source checkout. A development-only “run this nested file” habit can hide package-context mistakes. Adding both import-path mutations and relative-import fallback branches can make a program work accidentally in several modes while leaving duplicated state and unclear ownership.

The pair of experiments uses the identical tool.py and only changes how it is launched. It records metadata before attempting the relative import, catches the expected direct-mode ImportError as an observed result, and asserts that module mode imports the sibling successfully. This is stronger evidence than a directory diagram because it observes the exact context that CPython supplied.

## 8. Source, cached code and extension modules use different loading paths

For a normal source module, SourceFileLoader inherits operations that find its filename, read data and obtain a code object. `_LoaderBasics.exec_module` obtains that code and executes it in the module dictionary. SourceLoader.get_code attempts suitable bytecode-cache reuse, falls back to reading/compiling source when necessary, and may write a refreshed cache. These operations are not part of the OS ELF loader.

A bytecode-only module uses a sourceless loader with its own layout/validation rules. The presence of an orphaned tagged file inside __pycache__ does not mean the normal source-loader path will import it after its .py source is removed. Legacy adjacent `.pyc` cases and source-associated tagged caches are different search situations. Inspect the candidate filename and loader rather than generalizing from “Python can execute bytecode.”

A native extension module is commonly a shared object with a supported extension suffix. ExtensionFileLoader invokes low-level dynamic-creation/execution operations implemented through `_imp`. The operating-system loader then participates in mapping native code and resolving dependent symbols/libraries. A source file and extension file can therefore fail at different boundaries: syntax/compilation, interpreter ABI, architecture, missing shared library or extension initialization.

A compatible wheel tag is an installation-selection assertion, not proof that a particular extension's initialization will succeed. Conversely, an ImportError mentioning a native shared library cannot be repaired merely by deleting a .pyc. Follow the actual loader's input and error path. The broader package laboratory measures native extension build/import separately; this imports module does not invent an extension trace.

Frozen and builtin importers may provide modules before PathFinder ever examines filesystem entries. A local filename cannot override every builtin simply by sitting first on sys.path. When investigating shadowing, choose a path-based source module and inspect its spec/loader/origin. The example local json.py is useful specifically because its candidate behavior differs from a builtin-name assumption.

## 9. Bytecode caches: a header policy plus serialized code, not saved globals

A `.pyc` is a filesystem artifact containing validation information and a marshalled code representation. It does not contain the live module object or the values produced by the previous module execution. In a fresh process, even reuse of a valid code cache still requires constructing/executing module state when imported. sys.modules caching can avoid execution within one process; a .pyc normally avoids source parsing/compilation across processes. These are different savings.

The inspected SourceLoader.get_code reads the cache, classifies its header, interprets the flags and obtains the payload after the 16-byte header. Timestamp mode validates source modification time and size. Hash mode can validate a source hash depending on its checked/unchecked setting and the interpreter's `--check-hash-based-pycs` policy. If validation fails with one of the handled cache errors, the loader falls back to compiling source. It does not normally expose an invalid cache as a mysterious user syntax result.

| Header region | Meaning in the modeled CPython cache format |
| --- | --- |
| Bytes 0–3 | Interpreter bytecode magic number |
| Bytes 4–7 | Flags distinguishing timestamp/hash policies |
| Bytes 8–15, timestamp mode | Source timestamp and size fields |
| Bytes 8–15, hash mode | Source-hash field |
| Bytes 16 onward | Serialized code representation |

The bytecode-modes probe deliberately avoids sleeps. It compiles source with VALUE 1, changes it to same-size VALUE 2, and restores an identical controlled source mtime. Timestamp validation therefore has insufficient evidence of the change and can reuse the old code. A default checked-hash cache detects changed bytes and recompiles. An unchecked-hash cache can retain the old code under the default policy, while the always policy forces source-hash checking. The never policy suppresses checking even for the checked-hash cache in this controlled test. Each subcase records its actual result and header flags.

This is a designed counterexample, not a recommendation to preserve stale timestamps or disable validation. It identifies precisely what evidence a cache policy uses. Real build/extraction systems that preserve timestamps or rapidly rewrite same-size files can make this distinction relevant. Use controlled py_compile invalidation modes to inspect it, not unexplained blanket deletion of all caches.

The cache tag in __pycache__ separates interpreter/optimization cases. `-B` or PYTHONDONTWRITEBYTECODE suppresses writing caches; it does not mean sys.modules stops caching or that reading an existing suitable cache is universally forbidden. `cache_from_source` supplies the current tagged path for a source filename. Cache bytes are implementation/version-specific and must not be treated as a portable language-level serialization format.

The sourceless-cache-layout probe also verifies the orphan-cache distinction on the measured runtime: after removing the source, a tagged cache left in __pycache__ is not found by the ordinary module search; moving those controlled bytes to an adjacent orphan.pyc makes the sourceless loader path available. The dont-write-is-not-dont-read probe starts with an otherwise valid timestamp cache, changes same-size source while preserving mtime and runs with -B. It records reuse of the cached value with cache writing disabled. These are controlled observations of two distinct loader policies.

The `marshal` payload is not a safe interchange format for untrusted data. This experiment only examines files it created. The app's archive/source viewers show retained evidence and never execute uploaded bytecode. Correctly labeling a simplified visualization does not justify loading arbitrary binary code just to make an interaction feel more realistic.

## 10. Startup path construction: executable configuration before application imports

The initial module search path is constructed from launch mode, interpreter configuration and installation landmarks. Ordinary script launch, `-c`, module launch and interactive mode do not necessarily supply the same first entry. PYTHONPATH can add entries, the standard library and extension directories have their own locations, and site processing normally adds environment/site directories. Runtime code can subsequently mutate sys.path, so inspect the live value rather than reconstructing it only from a shell prompt.

The v3.12.3 getpath.py source is executed through CPython's path-configuration machinery with supplied helper operations and configuration values. It is not a user-facing module that you should import and call as if it were an ordinary path utility. It examines executable/base information, environment overrides and landmarks. A pyvenv.cfg home entry can identify the base installation needed to find the standard library while site.py later establishes environment prefixes in this version.

| Launch/configuration input | Causal effect to investigate | Common mistaken inference |
| --- | --- | --- |
| Script pathname | Usually places script directory first | Working directory must always be first |
| `-m` | Locates named module and normally uses cwd first | It is identical to executing its .py path |
| `-c` / interactive | Empty search entry can denote current directory | The empty string means no directory |
| PYTHONPATH | Adds search locations when honored | It installs a distribution or updates metadata |
| `-E` | Ignores Python environment variables | It disables all site processing |
| `-S` | Suppresses automatic site processing | It disables every import cache |
| `-I` | Isolated launch restrictions including unsafe path/env behavior | It is synonymous with -S |

An empty string in sys.path is resolved as the current directory for path-based discovery. PathFinder's source handles a missing current directory carefully and avoids caching that particular failure. Changing cwd within one process can therefore alter what an empty entry denotes. An absolute path entry continues to denote that path; confusing the two can produce a misleading “works only after cd” diagnosis.

Use the identity and venv startup records to establish the selected executable, prefixes, scheme and path. For environment-variable comparisons, isolate subprocess environments and record the exact flags. The experiment launcher removes inherited Python path/home overrides so a caller's unrelated workspace settings cannot silently supply the test module.

## 11. Site processing and `.pth` are executable startup behavior

`site` is standard-library startup code that adds site-specific directories and customization. It is not a package installer. In v3.12.3, site.main removes duplicate paths, performs venv handling, establishes user/system site locations and runs optional sitecustomize/usercustomize hooks according to its policy. Ordinary application source can therefore begin after site-related code has already executed.

`addsitedir` adds a chosen directory and processes eligible .pth files there in sorted filename order. `addpackage` skips comment/blank lines, executes a line starting with import plus space/tab, and otherwise treats a line as a path relative to that site directory. Existing path locations are appended if not already known. A .pth path line is not a requirement declaration; a nonexistent target is not made importable merely because its text appears there.

Executable .pth lines execute under the process's normal permissions before the application statement. Their effects can include modifying import paths/hooks or process-global state. This explains how one class of editable installation can expose a source tree without CPython reading pyproject.toml. The installer placed a startup mechanism where site processes it; startup then adjusts how import resolves names.

The actual `.pth` experiment creates a private venv without pip, obtains its purelib location from that interpreter and asserts the location lies inside the temporary venv before writing anything. It writes one absolute path line to a temporary module root and one import line setting a private marker on sys. A new normal process observes both the appended path and marker before its `-c` body reports state. A `-S` process observes neither. A `-I` process still processes the selected environment's site in the measured 3.12.3 run, demonstrating that isolated mode and no-site mode differ.

| Operation | Automatic? | What it proves |
| --- | --- | --- |
| Put .pth in an arbitrary cwd directory | No general automatic processing | A .pth is not a universally interpreted path file |
| Site processes an installed site-packages .pth | Normally during startup | Installer-created startup inputs can affect imports |
| Call site.addsitedir explicitly | Program-controlled processing | Application code can request a specific site-style addition |
| Use `-S` | Suppresses automatic site import | Changes this startup phase; not a complete process sandbox |

A malformed executable line can print a startup error and cause the remainder of that .pth file to be ignored in the inspected implementation. It does not necessarily prevent every later site file or the entire interpreter from starting. Error recovery belongs to the actual consumer. Treating every startup warning as fatal, or treating startup continuation as proof of an intact editable installation, both lose information.

The pth-line-error probe explicitly invokes site.addsitedir on a private directory containing a path line, a successful executable line, a failing executable line and a final path line. Earlier additions/side effects remain; the final line is skipped; stderr records the line failure and the interpreter continues. This measures the partial-processing behavior rather than assuming the entire file is atomic.

The recipe never writes a .pth into system Python, the user's home site or the course environment. That boundary matters because an executable startup artifact is persistent behavior, not a harmless text note. Inspect an unfamiliar installed .pth as code/configuration and explain who placed it there before relying on it.

## 12. A venv is a set of files plus a startup convention

The standard-library venv module is executable Python code. `python -m venv ENV` invokes its environment builder. In the pinned EnvBuilder.create sequence, it normalizes the target path, creates a context/directory structure, writes configuration, sets up the interpreter, optionally bootstraps pip, installs activation scripts and runs post-setup handling. The context carries calculated paths rather than pretending the environment is a separate operating system.

On a conventional POSIX layout, expect bin/, lib/pythonX.Y/site-packages, include-related paths and pyvenv.cfg. Interpreter setup chooses links or copies according to platform/options. The main environment executable can be a symlink to a base executable, while additional python/python3/python3.X names point at the environment's executable. A symlink resolving to the base binary does not imply the invoked environment path and startup prefixes are ignored.

`pyvenv.cfg` records home, include-system-site-packages, version and other builder information. Its home value identifies the base Python location; it is not the path where every third-party package should be installed. include-system-site-packages controls whether base site packages are exposed during site processing. It does not create a filesystem jail or prevent arbitrary code from reading the base installation.

| Artifact | Created/consumed by | Purpose |
| --- | --- | --- |
| pyvenv.cfg | venv builder / startup machinery | Identify base and environment policy |
| bin/python | venv builder / OS executable launch | Invoke Python through environment location |
| environment site-packages | venv/sysconfig / installers and import startup | Environment-specific third-party installation |
| activation script | venv builder / current shell | Modify shell lookup and prompt state |
| console wrapper | installer / OS and interpreter | Select interpreter and call installed entry point |

`with_pip` invokes ensurepip unless disabled. Ensurepip bootstraps pip using the interpreter's bundled artifacts; it is distinct from asking PyPI for the newest pip. In Python 3.12, setuptools is no longer a core venv dependency. An environment can therefore be valid while a requested build backend is not available without provisioning. Build-system requirements solve a different availability problem from environment creation.

The probe intentionally uses --without-pip so its import/startup observations do not depend on network or a particular bundled pip. It records pyvenv.cfg, executable link status, resolved executable and file entries. Other lifecycle experiments install a backend into disposable environments when actual build/install behavior is under examination. This separation makes the prerequisites visible rather than silently relying on the assistant's global tools.

### What a venv shares with the host, measured

Record `namespaces-venv-vs-host` (`evidence/gap-probes.json`) starts the venv's `bin/python` and the base `/usr/bin/python3.12` the same way, each with `PYTHONPATH=/tmp/injected-by-env`, and reads `/proc/self/ns/*`, the user ID and `sys.path`. Both processes report the same `pid`, `mnt`, `net`, `uts`, `user`, `ipc` and `cgroup` namespace inodes, the same `/proc/self/cgroup` line and the same user ID; only `sys.prefix` differs. `PYTHONPATH` reaches both `sys.path`. A venv changes which interpreter configuration and site-packages directory a process uses. It does not give the process its own process table, filesystem view, network stack or user, which is what a container runtime arranges by creating new namespaces (and usually cgroups) before the program starts. Code in a venv can read and write anything its user can.

## 13. Prefixes, venv detection and the 3.12/3.14 boundary

`sys.executable` describes the selected executable path as initialized for the runtime. `sys.prefix` and sys.exec_prefix identify installation prefixes used for the active environment; sys.base_prefix and sys.base_exec_prefix retain base installation prefixes. Comparing active and base prefixes is a useful recognized-venv test in the applicable startup mode. The shell variable VIRTUAL_ENV alone is insufficient because activation is optional.

The pinned getpath.py looks for pyvenv.cfg near the invoked executable when higher-priority home/path overrides do not suppress this detection. It reads the home entry to find base installation paths. Its source contains commented-out early prefix reassignment for the environment. In **3.12.3**, site.venv reads configuration near the executable, assigns sys.prefix/sys.exec_prefix to the environment site prefix, adds its site-packages and adjusts user/system site policy. This source ownership explains the effect of suppressing site.

The actual probe launches a venv interpreter directly with and without -S. On the measured 3.12.3 debug runtime, the normal launch reports the environment prefix and a different base prefix; -S reports base prefixes and omits the environment's site additions. That is recorded runtime evidence for the separately built 3.12.3 interpreter, directly matching the pinned source walkthrough. It is not evidence that every future version follows the same phase ordering.

Since Python **3.14**, the documented prefix assignment to a pyvenv.cfg environment moved into path initialization, so -S no longer controls that prefix change in the same way. Keep the two claims separate: location of site-packages processing and location of prefix assignment. A latest-documentation example using -S can otherwise appear to contradict the learner's 3.12 interpreter for a legitimate version reason.

| Question | Evidence to inspect |
| --- | --- |
| Which executable was selected? | sys.executable, shell command resolution |
| Which binary does a symlink resolve to? | realpath/readlink; this alone does not decide prefixes |
| Where is the active installation scheme? | sysconfig.get_paths on that interpreter/mode |
| Is automatic site enabled? | sys.flags.no_site and actual site additions |
| Is the environment prefix recognized in this version/mode? | Active/base prefix pair and exact Python version |
| Why did a `.pth` run? | Site startup path and installed file location |

When debugging, retain command-line flags and relevant environment overrides with the prefix output. Printing only `sys.prefix != sys.base_prefix` without launch context can erase the version-sensitive mechanism the experiment was intended to explain. A directory named .venv is not proof that any particular Python process is using it.

## 14. Activation modifies shell state; wrappers select an interpreter

Sourcing an activation script executes shell code in the current shell. A typical POSIX activation script records prior shell state, adjusts PATH to prefer the environment's bin directory, sets VIRTUAL_ENV, changes prompt information and clears relevant command lookup caches. The implementation details depend on the generated shell-specific script. Executing it in a child shell cannot retroactively change the parent shell's environment.

An explicitly invoked `/path/to/env/bin/python` can use the environment without activation. Conversely, an apparently activated prompt can coexist with a wrong selected Python if the activation text contains stale paths, another shell construct intercepts the command, or lookup state differs from the user's assumption. Inspect `type -a python`, sys.executable and the prefix pair. Prompt text is a presentation effect; command selection and interpreter initialization are separate observations.

A POSIX console wrapper normally begins with a shebang referencing an interpreter path and then imports/calls the entry-point target. The OS processes that interpreter directive before the wrapper's Python imports. Moving the environment can leave the shebang pointing to a nonexistent old location even when directly invoking the moved interpreter still works. Editing one activate line cannot update every wrapper and installed path reference.

The relocation probe demonstrates exactly which claim it establishes. It creates an environment, captures generated activation text, renames the temporary environment directory and invokes the moved interpreter explicitly. It then sources the moved activation file inside a subprocess shell. VIRTUAL_ENV still names the old directory; PATH preference points there; command lookup can fall through to a different existing Python. Its final sys.executable/prefix output identifies the actual selected runtime. This was the learner's earlier failure class, reproduced without touching their real directory.

The environment may also contain editable-install paths, native-extension dependencies or tooling references tied to a source location. A broad “search and replace .venv” repair is not a reproducibility strategy. Recreate at the final intended path from declared/recorded inputs, verify the chosen interpreter and run an import/CLI test outside the checkout. Keep observations from the old broken environment if they are needed to explain the failure before cleanup.

A venv does not isolate the Linux kernel, network, arbitrary environment variables, filesystem permissions, system compilers or native shared libraries. Containers add OS-level resource/filesystem/process-visibility mechanisms but still have their own boundary and host-kernel assumptions. The decision is driven by what must be controlled: Python dependency lookup, system library availability, process isolation or deployment packaging. Calling all these mechanisms “an isolated environment” without identifying the boundary makes failures harder to reason about.

## 15. Ubuntu's python3.12 layer: what the learner's interpreter adds to upstream 3.12.3

Sections 10 to 14 cite upstream CPython v3.12.3, and their measured probes ran on a separately built upstream 3.12.3. The learner runs `/usr/bin/python3.12` from Ubuntu's `python3.12 3.12.3-1ubuntu*` packages, which Linux Mint 22 also uses. The orig tarball of that package is byte-identical to python.org's 3.12.3, but its patch series changes `site.py`, `sysconfig.py`, `venv/__init__.py`, the POSIX `activate` template, `ensurepip/__init__.py` and `importlib/_bootstrap_external.py` (see `sources/ubuntu-python3.12-3.12.3-1ubuntu0.18/patch-impact.json`). The `installed-equals-patched` record checks that the files on the capture host are byte-identical to the retained patched copies, so the line numbers below are the lines that run.

| Evidence kind | What it covers here |
| --- | --- |
| Source-code inspection | Retained patched files under `sources/ubuntu-python3.12-3.12.3-1ubuntu0.18/patched/Lib/`, the six retained patches, and Debian's pip 24.0 files under `sources/pip-24.0-debian/` |
| Measured execution | `evidence/ubuntu-env.json`, from `python3 experiments/ubuntu_env.py` on Ubuntu 24.04.5 (container), python3.12 3.12.3-1ubuntu0.18, python3-pip 24.0+dfsg-1ubuntu1.3 |
| Unverified | The same behaviour on the learner's Linux Mint 22 machine. Mint uses Ubuntu's noble packages, but no capture from Mint is in this repository |

### Site directories: dist-packages, and three of them

Upstream `site.getsitepackages()` returns `{prefix}/lib/python3.12/site-packages`. Ubuntu's `site.py` (patched lines 375 to 401) returns, for the prefix `/usr`:

1. `/usr/local/lib/python3.12/dist-packages`: where a non-Debian installer writes by default.
2. `/usr/lib/python3/dist-packages`: where Debian packages (`python3-*`) install, shared by every Python 3 version.
3. `/usr/lib/python3.12/dist-packages`: listed, but not present on the capture host, so `site` does not add it to `sys.path`.

The measured `system-paths` record shows exactly these three, and `sys.path` ends with the two that exist. `/usr/lib/python3.12/site-packages` is not on the path at all. Inside a venv, the same function first appends `lib/python3.12/site-packages` under the venv prefix (line 387, `is_virtual_environment`), then the three Debian-style names under that prefix. Only `site-packages` exists in a venv, so only it reaches `sys.path` (`venv-paths`).

With `--system-site-packages`, `/usr` is also a prefix. Line 387 is evaluated per call, not per prefix, so `/usr/lib/python3.12/site-packages` is also listed for `/usr`. The measured `venv-system-site-path` record shows eight candidates and four real `sys.path` additions: the venv's `site-packages`, then `/usr/local/lib/python3.12/dist-packages` and `/usr/lib/python3/dist-packages`. That order is why a package installed in the venv shadows a Debian copy, and why removing it from the venv exposes the Debian one again.

### Install schemes: posix_local, deb_system and venv

`sysconfig` decides where an installer writes, separately from where `site` reads. Ubuntu adds two schemes (patched lines 40 and 52) and changes `_get_preferred_schemes` (lines 308 to 331):

| Condition | `get_default_scheme()` | `purelib` | `scripts` | Record |
| --- | --- | --- | --- | --- |
| System interpreter | `posix_local` | `/usr/local/lib/python3.12/dist-packages` | `/usr/local/bin` | `system-paths` |
| System interpreter, `DEB_PYTHON_INSTALL_LAYOUT=deb` (set by Debian package builds) | `deb_system` | `/usr/lib/python3/dist-packages` | `/usr/bin` | `system-paths-deb-layout` |
| Inside a venv | `venv` (line 341 returns it before the Debian branch runs) | `{venv}/lib/python3.12/site-packages` | `{venv}/bin` | `venv-paths` |

Upstream's `posix_prefix` scheme is still defined and still returns `/usr/lib/python3.12/site-packages`, a directory that is not on `sys.path`. A tool that asks for `posix_prefix` by name instead of the default scheme would install somewhere this interpreter never imports from. pip 24.0 asks for the default scheme, so this does not happen with Ubuntu's own pip; it is a counterexample to the claim that "the scheme name does not matter".

### PEP 668: the EXTERNALLY-MANAGED marker

`libpython3.12-stdlib` installs `/usr/lib/python3.12/EXTERNALLY-MANAGED` (copy in `installed/EXTERNALLY-MANAGED`). The file is data. Nothing in CPython reads it; pip does. The chain in Debian's pip 24.0:

1. `commands/install.py` line 275 computes `installing_into_current_environment`: false when `--dry-run` is combined with `--report`, or when `--root`, `--target` or `--prefix` is given.
2. Line 285 calls `check_externally_managed()` unless `--break-system-packages` (or `PIP_BREAK_SYSTEM_PACKAGES`) is set.
3. `utils/misc.py` line 639 returns early when `running_under_virtualenv()` is true, which `utils/virtualenv.py` line 19 decides by `sys.prefix != sys.base_prefix`. Otherwise it looks for `EXTERNALLY-MANAGED` in `sysconfig.get_path("stdlib")` and raises `ExternallyManagedEnvironment` with the file's `Error=` text.
4. `commands/uninstall.py` line 98 makes the same check, before pip looks up whether the named distribution is installed.

| Command on `/usr/bin/python3.12` (all dry runs, `--no-index`) | Exit | Record |
| --- | --- | --- |
| `pip install --dry-run WHEEL` | 1, `externally-managed-environment` | `pep668-blocked` |
| `pip install --dry-run --report FILE WHEEL` | 0 | `pep668-report-exemption` |
| `pip install --dry-run --target DIR WHEEL` | 0 | `pep668-target-exemption` |
| `pip install --dry-run --break-system-packages WHEEL` | 0 | `pep668-override-flag` |
| `PIP_BREAK_SYSTEM_PACKAGES=1 pip install --dry-run WHEEL` | 0 | `pep668-override-env` |
| `pip uninstall -y lab-not-installed-xyz` | 1, `externally-managed-environment` | `pep668-uninstall` |
| The same install from inside a venv | 0 | `venv-pip-not-blocked` |

So `--dry-run` alone is not an exemption: the check runs before resolution. The block depends on two facts at once: the interpreter is not in a venv, and its stdlib directory has the marker. Deleting the marker or passing `--break-system-packages` removes the check, not the reason for it. pip would then write into `/usr/local/lib/python3.12/dist-packages`, which comes before `/usr/lib/python3/dist-packages` on `sys.path`. A pip-installed `requests` would therefore shadow the Debian `python3-requests` for every system tool that imports it, without either package manager knowing about the other.

### ensurepip is disabled for the system interpreter, and venv takes pip from /usr/share/python-wheels

`ensurepip-disabled.diff` adds `_ensurepip_is_disabled_in_debian_for_system()` (patched `ensurepip/__init__.py` line 10) and calls it first in `_bootstrap` (line 178). It returns early in a venv; otherwise it prints a message and exits with status 1. The `ensurepip-system` record ran `python3.12 -m ensurepip --root TMP`: exit 1, the Debian message, and `TMP` was never created.

Inside a venv the same code runs, but returns early, and `_get_packages()` (line 87) finds pip. The wheel does not come from `ensurepip/_bundled`, which the Ubuntu package does not ship (`bundled_wheels_dir_exists` is false). The build sets `WHEEL_PKG_DIR=/usr/share/python-wheels/`, an upstream configure option, and line 98 uses that directory only if every bundled project is found there. The `venv-ensurepip-source` record reports `wheel_path: /usr/share/python-wheels/pip-24.0-py3-none-any.whl` from the `python3-pip-whl` package. So the pip in a new venv is Debian's 24.0 wheel, not upstream 3.12.3's bundled 24.0 wheel and not the newest pip from PyPI. Upgrading `python3-pip-whl` with apt changes the pip that the next `python3.12 -m venv` seeds.

The ensurepip directory is in the `python3.12-venv` package, not in `libpython3.12-stdlib`. When it is missing, upstream venv would fail with a `CalledProcessError` from `ensurepip`. Ubuntu's `_setup_pip` (patched `venv/__init__.py` line 358) catches it, checks for `ensurepip/__main__.py` and prints "apt install python3.12-venv". This case is Source-code inspection only: the capture host has `python3.12-venv` installed, and removing a system package is outside what the experiment may do.

### activate quoting: CVE-2024-9287

Upstream 3.12.3's `replace_variables` substitutes the venv path into `activate` with `str.replace`, inside double quotes: `export VIRTUAL_ENV="__VENV_DIR__"`. A directory name containing `$(...)` is then executed by the shell that sources `activate`. Ubuntu's `CVE-2024-9287.patch` (patched `venv/__init__.py` lines 406 to 451) quotes each value with `shlex.quote` and removes the double quotes from the template (patched `activate` line 45).

The experiment creates a venv whose directory name contains `$(touch PWNED)` and sources `activate` in a clean bash from an empty directory:

| Template | `VIRTUAL_ENV` line | After `source activate` | Record |
| --- | --- | --- | --- |
| Ubuntu patched (generated by `python3.12 -m venv`) | `export VIRTUAL_ENV='/tmp/.../env $(touch PWNED) x'` | `VIRTUAL_ENV` keeps the literal text; no `PWNED` file | `activate-patched-source` |
| Upstream 3.12.3 text substitution | `export VIRTUAL_ENV="/tmp/.../env $(touch PWNED) x"` | `touch` ran, `PWNED` exists, and `VIRTUAL_ENV` became `/tmp/.../env  x` | `activate-upstream-source` |

The upstream row reconstructs the template by reversing the CVE patch's `activate` hunk on the retained patched file, then applies upstream's unquoted `str.replace`. It runs the reconstructed text, not an unpatched venv builder. The lesson for diagnosis: an `activate` script is generated shell code, and two interpreters with the same version string can generate different code.

### sys.path[0] by launch mode, measured on the system interpreter

The `sys-path0` record runs a probe from a directory that is not the script's directory:

| Launch | `sys.path[0]` |
| --- | --- |
| `python3.12 DIR/show.py` | `DIR` (the script's directory, absolute) |
| `python3.12 -c ...` and `python3.12 -` (stdin) | `''`, the current directory, resolved at each lookup |
| `python3.12 -m show` from `DIR` | `DIR` as an absolute path, fixed at startup |
| `-P` with a script or `-c` | nothing prepended: `sys.path[0]` is `/usr/lib/python312.zip` |
| `-I` with a script | the same as `-P` (`-I` implies `-P`), and `sys.flags.isolated` is 1 |
| `-P -m show` from `DIR` | `No module named show`, exit 1 |

The last row is the counterexample to "`-m` finds modules in the current directory": it does so only because `-m` prepends the current directory, and `-P` removes that entry. These are upstream behaviours that Ubuntu does not patch; measuring them on `/usr/bin/python3.12` checks that the upstream table in section 10 holds for the learner's interpreter.

### The same import from two directories, measured

`experiments/gap_probes.py` records `import-cwd-*` and `import-script-outside` (`evidence/gap-probes.json`, Measured execution, ASSISTANT_RUN) put `helper.py` and `app.py` (which runs `import helper`) in `proj/` and start the system interpreter five ways:

| Command | Working directory | `sys.path[0]` | Result |
| --- | --- | --- | --- |
| `python3.12 -c 'import helper'` | `proj/` | `''` | imports `proj/helper.py` |
| `python3.12 -c 'import helper'` | parent of `proj/` | `''` | `ModuleNotFoundError: No module named 'helper'`, exit 1 |
| `python3.12 proj/app.py` | parent | `'<tmp>/proj'` | imports `proj/helper.py` |
| `python3.12 -m app` | parent | not reached | `No module named app`, exit 1 |
| `python3.12 -m app` | `proj/` | `'<tmp>/proj'` | imports `proj/helper.py` |

The same `import helper` line succeeds or fails depending on two inputs that are not in the source file: how the interpreter was started and where it was started. A script puts its own directory first, so its sibling modules are found from any working directory. `-c` and `-m` put the working directory first, so they find sibling modules only from that directory. The usual fix for code meant to run from anywhere is to install it (or run it with `-m` from the project root) rather than to rely on the working directory.

### Missing path entries and unwritable caches

`/usr/lib/python312.zip` is on `sys.path` but does not exist. The `system-path-entries` record shows `sys.path_importer_cache` holding `None` for it after startup: `PathFinder._path_importer_cache` tried each hook, none accepted the path, and `None` is cached so later imports skip it without calling the hooks again. Every existing directory maps to a `FileFinder`. Creating the zip file later would not be noticed until that `None` entry is removed or `importlib.invalidate_caches()` is called, which in 3.12.3 deletes `None` entries and relative-path entries (`PathFinder.invalidate_caches`, `_bootstrap_external.py` lines 1439 to 1446).

The `pyc-unwritable` record imports a module from a root-owned directory as the unprivileged user `nobody`. The import succeeds and `__cached__` still names `__pycache__/leaf.cpython-312.pyc`, but no `__pycache__` directory is created: `SourceFileLoader.set_data` (`_bootstrap_external.py` lines 1212 to 1241) catches the `OSError` from creating the directory, logs it only under `-v`, and returns. `__cached__` is where the cache would be, not proof that it exists. The same import as root (`pyc-writable-root`) writes the file. For the same reason Debian compiles packaged modules when the package is installed: `python3-distro`'s `postinst` runs `py3compile -p python3-distro`, and `/usr/lib/python3/dist-packages/distro/__pycache__/` holds the result. Without that step every normal user would recompile those modules on every start.

### Debian-installed distributions have no RECORD

The `system-dist-info` record lists the distributions under `/usr/lib/python3/dist-packages`. Every `.dist-info` there has `INSTALLER` set to `debian` and no `RECORD` file, and several are old-style `.egg-info` directories. For all of them `importlib.metadata.distribution(name).files` is `None`.

pip uses `RECORD` to know which files to delete. Debian's pip 24.0 `req/req_uninstall.py` raises `UninstallationError` when it is missing and adds the `INSTALLER` text as a hint. Two measured cases, both inside temporary venvs so nothing on the system could be removed:

| Case | Result | Record |
| --- | --- | --- |
| A dist-info with `INSTALLER` = `debian` and no `RECORD`, created inside a venv | Exit 1: `Cannot uninstall labdebianlike 1.0, RECORD file not found. Hint: The package was installed by debian.` The module file stays | `uninstall-no-record` |
| `pip uninstall -y distro` from a `--system-site-packages` venv, where `distro` is Debian's copy in `/usr/lib/python3/dist-packages` | Exit 0 with `Not uninstalling distro at /usr/lib/python3/dist-packages, outside environment ...` and `No files were found to uninstall`. The Debian copy stays | `uninstall-outside-env` |

The second row exits 0 although nothing was removed, so a script that checks only the exit status would wrongly conclude that the package is gone. Parts E and F come back to RECORD: it is the installer's own list of what it wrote, and only an installer that wrote one can be undone file by file.

### What changes for the learner

| Upstream claim in sections 10 to 14 | On Ubuntu/Mint python3.12 |
| --- | --- |
| Third-party code lives in `lib/python3.12/site-packages` | Outside a venv: `/usr/local/lib/python3.12/dist-packages` and `/usr/lib/python3/dist-packages` |
| `python -m pip install X` installs into the running interpreter | Blocked by PEP 668 outside a venv |
| `python -m ensurepip` bootstraps pip | Disabled outside a venv |
| `python -m venv` seeds pip from a wheel inside the stdlib | Seeds from `/usr/share/python-wheels`, and needs the `python3.12-venv` package |
| `activate` is generated by text substitution | Values are shell-quoted (CVE-2024-9287 fix) |
| Inside a venv | Same as upstream: `venv` scheme, `site-packages`, no PEP 668, ensurepip allowed |

The last row is the practical point: once a venv is active, the learner's interpreter behaves like the upstream source the walkthroughs cite. The differences are all at the system level.

Reproduce: `python3 experiments/ubuntu_env.py` (writes `evidence/ubuntu-env.json`; dry runs and temporary directories only; the unwritable-cache case needs root and `runuser`, and is recorded as skipped otherwise).

## 16. Diagnose an import failure by its earliest violated contract

An import traceback contains execution context, not just the final exception name. ModuleNotFoundError can name the requested package, a missing parent or a transitive import executed by the package body. A package may have been located correctly and then failed while importing its dependency. Reinstalling the requested package without examining the failing name can target the wrong layer.

Follow a controlled sequence. First record exact interpreter, launch mode and working directory. Then inspect metadata availability separately from candidate discovery. A find_spec request for a dotted name may import its parent, so even that inspection can execute code; explain the side effect rather than promising it is a pure filesystem query. Next inspect the traceback and module origin/loader appropriate to the point reached. Only then change installation or configuration.

| Symptom | First distinguishing observation | Likely boundary to investigate |
| --- | --- | --- |
| Works from checkout, fails from /tmp | sys.path and imported origin | Accidental source visibility or missing installation |
| Metadata version exists, import missing | Wheel package members | Discovery/artifact inclusion |
| Wrong module despite source edit | Module identity/cache and origin | sys.modules or installed-copy lifetime |
| Partially initialized module error | Traceback import order and required name | Top-level circular access |
| Relative import lacks parent | __package__/__spec__ and launch mode | Name-resolution context |
| CLI fails but explicit Python works | Wrapper shebang and command path | Interpreter selection before import |
| Native library loading error | Extension filename/loader and dependent library | ABI/platform/native linking |
| Startup warning before application | .pth/sitecustomize location and error | Executable startup customization |

Do not use import timing as proof of a universal performance law. `-X importtime` measures an instrumented execution with startup, dependency cache and filesystem cache conditions. A first process and a repeated import within that process exercise different work. A .pyc experiment can separate compilation reuse from module-body execution; a module-cache experiment can separate discovery from cached object retrieval. Decide which work you intend to measure before comparing durations.

## 17. Practice through changed conditions, with explicit evidence

Use the app's browser model for predictions and this module's real probes for execution. The following variations require reasoning rather than copying a finished assignment:

- Predict the namespace experiment after swapping roots, then after adding only a module file with the same leaf name. Distinguish regular-package, ordinary-module and namespace-portion precedence.
- Keep a reference to a module, delete only its sys.modules entry, import again and explain why two namespace dictionaries can coexist.
- Replace a top-level import with a from-import binding and predict how later rebinding versus list mutation changes the caller's observation.
- Move the launch working directory while executing the same package using -m; identify which path and package context assumptions remain valid.
- Change the bytecode probe to a different-size source update while preserving mtime. Explain why timestamp validation gains evidence it lacked in the same-size case.
- Remove only automatic site with -S, then use the same environment with -I. Explain the observed prefix and `.pth` differences using the applicable version's source.
- Diagnose the relocated environment using artifact bytes and selected executable evidence before suggesting a repair.

For each variation record prediction, controlled change, command, exact version, stdout/stderr/status and explanation. Mark assistance level if returning the result to the Zero-to-FDE mentoring chat. A successful assistant-run probe demonstrates the mechanism on that runtime; it does not credit the learner with independent implementation or close W01-L01.

### Evidence index

`evidence/imports-deep.json` retains 23 records: interpreter identity; module object/namespace; meta finder/loader ordering; path-hook/cache behavior; circular cleanup; namespace precedence; direct script; -m launch; bytecode-mode subcases; cache invalidation/reload; from-import binding; blocked module-cache entry; sourceless cache layout; -B read/write distinction; partial .pth failure; venv creation; normal environment identity; `.pth` startup; -S suppression; -I behavior; generated artifacts; relocated direct interpreter; stale activation selection. The bytecode record contains five separately executed validation-policy subcases. Temporary paths are historical evidence and are removed after the experiment.

Primary implementation references are the pinned `Lib/importlib/_bootstrap.py`, `Lib/importlib/_bootstrap_external.py`, `Lib/site.py`, `Lib/venv/__init__.py` and `Modules/getpath.py`. The source-walkthrough data gives exact file/symbol/line locations and causal steps. Public Python documentation supplies the language/import contracts and the explicitly separated 3.14 path-initialization change. The experiment script, source walkthroughs and browser simulation each state their own scope.


### Official contract and version references

- [Python 3.12 import reference](https://docs.python.org/3.12/reference/import.html): import language contracts, package attributes and caches. The documentation branch may contain later 3.12 patch revisions; retained v3.12.3 source identifies inspected implementation bytes.
- [Path initialization documentation](https://docs.python.org/3/library/sys_path_init.html): explicitly documents the 3.14 prefix-assignment change; this change is kept separate from 3.12 behavior.
- [PEP 552](https://peps.python.org/pep-0552/): timestamp/checked-hash/unchecked-hash cache design and runtime checking policy.
- [Python 3.12 venv reference](https://docs.python.org/3.12/library/venv.html): artifact structure, activation and portability boundaries.
