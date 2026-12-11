# Controlled local investigations

Run commands from the extracted app directory in its dedicated environment. A script's captured output is evidence of the runtime printed in that output. Reading a recipe or clicking a simulated step is not a measurement.

## 1. Source → wheel → clean install → execution

**Question:** Does the distribution include importable code, required resources and a functioning CLI when installed away from its source checkout?

**Prerequisites:** Python 3.12+, venv/ensurepip support, installed setuptools and packaging. The app's dedicated environment is sufficient. No network is needed after setup.

**Command:**

```bash
python experiments/lifecycle.py [--python /usr/bin/python3.12] [--output-dir evidence/lifecycle-NAME]
```

**Controlled inputs:** A fresh temporary copy of `specimen/`; fixed package metadata; one runtime dependency; a text resource; regular then editable installation. The script removes inherited PYTHONPATH/PYTHONHOME from subprocess environments.

**Observe:** each run writes a new directory, `evidence/lifecycle-<interpreter>/` (for example `evidence/lifecycle-python312/`). Its `lifecycle.json` has each exact argv, cwd, stdout, stderr and exit status; `wheels.json` has real archive member bytes and hashes; `installed-files.json` records added paths. The `evidence/lifecycle.json`, `wheels.json`, `installed-files.json` and `summary.json` at the top of `evidence/` are the inherited capture from an earlier runtime; the script no longer writes there. The clean install runs tests and `trace-probe`. A source edit leaves the regular installed resource unchanged; an editable installation exposes subsequent source/resource changes in fresh processes.

**Why:** Build discovery selects files; wheels copy or expose them; installation creates wrappers/records; startup/import selects installed code. Each phase has its own state.

**Limits:** The direct hook path has no frontend isolation: it calls the lab's setuptools 84.2.1 (first on `sys.path`, `-I`) in the chosen interpreter. A separate `pip wheel` command measures real isolation using the offline wheels in `artifacts/`. The setuptools and packaging wheels there were rebuilt from installed distributions; `evidence/wheel-provenance.json` shows they differ from PyPI's only in RECORD files. Temporary editable paths cease to exist after cleanup, so the retained editable wheel is for inspection only. This pure-Python specimen does not establish native compilation portability.

## 2. Actual PyPA build frontend

**Question:** Can the sdist supply everything needed to build a wheel under the frontend's default isolated path?

**Prerequisites:** Local fixture wheelhouse from experiment 1 and included `artifacts/research-tools/` wheels. venv/ensurepip.

```bash
python experiments/build_frontend.py
```

**Controls and observations:** A fresh frontend venv installs build 1.6.1 and pyproject_hooks 1.3.3 from retained artifacts; the script records their exact versions. PIP_NO_INDEX and PIP_FIND_LINKS make backend provisioning use the offline fixture. Inspect `evidence/build-frontend.json`: stderr shows isolated environment A, sdist construction, isolated environment B, and wheel-from-sdist. Outputs are retained under `artifacts/build-frontend/`.

**Why:** Building from an archive verifies source inclusion separately from building directly from a checkout.

**Limits:** This does not test an arbitrary public index, every backend or network failure. The backend wheel supplied to isolation is a labeled local reconstruction. A successful build is not a target-environment installation test; experiment 1 covers that boundary.

## 3. Runtime state, bytecode and native mappings

**Question:** What can Python expose about its own executing code and virtual mappings?

```bash
python experiments/runtime.py
python experiments/capture.py
```

**Prerequisites:** Linux for `/proc` observations. readelf/objdump/strace are optional; absent tools are recorded. Python stdlib supplies ast/dis/inspect/gc/tracemalloc/resource.

**Observe:** Exact Python version, fixed-function AST/disassembly, frame name, module spec, namespace keys, reference aliasing, shallow size, cyclic collection, resource usage and actual /proc/self/maps. The capture script adds executable program headers, objdump file information, a strace attempt and the venv/circular-import probes.

**Why:** AST/code/frame are distinct objects; virtual mappings describe memory regions rather than physical pages; container tracking and reference counting are separate mechanisms.

**Controls:** Fixed input functions; fresh subprocess for the main probe; absolute selected interpreter path.

**Limits:** Collected counts, addresses and resident memory vary. getsizeof is shallow; tracemalloc is not total RSS. Captured runtime is 3.12.16, not the pinned 3.12.3 source baseline. This workspace denied ptrace; the failed strace command is retained, not replaced with an invented trace.

## 4. A native C specimen

**Question:** How do actual ELF segments, sections, native code and virtual addresses differ from Python bytecode?

```bash
python experiments/native_probe.py
```

**Prerequisites:** Linux x86-64 in the captured run, gcc, readelf and objdump. Other supported architectures emit different instructions.

**Observe:** `evidence/native.json` contains the exact compile command, printed object/stack/allocation virtual addresses, program headers, section table and main disassembly. `-O0 -g` preserves useful debugging structure; it is not representative optimization performance.

**Why:** The compiler emits machine instructions; program headers guide loading, while section headers carry linking/analysis organization. A printed pointer is a virtual address from that process.

**Controls:** Tiny source in native.c; fresh temporary executable; no privileged operation.

**Limits:** No physical addresses, page-table walk, GDB stepping or CPython instruction-level trace was measured. Address placement differs across runs. Do not use one C allocation layout as a universal model of CPython arenas.

## 5. Relocated virtual environment

**Question:** Which references remain literal after renaming a venv directory?

```bash
bash experiments/relocate.sh
```

**Prerequisites:** Bash, Python venv support, a working `python` command. rg is optional; sed is the fallback.

**Observe:** The script creates a disposable venv without pip, moves it, prints the activation path, invokes the relocated interpreter explicitly, and sources activation inside a subshell. Compare VIRTUAL_ENV, type -a python and sys.executable.

**Why:** Renaming directories does not rewrite generated activation text or shebangs. Explicit interpreter startup and shell activation are separate boundaries.

**Controls:** Only the temporary directory is renamed; the parent shell and real course venv are untouched.

**Limits:** This particular relocated interpreter can still execute. Failure of one wrapper or lookup does not prove all artifacts fail the same way. Recreate environments at their final path rather than rely on a successful narrow probe.

## 6. Circular import and partial namespaces

**Question:** Why can a module be found in sys.modules but still lack a required name?

```bash
python experiments/circular.py
```

**Prerequisites:** Python only.

**Observe:** One temporary alpha/beta pair fails when beta reads alpha.ready before binding. A second run binds it first and succeeds. Exit codes, stdout and stderr are printed and captured by experiment 3.

**Why:** Import caches a module before executing its body. A cycle exposes partially initialized state. A new process plus removed temporary pycache prevents state/cache reuse from masking the changed order.

**Controls:** Only binding/import order changes; files live in a fresh temporary directory.

**Limits:** A successful reordered example is not a general endorsement of cyclic module design. Dependency ownership can still need restructuring.

## 7. Markers, real requirements and target tags

**Question:** How does the same marker evaluate for different target Python versions?

```bash
python experiments/markers.py
```

**Prerequisites:** The declared packaging dependency.

**Observe:** True for a controlled 3.12/Linux target and false for 3.13/Linux; parsed distribution name/extras/specifier/marker; the actual running interpreter's first supported wheel tags. Full code and output are in evidence/markers.json.

**Why:** Markers condition edges in the requirement graph; tags constrain artifact compatibility. These are different dimensions from a simple version bound.

**Controls:** Two explicit target marker fields; fixed expression; no distribution named example is installed.

**Limits:** Default environment values remain for fields not overridden. The browser resolver intentionally does not implement this real grammar or marker model. Tag acceptance does not prove every external shared library is available.

## 8. Observe meta-path discovery (local recipe)

**Question:** Do repeated imports query finders or return cached module objects?

**Prerequisites:** Fresh Python process; no modification to global site configuration.

Use the short observer finder in the **Observe a finder** article. Insert a finder whose find_spec logs and returns None; import fractions twice; remove the finder in finally. Compare the first and second calls, then repeat in a fresh process.

**Observe/why:** Queries occur for uncached names; returning None delegates to later finders. The second import normally uses sys.modules. Dependencies already cached before the observer can omit expected log lines.

**Limits:** This exact observer variant is a supplied local recipe, not a captured execution. It does not observe every loader action or bypass builtins. Never put executable experiments in a real site .pth file to observe startup.

## 9. GDB with a matching CPython debug build (local recipe)

**Question:** Which native evaluator boundary is reached while executing a tiny Python function?

**Prerequisites:** GDB, matching interpreter/debug symbols and CPython's GDB helpers. Use a separately built debug interpreter from v3.12.3 if exact source correspondence is needed; never replace system Python. Build prerequisites differ by Linux distribution.

Save a disposable script with a function returning x+1 and one call. With the matching executable:

```bash
gdb --args /absolute/path/to/matching/python script.py
```

Within GDB:

```text
break Py_BytesMain
break _PyEval_EvalFrameDefault
run
bt
continue
```

**Observe:** Breakpoints can hit during interpreter startup before the target file. Inspect the call stack and source location to identify the phase. `py-bt` is available only when the appropriate Python GDB helpers and debug state are loaded. Breakpoint resolution depends on build symbols and optimization.

**Why:** These are native C boundaries executing on the CPU. They are different from a Python debugger stopping on a source line.

**Controls:** Matching source tag, executable, flags and helper version; fixed tiny script.

**Limits:** GDB was absent and ptrace restricted in the workspace that wrote this recipe, so no output is claimed for this exact recipe. A later workspace ran a related fixed experiment with Ubuntu's `python3.12d` (`experiments/native_trace.py`, records `gdb-eval-frames-*` and `gdb-pool-header-*` in `evidence/native-trace.json`). A native evaluator breakpoint is not a clean one-to-one breakpoint for every Python function call: in 3.12 one evaluator invocation can run several Python frames.

## 10. Real system-call trace (local recipe after workspace denial)

**Question:** Which exec/open/mapping operations occur in this chosen interpreter launch?

```bash
strace -f -e trace=process,openat,mmap python -c 'import json; print(json.dumps({"probe": 1}))'
```

**Prerequisites:** Linux, strace installed, local policy permitting tracing. No sudo is needed for an ordinary child trace on a permissive local setup.

**Observe:** Exact execve argv/environment summary; opens for shared libraries, modules and caches; memory mappings. Keep stderr because that is where strace writes by default. Record interpreter and strace versions.

**Why:** System calls expose kernel boundaries; they do not enumerate every Python opcode or every allocator request, many of which stay in userspace.

**Controls:** Fixed tiny command; compare with and without one import in fresh processes.

**Limits:** The included attempt failed with Operation not permitted. Do not weaken system tracing protections just to obtain this evidence. A later workspace permitted tracing; `experiments/native_trace.py` records startup, import and allocator traces in `evidence/native-trace.json`. A successful local trace remains a measurement of that interpreter/build and filesystem cache state.

## 11. Native trace collection (measured, ASSISTANT_RUN)

**Question:** Which system calls, native frames and allocator structures correspond to Python startup, import, calls and object allocation in the distribution's release CPython 3.12.3?

```bash
sudo apt install strace gdb python3.12-dbg   # on the learner's own machine, only if wanted
python3 experiments/native_trace.py --out /tmp/native-trace.json
```

**Prerequisites:** Linux x86-64, strace, readelf/nm, GDB and Ubuntu/Debian `python3.12-dbg` for the GDB records; missing tools are recorded as skipped. The script never edits the system interpreter; every command runs from a temporary directory with only `PATH`, `LANG` and a temporary `HOME`.

**Observe:** see sections A18–A22 of `content/deep_execution.md`; each record holds question, changed variable, command, competing predictions, raw trace file and limits.

**Limits:** Values are for one interpreter build, kernel and filesystem. Arena counts vary between runs. Release-build static functions are not named. The first capture's GIL futex totals were undercounted (see A22); the script now joins split strace lines.

### Repeated trials and GIL line attribution (`native_trials.py` → `evidence/native-trials.json`)

```bash
sudo apt install strace gdb binutils python3.12-dbg   # on the learner's own machine, only if wanted
python3 experiments/native_trials.py --out /tmp/native-trials.json   # about 75 s
python3 -m unittest tests.test_native_live                           # a few seconds; invariants only
```

**Question:** Do the A18, A21 and A22 results survive repetition, and which lines of `Python/ceval_gil.c` make the futex calls?

**Method:** 15 untraced timing runs per configuration (1, 2 and 4 threads; 5 ms and 0.5 ms), interleaved in seeded random order; 7 traced runs for futex counts, startup counts and allocator counts; `strace -k` on `python3.12d` with `addr2line` for line attribution; GDB reading `gil->switch_number` at two markers. Every trial is kept with median, quartiles, minimum and maximum.

**Limits:** Shared 4-vCPU virtual machine; traced runs are slowed by tracing; line attribution uses the debug build. Missing tools produce skipped records with the reason.

## 12. Deliberately break packaging (12 variants)

**Question:** Which phase first violates its contract?

**Prerequisites:** Disposable specimen copy, dedicated venv, tools required by the selected variant. Read the Failure Laboratory's limitation before copying commands.

Choose one scenario: discovery root, backend, build requirement, Python constraint, dependency conflict, wrong interpreter, relocation, shadowing, circular import, stale editable metadata, missing data or incompatible native wheel.

**Commands:** The app gives a controlled change and observation recipe per variant. `<actual-wheel-name>` denotes the actual filename produced by the preceding command, not a literal command token. Do not rename an incompatible binary to fake tag compatibility.

**Observe/why:** Capture stdout, stderr and status, inspect the artifact or runtime identity appropriate to the phase, then change only the predicted cause. Return to the original input to verify the result is causal.

**Limits:** Most failure variants are recipes, not independently captured real backend executions. The namespace/import/resolver simulations are tested separately and remain explicitly simplified.

## 13. Ubuntu's python3.12 layer (measured, ASSISTANT_RUN)

**Commands:** `python3 experiments/ubuntu_env.py [--python /usr/bin/python3.12]` writes `evidence/ubuntu-env.json` (29 records).

**Observe/why:** On the distribution interpreter: site directories and install schemes with and without `DEB_PYTHON_INSTALL_LAYOUT=deb`; pip's PEP 668 block and the four ways past it (all `--dry-run --no-index` with the setuptools wheel from `/usr/share/python-wheels`); `ensurepip` refusing to run outside a venv (`--root` is a temporary directory); where a new venv's pip comes from; `--system-site-packages` path order; `activate` generated for a directory named with `$(touch PWNED)`, sourced with Ubuntu's quoting and with upstream text substitution; `sys.path[0]` for script, `-c`, stdin, `-m`, `-P` and `-I`; `None` importer-cache entries; an import by `nobody` from a root-owned directory; pip uninstall without RECORD and from outside the environment. Imports section 15 explains each result with patched-source line numbers.

**Limits:** Captured on Ubuntu 24.04.5 in a container, not on Linux Mint. Nothing outside temporary directories is written. The missing-`python3.12-venv` case is source inspection only. The upstream `activate` row reruns reconstructed upstream text, not an unpatched venv builder.

## 14. Import machinery for the simulator (measured, ASSISTANT_RUN)

**Commands:** `python3 experiments/import_machinery.py [--python /usr/bin/python3.12]` writes `evidence/import-machinery.json` (9 records).

**Observe/why:** `sys.meta_path`, `sys.path_hooks`, `sys.path_importer_cache`, `sys.path` and the modules already imported right after startup under `-I -S`, `-I` and `-s`; built-in and frozen module names; extension, source and bytecode suffixes; the `.pth` files in the site directories and the Debian package that owns each; which candidate wins inside one entry (module file over namespace directory, source over sourceless bytecode) and across entries (a later regular package over an earlier namespace portion); a script-directory `json.py` shadowing `json` while `os.py` does not; `None` cached for a missing entry and `''` cached under the working directory; `site.addsitedir` on a comment, a path, a missing path and an import line. The import simulator's lists and rules are copies of these results, checked by `tests/test_import_machinery.py`.

**Limits:** Captured on Ubuntu 24.04 in a container. Its site directories hold `.pth` files a learner machine may not have; the `pth-files` record names the owner where `dpkg` knows one. Temporary directories are deleted afterwards.

## 15. setuptools hook internals (measured, ASSISTANT_RUN)

**Command:** `python3 experiments/backend_internals.py [--python /usr/bin/python3.12]` writes `evidence/backend-internals.json` (6 records).

**Observe/why:** inside one hook process, the order of `egg_info.run`, `bdist_wheel.egg2dist` and the two `_bubble_up_info_directory` calls; the `.__bkp__` copy that `--keep-egg-info` creates; which files reach the `.dist-info`; what `prepare_metadata_for_build_wheel` returns and leaves. For `build_editable`, what `_simple_layout` and `_select_strategy` returned for the src specimen (default, compat, strict) and a flat tree (default, strict), the `.pth` contents, finder modules and link-tree symlinks.

**Limits:** hooks are called directly with the lab's setuptools first on `sys.path` in `python3.12 -I -S`, not through pip's hook runner; build requirements are not provisioned. Wrappers only observe. Temporary paths are deleted afterwards.

## 16. Lifecycle on Ubuntu python3.12 and wheel provenance (measured, ASSISTANT_RUN)

**Commands:** `python3 experiments/lifecycle.py --python /usr/bin/python3.12` writes `evidence/lifecycle-python312/` (lifecycle.json, wheels.json, installed-files.json, summary.json and the three built artifacts). `python3 experiments/wheel_provenance.py` writes `evidence/wheel-provenance.json` and needs network access to PyPI.

**Observe/why:** the same lifecycle as experiment 1, with the frontend being the interpreter's own pip (24.0 from `/usr/lib/python3/dist-packages` for `pip wheel`, then 24.0 inside the venv). The editable install's `.pth`, `__file__` and `direct_url.json` are printed. The provenance check shows what "reconstructed from installed distributions" changed relative to the PyPI wheels.

**Limits:** `pip wheel` writes only to a temporary wheel directory; nothing is installed into the system interpreter. `HOME` is a temporary directory and the pip cache is off. The script refuses to write into `evidence/` itself; the inherited files there come from an earlier runtime.

## 17. pip's hook subprocess and build isolation (measured, ASSISTANT_RUN)

**Command:** `python3 experiments/hook_exchange.py [--python /usr/bin/python3.12] [--only pip24-install]` writes `evidence/hook-exchange.json` (8 records). `--only` reruns the named cases and keeps every other record unchanged; rerun records carry `record_captured_utc`, and the file's limits name them. `pip24-install` (a regular `pip install .` with its runtime dependency, in a separate fresh venv) was added that way. Offline: every install uses `--no-index --find-links artifacts`.

**Observe/why:** for each hook pip runs, the `input.json` it wrote, the child argv and cwd, the environment the child received, the `sitecustomize.py` that default isolation generates, the `output.json` the child wrote and the value pip returned; every nested pip command and its description. A probe started with the hook's interpreter, cwd and environment shows `sys.path`, the prefix, the user-site state and where setuptools is imported from. Compare Ubuntu's pip 24.0 with pip 26.2.2, default isolation with `--use-feature venv-isolation` and with `--no-build-isolation`, and the two missing-backend counterexamples (exit 2, `no_backend` in `output.json`).

**Limits:** pip 26.2.2 is imported from its wheel file, so its hook script is a temporary copy and its nested install runs the archive path. The cases share one venv in order, so the no-isolation case sees the editable install made just before it. The probe is a separate process. The inherited container PATH is written as `<inherited PATH>`.

## 18. pip's resolver loop (measured, ASSISTANT_RUN)

**Command:** `python3 experiments/resolver_trace.py [--python /usr/bin/python3.12]` writes `evidence/resolver-trace.json` (13 records). Offline: `--no-index --find-links artifacts/dependency-lab/wheelhouse`, `--dry-run`. About 25 seconds.

**Observe/why:** for each preset in `content/dependency_examples.json`, pip's rounds, the requirement and parent behind every criterion, each pin and rejection, every preference tuple, pip 26's narrowing, each backjump with the state stack before and after, and pip 26's save and rollback of the stack. Compare Ubuntu's pip 24.0 with pip 26.2.2, and both with the teaching search (`model`). `summary` is derived from the events; `repeat` reports a second identical run.

**Limits:** resolution only; the Windows/Python 3.13 preset is skipped because pip evaluates markers for its own interpreter; pip 26.2.2 is imported from its wheel file; the wrappers record Python-level calls and time nothing.

## 19. Wheel reproducibility (measured, ASSISTANT_RUN)

**Command:** `python3 experiments/wheel_reproducibility.py [--python /usr/bin/python3.12]` writes `evidence/wheel-reproducibility.json`. Offline, pip 24.0 from ensurepip in a temporary venv, default build isolation. About 30 seconds.

**Observe/why:** seven `pip wheel` builds of the specimen: twice unchanged, once with a touched source file, three times with `SOURCE_DATE_EPOCH=315532800` and once with an edited resource. Every pair is compared member by member (name, CRC-32 and size, zip `date_time`), and the retained lifecycle wheel is compared with a new build.

**Limits:** one backend (setuptools 84.2.1), wheels only; sdists were not compared. The source copies keep the checkout's mtimes, so source timestamps in plain builds reflect when the checkout was written.

## 20. Gap probes (measured, ASSISTANT_RUN)

**Command:** `python3 experiments/gap_probes.py [--python /usr/bin/python3.12] [--offline]` writes `evidence/gap-probes.json`. Needs `strace`, `gdb` and `uv` on PATH; `--offline` skips the one PyPI download. Everything else runs offline in a temporary directory with a temporary HOME and `PIP_CONFIG_FILE=/dev/null`. About 90 seconds.

**Observe/why:** 29 small probes for requirements that were explained or modelled but not run: the same import from two directories; bash's PATH lookup, fork and exec under strace; one process's memory map; CPython's `PyNumber_Add` disassembled; thread-state and interpreter ids through the C API; pip given an sdist only, an sdist and a wheel, and `--only-binary`; pip's config file, environment variable and command-line precedence; how the `pip` script and `python -m pip` start; installing from the committed `pylock.pip.toml` and `uv.lock` as committed, relocated and with a wrong hash; `[project]` without `version`, `[build-system]` without `requires`, no `packages.find` table, an empty discovery root; a download from public PyPI; and the namespaces, cgroup and user a venv process shares with the host. Each record lists its command, working directory, environment overrides, exit code, expected exit code and the observations it must show.

**Limits:** one variant per probe; see LIMITATIONS.md, "Gap probes".

`experiments/hook_exchange.py` also gained the case `pip24-wheel-no-build-system` (a project without a `[build-system]` table); run it alone with `--only pip24-wheel-no-build-system`.

## 21. Field owners (measured, ASSISTANT_RUN)

**Command:** `python3 experiments/field_owners.py [--python /usr/bin/python3.12]` writes `evidence/field-owners.json`. Offline; unpacks the retained setuptools 84.2.1 wheel into a temporary directory and imports it with `python -I`. A few seconds.

**Observe/why:** for each of the 28 fields in the field reference, setuptools' own pyproject validator is given a document that is valid except for that field. The record shows whether it was rejected, the message, and the `$id` of the schema whose compiled check rejected it: the build-system schema, the pyproject.toml specification's `[project]` schema, setuptools' own schema, or none (pytest, mypy and Ruff tables are not checked). Three unknown-key counterexamples show standardized tables are closed and another tool's table is not.

**Limits:** the URLs are schema identifiers compiled into setuptools, not fetched documents; see LIMITATIONS.md, "Field owners".
