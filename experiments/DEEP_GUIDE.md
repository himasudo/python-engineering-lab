# Expanded experiment guide

Every collection below has actual evidence. Use the recorded argv/cwd/runtime and interpretation rather than copy incidental addresses or counts into a new claim. Scripts create private temporary specimens and never modify the learner's assignments. Run from the application directory in its dedicated environment.

## Exact CPython baseline

**Question:** Which observations can be correlated with the exact v3.12.3 implementation instead of a later patch runtime?

**Prerequisites:** Python3.12+ to run the driver; GCC/make and ordinary development libraries to compile CPython privately. The official source archive is retained; no system interpreter replacement occurs.

```bash
python research/build_cpython.py
python experiments/execution_deep.py --python .research/Python-3.12.3/python --cpython-source .research/Python-3.12.3
```

**Evidence:** `evidence/cpython-build.json`, configure/make/identity logs, and `evidence/execution-deep.json`.

**Controlled variables:** fixed source tag, debug configure flags, fixed probe code, recorded compiler/runtime. Selecting an interpreter preserves its invocation path so a venv symlink is not accidentally replaced by its resolved base interpreter path.

**Observe:** nineteen actual commands cover identity; token/AST/code transitions; syntax/scope/runtime failure phases; audit/profile callbacks; two callee-local snapshots sharing code; mortal-reference deltas; weakref cycle collection; allocation/page counters; allocator statistics; adaptive bytecode; startup flags; matching-header C layout extension; venv prefix behavior.

**Why:** Runtime objects, compiler output, frame state, references, allocator state and OS mappings have different owners/lifetimes. The deep module explains the structures/call paths behind each probe.

**Limits:** This is a 64-bit debug build, not a claim about exact release-build allocator bytes. Page counters are aggregate observations. GDB/ptrace was unavailable when this collection was captured; a later release/debug collection with GDB is described under Native trace collection below. Concrete explanatory counters correspond to the retained run and vary on rerun.

## Import and venv machinery

**Question:** Which cache/search/startup boundary explains an observed import result?

```bash
python experiments/imports_deep.py --python .research/Python-3.12.3/python
```

**Prerequisites:** Selected Python with its stdlib/venv support; ensurepip is not required for these probes.

**Evidence:** `evidence/imports-deep.json`:23 records including one filesystem snapshot and five nested pyc-policy executions.

**Controls/observations:** Fixed temporary modules, observers, custom loader/path hook, partial initialization with surviving side effects, namespace precedence with cache retention, direct-script/-m context, timestamp/checked/unchecked pyc policy, finder invalidation versus module cache/reload, from-import binding snapshots, None import block, orphan tagged versus adjacent bytecode, -B cache reuse, .pth partial failure, venv flags/config/links and relocation.

**Why:** The source walks connect cache checks, spec production, module publication, body execution, failure cleanup, path-hook delegation, bytecode validation and site processing. Comparing two controlled conditions locates the responsible state owner.

**Limits:** `.pth` errors can emit stderr while startup continues with exit0; inspect both. Temporary historical origins no longer exist. The browser import model intentionally excludes arbitrary module execution, so use these real probes for its omitted mechanisms.

## Packaging workbench

**Question:** Which phase consumes a changed field, and what artifact or execution proves its effect?

```bash
python -m workbench.runner metadata-static
python -m workbench.runner dynamic-version
python -m workbench.runner backend-path
python -m workbench.runner dynamic-build-dependency
python -m workbench.runner strict-editable
python -m workbench.runner hook-editable
python -m workbench.runner native-extension
python -m workbench.runner uninstall
python -m experiments.workbench_all
```

**Prerequisites:** The core app requirements, local wheelhouse, venv/ensurepip. Native case requires GCC and selected interpreter headers. Each target's pip/setuptools/packaging versions and executable/prefixes are measured after provisioning.

**Evidence:**25 per-case JSON captures and `evidence/workbench/verification.json` with51 behavioral/boundary checks. CLI regular wheels are retained under `artifacts/workbench/`.

**Controls:** Original fixed source; one field/layout/failure family per case; fresh project/target; no public index. The live editor supports a safe subset and cannot choose arbitrary backend/source code. Fixed dedicated cases demonstrate executable boundaries.

**Observe:** Hook names/args/returns/context; source versus target versions; wheel members and resource errors; installed METADATA/RECORD/INSTALLER/direct_url; wrapper shebang; regular/strict/hook editable behavior; compiler diagnostics; runtime extra activation; flat-versus-src origins; untracked files after uninstall.

**Why:** Build requirements, runtime graph, source selection, artifact installation, startup/import and application behavior are separate contracts. The dynamic-build case proves a hook-reported sentinel exists during later backend hooks while absent from runtime metadata/target import. Uninstall demonstrates the distinction between distribution metadata removal and a remaining namespace-capable directory.

**Limits:** Most nonzero phase exits are intentional and asserted. Missing README is an observed nonfatal backend warning. The initial unavailable-clang failure is retained separately; GCC success records explicit environment overrides. Temporary editable references are evidence, not reusable releases. GUI metadata is inspected without claiming Windows GUI process execution.

## Sdist/data and real tool consumers

**Question:** Can a source archive contain a resource that the resulting wheel omits, and which tool consumes each `[tool.*]` section?

```bash
python experiments/packaging_matrix.py
```

**Prerequisites:** Retained research wheels and venv support. The script installs tools only into a disposable environment.

**Evidence:** `evidence/packaging-matrix.json`:15 commands/nine assertions. It records actual pytest/mypy/Ruff versions.

**Controls:** Three variants toggle MANIFEST inclusion and include-package-data after removing explicit package-data rules. Each builds an sdist and then a wheel from it. Tool variants change strict, selected lint rules and pytest testpaths independently.

**Observe/why:** Archive membership is inspected at both stages. Real mypy/Ruff report an untyped definition/unused import under chosen settings and stop reporting them after those settings change. Plain CPython still runs the file. Pytest missing testpaths can trigger fallback discovery and warnings; captured behavior takes precedence over a simplistic expected failure.

**Limits:** These are selected backend/tool settings, not every schema extension or rule. A changed target/tool version can require revisiting expected diagnostics.

## Real dependency resolution, locks and hashes

**Question:** Which candidate graph satisfies the declared target/extra/constraint policy, and which bytes does a reproducible installation accept?

```bash
python experiments/dependencies_deep.py
```

**Prerequisites:** Core app tools. uv is optional for reproducing its branches; exact captured uv0.13.13 output is included.

**Evidence:** `evidence/dependencies-deep.json`:32 actual pip/uv commands,14 assertions and four deliberate failure cases. `artifacts/dependency-lab/` retains19 original wheels, candidate metadata, reports, constraints/hashed requirements, source snapshots, pylocks and uv project lock.

**Controls/observations:** Backtracking, incompatible roots, a consistent cycle, extra off/on, actual target markers, noninstalling constraints, prerelease matching versus resolver policy, Requires-Python rejection, dependency groups, offline missing wheel, clean hash verification, changed-byte rejection, cache state, pip pylock, uv compile/sync/export/project lock.

**Why:** Parsing/matching, active graph construction, candidate preference, artifact selection and byte verification are separate responsibilities. The interactive target resolver uses real packaging primitives but its own transparent finite search; compare with these real reports rather than call it pip's algorithm.

**Limits:** Synthetic original pure-Python catalog; no public-index yanked-release experiment or performance benchmark. Foreign targets are resolution-only. Hashes constrain bytes without proving publisher trust. Lock support is tied to the recorded tool versions.

## A real private package index and cache

**Question:** What HTTP requests does actual pip make, and can a second empty destination reuse cached responses?

```bash
python experiments/index_cache.py
```

**Prerequisites:** Local loopback networking allowed, pip, retained original fixture wheelhouse.

**Evidence:** `evidence/index-cache.json`:two successful commands, request paths, cache-file sets, downloaded filenames and pip output.

**Controls:** A temporary Simple HTML index serves original wheels with hashes/cache headers. Commands use separate empty destination directories and one shared explicit cache. Isolated frontend configuration prevents inherited pip proxy/index options from changing the private source. Loopback trust is per-command, not a global setting.

**Observe/why:** Compare Simple-index retrieval, wheel retrieval and Using cached output. A cache is independent from the output directory; index revalidation and wheel-body reuse are separate. No speed claim follows from two passes.

**Limits:** No public PyPI/TLS availability assertion. Temporary URLs/cache paths cease to exist after cleanup. Local policy may block binding or requests; retain that failure rather than weaken policy.

## Real native wheel compatibility rejection

**Question:** Does actual pip reject the unchanged compiled wheel for incompatible target tags?

```bash
python -m workbench.runner native-extension
python experiments/native_tags.py
```

**Evidence:** `evidence/native-tags.json`:matching Linux/CPython3.12 download succeeds; Windows platform and CPython3.13 ABI requests are rejected.

**Controls:** One actual original native wheel, explicit target platform/Python/ABI, no dependencies or public index, separate destinations.

**Why:** A target-compatible wheel needs an intersection with supported tags. The direct artifact path does not bypass that compatibility check.

**Limits:** Foreign-target candidate checking is not foreign native execution. No binary is renamed to fake compatibility. The native source/build command remains inspectable and reproducible on a compatible system.

## Native trace collection (`native_trace.py` → `evidence/native-trace.json`)

**Interpreters:** Ubuntu `python3.12` 3.12.3-1ubuntu0.18 (release, stripped, non-PIE) and `python3.12d` from `python3.12-dbg` of the same source package (`Py_DEBUG`, `-Og`, DWARF). Captured 11 December 2026 with strace 6.8 and GDB 15.1 (ASSISTANT_RUN).

**Controlled variables:** one per record: `-X frozen_modules=off`, `-S`, `--check-hash-based-pycs never`, cold/warm/touched/`-B` import, bytecode call versus C callback, `PYTHONMALLOC=malloc`, debug allocator hooks, thread count and switch interval.

**Observe:** 28 records: identity and ELF headers, ld.so library order, startup system calls, pyc header flags, import file-system calls, `strace -k` evaluator stacks, the stack of the first arena `mmap`, allocator phases with object addresses classified against `/proc/self/maps`, GDB `bt`/`py-bt` with interpreter-frame fields, GDB reads of `struct pool_header` and of the GIL state, and futex counts for one versus two CPU-bound threads.

**Limits:** Release static functions are unnamed; GDB reads use the debug build; strace timing is not recorded; arena counts vary between runs. The GIL futex totals in records `gil-handoff-*` are undercounted (split strace lines were dropped); see `native-trials.json`.

## Repeated native trials (`native_trials.py` → `evidence/native-trials.json`)

**Observe:** 8 records: GIL timing distributions (15 runs × 4 configurations), release futex counts by operation and result, startup and allocator repeatability, futex calls attributed to `ceval_gil.c` lines for two switch intervals, `switch_number` ownership changes, and the parser check that explains the first capture's undercount. Section A22 interprets them.

## System-level recipes and independent practice

The original [README](README.md) retains GDB and strace recipes with prerequisites, exact question, observations and limits. Those exact recipes remain unmeasured; the native trace collection below measures related fixed experiments. Use source/walk/probe evidence to explain one mechanism, change one input, predict its effect, then defend the observation independently in the ChatGPT Project. No assistant-written companion result constitutes learner assignment acceptance.
