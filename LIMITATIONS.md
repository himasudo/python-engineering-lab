# Limits of the expanded resource

Revision 2, 11 December 2026. Supersedes the first version retained under reports/v1/.

## Measured runtimes and versions

- CPython source: exact v3.12.3 selected files. The official full source archive is not in this repository; `research/omitted-downloads.json` records its filename, size and SHA-256 (REPOSITORY_DISTRIBUTION.md). The independent review added `Include/cpython/object.h` and seven other upstream v3.12.3 files with Git-blob and SHA-256 checks in `sources/remediation-provenance.json`; other unretained files remain unavailable locally.
- Deep execution/import probes: an actual privately compiled **CPython3.12.3, 64-bit Py_DEBUG=1**, GCC14.2.0. Build commands/archive digest and identity are retained. Debug-layout/allocator observations are not silently treated as release-build byte counts.
- App server, packaging and dependency probes: **CPython3.12.16** in this execution workspace, not the learner's laptop. Each target venv's actual executable/prefix/tool versions are recorded separately from host versions.
- Source-inspected/captured main tools: pip26.2.2, setuptools84.2.1, wheel0.48.0, packaging26.4; build1.6.1 and pyproject_hooks1.3.3; uv0.13.13; pytest9.2.0, mypy2.4.1 and Ruff0.17.7.
- Ubuntu layer probes (`evidence/ubuntu-env.json`): Ubuntu's `/usr/bin/python3.12` 3.12.3-1ubuntu0.18 with python3-pip 24.0+dfsg-1ubuntu1.3, on Ubuntu 24.04.5 in a container. Linux Mint 22 uses the same noble packages; nothing here was captured on Mint.
- Official living documentation can change. Exact implementation reasoning is tied to retained versioned bytes and hashes, with the 3.14 prefix change explicitly distinguished from 3.12.

## What is real execution

The server really parses TOML, evaluates packaging grammar/markers and runs finder functions on a fixed tree. The build workbench can run a selected original specimen in disposable directories/environments using local artifacts. Its edited configuration supports a bounded safe subset. Browser input never supplies arbitrary Python source, executable backend code, external dependencies, arbitrary file paths or shell commands.

Saved workbench runs contain exact target identity, argv, cwd, output, phase status, hook transcripts where instrumented, artifacts, installed metadata/wrappers and file differences. A successful real build does not mean its later import/resource/CLI succeeds; deliberate failures preserve those distinctions. Recorded temporary paths no longer exist after cleanup. Live UI jobs stay in the server's bounded session memory; CLI captures write JSON evidence.

## What is simulation or reconstruction

The reversible shell/kernel/build operation steps are schematic. The import editor models startup sys.path, meta_path (built-in and frozen names measured on Ubuntu python3.12), the path finder cache, FileFinder suffix order, namespace portions and zip entries. It does not execute module bodies, so a .pth import line, a custom meta_path finder it installs, sitecustomize, module locks, relative imports and from-import attribute access are not modelled; realpath of a script symlink is not resolved. Real probes and source walks cover those. The configuration inspector runs real setuptools discovery only on five fixed trees; settings that would import project code (tool.setuptools.dynamic, cmdclass) are dropped. Four failure-lab entries have no recorded run.

The original integer resolver remains available as a deliberately simple first model. The expanded resolver uses actual packaging version/requirement/specifier/marker/tag semantics with an explicit finite-catalog search and prerelease policy. It is not pip/uv and does not emulate network/index/metadata-build costs, installed-state preferences, yanks, every prerelease fallback or production heuristics. Target tags are supplied explicitly; the default only covers included py3-none-any fixtures. Target environment overrides merge into server defaults. pip's own resolution of six presets is recorded in `evidence/resolver-trace.json` and replayed in the Dependencies tab; that replay is a recording, not a live pip run, and covers resolution only (`--dry-run`, local wheelhouse, no download or install). The Windows/Python 3.13 preset is not run with pip, because pip evaluates markers for its own interpreter. pip 26.2.2 was imported from its wheel file for those traces.

The execution explorer's install traces stay schematic; values marked as recorded come from two separate runs (`hook-exchange.json` and `lifecycle-python312`), not one continuous session, and stepping runs nothing. Wheel reproducibility was measured for one backend (setuptools 84.2.1), with pip 24.0, for wheels only.

The state explorer navigates captured observations and clearly labeled reconstructions. Its object/frame graphics are not arbitrary live-memory inspection. Mortal getrefcount values include the probe's temporary reference. The frame views show two observed locals snapshots sharing a code identity, not all native frames. Hardware register/page-table state was not fabricated.

## Packaging editor and artifacts

The quick TOML preview has a fixed discovery tree, including an implicit namespace example. The actual base build specimen has its own files; choose the namespace workbench case for that fixture. Package-dir remapping and executable backend behavior have fixed dedicated cases instead of arbitrary editor execution. Parsed settings do not constitute full backend schema validation.

Actual simple-src, strict-link-tree and remapped-finder editable behaviors were measured. `evidence/backend-internals.json` records the setuptools 84.2.1 functions behind them from inside the hook process; the hook is called directly there, not through pip. The frontend-to-hook subprocess exchange is captured separately in `evidence/hook-exchange.json` for Ubuntu's pip 24.0 and for pip 26.2.2 imported from its wheel file; those hook-exchange captures did not measure an installed pip 26.2.2 (the new disposable-workbench runs do), and the probe of the hook's environment is a second process, not the hook process. The archived simple editable wheel refers to a temporary project removed after capture; inspect it, do not expect it to be an installable release. The retained native wheel is the original fixed C-extension specimen for Linux CPython3.12. Foreign platform/ABI rejection was measured through pip candidate validation; no foreign binary was executed.

The initial offline setuptools/packaging fixture wheels were reconstructed from installed distributions and are labeled accordingly. `evidence/wheel-provenance.json` compares them with PyPI: only the top-level RECORD differs (and vendored INSTALLER/RECORD/REQUESTED files are absent from the setuptools rebuild); all `.py` members are identical. Upstream links in source walks use the tag spellings recorded in each walk, and pip links use the repository's `src/` layout; they were not opened from this session. Steps that show Ubuntu's Debian-patched pip 24.0 files have no upstream link. Additional pip/research-tool wheels were downloaded through pip; original synthetic dependency/dev-sentinel wheels are generated from included code. Sources/licenses, artifact digests and provenance remain distinct. Hash consistency is not independent publisher authentication.

Native research-tool wheels target the captured Linuxx86-64/Python3.12 environment. The core reader/models do not require them. A different OS/architecture needs appropriate tooling, and all live scripts should be interpreted using the version they print. The app's execution scripts are designed for the learner's Linux environment, not claimed universally portable.

## Native instrumentation

GCC, readelf, objdump, a safe type-aware CPython layout extension and a numeric-protocol extension were executed. The workspace that produced that evidence denied ptrace and had no GDB; no security protection was weakened.

A later workspace (11 December 2026, ASSISTANT_RUN) permitted ptrace for an ordinary child and had strace 6.8 and GDB 15.1. `evidence/native-trace.json` records startup, import, allocator, GIL futex and `strace -k` traces of Ubuntu's release `python3.12` 3.12.3 (1ubuntu0.18), and GDB sessions on `python3.12d` from `python3.12-dbg` of the same source package. Limits of that evidence: no release-build debug symbols were available (debuginfod and the dbgsym archive were unreachable), so the release binary is only named through its 1,765 exported symbols and static functions appear under the nearest exported name; GDB structure reads use the `-Og` `Py_DEBUG` build, whose inlining and allocator hooks differ from release; strace adds a stop per call, so no durations are recorded; arena counts vary between runs (2–4 arena releases over 7 runs, `allocator-repeat`); the Ubuntu build carries distribution patches over the upstream v3.12.3 files retained in `sources/`. `research/ubuntu_patch_audit.py` applies those patches and records which files they change (`sources/ubuntu-python3.12-3.12.3-1ubuntu0.18/patch-impact.json`): none of the GIL, evaluator or allocator files is changed; `site.py`, `sysconfig.py`, `venv`, `ensurepip` and `importlib/_bootstrap_external.py` are. Those traces were captured in the build workspace (ASSISTANT_RUN), not reproduced on the learner's machine (USER_EVIDENCE would be a rerun of `experiments/native_trace.py` there).

Still not measured: physical page tables, TLB events, precise instruction-cycle costs and every allocator block. The release/debug allocator comparison now covers one object size per allocator tier (A21), not a full matrix.

Page-fault/resource counters are aggregate process observations. Allocation can touch/zero pages before an explicit later touch loop. tracemalloc, shallow getsizeof, virtual mappings and RSS measure different quantities. Native addresses and counters vary across runs; concrete values in explanatory interpretation correspond to the retained run.

## UI, coverage and independence

Inherited browser notes describe earlier interactions and desktop light/dark views. The independent review did not reproduce those observations: its browser binary was unavailable and the cloud browser could not reach the local app. HTTP and Node handler/render checks are not browser observations. A full narrow-device/assistive-tech test matrix and formal accessibility certification are not claimed. Responsive structure, semantic controls/tables and focus behavior are implemented; browser QA notes record exactly what was exercised.

The resource contains substantial deep original material and maps the requested initial scope to explanations and evidence. It does not claim all possible Python facts, every backend combination or a complete line-by-line CPython audit. Later typing/exceptions/dataclass/Pydantic/testing/Git/networking/FastAPI/database modules were not prematurely built.

All companion code/content/probes are assistant-authored. They do not prove learner mastery. No paid-course material, learner assignment implementation, public deployment, profile edit or outreach is included. Canonical Project source files/settings were not modified; W01-L01 remains open with its pending packaging diagnostic.

### Corrections to native evidence (11 December 2026, second pass)

- A22's first futex totals (105 and 775) undercounted. The parser dropped calls that strace split into `<unfinished ...>` and `<... resumed>` lines; record `gil-futex-parser-check` measures 114 versus 849 on one trace. The repeated, corrected counts are in `native-trials.json`. The first records are kept and labelled in A22.
- A22's "two threads took 39 % longer" came from one run; 15 interleaved runs give a median ratio of 1.15 with overlapping ranges. The statement is withdrawn in the section.
- A18 listed five startup `.pyc` files and called `tarfile_data_filter_default` a distribution hook. The capture script deduplicated by base name (six files were opened), and that module is started by a `.pth` file in `/usr/local` that no package owns on the capture machine. A18 now says which modules depend on the host.
- Timing and futex results come from a 4-vCPU shared virtual machine. They are not learner-machine results.

### Retained-evidence tests and live execution tests

`tests/test_native_trace.py` and `tests/test_native_trials.py` read retained files only; they pass on any machine and say nothing about whether the experiments still run. `tests/test_native_live.py` runs short versions of the GIL, futex, `switch_number` and startup experiments on the current machine and checks invariants (no CPU ÷ wall above 1.5 for two threads, futex traffic only with a second thread, most futex calls from `ceval_gil.c`, `switch_number` rising only with competing threads, `-S` < default < `frozen_modules=off`). Each test is skipped with the missing tool named; `LAB_SKIP_LIVE=1` skips them all.

### Gap probes (milestone 8)

`evidence/gap-probes.json` (29 records, ASSISTANT_RUN) measures one variant per probe on Ubuntu's `/usr/bin/python3.12` in a container running as root; each record's note names the variant. The shell trace is bash only. The memory-map probe places five addresses in one run; addresses change with ASLR. The disassembly matches only the `ob_type` load to a known offset, because the header that defines `PyTypeObject` was not retained during that capture. The header is now retained; the old disassembly probe was not retroactively rerun. The lock-file probes use uv 0.11.32, not the uv 0.13.13 that wrote the files. `public-pypi-download` needs network access. No implementation other than CPython was run: PyPy downloads come from `downloads.python.org`, which this environment cannot reach, so A25's comparison is documentation only.

### Field owners (milestone 9)

`evidence/field-owners.json` shows which schema setuptools 84.2.1's bundled validator checks each field against, by calling the validator directly with one wrong-typed value per field. The schema URLs are identifiers compiled into setuptools; the specification documents themselves are not retained and their sites are not reachable from this environment, so the lab does not quote them. The probe does not run a build, so build-time messages are not part of it.


### Independent-review boundaries

New captures under `evidence/remediation/` use CPython 3.12.16 and installed pip 26.2.2; they are not exact 3.12.3 execution measurements. All inherited evidence remains unchanged. `evidence/summary.json` is explicitly a historical import snapshot; current inventory and separately dated verification are exposed by `/api/evidence`.

ZIP import simulation assumes valid compatible bytecode, searches ZIP bytecode before source, and requires an explicit virtual directory entry for ZIP namespace portions. It does not validate bytecode headers. Filesystem path normalization resolves dot segments but does not model all realpath/symlink semantics. `sys.modules` belongs to an interpreter, not necessarily an entire process.

The fixed build runner filters inherited environment variables, disables external pip configuration and confines HOME/TMPDIR to its temporary tree. It is a bounded trusted-code workbench, not OS security isolation. Native compilation selects GCC/G++ as absolute executables from absolute host PATH entries, then gives subprocesses only those tool directories and OS defaults. Host compiler flags remain filtered. The regression executes a Linux toolchain through a nonstandard directory containing spaces; Homebrew/macOS and Windows were not executed. The new loader probe measures a missing `PyInit__wrong_name` symbol; missing-library and incompatible-binary failures remain described rather than newly executed. Full field-by-field successful contrast, omission and malformed-value build matrices remain incomplete (E27–E29).
