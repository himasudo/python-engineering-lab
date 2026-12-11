# Change log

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
