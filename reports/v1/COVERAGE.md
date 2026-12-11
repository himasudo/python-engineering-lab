# Coverage and evidence report

Prepared 10 December 2026, Asia/Kolkata. This is an original supplementary resource, not an archive of Zero-to-FDE. Implementation status and verification status are separate. **Implemented** means a functioning explanation/tool is present, not that every detail of the real technology is simulated. **Partial** identifies limits on requested depth or execution; **Missing** means no implementation/evidence for that component.

## Requested initial module

| Topic | Implementation | Evidence / boundary |
| --- | --- | --- |
| A: shell resolution, PATH, process creation, execve | Implemented explanations and reversible operation trace | Actual interpreter identity; strace attempted but denied. Shell-specific optimizations documented. |
| ELF executable, sections vs segments, dynamic linker, shared mappings | Implemented explanation, memory schematic, native probe | Actual readelf program/section tables and objdump main; CPython executable inspected. |
| Virtual address space, MMU/page tables, demand paging, faults | Partial: causal explanation and mapping visualization | Actual /proc/maps and resource counters; no page-table walk or hardware trace. |
| CPU instructions vs bytecode vs source/config | Implemented explicit separation and native/bytecode comparison | Actual C compile/disassembly and Python disassembly. |
| CPython entry, initialization, interpreter/thread state | Implemented explanation, pinned sources and stepper | CPython v3.12.3 source inspection; not a native debugger trace. |
| Tokenization, parsing, AST and compilation | Implemented explanation, AST probe, tokenizer/parser/compiler locations | Fixed source compiled/measured on 3.12.16; no interactive parser internals debugger. |
| Code objects, frames, locals, operand stack and function calls | Implemented explanations and reversible small stack model | Actual AST/disassembly/frame introspection plus bounded simulated stack. |
| Evaluation loop, specialization and bytecode dispatch | Partial: source-backed explanation, opcode inspection | No complete instruction-by-instruction CPython emulator or performance model. |
| PyObject, references, refcounts, cyclic GC | Implemented explanations, reference-binding visual and probes | Symbolic identities/known bindings; absolute refcount visualization is intentionally not claimed. |
| Allocation, arenas/pools and virtual memory | Partial: explanation and allocation probes | Real shallow sizes/tracemalloc/maps; no live arena/pool inspector. |
| Native builtins/extensions and alternative implementations | Partial: mechanisms and compatibility discussion | No native Python extension compilation/import experiment; no PyPy measurement. |
| B: modules vs packages vs distributions | Implemented explanations and distinct specimen names | Distribution metadata/import origin/CLI independently measured. |
| Module namespaces and execution | Implemented source/explanation/cache model | Actual namespace/spec probe and circular import execution. |
| Regular and namespace packages, __init__.py | Implemented editable virtual filesystem model | Tested aggregation and later regular-package precedence. |
| Absolute/relative imports and direct-script vs -m context | Partial: explanation and local recipe | Absolute/dotted import simulation; relative-import execution not simulated. |
| sys.path initialization, flags, site and .pth | Implemented explanations, actual path inspector, source | Version boundary for 3.14 explicit; only one optional .pth strategy modeled in import tool. |
| sys.modules, partial initialization and cache lifetime | Implemented stateful import model and explanations | Cache hits/None/cleanup tested; actual circular failure/success captured. |
| sys.meta_path/spec/finders/loaders/path hooks | Partial: detailed explanation, source excerpts and observer recipe | No interactive arbitrary finder execution; observer variant not measured. |
| Source, bytecode and extension loaders | Partial: explanation and source | Simulator only models .py and implicit namespace packages. |
| __name__/__package__/__spec__/__file__ | Implemented explanation and inspection recipe | Live module spec probe; not a full -m/script differential experiment. |
| __pycache__, timestamp/hash invalidation | Partial: explanation and reproducible investigation direction | No hash-cache mode viewer; exact variants not measured. |
| Shadowing and cwd-dependent imports | Implemented import model with mutable paths/cwd/cache | Tested search precedence; builtins/frozen/custom hooks explicitly excluded. |
| C: venv artifacts, config, symlinks, prefixes and startup | Implemented explanations, pinned venv source, runtime inspector | Actual disposable venv creation, prefix and file results. |
| Activation versus interpreter startup | Implemented explanation and relocated venv experiment | Real stale activation path and explicit relocated interpreter output. |
| pip/interpreter relation, shebangs, generated commands | Implemented separate phase explanations | Actual console wrapper executed in clean environment. |
| Isolation boundaries vs containers | Implemented explanatory comparison | No container creation or kernel namespace measurement. |
| D: pip, setuptools, wheel format/tool, build, packaging, indexes/PyPI | Implemented explicit identities, interfaces and lifecycle explanations | Installed source and tool versions recorded; no public-index availability survey. |
| sdists, built distributions, metadata, package discovery, entry points | Implemented explanations, real artifacts and viewer | Actual hook builds, frontend build, archive contents, wrappers and installed records. |
| distutils/setup.py history and modern hook separation | Implemented explanation | Not an executable historical tool-version comparison. |
| E: TOML syntax/parsed structures/types | Implemented real tomllib API and editable text | Parse errors, dates and malformed request tests. |
| build-system requires/backend/backend-path | Implemented detailed field ownership reference and bounded checks | Never executes arbitrary configured backends; complete schema validation absent. |
| project name/version/description/readme/requires-python/dependencies | Implemented field reference and metadata mapping | Actual wheel METADATA separately inspected; preview remains illustrative. |
| optional-dependencies/dynamic/scripts/entry points | Implemented field reference, extra trace, actual entry-point artifact | Actual .[dev] dependency installation not measured. |
| setuptools package-dir/discovery/include/exclude/namespaces | Partial: real finder on fixed tree, field reference | Arbitrary package-dir mappings parsed but not applied by preview. |
| Package data and flat vs src layout | Implemented explanation, resource tests, mutable discovery root | General backend MANIFEST/data interactions are not fully emulated. |
| Pytest/mypy/Ruff configuration | Implemented ownership/reference material | App does not execute editor tool settings; mypy/Ruff not run on learner work. |
| Omitted/malformed fields and expected artifacts/failures | Partial: per-field reference, actual artifact view, bounded errors | Not every legal schema/backend combination validated or predicted. |
| F: pip install ., -e ., build, index package and .[dev] | Implemented end-to-end explanations and six operation traces | Real hooks, pip isolated wheel build, clean wheel install, editable install and build frontend. Exact install . and dev-extra variants unmeasured. |
| Build isolation, requirements, hooks and metadata | Implemented source and state exploration | Actual isolated pip/build paths using labeled offline backend fixture. |
| Resolver/candidate metadata/version compatibility | Implemented causal explanation and integer model | Not pip's full resolver; no public-index source fallback timing experiment. |
| Native extension compiler/ABI/platform constraints | Partial: explanation and compatibility recipe | No Python native extension build or incompatible binary execution. |
| Wheel contents, METADATA/WHEEL/RECORD/entry points | Implemented literal archive viewer | Archive bytes/hash tests and installed metadata records. |
| Before/after install filesystem and uninstall records | Partial: real added-file diff; uninstall mechanism explained | No captured uninstall command or full uninstall-state visualizer. |
| Editable strategies and stale metadata | Implemented strategy-specific explanation and actual simple-src wheel | Setuptools strict/link-tree and custom hook variants are described, not executed. |
| G: direct/transitive/build/runtime graphs, markers/extras | Implemented explanations, real grammar/marker probe | Integer resolver intentionally excludes markers/extras; real marker test separate. |
| Resolution, conflict, backtracking and cycles | Implemented mutable graph model and step log | Tested satisfiable/unsatisfiable cycles and retroactive constraints. |
| Constraints, requirements, pins, hashes and locks | Implemented distinctions, practical reference and artifact hashes | No complete hash-locked deployment matrix or lockfile round-trip measurement. |
| Indexes/caches/offline/platform/Python dependencies | Implemented explanations and offline wheelhouse experiments | No exhaustive cross-platform resolution or cache benchmark. |
| pip freeze limits; pip/uv mechanisms; current standards | Implemented original comparison with official references | uv not executed; no unsupported tool-support/performance claim. |
| H: original src package with types/tests/runtime/dev deps/CLI/data | Implemented specimen separate from Note Store | Clean installed tests, CLI and resource checks; dev-extra tools not independently installed. |
| Source→config→discovery→build→wheel→install→startup→execution | Implemented combined content/tools/experiments | Evidence labels separate real measurement from simulated traces. |

## Requested interactions

| Interaction | Status | Verification |
| --- | --- | --- |
| Reversible execution stepper and state inspector | Implemented six operation traces | Browser next-step and state change; structured trace integrity tests |
| Expandable abstraction/implementation layers | Partial: each trace expands into linked source and explanation | No universal recursive native-call graph |
| Editable import simulator | Implemented bounded path/cache/namespace model | 11 model behavior tests plus statement binding; browser origin/namespace checks |
| Editable pyproject explorer | Implemented real parsing/finder, bounded schema checks | Server API tests; browser valid/wrong-root behavior |
| Dependency explorer | Implemented graph, mutable requirements, reversible search log | Backtracking/conflict/cycle tests; browser success/conflict |
| Real wheel explorer | Implemented | Archive bytes verified; regular/editable browser selection |
| Memory/execution visuals | Partial: schematic regions, object bindings, operand stack and actual maps | No true CPU/page-table debugger or live per-object refcount timeline |
| Versioned source explorer | Implemented 27 literal excerpts and full selected files | File hashes and excerpt-byte tests; browser navigation |
| Failure laboratory | Implemented 12 prediction/reveal recipes | Browser disclosure; most real variants remain recipes |
| Search/theme/responsive structure | Implemented | Desktop/light-theme/browser search checks; narrow viewport not interactively measured |
| Keyboard/screen-reader basics | Implemented semantic controls, labels, skip link, focus styles | AX tree observed; no formal WCAG certification or complete assistive-tech audit |

## Material gaps

1. No exact CPython **3.12.3 runtime** exists here; 3.12.3 implementation sources are pinned and measured runtime is **3.12.16**.
2. GDB absent; strace/ptrace denied. Native stepping, page tables and CPython native call traces remain unmeasured.
3. No arbitrary Python/backend execution sandbox; editor input cannot install/build arbitrary projects.
4. No full import system emulator, complete packaging schema/backend emulator or PEP 440/pip resolver.
5. No native Python extension build, multi-platform wheel test matrix or uv execution.
6. The content is substantial original explanatory coverage, not an exhaustive textbook or complete line-by-line source audit.

These gaps are disclosed rather than replaced with fake data. No paid service, deployment, public repository, profile change, assignment implementation or learner-mastery claim was part of this deliverable.
