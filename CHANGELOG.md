# Change log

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
