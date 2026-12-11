# Independent-review remediation — 11 December 2026

Baseline: main `3009a8d547dfb6b88a64477ff51c87f275a8b108`. Published code commit: `b629c1cfb81662549fa81b171a70c0a6cd533da3` (tree-identical to the independently tested local clone). Thirteen findings required changes; F07 was a false positive. No inherited experiment output was replaced. No learner mastery or browser acceptance is inferred.

| Finding | Disposition |
| --- | --- |
| F01 — inherited pip environment escapes disposable run | Filter environment before venv creation and every phase; private HOME/TMPDIR, disabled pip configuration and fixed offline wheelhouse. A hostile target/prefix/config/Python/compiler regression checks no external write. This is not OS security isolation. |
| F02 — failed build presented as successful/metadata-only | Separate parse/check/discovery/build status; propagate backend build errors; infer artifact contents only from an actual wheel. Missing-root regression and HTTP probe. |
| F03 — edited distribution name breaks metadata probes | Read the accepted distribution name for metadata/application checks; omitted scripts skip the wrapper probe. Renamed distribution measured through direct and HTTP builds. |
| F04 — evidence existence overstated as requirement acceptance | Separate scope, correctness and interaction verification. Reconcile stale boundaries; five requirements remain explicitly partial. No percentage of requirements passed is computed. |
| F05 — ZIP import behavior differs from CPython | ZIP bytecode before source, nested package importer context and explicit namespace directory entries. Compatible-valid-bytecode assumption documented; actual ZIP observations retained. |
| F06 — relative `.pth` targets miss path normalization | Resolve dot segments before existence/deduplication. Regression and actual `site.addsitedir` observation; symlink realpath remains outside the model. |
| F07 — skip link allegedly routes incorrectly | **Audit false positive:** the original click handler already prevents routing. Added a DOM-stub regression for preventDefault, focus and hash preservation. Actual keyboard/browser behavior remains unverified. |
| F08 — hidden field investigations and conflated owners | All 28 investigations exposed; specification owner and reading implementation shown separately. |
| F09 — integration links silently open unrelated evidence | Resolve integration links against actual catalog entries; unknown walk/experiment IDs display unavailable rather than the first entry. Rendered hash destinations checked. |
| F10 — missing implementation depth | New dispatch, extension-loader, METH_O/vectorcall and setuptools-consumer source walks; A26/A27/E7 explanatory sections and pinned retained files. Source paths are distinguished from executed call stacks. |
| F11 — generic pip status treated as unique diagnosis; no compiler argv | Correct exit-status explanation; retain verbose native compiler/linker commands and actual missing-initializer failure. Other native failure variants remain scoped. |
| F12 — stale summary presented as current | Keep inherited summary explicitly historical; compute current inventory; show independently dated verification separately. Finalizer refuses to overwrite the historical summary. |
| F13 — `sys.modules` described as process-wide | Correct to interpreter-specific state. |
| F14 — default npm command omits suites | Discover `tests/*.test.mjs`; complete suite includes navigation and reader/resolver regressions. |

## Verification and reproduction

All new execution records are under `evidence/remediation/`; `verification.json` indexes commands, results and limitations. Labels mean:

- **STATIC:** added source bytes/digests and literal excerpt checks; eight official CPython Git blobs and three retained-wheel setuptools consumer files. Not proof that every branch executed.
- **ASSISTANT_RUN:** 203 Python tests (196 passed, 7 tool-dependent skips), 52 JavaScript tests; all 25 controlled build cases rerun and each inherited phase outcome compared. Raw command output is retained separately from interpretation.
- **ASSISTANT_RUN:** real loopback HTTP APIs, a live renamed-distribution build, explicit native-target resolution, 683 Node-rendered states/internal destinations and 88 retained-file HTTP requests. Node rendering/DOM stubs have no browser/layout engine.
- **ASSISTANT_RUN:** clean extracted source bundle verifies hashes, serves routes and builds from local wheels. Offline installation and clean-checkout suite results are separately recorded in the verification index.
- **GITHUB_ACTIONS:** no CI outcome asserted here; any later PR run is separate evidence.
- **USER_EVIDENCE:** none supplied or inferred.
- **UNVERIFIED:** actual browser UI, responsive/light/dark appearance, keyboard/assistive-technology behavior, browser console/requests and foreign OS execution. The review workspace's browser binary was unavailable; the cloud browser could not reach the local app.

Commands (Python 3.12.16, Node 24.24.0 in the review workspace; local tools pip 26.2.2, setuptools 84.2.1 and packaging 26.4):

```bash
python -m unittest discover -s tests -v
npm test
python tools/acceptance_report.py --check
python tools/ubuntu_walk_lines.py --check
python experiments/remediation.py --output /tmp/new-review-experiments.json
python tools/verify_workbench_review.py --output /tmp/new-review-builds
python tools/verify_http_review.py --output /tmp/new-review-http
python tools/build_bundle.py --report /tmp/new-review-clean-bundle.json
```

New-run scripts refuse existing execution destinations where documented. Temporary paths in captures have expired. The clean bundle uses the executing interpreter and same OS, not a second-platform test. Core installation/builds use the included wheelhouse with `--no-index`; optional native instrumentation and research downloads have separate prerequisites.

## Material boundaries retained

A21 lacks a complete allocator matrix; E14 has bounded editor/consumer coverage; E27–E29 lack a full per-field contrast/omission/malformed-value pipeline matrix. These are material partial scope, not automatically accepted because an evidence record exists. Other requirements retain explicit reviewed boundaries; they are not blanket certification of correctness. Arbitrary Python/backend execution, production pip/uv heuristics, hardware counters and foreign-platform native execution remain reasonable exclusions when labeled.

The source inventory now contains five modules, 89 sections, 39 walks, 237 steps and 264 indexed source locations. Those counts describe files, not educational completeness or learner mastery.
