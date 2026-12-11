# Coverage and evidence — expanded revision 2

11 December 2026, Asia/Kolkata. This report supersedes the first implementation's report, retained under reports/v1/. It describes the original supplementary Python Engineering Lab, not the paid course or learner mastery.

The initial module now has five deep-reader modules covering Parts A–H, 74 navigable sections, approximately 32,400 words of new deep material, 28 source walkthroughs with 153 verified locations, and 180 unique literal source excerpts. The shorter 39-section orientation remains available separately. Counts describe artifact structure; they are not evidence of educational completeness by themselves.

[REQUIREMENT_MATRIX.md](REQUIREMENT_MATRIX.md) maps 162 technical bullets/integration requirements to explanatory modules and retained experiment collections. Each cited collection specifies the exact variant and runtime measured.

## Technical coverage

| Requested area | Explanatory depth and source | Functioning investigation / measured evidence | Boundary |
| --- | --- | --- | --- |
| A: shell words/PATH, process creation, execve, ELF, linker and C startup | Dedicated command, ELF, VM and native-disassembly sections with exact CPython entry paths | Actual native C compile/disassembly, executable headers and process mappings; reversible operation model | strace/ptrace blocked; GDB unavailable. Recipes retained. |
| A: initialization, interpreter/thread state, tokenizer/parser/compiler, code/functions/frames/evaluator | 17 sections; structure tables, alternate call entrances and failure paths; seven source walks | 19 successful exact-CPython3.12.3-debug commands: compilation, audit/profile transitions, frame state, specialization and layout extension | Source explanations are not represented as a captured universal native stack. |
| A: objects, ownership, refcounts, cycles, allocators and mappings | Header/payload/container distinctions, owned/borrowed references, GC graph reasoning, arenas/pools/raw allocation and page-fault interpretation | Measured 2→3→2 mortal-object refcount changes, weakref cycle collection, allocator stats, native structure sizes/offsets, tracemalloc/resource counters; interactive captured-state explorer | Values describe a 64-bit debug build. No physical page-table access or portable exact RSS claim. |
| B: module/package/distribution identities, namespaces, cache lifecycle and partial initialization | 16 imports/venv sections; seven source walks across importlib/site/venv/getpath | 23 exact-baseline evidence records plus five nested bytecode-policy executions: observers/loaders/path hooks, cleanup side effects, regular-vs-namespace precedence, None cache block, binding behavior | The editable path simulator remains a bounded model; real probes provide omitted mechanisms. |
| B: relative imports, script versus -m, startup paths, .pth and bytecode policy | Concrete metadata/path tables and source decision branches | Actual direct/-m comparison, timestamp/checked-hash/unchecked-hash policies, sourceless bytecode, -B cache reading, reload/cache distinctions, .pth side effects and partial failure | No arbitrary finder or source code executes from browser editor input. |
| C: venv artifacts/config/links/prefixes/activation/shebangs/relocation/isolation | Dedicated filesystem/startup explanation and explicit 3.12-versus-3.14 difference | Actual venv startup normal/-s/-S/-I, symlink/config snapshot, relocated activation versus explicit interpreter; installed wrapper bytes in build cases | Venv is not described as kernel/network/OS isolation. Containers are compared mechanistically without creating one. |
| D: every named packaging component and historical interfaces | Independent entity explanations and consumer/phase maps; standards separated from executables/formats/services | Actual pip/build/setuptools/packaging tools and artifacts; private Simple index request/cache experiment | Public PyPI availability and every legacy backend branch are not independently tested. |
| E: TOML values, build-system, project metadata, extras/dynamic/scripts/entry points | Per-field semantics, ownership, omissions, errors and verification in deep module plus 28 field-lab records | Real tomllib API; actual fixed-tree finder; bounded real edited-config build; measured backend-path, dynamic version, build requirements, remapping, filtering, namespaces, data, missing readme, Python restriction and static/dynamic conflict | The editor is a safe subset for a fixed specimen, not a complete schema/backend emulator. Dedicated cases cover executable boundaries. |
| E: package data and tool configuration consumers | Detailed MANIFEST/sdist/wheel distinctions; pytest/mypy/Ruff settings attributed to their consumers | Three actual package-data/sdist→wheel variants; actual pytest/mypy/Ruff runs with controlled settings changes; 15 commands and nine assertions | GUI entry-point metadata is measured; Windows GUI launcher behavior is not. |
| F: local install, editable install, build, named requirement and local extra | Full phase descriptions, six reversible operation models, frontend/backend source walks and hook contracts | 25 real packaging cases with 51 acceptance checks; literal pip install . and .[dev]; actual PyPA isolated sdist→wheel; actual pip/uv named-distribution operations | Recorded original dev sentinel keeps the extra experiment offline; tool consumers are measured separately. |
| F: isolation/hook negotiation/metadata/discovery/native compilation/install records/uninstall | Concrete pip virtual/venv implementations, setuptools hook outputs and strategy branches | A nonempty hook-reported build requirement becomes available to backend but not runtime; actual native extension, wrapper/metadata bytes, uninstall preserving untracked file, namespace after uninstall | The first compiler-name failure is retained separately from the successful explicit GCC run. |
| F: regular and multiple editable strategies, archive contents and compatibility | Path exposure/import-hook/strict link-tree explained from source | Actual simple-src editable wheel, remapped finder files, strict existing/new-file distinction, regular/native wheel members; actual pip accepts native Linux312 target and rejects Windows/313-ABI targets | Foreign-target validation does not execute a foreign binary. Temporary editable origins are historical. |
| G: real requirements/version grammar, markers/extras/groups/constraints and graph search | 19 deep sections, real PEP440/508 primitives, finite target-aware resolver, three pip source walks | Actual pip backtracking/conflicts/cycles/markers/extras/groups/constraints/prerelease policy; seven browser target presets and graph/decision trace | Transparent model policy differs from pip/uv; no index downloads or metadata builds occur in the resolver editor. |
| G: pins/requirements/locks/hashes/cache/offline/target scope and pip-vs-uv | Intent versus plan versus artifact/environment explained with controlled changes | 32 actual pip/uv commands and 14 assertions; clean hash install, tamper rejection, missing offline wheel, pip/uv pylocks, uv project lock/compile/sync; actual Simple-index request/cache passes | No popularity, universal performance, public-index/yanked or cross-platform execution claims. |
| H: original integrated src package, types/tests/runtime/dev/CLI/data and complete lifecycle | Eight integrated sections connect state owners, actual cases, source walks, failure diagnosis and independent transfer tasks | Full source, fixture artifacts, clean target tests/CLI/resource checks, filesystem changes and deliberate failures | The learner's Note Store and course assignments are not implemented or accepted by this companion. |

## Interaction coverage

| Interaction | Current implementation |
| --- | --- |
| Execution explorer | Six reversible schematic operations with actor/state/source expansion; separate measured-state explorer for refcounts, cycles, frames, tokens/AST/code/namespaces, adaptive bytecode, allocation counters and structure layouts. |
| Expandable layers | Operation-context details, retained source links and stateful source walkthroughs explaining inputs, outputs and failure boundaries. Distinct call entrances stay distinct. |
| Import simulator | Editable paths/cwd/files/packages/__init__.py/cache/alias request and one .pth path model; real import probes complement intentionally excluded execution features. |
| Pyproject explorer | Real parsing/finding plus field-specific changes and transfer into bounded actual build/install experiments; dedicated fixed cases for broader backend mechanisms. |
| Dependency explorer | Editable real-version candidate metadata, requirements/constraints/target fields, explicit prerelease policy, active directed graph and reversible decision log; actual pip/uv evidence linked. |
| Wheel explorer | Actual regular, editable and native artifact records, metadata/member hashes, binary identification; installed additions separately retained. |
| Source explorer | 28 sequential walkthroughs, 153 exact symbol locations, full retained files and hashes; 180 excerpt catalog entries. |
| Failure laboratory | Original 12 prediction/reveal entries plus actual workbench, dependency, import, data/config and native-tag failure captures. |
| Navigation/usability | Deep content split into 74 sections, searchable sidebar, semantic rendered tables/headings/code, light/dark themes, responsive CSS, copy controls and focus/skip behavior. |

## Verification scope

- Python application/API/content/source/artifact tests: retained in evidence/server-tests-v2.log.
- JavaScript model and Markdown tests: retained in evidence/model-tests-v2.log.
- Packaging acceptance assertions: evidence/workbench/verification.json.
- Exact-runtime, import, dependency, data/tool and compatibility assertions: their individual evidence collections.
- Browser verification: evidence/browser-qa-v2.json records observed interactions separately from automated tests.

Passing these checks verifies particular software/evidence contracts. It does not certify every explanation as exhaustive, establish learner mastery or represent a formal accessibility audit.

## Remaining environment or model limits

The original brief permits reproducible local recipes when system-level tools cannot run. Those recipes are provided for GDB/strace. The workspace still blocks ptrace and lacks GDB; no bypass was attempted. Physical page-table/hardware traces and foreign-platform native execution are not claimed.

A general CPython emulator, arbitrary-code sandbox, every possible backend/schema and production pip/uv resolver are not implemented. The requested educational mechanisms are explained with explicit model scope and real controlled evidence, rather than pretending those bounded tools reproduce entire production systems. See [LIMITATIONS.md](LIMITATIONS.md) for precise interpretation.
