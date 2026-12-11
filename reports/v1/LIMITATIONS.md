# Interpretation and implementation limits

## Version boundaries

- **Source baseline:** CPython v3.12.3. Full selected implementation files are retained, not the complete source tree.
- **Measured runtime:** CPython 3.12.16, Linux x86-64. That is not the user's laptop and not an exact 3.12.3 measurement.
- **Inspected installed tools:** pip 26.2.2, setuptools 84.2.1, wheel 0.48.0, packaging 26.4.
- **Actual build frontend experiment:** build 1.6.1, pyproject_hooks 1.3.3; isolated backend setuptools 84.2.1.
- Current official documentation can show newer patch/tool versions. Links are references; exact implementation claims should use the pinned/installed files and evidence.
- The 3.14 venv prefix change is called out; behavior is not silently imported into the 3.12 baseline.

## What executes

The server uses the standard library and listens on loopback. `/api/runtime` inspects the server process and compiles/disassembles a fixed function. `/api/toml` really parses supplied TOML, performs bounded checks and can run setuptools finder functions against a fixed disposable tree. It never imports the configured backend, runs arbitrary editor Python, resolves dependencies or starts installations. The editor has a 64 KiB request limit.

The execution stepper, object graph, operand stack, import trace and dependency graph are simplified simulations. The displayed process labels and object identities are schematic. They are not native addresses, PIDs, physical memory, full reference counts or pip logs. Real commands are in evidence files with versions/stdout/stderr/status.

## Import simulation

Supported: path-based `.py` modules, regular packages, implicit namespace portions, dotted names, `import x.y [as alias]`, explicit search order/cwd, cache reuse/blocked entries, body-failure marker and one optional `.pth` path strategy.

Excluded: arbitrary source interpretation, from-import attribute execution, relative imports, builtins/frozen precedence, extensions, zipimport, custom meta/path hooks, import locks, actual .pyc validation, module __path__ mutation and every cache/error recovery rule. The virtual filesystem stores marker strings, not executable source. `.pth` startup execution is explained but never executed from editor input.

## Resolver simulation

The model uses integer versions and explicit comparison bounds, newest-first candidate selection and backtracking with a search bound. It validates already-selected versions after new constraints arrive, and supports consistent dependency cycles. It is not PEP 440, pip or uv. It does not model markers/extras, yanks/prereleases, indexes/downloads, source metadata builds, hashes, platform tags, environment lock branching or production resolver heuristics. Real packaging grammar and markers are demonstrated separately.

## TOML preview

Parsing is real, but schema checks are intentionally incomplete. A successful bounded check does not certify a buildable project. The finder uses the recorded local setuptools against a fixed tree; include/exclude/namespaces are applied there. Arbitrary package-dir mappings, dynamic metadata providers, data-selection/MANIFEST interactions and other backend schemas are parsed/discussed without full emulation. The metadata mapping is an illustration, not a backend-produced METADATA file. The actual archive viewer is the place to inspect generated metadata.

## Artifacts and offline fixtures

The regular/editable specimen artifacts are real. The editable artifact contains a temporary source reference that no longer exists; it is retained for inspection only. Do not install that archived editable wheel expecting a working package. Install from a fresh specimen checkout instead.

The offline packaging and setuptools fixture wheels were reconstructed from installed distribution files. Their identity is explicitly distinguished from an upstream release download. They enabled controlled no-network build/install experiments and are not a general supply-chain or cross-platform reproducibility claim. build and pyproject_hooks research wheels were downloaded through pip and their actual use is captured.

## Native tools

readelf, objdump and gcc executed successfully. The strace attempt failed with Operation not permitted under the execution workspace's ptrace policy. GDB was not installed. No escalation or weakening of tracing protections was attempted. The Linux recipes remain unverified for the user's machine.

No true native CPython stepping, MMU/page-table inspection or Python native-extension compilation was performed. Schematic memory regions do not predict ASLR positions, resident pages or allocator arena ownership.

## UI and teaching

Core desktop interactions were checked in the cloud browser. Model/API tests are separate from browser observations. Browser extension metadata errors were present in the browser logs; no application error remained after the content-parser fix. No formal accessibility certification or native-mobile browser test is claimed. CSS supplies narrow layouts, but a narrow viewport was not exercised through the available browser API.

The 39 mechanism articles, field reference and experiments provide substantial original coverage. They do not constitute an exhaustive textbook, complete source audit or preservation of the paid course. The app is a companion, with no grading, assignment submission, course checkboxes or progress dashboard. This assistant-authored artifact and its tests confer no learner mastery.

Canonical Project sources and settings were not changed. The pending W01-L01 packaging diagnostic remains the next teaching checkpoint. See the separate progress handoff for exact resumption instructions.
