# Python Engineering Lab — deep revision

**Repository edition:** Start with [REPOSITORY_DISTRIBUTION.md](REPOSITORY_DISTRIBUTION.md). Core fixtures/evidence are included; the large official CPython archive and optional research-tool wheels are reproducible downloads. For Claude continuation, read [Claude_Duet_Lab_Handoff.md](Claude_Duet_Lab_Handoff.md).

An original, locally runnable technical investigation companion for the Zero-to-FDE ChatGPT Project. The initial module follows native execution, CPython3.12.3, imports, venvs, packaging, configuration, installation and reproducibility. The learner's Note Store and course sequence remain independent.

This revision adds a deep section reader, source walkthroughs, actual packaging builds from bounded configurations, target-aware requirement resolution, measured-state exploration and substantially richer captured failures. The original short orientation and simple models remain labeled as such.

## Start locally

Requires Python3.12+, a modern browser and the learner's Linux environment. From the extracted `python-engineering-lab` directory:

```bash
python3 -m venv .lab-venv
source .lab-venv/bin/activate
python -m pip install -r requirements-lab.txt
python server.py
```

Open **http://127.0.0.1:8765/**. Ctrl+C stops the server. `python server.py --port 8766` selects another port. It binds to loopback. Use a separate environment; do not rename or reuse the course's venv.

The app uses buildless HTML/CSS/JavaScript and a standard-library Python server. No npm install, AI API key, paid service, external font or runtime content download is required. Setuptools/packaging provide real local inspection. The fixed build workbench uses retained local wheels in `artifacts/` and disposable copies; it never installs into system Python or the learner's repository.

An offline setup can install the recorded tools from the included wheelhouse:

```bash
python -m pip install --no-index --find-links artifacts pip==26.2.2 setuptools==84.2.1 packaging==26.4
```

The initial setuptools/packaging fixture wheels were reconstructed from inspected installed files; they are explicitly distinguished from upstream downloads. Original synthetic dependency wheels contain only included teaching-fixture code. Sources and licenses are retained. The core app remains usable without optional native research-tool wheels or uv.

## Where the depth lives

| Tool | What it lets you inspect |
| --- | --- |
| **Deep reader** | Five modules, 89 navigable sections: native/CPython execution; imports/venvs; packaging/config/install; dependencies/reproducibility; integrated lifecycle. About 46,500 words of deep material (32,400 in the import commit), plus the shorter orientation, field references and experiment guides. |
| **Execution** | Six reversible schematic operation traces, operand-stack model and links into measured refcount/frame/code/specialization/allocation/layout observations. |
| **Imports** | Virtual filesystem and launch mode (script, `-c`, `-m`, `-I`, `-P`, `-S`, `PYTHONPATH`, `.pth` files): the page shows sys.path being built, each `meta_path` finder consulted, `path_importer_cache` and `sys.modules`. Lists and rules are measured on Ubuntu python3.12. |
| **TOML** | Real parsing and real setuptools 84.2.1 discovery (optionally a wheel build) on five fixed trees, per-field ownership/default/failure references and transfer of supported edits into a real fixed-specimen build. |
| **Dependencies** | Real PEP440/508 parsing, extras/markers/Requires-Python/constraints, target-aware graph and reversible finite search; compare actual pip/uv evidence. |
| **Build lab** | 25 captured controlled cases and a live local run button. Metadata, in-tree hooks, dynamic build/runtime requirements, discovery/data/layouts, editable strategies, native build, entry-point consumers and uninstall. |
| **Wheels** | Actual regular, editable and native archive records, literal metadata/member contents and hashes; installed additions retained separately. |
| **Source walks** | 39 walkthroughs / 237 exact locations explaining inputs, state, outputs and failure boundaries; 264 indexed literal excerpts and full retained files. |
| **Failures** | 15 predict-then-reveal failures; 11 show the recorded command, exit status and output, labelled inherited capture or ASSISTANT_RUN. |
| **Evidence** | Exact commands, working directories, target versions, stdout/stderr/status, assertions, actual source/build provenance and deliberate failures. |

Numbers describe structure, not mastery or correctness by themselves. Evidence-existence classifications do not establish requirement acceptance; correctness, interaction verification and remaining scope are recorded separately. Read [ACCEPTANCE_REPORT.md](ACCEPTANCE_REPORT.md) for the status of each requirement and the record that shows it, and [COVERAGE.md](COVERAGE.md), [REQUIREMENT_MATRIX.md](REQUIREMENT_MATRIX.md) and [LIMITATIONS.md](LIMITATIONS.md) for the actual scope and boundaries.

## Reproduce controlled packaging cases

With the app environment active, run from this directory:

```bash
python -m workbench.runner metadata-static
python -m workbench.runner dynamic-build-dependency
python -m workbench.runner strict-editable
python -m workbench.runner native-extension
python -m experiments.workbench_all
```

The full 25-case capture can be refreshed deliberately with `python -m experiments.workbench_all --refresh`. CLI captures write `evidence/workbench/`; regular wheel artifacts are retained under `artifacts/workbench/`. Successful builds and expected downstream failures have separate phase exit codes. Read the exact configuration and target identity before interpreting a result.

Live browser runs use the same fixed engine but keep their result in bounded server session memory. Copy the displayed JSON or use the CLI to retain your own run. Only one browser-requested build runs at a time. Browser editor text cannot choose arbitrary executable code, external requirements or filesystem paths.

## Reproduce the deeper probes

The commands and all retained outputs are available even before rerunning. For actual reruns:

```bash
python research/build_cpython.py
python experiments/execution_deep.py --python .research/Python-3.12.3/python --cpython-source .research/Python-3.12.3
python experiments/imports_deep.py --python .research/Python-3.12.3/python
python experiments/dependencies_deep.py
python experiments/packaging_matrix.py
python experiments/index_cache.py
python experiments/native_tags.py
```

The exact CPython builder uses a local official source archive when available, otherwise downloads it; the Git edition retains its digest instead of the large archive. It compiles privately with `--with-pydebug --without-ensurepip`; it does not replace system Python. GCC/make and ordinary development libraries are system prerequisites, not supplied by a Python lockfile. Build logs and archive digest are retained. Debug-build structure/allocator observations are labeled, while packaging/tools probes use their separately recorded interpreter.

For the actual pytest/mypy/Ruff/build probes, provision the optional tools in the app's dedicated environment:

```bash
python -m pip install --no-index --find-links artifacts --find-links artifacts/research-tools -r requirements-experiments.txt
```

The original full-download native research wheels target Linuxx86-64/Python3.12; restore the optional wheelhouse for the offline optional-tool command above (see REPOSITORY_DISTRIBUTION.md). uv CLI is optional for reproducing the uv cases; its captured0.13.13 results are included even when the CLI is absent. No foreign native binary is executed by target-resolution experiments.

Original lifecycle/native/marker probes remain in `experiments/`. [experiments/README.md](experiments/README.md) explains the original controlled observations; [experiments/DEEP_GUIDE.md](experiments/DEEP_GUIDE.md) maps the expanded collections. GDB/strace recipes are retained because GDB was unavailable and ptrace was blocked in the original workspace. `experiments/native_trace.py` adds measured strace and GDB evidence for the release and debug CPython 3.12.3 builds (`evidence/native-trace.json`, execution sections A18–A22); [AUDIT_2026-12-11.md](AUDIT_2026-12-11.md) records the audit, the Memory Systems Lab overlap map and the gap register, and [CHANGELOG.md](CHANGELOG.md) lists what changed.

## Verify the application and retained evidence

Node18+ is required only for JavaScript tests; no npm dependencies:

```bash
python -m unittest discover -s tests -v
npm test
```

The suites check APIs, safe configuration boundaries, target resolution, marker/extra propagation, cycles, source excerpt/hash integrity, archive records and Markdown rendering. Experiment suites separately assert actual behavior and intended failures. Latest review results are indexed in `evidence/review-followup/verification.json`; the original independent pass remains in `evidence/remediation/verification.json`. The latest suites run 204 Python tests (7 tool-dependent skips) and 53 JavaScript tests, separately from actual HTTP/build reruns. See [FOLLOWUP_REVIEW_2026-12-11.md](FOLLOWUP_REVIEW_2026-12-11.md). `evidence/browser-qa-v2.json` is inherited evidence; current desktop/responsive, accessibility and browser-console QA remain unverified. See [REMEDIATION_2026-12-11.md](REMEDIATION_2026-12-11.md).

## Structure and provenance

`server.py` serves fixed inspection/build APIs. `web/` contains the buildless UI, renderer and explicit models. `content/deep_*.md` holds deep modules; `content/chapters.md` holds short orientation. JSON files hold field labs, source walks and fixture metadata. `workbench/` contains fixed build and transparent resolver engines. `specimen/` is the original typed package, resource, CLI and tests. `sources/` and selected dependency-source snapshots retain exact implementation bytes/licenses. `research/` and `experiments/` contain reproducible preparation/probes. `artifacts/` and `evidence/` distinguish bytes from command observations.

The private `.research/` build tree is a local working product and is not required in the repository; the reproduction script and archive digest are included. Setup does not silently refresh source/tool versions. When explicitly refreshing source excerpts with `tools/collect_sources.py`, follow it with `tools/index_retained_sources.py` to rebuild the full walkthrough index.

See [THIRD_PARTY.md](THIRD_PARTY.md). All supplementary explanations, original specimens, fixture generators, app code and tests are assistant-authored. No learner mastery, assignment acceptance, Project-settings change, public deployment or paid-course redistribution is implied.
