# Packaging, build systems and installation: a mechanism-first reference

This module follows a project from files on disk to distribution metadata, built artifacts, installed paths and finally imported runtime objects. It uses the lab's original specimen rather than the learner's Note Store. References to source mean the inspected setuptools **84.2.1** and pip **26.2.2** files. Standards are identified separately from these implementations. A workbench case denotes an experiment; its captured evidence, rather than this text, establishes the actual output on a particular run.

## D1 — Identify the thing before following its work

### pip: an application running inside a selected interpreter

pip is Python software that implements installation-related workflows. `python -m pip install .` starts the selected Python interpreter, resolves the pip package through that interpreter's module search machinery, and executes pip's command-line entry. pip then interprets an installation request. Its inputs include the arguments, project files or candidate metadata, configuration files, environment variables and the currently selected target environment. Those inputs are not all stored in pyproject.toml.

During an operation pip maintains candidate and requirement state, downloaded/build artifact locations and a plan for changes to the environment. Depending on the request it acts as a build frontend, a dependency integration frontend and an installer. Those are responsibilities, not necessarily three separate processes. pip can delegate construction of a wheel to a backend and then install the wheel itself. It can also install an already-built wheel without running that project's backend.

The output of a successful installation includes filesystem changes and installed metadata, not merely the terminal's success line. With a local project, the installed import package may have a different name from the requested distribution. A package can also advertise command wrappers and plugin entry points. pip's completion status establishes that its requested operation reached its success path; it does not establish that every application import, resource read or external dependency works.

Observe the selected tool with `python -m pip --version`, inspect the installed distribution through importlib.metadata, and check the application's module origin in a fresh process. A standalone `pip` command is found by shell command lookup and may have a shebang naming another interpreter. Using `python -m pip` makes the interpreter choice explicit, while still leaving configuration and target options to inspect.

### setuptools: project interpretation and artifact construction

Setuptools is Python software whose build backend implements hooks exposed through `setuptools.build_meta`. It consumes supported project metadata and its own configuration, discovers Python packages/modules, selects data files, may drive native compilation and constructs source or built distributions. Its build-time state includes a Distribution object and command objects carrying translated configuration and file selections. These are not the same object as an imported application module.

For the modern hook path, a frontend arranges a build context and imports the backend reference. Setuptools reads project input and translates it into its internal build machinery. Its historical setup.py command infrastructure still appears inside its implementation even when the caller uses modern hooks and declarative pyproject.toml. That is an implementation connection; it does not mean users should bypass the frontend and run setup.py install.

Setuptools can be a build dependency without being an application runtime dependency. If a wheel has already been built, the application's ordinary operation generally does not require setuptools merely because setuptools produced the artifact. Conversely, a project that imports setuptools during application startup would have created an actual runtime requirement of its own.

Observe setuptools' contribution through the hook transcript, discovered package list, archive members and generated metadata. If the backend fails, identify whether it was validating configuration, reading dynamic metadata, finding sources, invoking a compiler or writing an artifact. Calling every such failure a pip problem discards the boundary that makes the failure understandable.

### Wheel: format, file and separately distributed tooling

A wheel is first a standardized **built-distribution format**. An individual `.whl` is a ZIP archive conforming to that format. Its standardized filename carries distribution/version/build/tag information, while its contents include installable files and a `.dist-info` directory. Reading the archive with zipfile does not import the package or execute its backend.

The distribution named `wheel` is a separate Python project that historically supplied wheel-building commands and library support. Thus the statements “this backend builds a wheel,” “this file is a wheel,” and “the wheel distribution is installed” describe different facts. Backends can provide or vendor the support they need. Determine the inspected backend's requirements instead of adding a runtime dependency simply because the word wheel appears in its implementation.

The archive is close to an installed layout, but installation can still spread `.data` members into scheme destinations, generate entry-point launchers, compile bytecode and rewrite the installed RECORD. Therefore blindly unzipping an arbitrary wheel into site-packages is not a complete substitute for understanding an installer's work. The workbench's regular/editable archive comparison supplies the actual member list for the inspected specimen.

### build: a focused build frontend

The PyPA distribution named `build` supplies a frontend commonly invoked as `python -m build`. It reads a source project, arranges backend requirements and calls the build protocol. Its purpose is to produce artifacts, rather than satisfy an application's entire runtime environment. By default the measured workflow builds an sdist and then builds a wheel from that sdist; targeted command options can request other paths.

That sdist-to-wheel step is a useful integrity boundary. A wheel built from the checkout can accidentally use a file that was omitted from the source archive. Building from the archive makes that omission observable. Building the wheel successfully still does not test installation or application behavior; those are later experiments.

The lab retains separate evidence for direct setuptools hook calls and the actual build frontend. They can produce similar filenames while exercising different provisioning and orchestration paths. The measured frontend version is recorded by its experiment, rather than inferred from whichever build version a current documentation page happens to describe.

### packaging: parsers and semantic primitives

The `packaging` distribution supplies a library for interpreting requirements, versions, specifiers, markers and compatibility tags. It accepts data and returns structured objects or decisions. `Requirement('sample[fast]>=2; python_version < "3.13"')` parses a string; it does not contact an index or install anything. `SpecifierSet` membership does not discover available releases. `sys_tags()` describes an environment's supported artifact tags; it does not prove every native library needed by a wheel is present.

This separation makes controlled experiments possible. A parser failure, a false version membership result, an incompatible wheel tag and an absent index candidate are different observations. A resolver can use these primitives without the packaging library itself being the resolver or installer. The specimen deliberately declares packaging as a runtime dependency because its application function actually calls it.

### PyPI and package indexes: services and interfaces

PyPI is a specific hosted package repository/index service. A package index is a role implemented through a discovery interface; an internal server or a local test server can implement it too. The frontend asks its configured sources for candidate files and metadata. The Python import system does not perform these index queries on an ordinary `import` statement.

A project page for humans, the simple repository API and the actual artifact bytes have different consumers and protocols. The installer may use links and repository metadata to locate candidates, then download a compatible wheel or a source archive. Index configuration and policy therefore affect what candidates are visible even when the project's requirement strings are unchanged.

A local wheelhouse supplied with `--no-index --find-links` is another candidate source, useful for controlled offline experiments. It does not automatically contain the complete dependency closure or the build requirements required for a source fallback. Verify offline completeness by actually provisioning a fresh environment with networking excluded from candidate selection.

### Source distributions and built distributions

An sdist is a source archive with the files needed to represent and build a project release. The backend decides how to select many of those files under the applicable standards and configuration. It can contain C source, generated source, templates, tests and build configuration. It is not an importable environment and does not by itself resolve or install its dependencies.

A built distribution contains artifacts prepared for installation. A pure-Python wheel may need no native compiler at the target. A wheel with an extension contains native code prepared for a compatibility target, but can still depend on system libraries. “Built” does not mean “the program has run successfully on this machine.”

Inspect source archive and wheel separately. The first answers what can be reconstructed; the second answers what an installer receives. The installed filesystem answers what was actually placed into the chosen environment. Runtime objects and import cache state form another layer after that.

### Frontend, backend, metadata, discovery and entry points

A **frontend** orchestrates a user request and calls a standard backend interface. A **backend** knows how to construct artifacts for its particular project format. The standardized hook contract prevents pip from needing to implement every project's compiler and file-selection rules. A backend is executable Python code, so using a standardized protocol does not make building an untrusted project a security sandbox.

**Distribution metadata** is structured information about a project release: identity, version, requirements and other declared properties. It can be generated before a wheel so a resolver can consider the candidate without completing all construction work. **Package discovery** determines which import packages/modules the backend should include. It operates on project names and filesystem locations, not on the index's available dependency versions.

An **entry point** is metadata advertising a named object under a group. The consumer defines what the group means. The console_scripts consumer is an installer that generates command wrappers. A plugin consumer may discover an entry point through importlib.metadata and later load its object. Reading metadata need not import the target, but loading it invokes executable import behavior.

A project can therefore have a distribution called `trace-probe-lab`, an import package `trace_probe`, a command `trace-probe` and a plugin group chosen by another application. Each name belongs to a different interface. Do not derive one blindly from another.

## D2 — Why the modern interfaces exist

### Historical setup.py and the frontend/backend boundary

In the historical distutils/setuptools model, setup.py was an executable Python configuration script used by command machinery. Running a setup command could require code that was not yet installed, creating a bootstrap problem. A frontend tied directly to that command interface also had difficulty supporting alternative build implementations without reproducing setuptools conventions.

The modern arrangement describes the build system first, provisions the declared requirements and calls a small hook interface. PEP 518 supplies the build-requirement declaration, PEP 517 the backend interface, standardized project metadata builds on PEP 621 and PEP 660 defines editable hooks. These are specifications, not applications named after PEP numbers. Current maintained packaging specifications provide the normative formats; historical PEPs explain their origin and interfaces.

The source shows that setuptools can implement its hooks by configuring and running existing command machinery. For example, its `build_wheel` reaches `_build_with_temp_dir`, which calls `run_setup`; that method executes an actual setup script or setuptools' supplied fallback. Modern caller interface and historical internal machinery can coexist. Understanding this avoids two wrong conclusions: that pyproject projects can never execute Python while building, or that internal use of setup commands means the frontend protocol is irrelevant.

Distutils was removed from the Python standard library in 3.12. Setuptools can still provide compatibility implementations and modules with related names. An import's origin is therefore essential when diagnosing which implementation is running. A successful import named distutils is not proof that Python 3.12 still includes the old stdlib distribution unchanged.

## E1 — Parse TOML, then identify each consumer

### From bytes to tables and typed values

TOML is a configuration data format. `tomllib.load` takes a binary file object and constructs Python data structures. It does not decide whether a project is buildable. A section header creates a table; an array creates a list; quoted requirement expressions remain strings until another parser interprets them. A TOML date/time can become a date/time object, not a string. These types matter when a later tool validates its schema.

```toml
[project]
name = "signal-analysis-demo"
version = "0.1.0"
requires-python = ">=3.12"
dependencies = ["packaging>=24"]

[tool.setuptools]
package-dir = {"" = "src"}

[tool.setuptools.packages.find]
where = ["src"]
namespaces = false
```

```python
import tomllib
with open('pyproject.toml', 'rb') as file:
    config = tomllib.load(file)
assert isinstance(config['project']['dependencies'], list)
assert config['tool']['setuptools']['package-dir'][''] == 'src'
```

The dotted table header above builds nested tables. It is unrelated to the dotted import reference `setuptools.build_meta`. The empty-string mapping key is legitimate and requires quoting. Repeating or redefining a table/key inconsistently fails at TOML parsing, before the backend can discover packages.

There are four separate decisions to inspect: whether the bytes parse, whether the consumer recognizes the resulting structure, whether the consumer accepts the values, and whether accepted values describe the intended artifact. `where = ['lib']` can be well-formed data of the expected type while searching the wrong location. CPython's ordinary script execution does not read pyproject.toml automatically merely because the file is nearby.

### Consumer and phase map

| Input | Defining owner | Typical direct reader | State changed by reading it |
| --- | --- | --- | --- |
| `[build-system]` | Packaging build-system standards | Frontend/hook runner | Backend requirements and import configuration |
| `[project]` | Standardized project metadata | Supporting backend | Distribution metadata generation |
| `[tool.setuptools]` | Setuptools | Setuptools backend/commands | Package/file selection and backend behavior |
| `[tool.pytest.ini_options]` | pytest | pytest | Collection/execution options |
| `[tool.mypy]` | mypy | mypy | Static-analysis settings |
| `[tool.ruff]` | Ruff | Ruff | Lint/format settings under its versioned schema |
| `[dependency-groups]` | Packaging dependency-group specification | Supporting environment/workflow tool | Local provisioning requests, not published extras |

This map determines where to look when a field appears ignored. Running Python does not invoke all these consumers. Building a wheel does not automatically run pytest or mypy. A static checker can read a field successfully without imposing any runtime validation on application input.

#### Which schema the backend checks each field against, measured

`experiments/field_owners.py` gives setuptools 84.2.1's own validator (`setuptools/config/_validate_pyproject`, from the retained wheel) a document that is valid except for one field with a wrong-typed value, once per field in the field reference ([field-owners.json](../evidence/field-owners.json), ASSISTANT_RUN). fastjsonschema names each compiled check after its schema's `$id`, so the rejecting function shows which schema owns the field:

| Fields | Rejected by the schema with `$id` | What that says about ownership |
| --- | --- | --- |
| `build-system.requires`, `build-backend`, `backend-path`, `dependency-groups` | `https://packaging.python.org/en/latest/specifications/declaring-build-dependencies/` | The schema for the whole file; `[dependency-groups]` has no schema of its own here and is checked at the top level |
| every `[project]` field in the reference | `https://packaging.python.org/en/latest/specifications/pyproject-toml/` | The standardized `[project]` table, described in the schema as "as initially defined in PEP 621" |
| every `[tool.setuptools]` field in the reference | `https://setuptools.pypa.io/en/latest/userguide/pyproject_config.html` | Setuptools' own documentation: tool-specific |
| `tool.pytest.ini_options`, `tool.mypy`, `tool.ruff` | none: the document is accepted | The backend does not validate other tools' tables; pytest, mypy and Ruff read them later |

The counterexamples are the unknown keys. `project.not-a-field` and `tool.setuptools.not-a-field` are rejected ("must not contain {'not-a-field'} properties"), because both schemas list their keys. `tool.pytest.not-a-field` is accepted. A standardized table is closed; another tool's table is opaque to the backend. The URLs are the schemas' identifiers as compiled into setuptools, not documents fetched or retained here.

## E2 — The build-system table in detail

### `requires`: distributions needed before the backend can work

`[build-system].requires` is an array of requirement strings. It names distributions that must be available to run the build system. It is read during frontend provisioning, before backend import and before a backend can request additional requirements. The frontend's selected candidate sources and target interpreter constrain whether these requirements can be installed.

```toml
[build-system]
requires = ["setuptools>=77"]
build-backend = "setuptools.build_meta"
```

This does not install setuptools as an application runtime requirement. If application code never imports or depends on it, it need not appear in Requires-Dist. Conversely, putting packaging only in build-system.requires will not satisfy an installed application's `import packaging`. Build and runtime are separate requirement graphs.

Omitting requires from a present build-system table is a configuration error. Omitting the entire table is a different case: tool-only pyproject files are legitimate and build frontends have defined fallback rules. Do not report every absent build-system as a TOML syntax error. In a present table, `requires = 'setuptools'` is the wrong type; `requires = ['some-unavailable-build-requirement==999']` has a potentially valid shape but fails provisioning if no candidate is visible.

Workbench case `requirement-impossible` isolates provisioning. Inspect whether any backend hook was reached. If failure happened while selecting/installing build requirements, changing application imports or package discovery cannot repair that earliest boundary. `--no-build-isolation` changes who must provision the backend; it does not make an invalid build declaration correct.

### `build-backend`: an importable implementation reference

The backend value is a Python object reference, typically `module` or `module:object`. It is not a shell command, distribution requirement or executable pathname. The frontend/hook runner loads this reference inside the build context and calls its hooks. A distribution called setuptools supplies an importable `setuptools.build_meta`, but that relationship is a fact of that distribution, not a universal naming conversion.

If backend loading fails, no package discovery or application installation may have happened. Case `backend-missing` changes only this reference so the failure is distinct from unavailable build requirements. Inspect the captured exception phase and compare it with the provisioning case. An empty or malformed reference can also fail before useful backend work begins.

When no explicit backend is present, a frontend may select a compatible fallback under its supported legacy-project rules. The exact fallback and supported project forms depend on the frontend version. The experiment's printed pip version and retained `_internal/pyproject.py` are stronger evidence for a specific run than a remembered behavior from an older pip release.

### `backend-path`: load a backend from the source tree

An in-tree backend can be part of the project being built. `backend-path` supplies paths relative to the source tree so the hook runner can import it. The standard constrains those paths to remain within the source tree after resolution, including symlink effects. This feature is not a general mechanism for reaching arbitrary directories or changing the installed application's import path.

```toml
[build-system]
requires = ["setuptools>=77"]
build-backend = "lab_backend"
backend-path = ["build_support"]
```

A file `build_support/lab_backend.py` can implement hooks or delegate to a backend installed through requires. The resulting wheel need not include build_support at runtime. Case `backend-path` should expose the hook transcript and resulting archive so this separation is visible.

Omitting backend-path uses normal backend import locations. A string rather than an array is malformed. A path escaping the source root violates the interface. A path within the tree that simply lacks the requested module is a different, ordinary backend-loading failure. Predict each failure phase before reading its output. The local workbench should constrain user edits to known cases; parsing a path is not permission to execute arbitrary uploaded backend code.

## E3 — Project identity and descriptive metadata

### `name` and `version`: release identity

The project name identifies a distribution. It does not name its import directory or console command. A backend validates the standardized name syntax and emits a metadata Name. Candidate lookup normalizes names according to packaging rules; wheel filenames and metadata representation can have normalized spellings. Inspect actual fields rather than assume case, hyphen and underscore display is identical everywhere.

Under standardized project metadata, name must be statically declared and is not a dynamic field. Version must be supplied statically or declared dynamic and provided by the backend. A static version is a string interpreted under the version specification. A numeric TOML value is the wrong data type even if it prints like a version.

```toml
[project]
name = "signal-analysis-demo"
version = "0.1.0"
```

Case `metadata-static` follows these values into METADATA and the wheel filename. Changing the installed source file later does not rewrite the installed distribution version. Application code that reads importlib.metadata.version observes installed metadata, which can intentionally differ from a development source constant after edits.

Omitting `version` without listing it in `dynamic` is an error at the backend, not at pip. Record `omit-version` (`evidence/gap-probes.json`) removes the line from the specimen and runs `pip wheel`: pip installs the build requirements, then `get_requires_for_build_wheel` fails inside setuptools' validation with ``configuration error: `project` must contain ['version'] properties``, and pip exits 1 with "Getting requirements to build wheel did not run successfully". No metadata or wheel is produced.

Two other omissions were measured the same way. With `requires` removed from a `[build-system]` table that still names `build-backend` (record `omit-build-requires`), pip 24.0 stops before creating any build environment: `error: missing-pyproject-build-system-requires`, "The [build-system] table is missing the mandatory `requires` key", exit 1; no hook runs. With the whole `[tool.setuptools.packages.find]` table removed (record `omit-packages-find`), the build succeeds and `trace_probe/__init__.py` is still in the wheel, because setuptools' automatic discovery recognises the `src` layout. Removing the entire `[build-system]` table is the third case: pip falls back to `setuptools.build_meta:__legacy__` with build requirement `setuptools>=40.8.0` (record `pip24-wheel-no-build-system` in `evidence/hook-exchange.json`).

For dynamic versioning, declare the delegation explicitly. With setuptools, an attr directive can identify a source value:

```toml
[project]
name = "signal-analysis-demo"
dynamic = ["version"]

[tool.setuptools.dynamic]
version = {attr = "signal_analysis.__version__"}
```

This is a setuptools-specific provider feeding standardized metadata. It is not itself a standard way every backend must understand dynamic versioning. Literal static analysis can avoid importing the module for simple values; other expressions can require import/evaluation paths depending on implementation. If such an import requires runtime dependencies absent from the build context, metadata preparation can fail. A side-effect-free version module avoids accidental coupling. Compare case `dynamic-version` with `static-dynamic-conflict`, which intentionally gives the field two owners.

### `description` and `readme`: metadata inputs, not runtime resources

Description is a short summary string. Readme supplies a longer description from text or a file with an appropriate content type. A conventional supported file extension can allow content-type inference; the table form makes the source and content type explicit. Supplying both text and file in the same readme table is invalid.

```toml
[project]
description = "A controlled packaging specimen"
readme = {file = "README.md", content-type = "text/markdown"}
```

The backend reads the referenced file during metadata preparation/build. It does not promise to install that file beside the application for later resource reads. README in an sdist and a long description embedded in METADATA are separate artifacts from package runtime data. The specimen's message.txt is an intentional runtime resource governed by package-data rules instead.

Omitting description/readme leaves those optional descriptive values absent. A missing readme file is not equivalent to omitting the field. Case `readme-missing` reaches the backend's file-reading/validation boundary. To verify the successful case, inspect the METADATA summary, description content type and body, plus the sdist member list. A valid Markdown document can still render poorly at a hosting service, which is another concern beyond build correctness.

### Other common metadata without hidden operational effects

Authors/maintainers are structured metadata, URLs advertise related locations, keywords/classifiers categorize the project and license-related fields describe licensing under the supported metadata/backend schema. These fields do not provision dependencies or grant runtime permissions. Current license expression/license-file support must be checked against the backend version and maintained specification; old examples using legacy forms are not automatically current guidance.

Changing a classifier does not make Python compatible with the claimed version. `requires-python` is the machine-consumed interpreter constraint. A license declaration does not prove the project owns every bundled file's rights. In this lab these fields are teaching data; no legal-compliance claim is inferred from generating metadata successfully.

## E4 — Runtime requirements, extras and dynamic fields

### `requires-python`: candidate eligibility, not interpreter installation

This field is a Python-version specifier string. The backend emits Requires-Python, and an installer evaluates the target interpreter against it. It neither downloads Python nor changes sys.executable. A candidate can therefore build metadata successfully and still be rejected for installation into the current interpreter.

```toml
[project]
requires-python = ">=3.12,<3.14"
```

Omitting it declares no explicit restriction at this layer. That does not prove the code works on every Python. An invalid specifier fails parsing/metadata validation. A well-formed `>=99` excludes the current interpreter and is used in case `python-incompatible`. Observe the actual failure phase; backend execution and target compatibility checks can be separate steps.

### `dependencies`: application requirements carried in metadata

This is an array of standardized requirement strings. Each string can include a distribution name, extras, version clauses, markers or a direct reference in supported forms. The backend writes the runtime requirements to distribution metadata; the resolver combines them with those of selected dependencies. Importing the installed application later does not automatically run a resolver or fetch a missing dependency.

For the specimen, packaging is a real runtime dependency because the application calls its library API. A pure-Python wheel can thus require installing another distribution even though it needs no native compiler. Metadata dependencies should describe application needs, not indiscriminately copy every package from the author's development environment.

Omission means no requirements were declared, not that dependency inference will examine every import and fill them in. A malformed requirement string is a declaration error. A syntactically valid but incompatible set can fail later during resolution. Distinguish both from a wheel that installed without dependencies because the command deliberately used `--no-deps`.

### `optional-dependencies`: published extras add edges

An extra maps a name to additional runtime requirement strings. Selecting `.[dev]` requests the local project plus its base and dev-extra requirements. It does not create a separate virtual environment or replace the base dependencies. The backend expresses this as advertised extras and conditional requirement metadata; the installer activates those edges for the requested extra.

```toml
[project.optional-dependencies]
dev = ["pytest>=8", "mypy>=1.10"]
```

Case `dev-extra` should show the resulting Provides-Extra and extra-conditioned Requires-Dist lines, then the real installed distribution set. Quoting `'.[dev]'` prevents the shell from treating brackets as glob syntax. Installing the project without the extra does not request those optional edges, although tools might already exist for unrelated reasons in a contaminated environment.

A local dependency group named dev is a different interface: it is workflow provisioning data and is not automatically published as the project's dev extra. Tools differ in group-selection commands; record the actual tool/version. Putting pytest configuration under tool.pytest does not install pytest, whether or not a dev extra exists.

### `dynamic`: delegate responsibility explicitly

The dynamic list names metadata fields the backend must obtain rather than treating their values as static project data. It does not mean “mutable while the installed application runs.” Static project metadata is not supposed to be silently overwritten by a backend, and declaring a field both statically and dynamically is an ownership conflict.

Not every field can be dynamic, and a dynamic declaration alone does not provide its value. A backend-specific provider, plugin or build logic must fulfill the obligation. Required metadata still has to emerge. Case `static-dynamic-conflict` verifies that wrong ownership can fail before artifact construction; case `dynamic-version` shows a valid provider path.

To investigate, compare the TOML's dynamic list, the provider input, prepared metadata and final wheel metadata. Then change only the provider input. Test both a fresh build and a fresh process reading installed metadata. These two observations separate build-time computation from installed metadata lifetime.

## E5 — Entry points are serialized object references

### Console scripts and GUI scripts

`[project.scripts]` maps command names to Python object references. A typical reference `signal_analysis.cli:main` identifies a module and callable. The backend serializes it as console_scripts entry-point metadata. The installer uses that metadata to generate a launcher for the target interpreter. At command execution, that launcher imports and calls the target.

```toml
[project.scripts]
signal-analysis = "signal_analysis.cli:main"
```

Four observations isolate the full path: the original mapping, wheel entry_points.txt, installed wrapper bytes and a successful invocation in a fresh process. A wrapper can be present but outside PATH, have a stale interpreter shebang after relocation or point at an absent callable. These failures occur after different earlier stages succeeded.

Omitting scripts generates no declared console wrappers. A malformed object reference can be rejected early; a syntactically plausible reference whose module/callable does not exist can fail when invoked. Editable source exposure does not automatically regenerate wrapper metadata after changing the scripts table. Reinstall when the advertised interface changes.

GUI scripts use a related entry-point group, with platform-specific launcher behavior. Do not infer a Windows GUI launcher's console behavior from a POSIX text wrapper. This lab's measured CLI environment is Linux; other target launchers require their own measurements.

### General entry-point groups and consumers

A custom `[project.entry-points."consumer.group"]` table advertises objects for another consumer. The group is one string, hence quoting a dotted group name avoids accidentally creating unsupported nested tables. The consumer owns the expected callable/class interface and conflict policy. The installer need not execute every plugin entry point while installing it.

```toml
[project.entry-points."example.readers"]
plain = "signal_analysis.readers:PlainReader"
```

Reading this with importlib.metadata yields advertised names and values. Calling the entry point's load method crosses into imports and can execute module initialization. Plugin discovery, plugin loading and plugin invocation must therefore be tested separately. A group name alone neither validates interface compatibility nor creates a command executable.

## E6 — File selection is a multi-stage transformation

### Package names, source roots and installation destinations

A package name describes an import hierarchy. A source path describes where the backend finds its files. An installed path describes where the installer places artifact members under a target scheme. A src layout intentionally makes these differ: `src/signal_analysis/core.py` is discovered as module `signal_analysis.core`, not as an import rooted at `src.signal_analysis`.

Setuptools package-dir mappings translate names into source locations. A common empty-string mapping sets a shared source root. An explicit named mapping can place `signal_analysis` in a directory with a different name:

```toml
[tool.setuptools]
packages = ["signal_analysis"]
package-dir = {signal_analysis = "implementation"}
```

Here `implementation/__init__.py` supplies the installed package `signal_analysis`. The wheel should contain `signal_analysis/__init__.py`, not force the end user's imports to expose the checkout's implementation directory name. Case `remapped-package-dir` tests the transformation through an actual artifact. A preview that only displays the parsed dictionary has not verified this behavior.

A wrong mapping can point to missing sources or select unintended files. The backend's package_dir and package list interact; changing one independently can produce a configuration that parses while describing an inconsistent source tree. Observe file-selection errors and the wheel member list rather than patch runtime sys.path to hide the build mistake.

### Explicit package lists, automatic discovery and find configuration

An explicit packages list requests named packages directly. Automatic discovery chooses likely packages when packages/py_modules have not already been specified. Explicit find configuration supplies roots and filters. These are related but not identical paths through setuptools, and flat-layout auto-discovery has safeguards/exclusions intended to avoid bundling unrelated top-level directories.

```toml
[tool.setuptools.packages.find]
where = ["src"]
include = ["signal_analysis", "signal_analysis.*"]
exclude = ["signal_analysis.internal_tests", "signal_analysis.internal_tests.*"]
namespaces = false
```

`where` names filesystem search roots. `include` and `exclude` match package names. Patterns apply to the qualified name of each candidate, so a pattern matching only the parent may not match its subpackages. `signal_analysis.*` addresses children; `signal_analysis*` is broader and can match sibling names sharing the prefix. Predict that distinction before running `include-exclude`.

In the inspected finder implementation, `_Finder.find` creates include/exclude filters, then `PackageFinder._find_iter` walks directories, derives a dotted name and tests eligibility. Regular-package discovery checks for __init__.py. PEP420PackageFinder changes that eligibility test for implicit namespaces. The configuration controls which finder path is used; Python runtime namespace semantics remain a separate later layer.

A discovery root with no intended package can yield a failure or an artifact containing only metadata under some configurations. Success of metadata generation is not proof of an import package. Case `wrong-root` supplies a controlled root change; the correct evidence is the actual artifact or backend error followed by a clean import attempt, not a universal prediction of one backend error string. With setuptools 84.2.1 both outcomes are recorded. `where = ["lib"]` with no `lib` directory stops the wheel build (`error in 'egg_base' option: 'lib' does not exist or is not a directory`, workbench `wrong-root`). The same setting with an empty `lib` directory exits 0 and produces a 1704-byte wheel whose five members are all under `trace_probe_lab-0.1.0.dist-info/` (record `discovery-empty-root` in `evidence/gap-probes.json`). That wheel installs; `import trace_probe` would then fail.

### Namespace discovery and accidental directories

Implicit namespace packages can omit __init__.py. With namespace discovery enabled, broad roots can classify more directories than the author intended. A tests or data directory below the search root can become a namespace candidate. Disabling namespaces can conversely omit a deliberate namespace hierarchy.

The right configuration depends on the intended import interface. Adding __init__.py solely to suppress a build symptom can alter runtime aggregation semantics. First decide whether the namespace is meant to combine portions from multiple distributions, then choose discovery and tests accordingly. Case `namespace-package` should show both the package-selection result and the imported namespace's paths in the target environment.

The lab's original small finder API runs on a fixed tree and is useful for isolating include/exclude behavior. It cannot validate every package-dir, build-generated package or data-selection case. Actual wheel construction in the expanded workbench supplies that missing boundary without pretending that all backend logic can be inferred from a directory listing.

### Package data, MANIFEST.in and two different archives

A runtime resource belongs in the installed package or another intentional installation location. Merely existing in a checkout does not include it in a release. Setuptools has interacting mechanisms for source-archive contents and wheel package data. MANIFEST.in affects sdist selection; package-data, include-package-data and exclude-package-data affect package-associated data according to backend rules.

```toml
[tool.setuptools.package-data]
signal_analysis = ["*.txt", "templates/*.html"]

[tool.setuptools.exclude-package-data]
signal_analysis = ["private-*.txt"]
```

For pyproject-based setuptools configuration, include-package-data defaults to true in the inspected documentation/configuration context; older setup.py/setup.cfg defaults differ. This makes input provenance important. Do not copy a default from a different frontend/backend configuration era and present it as universal.

Data explicitly selected through package-data need not depend on a VCS plugin. Other selection can depend on a manifest or configured file-tracking plugin. A source checkout tracked by Git does not automatically mean every backend will include every tracked file. Generated source manifests and build directories can retain stale selections, so controlled experiments should use fresh project copies or deliberately clean relevant generated state.

Case `package-data` verifies a resource through the regular wheel and a clean installed read using importlib.resources. Case `exclude-data` deliberately removes it, then compares archive contents and runtime behavior. Editable imports can expose a resource still present in the checkout even when a regular wheel omits it; that is why editable-only tests are insufficient for release verification.

Reading package resources through `importlib.resources` avoids assuming __file__ always identifies a normal directory containing every installed asset. It still requires the resource to have been packaged correctly. A better API cannot recover a file absent from the distribution.

### Tool configuration is not tool installation

pytest reads `[tool.pytest.ini_options]` for recognized options such as testpaths and addopts. Those settings affect collection/execution when pytest runs. They do not install the package, create an isolated environment or guarantee tests imported the release artifact. Inspect module origins during clean-install tests so accidental checkout visibility does not hide missing wheel contents.

Mypy reads its own configuration and analyzes code according to its supported schema. Strict checking strengthens selected static checks; it does not cause dataclass constructors or HTTP handlers to validate arbitrary runtime values. A configuration key can be ignored/rejected under the wrong tool/version or because another configuration file was selected.

Ruff reads tool.ruff and supported nested settings for its lint/format responsibilities. Its schema and inference rules evolve independently of setuptools. Build success does not imply Ruff or mypy ran. Record tool versions and commands before asserting a setting was effective. This companion's workbench focuses on packaging consequences; it must label a tool-only field as such rather than fabricate a wheel change for every edit.

## E7 — Follow configuration into setuptools' actual consumer state

The [configuration-consumer walk](#walks/setuptools-config-consumer) retains `setuptools/config/pyprojecttoml.py`, `_apply_pyprojecttoml.py` and `expand.py` from the exact 84.2.1 wheel. It closes a gap left by a hook-only view: the hook is an entry interface, while these functions turn TOML data into the Distribution state consumed by discovery/build commands. Source inspection and the browser's bounded real execution remain distinct evidence.

`apply_configuration(dist, filepath, ...)` calls `read_configuration` with expansion enabled and then applies the result. Reading checks the file, parses typed TOML values, selects the project and setuptools tables and establishes defaults such as include-package-data for this configuration route. It validates a subset containing the backend's relevant tables. A table for pytest is not silently converted into a setuptools option, and a successful build does not prove pytest executed.

There are three different failure boundaries here. Malformed TOML fails before a valid table exists. Wrong-typed or unknown fields can fail backend schema validation. Well-shaped data can still fail when expansion or a later command reads files and constructs an artifact. The field-owner experiment invokes the compiled validator directly and isolates its schema decisions; it does not measure all these surrounding phases.

Expansion resolves declarations whose initial data is not yet the final command input. `_expand_packages` treats an explicit package-name list differently from a find directive. For a find mapping it supplies the project root and a package-dir mapping, invokes the finder and replaces the directive with its package list. When no explicit packages or modules were configured, separate automatic-discovery logic can infer the src layout. A namespace flag changes eligibility; a name pattern selects packages, not arbitrary filesystem paths. Dynamic attr/file providers are another expansion path and can read files or import project code. The browser inspector excludes dynamic/cmdclass inputs from this path and reports the dropped settings; fixed cases demonstrate allowed dynamic behavior separately.

`_apply_project_table` normalizes standardized field names, reconciles missing/dynamic metadata, unifies entry points and applies each value through a correspondence handler or configuration setter. `_apply_tool_table` handles setuptools-specific declarations. The Distribution then finalizes requirements and licensing inputs before later command work. The output is mutable backend state, not installed metadata yet. egg_info/dist_info/bdist_wheel consume it to produce their own files.

A practical investigation should keep four observations separate: parsed data, backend Distribution/discovery state, wheel metadata/member bytes, and installed behavior. The TOML API now returns parse/check/discovery/build stages. Discovery can legitimately return no packages while the optional wheel build fails because the configured root does not exist. It must not predict a metadata-only wheel from that empty list. An existing empty root can produce such an artifact; only the successful build's actual members establish that outcome.

The live build's distribution name is independent of `trace_probe` and `trace-probe`. Changing project.name changes Name/filename/metadata lookup identity without renaming the import package. Verification now derives the distribution name from the accepted configuration instead of querying the old name. Removing the scripts declaration similarly means no wrapper should be expected. Compare those changes in fresh processes outside the checkout; a stale process module cache is a different state owner.

The field reference exposes both the defining standard/tool and the reading component, and includes explicit packages and dynamic-version providers. The acceptance report treats one measured field or direct schema call as evidence for that variant, not proof that every omission/malformed combination has been exercised. Per-field coverage can remain partial without making the recorded behavior less useful.

## F1 — The full regular-install path

### `python -m pip install .`: phases with independently owned state

The shell selects an interpreter and passes arguments/environment. CPython resolves pip and runs its entry. Pip classifies `.` as a local project location, reads build-system input and prepares an appropriate build context. The hook runner loads the declared backend, whose metadata describes this candidate's runtime requirements. The resolver needs that metadata to decide what else must be selected.

Build requirements can be static declarations plus dynamically requested hook requirements. In an isolated build, the frontend makes those requirements available independently of the application's target environment. In the inspected pip version, abstract BuildEnvironment has concrete virtual-prefix and venv implementations. The exact selected mode should be observed in the run; neither “always a full new venv” nor “never a new interpreter” is a universal description.

The backend may supply prepare_metadata_for_build_wheel. If a needed optional metadata hook is unavailable, a frontend/hook runner can build a wheel and extract metadata through its supported fallback. Metadata preparation is thus a meaningful phase, not necessarily a promise that no compilation or other backend execution occurs before resolution finishes.

The resolver interprets runtime requirements from this metadata and candidates it considers for dependencies. Candidate evaluation, metadata preparation and backtracking can interleave. A neat diagram of five boxes is a conceptual map, not an assertion of one subprocess sequence for every request. Captured hook names and command logs determine the actual sequence for the controlled case.

Once a consistent selection is ready, pip obtains/builds compatible wheels and installs them according to the target scheme. Package files, data, metadata, bytecode and generated scripts can be written. Installation of the local project is ordinary copying when it uses a regular wheel; future source edits do not automatically rewrite that installed copy.

Use four separate checks: inspect generated METADATA; inspect archive members; inspect installed paths/origins away from the checkout; execute the intended behavior and resource/CLI tests. `pip check` adds an installed-dependency metadata consistency check, but does not replace those behavioral and artifact checks.

### What build isolation actually separates

An isolated context ensures build tooling is chosen from build requirements rather than accidentally inherited from the author's target environment. It addresses reproducibility and availability. It is not a privilege boundary: backend code still runs as the current OS user, with access allowed by that process's environment and system policy.

The virtual-prefix implementation in inspected pip manages temporary prefixes, writes a site customization helper and adjusts environment/import-path handling. The venv implementation creates a separately configured environment and selects its executable. Both fit the shared abstract contract, so begin at the factory/selected mode before explaining a particular concrete path.

`--no-build-isolation` asks the caller to supply the required build environment. It is useful for a controlled experiment with known installed tools, but can conceal an undeclared requirement if the author's environment happens to contain it. Compare isolated and no-isolation builds in fresh contexts. If only the latter succeeds, inspect what was inherited before treating isolation as the bug.

### Build isolation and the hook process, measured

`evidence/hook-exchange.json` (Measured execution, ASSISTANT_RUN, Ubuntu python3.12 3.12.3) runs `pip wheel` and `pip install --editable` on the specimen with Ubuntu's pip 24.0 and with pip 26.2.2, offline against the lab's artifacts. A driver wraps pyproject_hooks and pip's subprocess helper to record what crosses each process boundary; the wrappers change nothing. The walks [Hook call (pip 26.2.2, pyproject_hooks 1.2.0)](#walks/packaging-hook-exchange) and [Ubuntu pip 24.0 (python3-pip): build environment and hook child](#walks/packaging-build-env-ubuntu-pip24) show each source step next to its recorded value.

Each hook is one child process. pip writes `{"kwargs": …}` to `input.json` in a new temporary directory, runs `[python, _in_process.py, hook_name, control_dir]` with the project as its working directory, and reads `output.json` when the child exits. The control directory held exactly those two files after every successful hook. The backend name travels only as an environment variable: `PEP517_BUILD_BACKEND` in the pyproject_hooks 1.0.0 that Ubuntu's pip 24.0 vendors, `_PYPROJECT_HOOKS_BUILD_BACKEND` in the 1.2.0 that pip 26.2.2 vendors. A backend that reads the old name therefore cannot rely on it.

| Case | Hook interpreter | PYTHONPATH / PYTHONNOUSERSITE | Where setuptools was found | Nested build-requirement install |
| --- | --- | --- | --- | --- |
| Ubuntu pip 24.0, system python3.12 | `/usr/bin/python3.12` | pip's `site` directory / `1` | `overlay/local/lib/python3.12/dist-packages` (Debian's local scheme) | `python3.12 …/pip/__pip-runner__.py install --ignore-installed --no-user --prefix …/overlay` |
| pip 26.2.2, default (virtual) | `/usr/bin/python3.12` | pip's `site` directory / `1` | `overlay/local/lib/python3.12/dist-packages` | `python3.12 <wheel>/pip install --prefix …/overlay … --target "" --ignore-installed` |
| pip 26.2.2, `--use-feature venv-isolation` | `<build venv>/bin/python3.12` | empty / unset | `<build venv>/lib/python3.12/site-packages` | `<build venv>/bin/python3.12 <wheel>/pip install --prefix <build venv>`, without `--ignore-installed` |
| Ubuntu pip 24.0 in a venv, editable | `<venv>/bin/python` | pip's `site` directory / `1` | `overlay/lib/python3.12/site-packages` | `__pip-runner__.py` from the venv's pip |
| same venv, `--no-build-isolation` | `<venv>/bin/python` | unset / unset | the venv's own `site-packages` | none |

The default isolation is not a separate interpreter. It is a generated `sitecustomize.py` on `PYTHONPATH`: the child starts with the normal `sys.path`, `site` imports the helper, and the helper removes the paths that `site` added for the interpreter's site directories and adds the overlay and normal prefixes with `site.addsitedir`, so `.pth` files there are processed. A probe started with the same environment had pip's site directory at `sys.path[1]` and imported setuptools 84.2.1 from the overlay. Inside a venv, the "system" directories the helper removes are the venv's own, so the project's other dependencies are not visible to the backend there either. pip 26.2.2's helper first clears `sys.path` before calling `addsitedir`, with a comment that Python 3.15 no longer re-runs `.pth` files for known paths; pip 24.0's does not.

`--use-feature venv-isolation` creates a real venv with `venv.EnvBuilder` and runs the hook with that venv's interpreter. `PYTHONPATH` is set to an empty string, `PYTHONNOUSERSITE` is not set, and the probe still reported `site.ENABLE_USER_SITE` as False, because a venv whose `pyvenv.cfg` excludes system site-packages turns the user site off in `site.venv()` (CPython `Lib/site.py`, line 547).

`--no-build-isolation` changes what the backend can see, and also which hooks run. pip skipped `get_requires_for_build_editable` and installed nothing, so a requirement that the backend would ask for at that step is not installed by pip. The child imported the venv's own setuptools, and its `sys.path` ended with the specimen's `src` directory, which an earlier editable install in the same venv had added through a `.pth` file. A backend running without isolation can therefore import the project it is building from a previous install.

Counterexample: with `build-backend = "setuptools.build_meta_missing"`, the first hook's child cannot import the backend. `_build_backend` turns the ImportError into `BackendUnavailable`, `main` writes `{"no_backend": true, "traceback": …}` (pyproject_hooks 1.2.0 adds `backend_error`), and pip raises in the parent. That exception is not one of pip's own error classes, so both pip versions reach the catch-all handler in `cli/base_command.py` and exit with status 2 (`UNKNOWN_ERROR`), not 1. Status 2 is a generic uncaught-exception outcome, not a unique diagnosis. In these two captures the traceback names BackendUnavailable; inspect the actual exception and earliest failed phase before investigating backend names, paths or dependencies.

Two artefacts of the setup are recorded as limits. pip 26.2.2 was imported from its wheel file, so `importlib.resources.as_file` gave the child a temporary copy of `_in_process.py`, and `get_runnable_pip` returned the archive path instead of `__pip-runner__.py`; an installed pip 26.2.2 passes the real paths, as Ubuntu's pip 24.0 does. The probe is a second process with the hook's interpreter, working directory and environment, not the hook process itself.

## F2 — Hook negotiation through real setuptools source

### Requirements, metadata and wheel hooks

In setuptools.build_meta, `_BuildMetaBackend.get_requires_for_build_wheel` delegates to `_get_build_requires`. That helper configures command arguments for egg_info, runs setup under a patched Distribution and catches SetupRequirementsError to report dynamically requested requirements. Thus returning requirement strings to the frontend is distinct from installing those requirements inside the hook itself.

`prepare_metadata_for_build_wheel` configures a dist_info command with the caller's metadata directory, runs setup under no_install_setup_requires and normalizes the resulting information directory location. Its return is a basename, while written directories/files are side effects. A caller that treats the return string as the entire metadata has misunderstood the contract.

`build_wheel` chooses a bdist_wheel command path. `_build_with_temp_dir` creates a temporary output directory inside the requested result directory, constructs arguments, executes the backend command machinery, locates the expected artifact and moves it to the final output location before returning its basename. Failure can occur before or after any of these mutations; a missing wheel is not enough to identify the cause.

`build_sdist` uses the same helper with source-distribution arguments. The frontend's later wheel-from-sdist path supplies a source tree reconstructed from that archive. The backend must therefore have included all needed source/config/data inputs, rather than rely on files that existed only in the original checkout.

A logging in-tree backend in case `build-hook-transcript` makes the protocol visible: hook name, arguments/config settings, requirement return, metadata directory and artifact filename. That transcript is measured backend execution, while a reconstructed call graph remains source inspection. Label both accurately.

### Hook signatures, return values and consistency obligations

A hook name identifies a callable on the loaded backend object. The frontend supplies directories and optional configuration settings; the backend writes files and returns small pieces of data describing them. The table shows the conceptual contract rather than a guarantee that every frontend calls every optional hook on every request.

| Hook | Important input | Return value | Written state / interpretation |
| --- | --- | --- | --- |
| `get_requires_for_build_wheel` | Optional config settings | Requirement-string list | Additional Python build requirements; static requires must already make the backend callable |
| `prepare_metadata_for_build_wheel` | Metadata directory, optional settings | `.dist-info` directory basename | Prepared metadata under caller destination; optional hook |
| `build_wheel` | Wheel output directory, settings, optional metadata directory | Wheel basename | Complete wheel file in caller output directory |
| `get_requires_for_build_sdist` | Optional settings | Requirement-string list | Additional requirements specifically for source-archive construction; optional hook |
| `build_sdist` | Source-archive output directory, optional settings | Source archive basename | Source distribution built in destination |
| `get_requires_for_build_editable` | Optional settings | Requirement-string list | Extra requirements for editable construction; optional PEP 660 hook |
| `prepare_metadata_for_build_editable` | Metadata directory, optional settings | `.dist-info` basename | Metadata for the editable install; optional hook |
| `build_editable` | Wheel output directory, settings, optional metadata directory | Editable wheel basename | Intermediate editable wheel consumed by frontend |

A returned basename should be interpreted relative to the directory supplied by the caller. It is not a URL and is not an instruction to import application code. An implementation can print build diagnostics on stdout/stderr in addition to returning through the hook runner; those channels serve different consumers.

When the frontend passes a prepared metadata directory into a later wheel build, the protocol's consistency requirements matter: the backend cannot freely report one requirement set for resolution and silently substitute unrelated metadata during final construction. Unknown files placed into prepared metadata can also carry information that must survive the relevant protocol path. Source inspection and the hook transcript should identify which directory is supplied and which metadata is reused, rather than assuming matching filenames imply identical contents.

Editable metadata is intended to describe the same project identity as its regular artifact. PEP 660 permits additional runtime dependencies needed for the editable mechanism itself. Consequently a legitimate editable artifact can need a helper library that the release wheel does not. This is a narrow protocol allowance, not permission to treat editable and regular project dependencies as unrelated environments.

Optional-hook absence and a hook raising an error are different events. A supported fallback can address the absence of metadata preparation by building a wheel and inspecting it. An arbitrary exception from an implemented hook does not generally mean the frontend should ignore the failure and pretend it was absent. Compare hook availability, invocation and exception propagation separately in the source walk.

### What the metadata hook leaves on disk, measured

`evidence/backend-internals.json` (Measured execution, ASSISTANT_RUN, Ubuntu python3.12 3.12.3, setuptools 84.2.1) calls `prepare_metadata_for_build_wheel` directly on the specimen with wrappers around the inner functions. The wrappers record calls; they do not change arguments or results. The walk [Metadata hook: egg-info is written, converted and kept](#walks/packaging-egg-info-to-dist-info) shows each source step next to the recorded value.

| Order | Call (source) | Observed state |
| --- | --- | --- |
| 1 | `egg_info.run` (egg_info.py 322) | `trace_probe_lab.egg-info/` with PKG-INFO, SOURCES.txt, dependency_links.txt, entry_points.txt, requires.txt, top_level.txt. dependency_links.txt holds only a newline. |
| 2 | `_maybe_bkp_dir` (dist_info.py 83) | `trace_probe_lab.egg-info.__bkp__/` exists beside the original when egg2dist starts, because the hook passes `--keep-egg-info` (build_meta.py 377). |
| 3 | `bdist_wheel.egg2dist` (bdist_wheel.py 614) | `trace_probe_lab-0.1.0.dist-info/` holds METADATA, entry_points.txt and top_level.txt. PKG-INFO became METADATA; requires.txt and SOURCES.txt were not copied; the blank dependency_links.txt was deleted. egg2dist then deleted the .egg-info, and the backup was moved back. |
| 4, 5 | `_bubble_up_info_directory` (build_meta.py 340), `.egg-info` then `.dist-info` | Returned `trace_probe_lab.egg-info`, then `trace_probe_lab-0.1.0.dist-info`. Nothing moved, because dist_info already wrote at the top level. |

The hook returned `trace_probe_lab-0.1.0.dist-info`, and `metadata_directory` ended with both info directories. The requirements reach METADATA as `Requires-Dist` lines inside PKG-INFO; requires.txt is a setuptools-internal format that the .dist-info does not carry.

Two consequences follow from the source and the measurement. A frontend that lists `metadata_directory` and expects a single entry is wrong for setuptools 84.2.1. `_find_info_directory` (build_meta.py 355) asserts that exactly one directory with the suffix exists at the first level that has a match, so a metadata directory reused across two builds with different versions fails with an AssertionError inside the hook, not in the frontend.

The build_editable hook goes through the same conversion twice. The measured editable records show an `egg_info.run` and an `egg2dist` under a `.tmp-*` directory for the editable wheel's own metadata, and a second `egg_info.run` in a `*.build-temp` directory used by the editable strategy.

Ubuntu's own setuptools (python3-setuptools 68.1.2, `/usr/lib/python3/dist-packages`) is installed as an .egg-info directory with no RECORD file. The lab never runs it as a backend: every hook call here puts the lab's setuptools 84.2.1 first on `sys.path` in a `-I` process, and `evidence/wheel-provenance.json` shows that wheel's .py files are byte-identical to the PyPI wheel.

### Configuration settings are a separate input channel

Frontend options such as `--config-settings editable_mode=strict` become a mapping supplied to backend hooks. The meanings of keys are backend-specific. A key valid for setuptools is not automatically valid for another backend. Multiple supplied values and string/list treatment should be inspected in the actual hook transcript and version.

These settings differ from standardized `[project]` metadata and from a shell environment variable. They can change build behavior without changing the source file. Reproducibility records should therefore retain the actual command/config settings, not only the pyproject content. An artifact cannot always reveal which optional backend setting produced it.

## F3 — Editable installation is a protocol with multiple strategies

### What the editable wheel communicates

PEP 660 adds editable requirement, metadata and build hooks. A backend creates an intermediate wheel that installs metadata and a source-exposure mechanism. The frontend installs that wheel through its installation machinery. The artifact is a communication mechanism for the local development install, not the release wheel to publish or copy to another machine expecting the source directory to exist.

In inspected setuptools, get_requires_for_build_editable delegates to its wheel requirement path, and prepare_metadata_for_build_editable delegates to wheel metadata preparation. build_editable constructs an editable_wheel command, passing prepared dist-info information when available. This reuse explains similar metadata paths without implying regular and editable artifacts contain the same application files.

The editable_wheel command runs build subcommands, gathers outputs/mappings and selects a strategy. Source changes can therefore still require rebuilding native outputs. Editable is not a promise that changing every byte in every source/config/resource file requires no further action.

### Static path exposure, generated import hooks and strict link trees

The inspected strategy selection first recognizes strict mode. It creates an auxiliary directory and uses `_LinkTree`; the resulting path exposure refers to a link tree selected from build outputs. Deleting this auxiliary build directory can break the installed editable mechanism. A new file added later may not join that selected tree until reinstall/rebuild.

For a simple source-root mapping, setuptools can choose `_StaticPth`, which writes path entries into a .pth file. At future normal interpreter startup, site processing adds those paths. CPython imports then find source files through its path-based machinery. The backend is not secretly queried on every ordinary import to rediscover the project.

For other mappings, `_TopLevelFinder` writes a finder implementation and activation .pth. The finder maps names to source roots without broadly adding unrelated top-level directories. This is why extrapolating from a simple src project's one-line .pth to every editable installation is wrong.

Cases `strict-editable` and `hook-editable` compare real artifact members and fresh-process imports. Test an existing-file edit, a newly created module, a metadata edit and removal of auxiliary/source state independently. Their outcomes need not match. Inspect `__file__`/spec origin and the installed .pth/hook rather than assume the source location from the word editable.

### Measured strategy selection for the src and flat layouts

The same evidence file calls `build_editable` on the src-layout specimen and on a flat-layout copy, with no config settings, with `editable_mode=compat` and with `editable_mode=strict`. The walk [Editable strategy selection depends on mode and layout](#walks/packaging-editable-strategies) shows these values at each branch of `_select_strategy`.

| Record | `_simple_layout` returned | Strategy | What the editable wheel installs |
| --- | --- | --- | --- |
| src, default | True (`package_dir={'': 'src'}`) | `_StaticPth` | `__editable__.trace_probe_lab-0.1.0.pth` with one line: the absolute path of `src` |
| src, compat | True | `_StaticPth` | Same .pth; setuptools also prints a warning that compat mode is deprecated |
| src, strict | not called | `_LinkTree` | .pth naming `build/__editable__.trace_probe_lab-0.1.0-py3-none-any` inside the project; that directory holds symlinks to `__init__.py`, `cli.py` and `message.txt` |
| flat, default | False (`package_dir={}`) | `_TopLevelFinder` | `__editable___trace_probe_flat_0_1_0_finder.py` plus a .pth line `import __editable___trace_probe_flat_0_1_0_finder; __editable___trace_probe_flat_0_1_0_finder.install()` |
| flat, strict | not called | `_LinkTree` | .pth naming a link tree under the project's `build/` |

Strict mode returns before `_simple_layout` is consulted, which is why that call is absent in both strict records. The flat default is the case where a one-line path .pth would be wrong: the flat tree also has `tests/` (a package with `__init__.py`) and `docs/conf.py` at its root. Adding the project root to `sys.path` would make `tests` and `docs` importable too, although discovery packaged only `trace_probe` (the `_simple_layout` call above shows `packages=['trace_probe']`). So setuptools installs a finder that maps only `trace_probe`.

An installed run on Ubuntu python3.12 with pip 24.0 (`evidence/lifecycle-python312/`, Measured execution, ASSISTANT_RUN) confirms the default src case through a real frontend. After `pip install --no-build-isolation --editable`, site-packages held `__editable__.trace_probe_lab-0.1.0.pth` containing the specimen's `src` path. A fresh process imported `trace_probe` from `specimen/src/trace_probe/__init__.py` and saw an edited `message.txt`. `direct_url.json` recorded `{"dir_info": {"editable": true}, ...}`. The same run shows that the earlier regular install ignored the edit.

### Metadata lifetime and the process import cache

Three changes that look like editing the same project act on different state owners:

| Change | Existing process | Fresh process | Reinstallation concern |
| --- | --- | --- | --- |
| Existing exposed Python source | May keep old module in sys.modules | Usually sees updated exposed file | Normally no reinstall for simple source edit |
| Requirement or entry-point table | Existing installed metadata stays unchanged | Same installed metadata remains | Reinstall to regenerate metadata/wrappers |
| Native extension source | Existing loaded native module remains | May load old compiled extension | Rebuild native artifact; restart as appropriate |
| Newly added module under strict link tree | Old cache/tree can remain | New file may be absent from selected tree | Rebuild/reinstall may be needed |

This table describes mechanisms and strategy expectations, not a fabricated result for every backend. Use the workbench's actual cases to verify the chosen implementation. Resetting sys.modules is not equivalent to reinstalling metadata, and invalidating finder caches does not rebuild an extension.

## F4 — Installation records and uninstallation

### A wheel's members are transformed into an installation scheme

The inspected pip `_install_wheel` parses the artifact metadata, chooses purelib or platlib according to Root-Is-Purelib and maps archive paths into scheme destinations. Its internal state distinguishes installed paths, changed files and newly generated files. That distinction matters because copied source, rewritten scripts and generated wrappers require different treatment in the installed RECORD.

The installer handles members below a `.data` directory according to scheme keys such as scripts/data/headers. It validates paths so an archive member cannot simply escape the destination root through traversal. These checks are installation behavior; the app's archive viewer merely reads retained artifacts and is not itself a production installer.

It can compile installed .py files into bytecode. It generates console/GUI scripts from metadata, sets launcher properties, records INSTALLER, optionally records a direct URL origin and marks requested installation state. It then rewrites RECORD to describe final installed paths and generated/changed files.

Inspect the regular wheel's RECORD beside the installed RECORD. Expect differences when files were generated or rewritten. A RECORD hash verifies file bytes relative to that manifest; it is not an authorship guarantee, and the record's own entry has special empty hash/size treatment. `direct_url.json` can record an editable local source origin but does not make that temporary path portable.

### Uninstallation uses ownership records, not import analysis

An uninstaller needs a set of paths owned by the installed distribution. It does not inspect the application's imports and decide which source files appear relevant. In pip, uninstallation_paths and UninstallPathSet.from_dist obtain recorded paths and related artifacts. Removal can stage files for rollback; successful completion commits deletion of staged installation files.

Case `uninstall` should record before/after installed files, metadata lookup and fresh-process import behavior. The source checkout can remain intact after uninstalling an editable project because it is not simply a copied installed artifact owned for deletion. A previously imported module object can remain referenced in a running process even after installed files are removed, so test in a fresh process.

Uninstalling one distribution does not normally mean recursively uninstalling every dependency that might now be unused. Another project may still need those dependencies, and package managers have different environment-synchronization policies. Removal of user-created or unrecorded runtime data should not be inferred from a package uninstall's success line.

## F5 — Index candidates, wheel tags and native builds

### `pip install some-package`: finding is not importing

The name in this command is a distribution request. Pip queries configured candidate sources, evaluates requirements, reads metadata and chooses compatible files. It may already find installed satisfying candidates according to its options/policy. It does not begin by executing `import some_package` and asking that module to fetch itself.

An artifact's Python/ABI/platform tags must intersect the target's supported tag set. Requires-Python is a separate metadata constraint. Runtime requirements add further constraints. A compatible `py3-none-any` filename can still be ineligible because its Requires-Python excludes the interpreter; a tag-compatible native wheel can still fail at runtime when an external shared library is missing.

If acceptable wheels are unavailable and source candidates are allowed, the frontend can provision a backend and build a wheel from the source distribution. `--only-binary=:all:` intentionally changes that policy. A missing compiler/header/system library can then make source fallback fail even though version resolution found a candidate. The first concrete compiler/linker error is more useful than the outer message that wheel building failed.

The native-extension case exposes a small C module, compile/link command, extension filename, built wheel tags and an actual import/call. CPU architecture, Python ABI, extension suffix and system libraries are observable compatibility inputs. Renaming an incompatible binary's filename does not change its machine code or ABI.

### `pip install '.[dev]'`: the same pipeline with extra edges

The local project/backend path remains, and build requirements remain separate from runtime extras. After metadata preparation, requesting dev activates the declared additional requirement edges together with base requirements. The resolver must find one consistent environment satisfying all active edges and their transitive requirements.

The resulting install is regular unless editable mode was also requested. Installing an extra does not switch the package's source-exposure mode by itself. Inspect metadata and installed dependency versions separately from package origin. Case `dev-extra` records the actual command and target environment, rather than using a prepopulated author environment as proof.

### What a complete local packaging explanation must establish

For a new configuration variant, identify the original input, the reader/phase, the state mutation, the artifact difference, the installed difference and the runtime consequence. Then supply a controlled failure variant and explain the first violated contract. A configuration screenshot or a passing import alone cannot establish this entire lifecycle.

The workbench and source walks divide this task into observable boundaries. They do not claim to implement every build backend, every legacy format or every possible target platform. The skill to transfer is to locate the consumer and inspect its actual inputs/outputs, with standards and implementation details labeled separately.

## F6 — How pip starts, reads its configuration and falls back to an sdist, measured

All records in this section are in `evidence/gap-probes.json` (Measured execution, ASSISTANT_RUN, Ubuntu python3.12 with the venv's pip 24.0), produced by `experiments/gap_probes.py`.

### Two ways pip starts

`pip-start-script` reads the venv's `bin/pip`. It is a generated console script: the shebang is the venv's own `bin/python3.12`, and the body imports `pip._internal.cli.main.main`, strips a `-script.py`/`.exe` suffix from `sys.argv[0]` and calls `sys.exit(main())`. Running `bin/pip` therefore selects the interpreter through the shebang (the kernel reads it at `execve`), not through `PATH`.

`pip-start-module` runs `python -X importtime -m pip --version`. `runpy` is imported, then the `pip` package, then `pip._internal.cli.main`; 249 `pip*` modules appear for `--version` alone. `pip/__main__.py` has no row, because `runpy` executes it as `__main__` rather than importing it. Both routes reach the same `main()`; they differ in how the interpreter was chosen.

### Configuration: file, then environment, then command line

`pip-config-debug` runs `pip config debug` with `PIP_CONFIG_FILE` pointing at a file that sets `no-index = true` and `find-links` to the lab's dependency wheelhouse. pip reports the variable and the file it names (`global.no-index`, `global.find-links`), then the global files `/etc/xdg/pip/pip.conf` and `/etc/pip.conf` (absent) and the venv's `pip.conf` (absent). Three dry-run installs of `fde-app>=1` then show the precedence:

| Record | Sources of `find-links` | Exit | Selected |
| --- | --- | --- | --- |
| `pip-config-file` | the config file only | 0 | `fde-app==2.0.0`, `fde-codec==3.2.0` |
| `pip-config-env-overrides` | the file, and `PIP_FIND_LINKS` naming an empty directory | 1 | `No matching distribution found for fde-app>=1` |
| `pip-config-cli-overrides` | the file, the variable, and `--find-links` naming the wheelhouse | 0 | `fde-app==2.0.0`, `fde-codec==3.2.0` |

The environment variable replaced the file's value rather than adding to it, and the command-line option replaced the variable's. `experiments/gap_probes.py` sets `PIP_CONFIG_FILE=/dev/null` for its other probes so that no user or site file changes their results.

### Source distribution fallback

Three fresh venvs install `trace-probe-lab` with `--no-index` from local directories that also hold `setuptools` and `packaging` wheels:

| Record | Available | Exit | What pip did |
| --- | --- | --- | --- |
| `sdist-only` | `trace_probe_lab-0.1.0.tar.gz` | 0 | installed build dependencies, ran the metadata and wheel hooks ("Building wheel for trace-probe-lab"), stored the built wheel in a temporary wheel cache (the cache was disabled), installed it |
| `sdist-and-wheel` | the sdist and `trace_probe_lab-0.1.0-py3-none-any.whl` | 0 | installed the wheel; no build |
| `sdist-only-binary` | the sdist, with `--only-binary :all:` | 1 | `No matching distribution found for trace-probe-lab`; the sdist is not a candidate |

With both forms of the same version available, pip prefers the wheel. A fallback build needs the build requirements to be reachable too; here they were supplied as local wheels, which is why `--no-index` still succeeded.

### The public index

`public-pypi-download` runs `pip download -v --no-deps --index-url https://pypi.org/simple/ packaging==26.4`. pip reads the metadata file `packaging-26.4-py3-none-any.whl.metadata` from `files.pythonhosted.org` before it downloads the wheel (PEP 658 metadata served separately). The downloaded wheel's SHA-256 is `81383611…3ea2`, the value listed on PyPI and recorded in `evidence/wheel-provenance.json`; the lab's own `artifacts/packaging-26.4-py3-none-any.whl` has a different SHA-256 (`b5204adf…`) because it is a local rebuild whose `RECORD` differs (wheel-provenance). This is the one probe that needs network access.

## Primary source index for this module

Implementation inspection: retained `sources/setuptools-84.2.1/setuptools/build_meta.py`, `setuptools/discovery.py`, `setuptools/command/editable_wheel.py`; retained pip build/install files and the expanded walk's concrete build-environment, pyproject and uninstall files where present. Walk records include exact line locations and file hashes.

Standards: [pyproject.toml](https://packaging.python.org/en/latest/specifications/pyproject-toml/), [PEP 517 hook interface](https://peps.python.org/pep-0517/), [PEP 660 editable hooks](https://peps.python.org/pep-0660/), [wheel distribution format](https://packaging.python.org/en/latest/specifications/binary-distribution-format/), [entry points](https://packaging.python.org/en/latest/specifications/entry-points/), [recorded installed projects](https://packaging.python.org/en/latest/specifications/recording-installed-packages/).

Tool behavior: [setuptools discovery](https://setuptools.pypa.io/en/latest/userguide/package_discovery.html), [setuptools data selection](https://setuptools.pypa.io/en/latest/userguide/datafiles.html), [setuptools editable modes](https://setuptools.pypa.io/en/latest/userguide/development_mode.html), [pip build-system interface](https://pip.pypa.io/en/stable/reference/build-system/). These are living pages; the source/versioned measured record identifies the implementation actually inspected. When a living page's terminology disagrees with an actual callable, verify the standard and inspected source before copying the wording.
