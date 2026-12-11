# One package across every execution boundary

## H01 — Define the specimen and the question before running a tool

The original specimen is deliberately small enough that you can inspect every application file and every distribution artifact. Its distribution name is `trace-probe-lab`; its import package is `trace_probe`; its command is `trace-probe`. The runtime dependency is the distribution `packaging`. The package reads one text resource and evaluates a version constraint. The CLI parses two strings and calls that function. These names participate in separate lookup systems even though they belong to one release.

The investigation question is precise: **Can a fresh interpreter outside the source checkout find the installed module, its resource and its declared runtime dependency, and can the generated command invoke the intended callable?** This is more informative than asking whether a tool printed success. It creates observable contracts for discovery, artifact construction, dependency installation, import and application behavior.

Read the actual `specimen/pyproject.toml` and `specimen/src/trace_probe` files. Configuration is an input to a backend and other tools. The module code is an input to compilation/import. A wheel is an output of the backend and input to an installer. A runtime module namespace is an output of loading/executing code and an input to later attribute lookup. A shared filename or project name does not collapse those distinct entities.

| Boundary | Input | Component responsible | State/output to inspect |
| --- | --- | --- | --- |
| Launch | shell words, PATH, environment | shell/kernel/CPython startup | selected executable, argv, prefixes, paths |
| Project selection | local path and extras | pip/build frontend | selected source root and build configuration |
| Backend loading | `requires`, backend reference/path | frontend/build context | available backend distributions and hook calls |
| Artifact construction | source, metadata and discovery rules | setuptools | sdist/wheel members and generated metadata |
| Installation | selected compatible wheels | pip installer | target files, wrappers, installed records |
| Import | module name and interpreter state | importlib/finders/loaders | module origin, namespace and cache |
| Application | version/constraint strings | specimen + packaging | boolean result or a located exception |

Each row can fail independently. A metadata-only wheel can install while the application import fails. A complete wheel can be installed in one interpreter while another interpreter reports no module. A command wrapper can target the wrong interpreter while `python -m trace_probe.cli` works in the intended environment. These outcomes point to different state owners.

## H02 — Read the configuration as a set of consumer contracts

The specimen's build table names `setuptools.build_meta` and declares its required backend distribution. `[project]` describes the distribution and runtime requirements. Package discovery searches `src`. Package-data selection includes text files under `trace_probe`. The scripts table advertises `trace_probe.cli:main`. Pytest and mypy settings belong to their tools and do not cause Python startup to enforce those settings.

Use the TOML inspector first. Parsing constructs nested values; actual finder output on its fixed tree tests one subset of discovery. Then choose **Open in real build lab**. That transfers the edited text to a controlled builder using fixed original source. The builder performs real metadata/build/install operations for an explicitly supported subset. A rejected edit means the local experiment interface does not support that executable/configuration freedom; it is not proof that the underlying packaging standard forbids it. Dedicated fixed cases demonstrate in-tree backends, remapping and extensions.

A productive field experiment has four observations: the parsed value, the consumer that reads it, the generated artifact/diagnostic, and a fresh execution that tests the resulting contract. Changing `description` should affect metadata without changing the package's function result. Changing discovery can affect package membership. Changing `requires-python` affects candidate/installation eligibility rather than automatically choosing another interpreter. Changing a script target changes generated entry metadata/wrappers after reinstalling; it does not rewrite an already-imported module.

The **Field ownership reference** supplies omitted/malformed distinctions. Its linked case is a related measured specimen, not a claim that every possible value of that field was tested. Compare the case's exact configuration to the variation you intend to investigate.

## H03 — Observe backend negotiation rather than infer it from a progress line

Open the [in-tree backend case](#workbench/backend-path) and [hook transcript](#workbench/build-hook-transcript). The fixed backend delegates to setuptools while recording hook name, arguments, interpreter identity, search path, backend version, return value and any raised exception. These records cross a real frontend/backend boundary; they are not generated by the execution stepper.

A metadata hook receives an output directory and writes a dist-info directory, returning its basename. A wheel hook receives an output directory and writes a wheel, returning its filename. Configuration settings are backend-specific data passed through the frontend. Requirements hooks return additional distributions needed before later hooks. These values describe a protocol; application imports are not the communication mechanism between the frontend and backend.

The [dynamic build-dependency case](#workbench/dynamic-build-dependency) makes the otherwise invisible second provisioning pass observable. The fixed requirements hook adds `lab-dev-sentinel==1.0`. Its first record has no sentinel distribution available. Subsequent metadata/build records show the sentinel available in the backend context. The wheel's runtime Requires-Dist does not name it, and the target application environment does not import it merely because it was a build requirement. Static build requirements, hook-reported build requirements and runtime requirements are three separate inputs/graphs.

Use the actual `target_identity` and hook identities to determine how the frontend implemented isolation in that run. A temporary prefix/path strategy and a separately created venv can have different `sys.executable`/`sys.prefix` observations. The inspected pip version supports concrete isolation implementations; do not convert one capture into a claim that every build context always has a separate interpreter executable.

The source walkthroughs explain where pip reads pyproject, provisions build requirements, obtains metadata and delegates wheel construction. The source has branches; the UI's selected walk is an explanatory path, not a universal native call stack.

### The hook exchange inside an install, measured

Evidence: measured execution, ASSISTANT_RUN, records `pip24-install` and `pip24-editable` in [the hook-exchange run](#experiments/hook-exchange) (Ubuntu python3.12, Ubuntu pip 24.0, setuptools 84.2.1 from the offline wheelhouse, default build isolation).

- **Separate processes:** pip never imported the backend. Each hook ran as its own child: the venv's `python`, then `pip/_vendor/pyproject_hooks/_in_process/_in_process.py`, the hook name and a new temporary directory.
- **What crossed the boundary:** the backend name travelled in one environment variable, `PEP517_BUILD_BACKEND=setuptools.build_meta`. The hook's arguments went in `input.json` and its result came back in `output.json`; those were the only two files in the directory afterwards.
- **Capability check:** before the editable hooks, pip 24.0 ran a `_supported_features` child. Its `output.json` was `{'unsupported': False, 'return_val': ['build_editable']}`, so pip went on to `get_requires_for_build_editable` rather than falling back.
- **Regular install:** `get_requires_for_build_wheel` returned `[]`, `prepare_metadata_for_build_wheel` returned `trace_probe_lab-0.1.0.dist-info` and `build_wheel` returned `trace_probe_lab-0.1.0-py3-none-any.whl`. A nested `pip install` into a temporary prefix had installed `setuptools>=77` before the first hook.

The [execution explorer](#execution) now shows these values beside the schematic state for the operations `pip install .` and `pip install -e .`, at the step "Run each hook in a child process". Stepping does not run pip; the values come from the recorded run.

## H04 — Compare source, archive and installed state

The [regular wheel case](#workbench/metadata-static) retains generated wheel members and installed metadata. Expand METADATA, WHEEL, RECORD and entry_points.txt. Then inspect the generated wrapper and installed direct_url.json/INSTALLER/RECORD. Some installation artifacts were generated or rewritten by the installer and were never present as identical bytes inside the original wheel.

The native-extension case adds a platform-specific compiled module and a corresponding wheel tag. It captures the compiler command and explicit compiler-selection overrides. The initial attempt failed because the selected Python's recorded compiler name was unavailable. That original failure is retained separately; the successful GCC override is also recorded. A missing compiler is not a dependency-resolution failure. Build metadata can be valid while native compilation fails. The [native tag experiment](#experiments/native-tags) then asks actual pip to accept that unchanged native wheel for its matching Linux/CPython3.12 target and reject it for a Windows target or CPython3.13 ABI. Those foreign-target checks do not execute a foreign binary.

The [flat/src case](#workbench/flat-src) controls working directory before installation. The flat checkout exposes its top-level package when that checkout is searched. The src checkout requires an installation or explicit source exposure. Outside both checkouts, neither uninstalled package is available. After installing the wheel, a fresh interpreter outside the checkout locates the installed artifact. Inspect origins to identify which boundary a test actually exercised.

The package-data matrix builds sdists and then wheels from those sdists. With a MANIFEST entry present, the source archive can contain the resource even when include-package-data is disabled for wheel construction. Enabling the wheel-selection rule changes the built artifact. Removing the source input from the archive means a later wheel build cannot reconstruct that missing resource from the original checkout. This is why inspecting only the final source tree or only one artifact format can hide a release error.

Open the [matrix and tool-consumer evidence](#experiments/data-tools). Its observations include both source-archive membership and wheel membership for the controlled variants. Resource availability in an editable checkout is a different observation from resource availability in a clean installed wheel.

## H05 — Trace fresh regular and editable executions

The [local source-install case](#workbench/local-install) executes pip installation directly from the project. The [local dev-extra case](#workbench/local-dev-install) selects the dev extra in that same frontend request. The extra adds an original sentinel requirement so the experiment remains offline and transparent. The separate configuration-consumer suite installs and executes real pytest, mypy and Ruff to demonstrate their own settings.

After installation, a fresh process initializes paths/site state, asks import machinery for `trace_probe`, executes its body and imports its declared dependency. The CLI wrapper identifies an interpreter before it imports/calls the advertised object. `importlib.resources` reads the package resource through a package-aware API. The version-specifier function invokes packaging's grammar/semantics rather than lexically comparing strings.

Compare [strict editable](#workbench/strict-editable) and [import-hook editable](#workbench/hook-editable). In strict mode, existing linked source changes can become visible while a newly added file remains outside the linked exposure tree. In the remapped layout, setuptools generates a finder strategy that you can inspect as installed source. The simple src-layout editable wheel in the original archive explorer instead demonstrates a path-based mechanism. These are separate measured strategies; the editable contract does not require one universal implementation.

Reinstallation regenerates installed metadata and entry wrappers. Restarting the process refreshes ordinary import execution. Invalidating finder caches refreshes finder state. These operations solve different stale-state problems. Choose the operation that owns the stale object rather than repeat all three until something appears to work.

### Phase order and module origin, measured

Evidence: measured execution, ASSISTANT_RUN. Two separate runs are used, and each value names its run.

- **Order inside one regular install** (`pip24-install` in [hook-exchange](#experiments/hook-exchange)): pip's output shows metadata preparation finishing, then `Processing <lab>/artifacts/packaging-26.4-py3-none-any.whl (from trace-probe-lab==0.1.0)`, then the wheel build starting. The runtime dependency named in the prepared metadata was found before the project's wheel existed. Both distributions were installed in one final step.
- **Where the import came from** ([lifecycle-python312](#experiments/lifecycle-python312), records 9, 17 and 18): after the regular install, a fresh interpreter reported `trace_probe.__file__` under the target venv's `site-packages`. After the editable install it reported the checkout's `src/trace_probe/__init__.py`, and `sys.path` held the checkout's `src` directory, which matches the one line in `__editable__.trace_probe_lab-0.1.0.pth`.

These two runs used different temporary directories and are not one continuous session. The lifecycle paths still show their original `/tmp/python-engineering-…` names.

## H06 — Diagnose the earliest violated contract

A useful failure report contains the exact command, selected interpreter, working directory, relevant configuration, first meaningful diagnostic, exit status and the artifact/state that disproves the competing explanation. “Import broken” is too vague if metadata preparation never completed. “Dependency missing” is too vague if the installed wrapper invokes another interpreter.

| Observation | First boundary to inspect | Controlled next observation |
| --- | --- | --- |
| Backend cannot be imported | build requirements/backend reference/path | hook context and provisioning stderr |
| Wrong root produces no package or a build error | package discovery | exact finder/build diagnostic and wheel members |
| Build succeeds, resource read fails | data selection and artifact completeness | wheel member list plus clean resource invocation |
| Requires-Python rejects the target | metadata/candidate eligibility | target version and actual metadata restriction |
| Strict editable sees old files but not a new module | source exposure strategy | installed .pth/link tree and reinstall behavior |
| Module origin is unexpected | startup paths and runtime cache | executable, sys.path, spec/origin and fresh-process comparison |
| Missing README is nonfatal in this backend | metadata input policy | actual warning plus generated long-description metadata |
| Uninstall leaves a directory | installer ownership | installed RECORD and untracked file membership |

The README case is intentionally valuable because the measured result is not the most dramatic failure one might predict. The current backend warns but builds. Preserve that observation and its version. Do not turn a warning into a claimed exception for narrative convenience.

The uninstall case adds an untracked file before removal. Pip removes its recorded installation while retaining the unrelated file. The remaining directory can participate in implicit namespace import even though distribution metadata is gone. Inspect the post-uninstall namespace/spec separately from `importlib.metadata.version`. Distribution removal and the process-wide possibility of resolving a filesystem name are distinct contracts.

## H07 — Use reproducibility evidence at the appropriate target scope

A requirements declaration states acceptable inputs. A resolved plan records chosen candidates for a target or target set. Artifact hashes identify accepted bytes. A wheelhouse makes selected bytes available offline. An interpreter/OS/toolchain declaration describes the environment in which those bytes can be used. Application tests establish a particular behavior under that environment. These layers support one another; none substitutes for all the others.

The dependency collection provides original wheel candidates with real PEP 440 versions and metadata edges. Actual pip/uv cases capture backtracking, conflicts, extras, marker selection, constraints, hash installation, tamper rejection and missing offline artifacts. The transparent browser resolver uses the same metadata but its own explicit finite search and prerelease policy. Comparing its decisions with real tool reports teaches where a simple model ends and a production resolver's policies begin.

The loopback index experiment observes real Simple-index HTTP requests and pip's cache state without relying on a public package service. Separate empty download destinations prevent an existing output file from masquerading as a cache hit. Index-page revalidation and wheel-body reuse are separate operations; use the request log and pip output rather than infer one from elapsed time. No universal performance claim follows from those two passes.

To investigate a different target, change its Python/platform marker fields and supplied compatibility tags, then state whether you performed only resolution or actually executed a compatible artifact. A Windows-target resolution on Linux does not demonstrate Windows execution. A debug CPython 3.12.3 structure measurement does not imply every release build has identical allocator overhead. These distinctions allow deep investigation without fabricated certainty.

### Why one source gave three wheel hashes, measured

The lab holds three builds of the unchanged specimen, all 2,663 bytes, with three different SHA-256 values (the retained lifecycle wheel, the lifecycle `pip wheel` run and the `pip24-install` build). [The wheel reproducibility run](#experiments/wheel-reproducibility) (measured execution, ASSISTANT_RUN; Ubuntu python3.12, pip 24.0, setuptools 84.2.1) rebuilt the specimen seven times and compared every zip member.

| Pair compared | Same SHA-256 | Member bytes that differ | Zip timestamps that differ |
| --- | --- | --- | --- |
| same copy, rebuilt 2 s later | no | none | the five dist-info files |
| copy with `__init__.py` touched | no | none | dist-info files and `__init__.py` |
| both with `SOURCE_DATE_EPOCH=315532800` | yes | none | none |
| touched copy, `SOURCE_DATE_EPOCH` set | yes | none | none |
| `message.txt` edited, `SOURCE_DATE_EPOCH` set | no | `message.txt`, `RECORD` | none |
| retained lifecycle wheel and a new build | no | none | the five dist-info files in the recorded run; a fresh clone also changes the three source files' timestamps |

- **Cause:** every member's contents matched. The hash changed because each zip entry stores a timestamp: source members carry the file's modification time and the generated dist-info files carry the time they were written.
- **Fix measured here:** with `SOURCE_DATE_EPOCH` set, every member was stamped 1980-01-01 00:00:00 and repeated builds were byte-identical. A real content change still changed the hash.
- **Limit:** one backend, one pip and one archive format were measured. A hash lock pins the exact bytes you accepted; it does not mean a rebuild from source will reproduce them unless the build is made reproducible.

## H08 — Practise independent explanations using changed conditions

Use this companion to generate concrete predictions and then test them. The learner's Note Store remains independent. For a selected mechanism, explain the current state without the source excerpt visible; change one condition; predict the earliest affected phase; execute a disposable experiment; and defend why the observation supports the diagnosis.

Useful transfer tasks include changing package discovery without changing the distribution name; introducing a runtime dependency without adding it to build requirements; making a namespace portion become a regular package; making source metadata stale under editable installation; excluding a resource that passes checkout tests; and choosing a target that activates another dependency edge. These tasks share causal foundations while varying the failure surface.

Do not count reading a section, copying a command or accepting assistant-written code as independent implementation mastery. For the primary course, bring the exact commit, your commands/results and your own explanation back to the ChatGPT Project. The companion supplies mechanisms and original experiment specimens; it does not grade or complete the course assignment.
