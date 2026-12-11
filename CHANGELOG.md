# Change log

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
