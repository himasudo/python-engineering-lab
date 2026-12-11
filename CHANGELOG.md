# Change log

## 2026-12-11 — measured probes for the requirements that were only explained, and corrections they forced (milestone 8)

Base: `145b6fd`. Audit rows R25 to R31 ([AUDIT_2026-12-11.md](AUDIT_2026-12-11.md)). A requirement-by-requirement audit of milestone 7 found 14 bullets only partly covered, 2 explained without a run and 1 shown by inspection only; this milestone measures what can be measured here.

### Added

- `experiments/gap_probes.py` and `evidence/gap-probes.json` (29 records, ASSISTANT_RUN, Ubuntu python3.12 3.12.3): imports from two working directories (B21); bash's PATH lookup, `clone` and `execve` under strace (A01 to A03); one process's memory map with five addresses placed (A07, A08); `PyNumber_Add` disassembled from the release binary (A10); thread-state and interpreter ids through the C API (A12); sdist fallback, wheel preference and `--only-binary` (F22); pip's config file, environment and command-line precedence (F08); the `pip` script and `python -m pip` start-up (F06); installing from the committed `pylock.pip.toml` and `uv.lock` as committed, relocated and with a wrong hash (G16); `[project]` without `version`, `[build-system]` without `requires`, no `packages.find`, an empty discovery root (E28, D13); a download from public PyPI compared with the lab's wheel (D06); namespaces, cgroup and user shared by a venv and its base interpreter (C14, C15). `tests/test_gap_probes.py`.
- `hook-exchange.json` case `pip24-wheel-no-build-system`: with no `[build-system]` table pip 24.0 uses `setuptools.build_meta:__legacy__` and installs `setuptools>=40.8.0`. The `--only` notes now name every later run by its capture time.
- Source walk **thread-state** (7 steps, `pylifecycle.c` and `pystate.c`) and deep_execution sections A23 (shell, map, machine code, measured), A24 (interpreter and thread state, measured) and A25 (other implementations, documentation only). Measured subsections in deep_imports_env (the same import from two directories; what a venv shares with the host), deep_packaging (omitted fields; F6 on pip start-up, configuration, sdist fallback and public PyPI) and deep_dependencies (installing from the committed locks).
- Field reference: investigations can link measured records; the server resolves them like failure runs. `tests/test_field_labs.py`. `tests/test_scope.py` checks that the tree has no Note Store implementation (H05).

### Corrected

- The wrong-root failure card, the `packages.find.where` field and chapter text said a wrong root gives a metadata-only wheel. The recorded run stops the build (`'lib' does not exist`); a metadata-only wheel comes from an empty root, now recorded (`discovery-empty-root`).
- The `project.readme` field said a missing file can fail the build; setuptools 84.2.1 warns and builds (workbench `readme-missing`).
- `project.scripts`, `gui-scripts` and `entry-points` linked to `metadata-static`, which declares none of them; they now link to `entry-points`. The pytest, mypy and Ruff tables link to their `packaging-matrix.json` runs; name, description and dependencies say that the change itself is not recorded.
- `tools/build_content.py` regenerated `content/traces.json` and would have erased milestone 7's recorded values; it no longer writes that file.
- LIMITATIONS.md and THIRD_PARTY.md said the full CPython source archive is retained; REPOSITORY_DISTRIBUTION.md says it is omitted, which is what the tree shows.

### Still limited

- One variant per probe. No implementation other than CPython was run: the PyPy download host is not reachable from this environment. The disassembly ties only the `ob_type` load to a known offset. No manual browser check was done.

## 2026-12-11 — the integrated lifecycle with recorded hook processes and wheel bytes (milestone 7)

Base: `644a115`. Audit rows R22 to R24 ([AUDIT_2026-12-11.md](AUDIT_2026-12-11.md)).

### Added

- Execution explorer: the operations `pip install .` and `pip install -e .` gain the step "Run each hook in a child process", and 13 of their 18 steps now show values from recorded runs under the schematic state (child argv, the environment pip added, the control-directory files, each hook's `output.json`, pip's output, the `.pth` file, `direct_url.json` and the module origin in a fresh interpreter). Each value names its run and links to it; the existing steps, wording and "Simplified simulation" label are kept. `/api/traces` now resolves these pointers on the server, the same way walks do. `tests/test_lifecycle_observed.py` (6) and `tests/lifecycle_observed.test.mjs` (4).
- `experiments/hook_exchange.py`: case `pip24-install`, a regular `pip install .` with its runtime dependency into a separate fresh venv, and `--only`, which reruns named cases and keeps every other record. `evidence/hook-exchange.json` now has 8 records; the 7 earlier ones are byte-identical to the previous capture and the new one carries `record_captured_utc`.
- `experiments/wheel_reproducibility.py` and `evidence/wheel-reproducibility.json` (ASSISTANT_RUN): seven builds of the specimen compared member by member. Without `SOURCE_DATE_EPOCH` only zip timestamps differ; with it repeated builds are byte-identical and a content edit still shows. `tests/test_wheel_reproducibility.py` (4).
- deep_integration: measured subsections in H03 (the hook exchange inside an install), H05 (phase order and module origin) and H07 (why one source gave three wheel hashes).

### Verified (ASSISTANT_RUN, clean clone of the branch)

- Manifest, 163 Python tests and 45 Node tests passed. Rerunning `hook_exchange.py` gave the same exit codes, hook sequences and return values for all 8 cases; the only change in `output.json` was the random temporary filename in the missing-backend traceback. Rerunning `wheel_reproducibility.py` gave the same `SOURCE_DATE_EPOCH` wheel hash (`9bbf08a8…`) as the recorded run, from a different checkout. The retained-wheel comparison there also showed source timestamps differing, because the clone's files have new mtimes; H07 states this.

### Still limited

- The explorer's recorded values come from two separate runs (hook-exchange and lifecycle-python312), not one continuous session; each value names its run. Only pip 24.0 with setuptools 84.2.1 and wheels were measured for reproducibility. No manual browser check was done.

## 2026-12-11 — pip's resolver loop, measured for two pip versions (milestone 6)

Base: `aacbf48`. Audit rows R19 to R21 ([AUDIT_2026-12-11.md](AUDIT_2026-12-11.md)).

### Added

- `experiments/resolver_trace.py` and `evidence/resolver-trace.json` (13 records, ASSISTANT_RUN on Ubuntu python3.12 3.12.3): every controlled dependency example resolved offline with `pip install --dry-run --report` by Ubuntu's pip 24.0 (resolvelib 1.0.1) and by pip 26.2.2 (resolvelib 1.2.1). A driver records every reporter callback, every `get_preference` tuple, pip 26's `narrow_requirement_selection`, and each backjump with the state stack before and after, the optimistic ratio and the save and rollback calls. Each run is repeated once and must give identical events. The teaching search runs on the same example and both selections are recorded. The Windows/Python 3.13 preset is recorded as skipped with the reason. `tests/test_resolver_trace.py` (13).
- Measured findings: the two versions pick the same assignment as each other and as the teaching search on every preset; pip 24.0 orders by inferred depth and pip 26.2.2 by upper bound, so they pin codec and db in opposite orders; pip 24.0's `direct` field is False in every tuple because `zip()` makes `candidate` a tuple; on the conflict preset pip 26.2.2's optimistic backjump fails, its saved stack is restored and the conflict is met in rounds 3, 6 and 10 against round 2 for pip 24.0.
- Source walks "Resolver loop (Ubuntu pip 24.0, resolvelib 1.0.1)" (8 steps) and "Resolver loop (pip 26.2.2, resolvelib 1.2.1)" (9 steps), each step with recorded values.
- Dependencies tab: choosing a preset now shows pip's recorded trace for both versions beside the teaching search, with round-by-round stepping, the events of each round in words and raw, the first preference tuples, pip's error for the conflict preset, and an agreement verdict. `tests/resolver_trace.test.mjs` (7).
- Retained resolvelib `__init__.py`, the resolver and reporter modules, and pip's `provider.py`, `reporter.py` and `factory.py` for both pip versions; the Ubuntu copies are hashed in `SOURCE.json` and the pip 26.2.2 copies are checked against the wheel's bytes.
- deep_dependencies "pip's resolver loop, measured".

### Corrected

- deep_dependencies now says that its 3.12.16 run is historical evidence and that the resolver traces come from Ubuntu's 3.12.3.

### Still limited

- `--dry-run` covers resolution only; the local wheelhouse makes discovery cheap and exercises no index, lazy wheel or metadata build. pip 26.2.2 was imported from its wheel file. No manual browser check was done.

## 2026-12-11 — pip's hook subprocess and build isolation, measured (milestone 5)

Base: `07bfd17`. Audit rows R16 to R18 ([AUDIT_2026-12-11.md](AUDIT_2026-12-11.md)).

### Added

- `experiments/hook_exchange.py` and `evidence/hook-exchange.json` (7 records, ASSISTANT_RUN on Ubuntu python3.12 3.12.3): `pip wheel` and `pip install --editable` on the specimen with Ubuntu's pip 24.0 and with pip 26.2.2 (default isolation and `--use-feature venv-isolation`), an editable install with `--no-build-isolation`, and two counterexamples whose `build-backend` cannot be imported. A driver wraps pyproject_hooks and pip's `call_subprocess` and records, for every hook, `input.json`, `output.json`, the child argv, cwd, the environment it received, pip's `sitecustomize.py`, a probe of `sys.path` and setuptools in that environment, and every nested pip command. `tests/test_hook_exchange.py` (15).
- Source walks "Hook call (pip 26.2.2, pyproject_hooks 1.2.0): input.json, a subprocess, output.json" (9 steps) and "Ubuntu pip 24.0 (python3-pip): build environment and hook child" (5 steps), each step with recorded values. The virtual and venv isolation walks and the build-requirement step of the provisioning walk now show measured values too.
- Retained pyproject_hooks `_impl.py`, `_in_process/__init__.py` and `_in_process/_in_process.py`, `utils/subprocess.py`, `cli/base_command.py` and `cli/status_codes.py` for both pip versions, Ubuntu's `build_env.py`, and pip 26.2.2's `build_env/installer.py`. The Ubuntu copies are hashed in `SOURCE.json`; the pip 26.2.2 copies are checked against the wheel's bytes.
- deep_packaging F1 "Build isolation and the hook process, measured".

### Corrected

- Generated upstream links for pip pointed at `pip/...` in the pip repository; the package lives under `src/pip/...` there. Links are now built with `src/`, and walk steps that use the Debian-patched copies carry no upstream link, because no upstream file has their bytes.

### Still limited

- pip 26.2.2 was imported from its wheel file, which changes the hook script path and the nested pip command; an installed pip 26.2.2 was not measured. Upstream links were not opened from this session. No manual browser check was done.

## 2026-12-11 — setuptools hook internals and an Ubuntu lifecycle run (milestone 4)

Base: `b4f7ca4`. Audit rows R13 to R15 ([AUDIT_2026-12-11.md](AUDIT_2026-12-11.md)).

### Added

- `experiments/backend_internals.py` and `evidence/backend-internals.json` (6 records, ASSISTANT_RUN on Ubuntu python3.12 3.12.3, setuptools 84.2.1). The script wraps `egg_info.run`, `bdist_wheel.egg2dist`, `_bubble_up_info_directory`, `_simple_layout` and `_select_strategy` inside a hook process and records their arguments, results and the files on disk at each call. Records: the metadata hook's egg-info to dist-info conversion; `build_editable` for the src specimen (default, compat, strict) and a flat layout (default, strict). `tests/test_backend_internals.py` (8).
- Source walk "Metadata hook: egg-info is written, converted and kept" (7 steps across `build_meta.py`, `dist_info.py`, `egg_info.py`, `bdist_wheel.py`). Walk steps can now carry `observed` pointers into an evidence file. The server resolves them when the page loads, and the walk view shows the recorded values with their provenance. The editable-strategy walk shows the measured outcome at each branch.
- Retained `setuptools/command/dist_info.py`, `bdist_wheel.py` and `egg_info.py` (84.2.1) from the lab's wheel. A test checks every retained setuptools file against the wheel's bytes.
- `experiments/wheel_provenance.py` and `evidence/wheel-provenance.json`: the lab's setuptools 84.2.1, packaging 26.4 and pip 26.2.2 wheels compared with PyPI's. pip is identical. The two wheels rebuilt from installed distributions differ only in their top-level RECORD (and lack vendored INSTALLER/RECORD/REQUESTED files); every `.py` member is identical.
- `evidence/lifecycle-python312/`: the lifecycle experiment run on Ubuntu `/usr/bin/python3.12` with its own pip 24.0 (23 commands, all as expected): direct hooks, wheel from sdist, an isolated `pip wheel`, a venv install, tests, the regular copy ignoring a source edit, an editable install following it, and the `.pth` and `direct_url.json` it left. `tests/test_lifecycle_ubuntu.py` (9).
- deep_packaging F2 "What the metadata hook leaves on disk, measured" and F3 "Measured strategy selection for the src and flat layouts".

### Corrected

- `experiments/lifecycle.py` overwrote `evidence/lifecycle.json`, `wheels.json`, `installed-files.json`, `summary.json` and the wheels in `artifacts/` on every run, and its summary text stated "CPython runtime is 3.12.16" whatever ran. It now takes `--python` and `--output-dir`, refuses to write into `evidence/` itself, records the interpreter it ran, uses the wheels in `artifacts/` and runs the direct hooks with the lab's setuptools first on `sys.path` under `-I`. Rebuilding a wheel from an installed distribution now fails with a clear message when the distribution has no RECORD (Debian packages), instead of `StopIteration`. The inherited top-level files are unchanged.
- Walk steps may name their own `source_file`; `tools/index_retained_sources.py` and the walk test follow it.

### Still limited

- The hooks in `backend-internals.json` are called directly in one process, not through pip's hook runner; the subprocess and JSON exchange between pip and the hook is not captured yet. No manual browser check was done.

## 2026-12-11 — Interactive tools expose real state (milestone 3)

Base: `39915d3`. Audit rows R10 to R12 ([AUDIT_2026-12-11.md](AUDIT_2026-12-11.md)).

### Added

- Configuration inspector: `workbench/discovery.py` runs setuptools 84.2.1 (`artifacts/setuptools-84.2.1-py3-none-any.whl`) in a separate `-I` process on a temporary copy of one of five fixed trees. It shows `packages`, `package_dir`, `py_modules`, `package_data`, `PackageDiscoveryError`, and with "Also build the wheel" the wheel members and METADATA. A "Remove packages.find" button switches to automatic discovery. `tests/test_discovery.py` (8 tests).
- `experiments/import_machinery.py` and `evidence/import-machinery.json` (9 records, ASSISTANT_RUN on Ubuntu python3.12 3.12.3): startup `meta_path`, path hooks, `path_importer_cache`, `sys.path` and already-imported modules under `-I -S`, `-I` and `-s`; built-in and frozen names; suffix lists; `.pth` files and their Debian owners; precedence inside one entry and across entries; script-directory `json.py` versus `os.py`; the finder cache for a missing entry and for `''`; `site.addsitedir` on each kind of `.pth` line.
- Import simulator: `startupPath` (launch mode, `-I`, `-P`, `-S`, `PYTHONPATH`, site directories, `.pth` rules from `site.addpackage`), `meta_path` consultation, `path_importer_cache` kept between traces, FileFinder suffix order (extension, source, sourceless), empty-directory namespace portions, zip entries. The page shows the startup log, the trace, the finder cache and `sys.modules`; four Ubuntu presets. The view moved to `web/import_ui.mjs`. `tests/import_model.test.mjs` (6), `tests/import_ui.test.mjs` (4), `tests/test_import_machinery.py` (7).
- Failure lab: entries link recorded runs; `/api/failures` attaches command, exit status, output head and tail, and provenance. New entries: PEP 668, disabled ensurepip, pip uninstall of a Debian package. `tests/test_failures.py` (4).

### Corrected

- Failure lab labels: every entry said "Unverified local experiment recipe". Recipes are now labelled as recipes, and the 11 with recorded runs say so. The wrong-ABI limitation claimed no incompatible wheel was tested; two pip rejections are recorded. The import-shadowing entry now explains why `os.py` does not shadow `os`.
- COVERAGE, LIMITATIONS and the chapter note on the import simulator.

### Still limited

- No manual browser check was done for these pages in this pass; the views are rendered and checked in Node tests only. The import simulator does not execute module bodies or `.pth` import lines.

## 2026-12-11 — Ubuntu's python3.12 layer (Parts B to D)

Base: `1765187`. Closes most of audit row R9 ([AUDIT_2026-12-11.md](AUDIT_2026-12-11.md)).

### Added

- `experiments/ubuntu_env.py` and `evidence/ubuntu-env.json` (29 records, ASSISTANT_RUN on Ubuntu 24.04.5, python3.12 3.12.3-1ubuntu0.18): installed stdlib files equal the retained patched copies; `site.getsitepackages()` and install schemes (`posix_local`, `deb_system`, `venv`); PEP 668 block and its four exemptions (all dry runs); `ensurepip` disabled outside a venv; venv pip seeded from `/usr/share/python-wheels`; `--system-site-packages` path order; activate quoting for a path containing `$(touch PWNED)` (Ubuntu patched versus upstream text substitution); `sys.path[0]` for script, `-c`, stdin, `-m`, `-P`, `-I`; `None` importer-cache entry; import by an unprivileged user from a root-owned directory; pip uninstall without RECORD and from outside the environment.
- Imports section 15, "Ubuntu's python3.12 layer" (sections renumbered: 16 diagnosis, 17 practice). 80 sections, about 39,000 words.
- `sources/pip-24.0-debian/`: Debian's pip 24.0 files for the PEP 668 and uninstall walkthroughs, with `SOURCE.json` hashes. `sources/ubuntu-python3.12-3.12.3-1ubuntu0.18/installed/EXTERNALLY-MANAGED`.
- `tools/ubuntu_walk_lines.py`: adds the Ubuntu line, offset and whether the excerpt and definition are unchanged to every walk step in a file Ubuntu patches (31 steps). The source walk shows that line and links the patched file; `venv` `install_scripts` is flagged as changed by an Ubuntu patch.
- `tests/test_ubuntu_env.py`: 15 tests on the retained evidence, cited line numbers, retained hashes and walk fields; 2 live tests when `/usr/bin/python3.12` is an Ubuntu package (skipped otherwise or with `LAB_SKIP_LIVE=1`).
- `/api/experiments` collection `ubuntu-env`.

### Corrected

- `experiments/README.md`: duplicate section number 11 (the packaging-failures section is now 12); new section 13.
- Counts in README, COVERAGE and `tools/build_bundle.py` (80 sections). `tools/coverage_matrix.py`: Parts B, C and D list `ubuntu-env.json`.

### Still limited

- Not captured on Linux Mint 22 itself. The missing-`python3.12-venv` path is source inspection only. The upstream `activate` row reruns reconstructed upstream text, not an unpatched builder.

## 2026-12-11 — Review findings on the native evidence (second pass)

Base: `ac3b839`. Findings and status: [AUDIT_2026-12-11.md](AUDIT_2026-12-11.md) section 6.

### Added

- `experiments/native_trials.py` and `evidence/native-trials.json` (8 records, ASSISTANT_RUN): GIL timing over 15 interleaved runs per configuration; release futex counts by operation and result; startup and allocator repeatability; futex calls attributed to `ceval_gil.c` lines with `strace -k` + `addr2line` on `python3.12d`; `gil->switch_number` read with GDB; a parser check for the first capture.
- Upstream sources `Python/ceval_gil.c`, `condvar.h`, `thread_pthread.h`, `ceval_macros.h`, `Include/internal/pycore_gil.h`; source walk `gil-handoff` (13 steps). Walks: 29 / 166 locations; excerpt index: 193.
- `research/ubuntu_patch_audit.py` and `sources/ubuntu-python3.12-3.12.3-1ubuntu0.18/`: the 89 Ubuntu patches applied to v3.12.3, which files they change, and the patched copies of the files the lab cites.
- `tests/test_native_trials.py` (retained evidence, walk excerpts and hashes, Ubuntu audit) and `tests/test_native_live.py` (live runs on the current machine; skipped with the missing tool named).
- `/api/experiments` collection `native-trials`. Source-walk caption shows the enclosing function when a step names a statement.

### Corrected

- A22 rewritten: source protocol with line numbers, futex attribution, `switch_number`, repeated timing; "39 % longer" and the CPU ÷ wall exclusion inference withdrawn; first-capture futex totals labelled as undercounted.
- `native_trace.py`: joins `<unfinished ...>`/`<... resumed>` strace lines before counting; records full `.pyc` paths.
- A18: six `.pyc` files, not five; `_distutils_hack` and `tarfile_data_filter_default` are host-dependent `.pth` imports, not part of the interpreter package.
- A21: arena counts given as ranges over 7 runs.
- Counts in README, COVERAGE, `tools/build_bundle.py` (79 sections, 29 walks, 166 locations, 193 excerpts); `tools/coverage_matrix.py` Part A evidence lists `native-trials.json`.
- LIMITATIONS: corrections list; retained-evidence versus live tests. THIRD_PARTY: new sources and Ubuntu patches.

### Verification (ASSISTANT_RUN, this machine)

- `python3 -m unittest discover -s tests`: 73 tests OK (5 of them live).
- `node --test tests/*.test.mjs`: 21 pass.
- Clean checkout: see the PR description for the commands and results.

### Still limited

- Results are from a shared 4-vCPU virtual machine; no learner-machine rerun.
- Parts B–H do not yet reflect the Ubuntu patches to `site`, `sysconfig`, `venv` and `ensurepip`.

## 2026-12-11 — Native evidence for the release interpreter

Base: `d14e9b4` (import commit). Details and the gap register: [AUDIT_2026-12-11.md](AUDIT_2026-12-11.md).

### Added

- `experiments/native_trace.py`: fixed, disposable-directory probes using strace, `strace -k`, readelf/nm, `LD_DEBUG` and GDB against Ubuntu `python3.12` 3.12.3 (release) and `python3.12d` (debug). Every record holds question, changed variable, command, competing predictions, observations and limits.
- `evidence/native-trace.json` (28 records, ASSISTANT_RUN, 11 December 2026) and raw traces in `evidence/native-trace/`.
- Execution sections A18 (ELF, ld.so, startup system calls), A19 (import system calls, timestamp versus checked-hash `.pyc`), A20 (Python frames versus C frames), A21 (pymalloc → glibc → kernel mappings), A22 (GIL state and futex hand-offs).
- `/api/experiments` collection `native-trace`, shown in the Experiments view.
- `tests/test_native_trace.py`: checks the evidence file's structure and the cross-record relations the new sections rely on.
- `AUDIT_2026-12-11.md`, this file.

### Corrected

- A02, A08, A14, LIMITATIONS.md, COVERAGE.md, README.md, `experiments/README.md`, `experiments/DEEP_GUIDE.md`: statements that ptrace was denied and GDB absent now say this applied to the original workspace and point to the new records. The original statements' facts are kept.
- A04: generic virtual-memory teaching replaced by a refresher with Memory Systems Lab routes (commit `d336063`) and a Python bridge; the table of Python-visible memory quantities is kept.
- `tools/coverage_matrix.py`: header sentence matches the committed `REQUIREMENT_MATRIX.md`; Part A rows list `native-trace.json`.
- `tools/build_bundle.py`: clean-extract probe expects 79 depth sections (was 74). The probe was run against a temporary bundle; `evidence/clean-bundle-v2.json` was not rewritten, so it still describes the earlier bundle.
- `MANIFEST_SHA256.json` regenerated: 318 files.

### Deepened

- Frames (A20), allocator (A21), GIL (A22), startup and import file-system behaviour (A18, A19), each measured on the release build.

### Already adequate (unchanged)

- Inherited measurements and sections A05–A07, A09–A13, A15–A17; all inherited evidence files are unchanged.

### Still limited

- Release-build static functions are unnamed (no release debug symbols).
- New evidence is ASSISTANT_RUN; no learner-machine rerun yet.
- GIL wake-up sequence is not checked line by line against `ceval_gil.c` (not retained).
