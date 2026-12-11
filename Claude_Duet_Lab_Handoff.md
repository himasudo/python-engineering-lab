# Claude Duet — Python Engineering Lab continuation brief

Prepared 11 December 2026. This GitHub repository and this file form the handoff; no ZIP attachment is needed. The repository contains the existing implementation, content, exact-source snapshots, experiment scripts, core fixtures and evidence. Read REPOSITORY_DISTRIBUTION.md for omitted reproducible research downloads. Read and improve this implementation. Do not start by rebuilding it from memory or accepting its claims uncritically.

## Objective and authority

I want you to autonomously audit, deepen and improve my existing local Python Engineering Lab. The deliverable is a technically rigorous, navigable investigation environment for the initial Python module. My aim is independent engineering understanding: predicting behavior, locating the responsible component, inspecting state, designing experiments, diagnosing failures and defending trade-offs.

The original specification is included below in full. It defines the initial scope, Parts A–H, and the mechanisms I asked for. These continuation instructions govern how you improve the existing deliverable. The resource complements my Zero-to-FDE ChatGPT Project. The course, conversational mentoring, independent assignments and mastery tracking stay there.

I have about 1.5 years of professional AI/backend experience. My current focus is Python/FastAPI, Linux, systems, networking, databases and engineering fundamentals. Django is historical; Go is not my current focus. My learner machine is Linux Mint with Python3.12.3. Diagnose gaps; do not assume either beginner status or mastery. I dislike fictional analogies, shallow glossary definitions, huge undifferentiated lectures and decorative learning dashboards.

## Latest scope correction — reuse Memory Systems Lab

This section records my explicit clarification after the initial handoff and overrides any conflicting hardware-first expansion request in this document or its historical original specification.

I already have a separate **Memory Systems Lab**: https://github.com/himasudo/memory-system-interactive . Reuse it as the home for generic hardware and memory-system foundations. The Python Engineering Lab should supply concise contextual refreshers and precise references to existing lessons, then concentrate its new depth on Python-specific mechanisms and their connections to the underlying system.

A current README inspection on 11 December 2026 found a seven-part curriculum covering C-to-machine-code/µops, out-of-order execution, process address spaces, page tables/TLBs, demand paging, caches/DRAM, ordering/coherence and devices/I/O. Inspected README blob: `4cbc1226463ebaced12ffcda87263cdaed411ca9`. This establishes documented overlap, not a fresh execution/accuracy audit of every lesson. Inspect the actual relevant lessons and record the commit you use before mapping coverage.

| Existing foundation to reference | README routes to inspect | New Python-lab responsibility |
| --- | --- | --- |
| Instructions, µops and CPU execution | #cpu-code, #cpu-uops, #cpu-ooo, #core | Connect CPython's compiled native evaluator and extension functions to machine execution; distinguish Python bytecode from CPU instructions. |
| Process address spaces and address translation | #vm-space, #vm-walk, #vm-tlb | Locate a Python process/object allocation in that existing model; distinguish virtual addresses from object identity and observed mappings. |
| Faults, demand paging and file mappings | #vm-faults, #vm-demand, #vm-files, #vm-cow | Explain the specific Python/allocator/mapping observation that needs this prerequisite; avoid re-teaching the full generic VM sequence. |
| Cache hierarchy, DRAM and coherence | #cache-lookup, #cache-levels, #dram, #coh | Include a short relevant refresher only when it helps explain a concrete Python/native-code behavior; retain generic deep simulations in Memory Systems Lab. |
| CPython object ownership, frames, bytecode dispatch, GC and allocator policy | Check existing coverage before claiming overlap | Give these full implementation-specific depth here, including the bridge from CPython allocation policy to native allocation and OS mappings. |
| Imports, environments, packaging, build/install protocols and dependency management | Check for any specific existing overlap | These remain central, deeply investigated topics of the Python Engineering Lab. |

First create a small overlap/ownership map: **reference existing**, **brief refresher plus Python bridge**, **new depth required**, or **coverage unverified**. Do not declare existing lessons missing merely because they are absent from this archive. Do not infer mastery from their existence either. If a relevant Memory Systems Lab lesson cannot be read, preserve a clear reference and mark its coverage unverified; continue independent Python work without rebuilding a whole hardware course by default.

A refresher should state only the facts required for the current investigation, include a compact figure or state example where useful, identify the existing lesson by title/route and offer the deeper reference. No mandatory hardware-course rerun before reaching Python mechanisms. Keep CPython-specific material rigorous: reducing generic prerequisite repetition must not remove the explanation of how Python uses those mechanisms.

Inspect existing hardware sections in the supplied Python lab before adding more. Retain useful Python-specific bridges, measurements and provenance; consolidate repetitive generic teaching into short refreshers and references. Do not blindly delete entire chapters or existing evidence. The two labs remain separate resources. Do not edit, rebuild or republish Memory Systems Lab as part of this task. External references must be optional for local app startup; core Python investigations must still work offline.

Do not assume ELF loading, process launch or every OS detail is already adequately covered just because the hardware lab exists. Verify the relevant overlap, then fill the Python-relevant gap at the appropriate depth.

## Usage budget and execution route

Use only the execution route and usage budget the repository owner authorizes privately. Account balances and billing details are not part of this public repository. Do not enable paid overages, purchase services or change billing settings.

Prefer coding and research inside Duet's own tasks. Anthropic's documented November offer covers native Duet coding tasks but excludes Claude Code sessions started by Duet and Cowork sessions; my actual offer may differ. Do not silently move this project to an excluded route. If native tasks lack necessary capabilities, finish the useful native research/content/review work, preserve artifacts, and identify precisely which execution step needs another route. Ask before an excluded route or additional payment becomes necessary. Do not claim you can guarantee credit coverage or continuous runtime.

Make routine reversible implementation decisions autonomously. Do not pause for plan approval, color choices, minor dependencies or repeated permission to continue. Stop only when the bounded deliverable is complete, a genuine nonrecoverable blocker needs my input, or a platform/usage limit prevents further work. Elapsed time is not a completion criterion. Keep concise substantive updates and durable checkpoints so interruption does not lose the work. Use parallel independent reviewers only if supported, useful and covered by the authorized route; avoid duplicated work.

Reference checked 11 December 2026: [Anthropic’s documented offer](https://support.claude.com/en/articles/18518702-claude-duet-promotional-credit-november-offer). This reference does not verify my account eligibility or remaining balance.

## Establish the baseline before changing it

1. Read or clone this repository, pin the inspected commit and verify its manifest. If repository access or execution is unavailable, say so concretely; never pretend to have inspected files.
2. Read README.md, COVERAGE.md, LIMITATIONS.md, REQUIREMENT_MATRIX.md and REPOSITORY_DISTRIBUTION.md. Inspect server.py, web/, workbench/, content/, experiments/, research/, tests/, sources/ and evidence/ adaptively rather than dumping everything into one context.
3. Run the existing application and appropriate tests. Existing reported baseline: 40 Python tests, 21 JavaScript tests, 25 captured packaging cases/51 checks, five deep modules/74 sections, 28 source walkthroughs/153 locations. These are inherited claims to verify, not evidence of your own execution.
4. Preserve the original artifact/evidence baseline and record changes. Investigate failures before replacing fixtures, loosening assertions or upgrading tools. The original full package includes native research-tool wheels for Linuxx86-64/Python3.12. They are omitted from Git; see REPOSITORY_DISTRIBUTION.md for restoration and exact hashes. Do not assume they fit your machine.
5. Write a concise gap register with severity, concrete example, affected file/section, missing causal detail or behavior, and the experiment/source needed to close it. Then implement the improvements in priority order without stopping at the register.

## What deeper means

Audit all initial-module requirements under the reuse boundary above. Previously covered generic hardware foundations can be satisfied by verified references plus a concise refresher and the Python-specific bridge; they do not require a duplicate full module. The existing matrix is a traceability aid, not proof that a topic has been taught adequately. A topic heading, a link, a long excerpt, a passing test and a large word count are insufficient by themselves.

For each substantive mechanism, ensure the reader can establish its prerequisites, inputs, responsible component, entry point, mutable/persistent state, state transitions, outputs, failure boundary and an observation that distinguishes competing explanations. Add worked examples and controlled counterexamples where the current treatment skips an important causal step. Expand inline prerequisites or provide a clear linked prerequisite; do not explain one opaque term by introducing three others.

Pay particular attention to these audit questions, but verify whether they are already answered before adding material:

- Can a reader follow a selected Python command from shell resolution through process/executable loading and CPython initialization into source compilation, code/frame state, evaluation and native execution, using brief prerequisite refreshers and existing Memory Systems Lab references where appropriate? Are alternate entrances and implementation branches distinguished?
- Are machine instructions, interpreter dispatch, Python bytecode, object representation, owned/borrowed references, refcounts/cyclic GC, allocator layers and virtual-memory observations connected without claiming schematic addresses are measurements?
- Do import explanations handle cache insertion/failure cleanup, partial initialization, namespace precedence, relative imports, finder/loader/path hooks, bytecode validation and startup flags accurately? Do controls expose meaningful changed conditions?
- Can the reader reason about interpreter selection, venv prefixes/activation/shebangs/site processing and relocation from actual files and versioned source?
- Are frontend/backend hooks, static and hook-reported build dependencies, runtime dependencies, metadata, source discovery, sdist/wheel data selection and installer-generated files treated as separate contracts?
- Are regular/editable/strict/import-hook mechanisms, wrappers, RECORD/direct_url, uninstall and native compatibility explained through observed artifacts and failure cases?
- Can the reader reason about real version/requirement grammar, markers/extras/groups/constraints, graph consistency, backtracking/prerelease policy, hashes, lock target scope, cache state and offline reproducibility? Does the teaching resolver explain precisely where it differs from pip/uv?
- Does the integrated specimen preserve the causal context from source/configuration through build/install/import/application behavior, with experiments that reveal the earliest violated contract?

Do not force unrelated internals into every section. Do not grow into later typing, exceptions, dataclass, Pydantic, FastAPI or database modules during this task. Include only prerequisite detail needed for the initial module and preserve the original future scope.

## Evidence and version discipline

Use official specifications, documentation and implementation source. Pin implementation claims to exact versions/tags/commits and retained hashes. CPython3.12.3 is the primary baseline. The existing deep execution/import measurements used an actual 64-bit debug3.12.3 build; packaging/tool captures used a separately recorded3.12.16 environment. Do not mix their layouts, outputs or startup behavior. Explain relevant newer-version differences separately.

Keep these categories explicit: measured execution; source-code inspection; specification-defined behavior; simplified simulation; illustrative example; unverified local experiment. Record actual argv, cwd, interpreter/tool identities, relevant environment changes, stdout/stderr, exit status, assertion and interpretation. Never invent output, addresses, paths, symbols, timing or benchmark results. Preserve expected failures and contrary observations; do not rewrite them into a more dramatic narrative.

Earlier workspace limitations were absent GDB and denied ptrace/strace. Those may differ in your environment. Try permitted tools when available, without weakening protections or requiring unnecessary privilege. If blocked, retain an honest limitation and a locally reproducible Linux recipe. Foreign-target resolution is not foreign binary execution. Debug-build byte counts are not universal release-build constants.

Each new major experiment needs a precise question, isolated changed variable, commands/prerequisites, expected observations or competing predictions, actual result, causal interpretation and limits. Disposable directories and environments only; do not modify system Python or my learner repository.

## Implementation and teaching experience

Preserve working functionality and the buildless local setup unless a demonstrated improvement justifies a change. Do not switch frameworks merely to make the project appear larger. Keep the app usable without AI API keys, paid services, account login or ongoing network content downloads.

Improve navigation and meaningful investigation controls alongside content. Forward/back state exploration must show actual changes; labels must separate captured state, reconstruction and simulation. Source walks need inputs/state/control flow/output/failure context, not unexplained source dumps. Allow comparisons and reversible variations where they teach causality. Check typography, table/code readability, keyboard focus, accessible labels and usable desktop/narrow layouts. Decorative animation, XP, certificates and progress dashboards are out of scope.

Browser editors must not become arbitrary-code execution endpoints. Maintain fixed-fixture/local-wheel boundaries, input validation, loopback binding and safe file access. Preserve source licenses/provenance. Do not weaken safety boundaries merely to make a demo succeed.

The supplementary app and its fixtures are yours to modify. My actual Note Store, course assignments, public profiles and repositories are not. Do not publish, deploy, send outreach, expose private material, merge learner work or mark any learning objective mastered.

## Completion and handback

Complete implementation, verification and packaging, not just a proposal or an audit. Before handback:

- Close high-priority correctness and causal-explanation gaps across Parts A–H, or identify a specific unavoidable blocker with the best reproducible alternative.
- Verify important semantic/model invariants, source excerpt/hash integrity, target and failure behavior, artifact contents, actual configuration experiments and representative UI flows. Add tests for meaningful new behavior; do not inflate the test count with implementation-mirroring assertions.
- Check local launch and a clean extracted download. Record which checks you actually ran, which were inherited captures and which remain unverified. Use STATIC, ASSISTANT_RUN, GITHUB_ACTIONS, USER_EVIDENCE and UNVERIFIED where applicable.
- Update README, requirement coverage, limitations, provenance/licenses and an explicit change log. Distinguish corrected, deepened, already adequate and still limited topics. Do not silently erase earlier evidence.
- Deliver the complete runnable source/content/fixtures/scripts/evidence bundle and concise setup instructions. Retain an actionable resume checkpoint if a genuine limit interrupts work.
- Provide a candid final result with actual improvements, verification and remaining limits. Do not certify exhaustive knowledge or confuse software acceptance with learning mastery.

Private learner progress and diagnostics are maintained outside this public repository. Do not infer mastery or change course progress from assistant-authored work. This task improves the companion application.

---

# Original user specification — complete

The following is the historical original initial-module brief. The latest scope correction above takes precedence: generic hardware/memory foundations already in Memory Systems Lab are referenced with concise refreshers instead of rebuilt. The continuation instructions also govern the audit/deepening workflow, starting point and execution route.

# Project: Interactive Python Engineering — From Hardware to Python Packaging

## 1. Background

I am currently studying the Zero-to-FDE course inside a ChatGPT Project. I have approximately 1.5 years of professional AI/backend engineering experience and substantial experience with Python.

I also have familiarity with:

- C programming and pointers
- Linux and system programming
- Assembly and computer architecture fundamentals
- Virtual memory and operating system fundamentals
- Some CPython internals
- Backend engineering and databases

My current environment is Linux Mint with Python 3.12.3. My current backend focus is Python and FastAPI.

Do not assume that professional experience implies mastery of Python internals or its engineering toolchain. I want to fill the gaps in my understanding systematically.

I am currently studying W01-L01 of Zero-to-FDE: Python as backend code, not notebook code.

My immediate difficulty is that I understand how to use many Python tools but lack a sufficiently detailed mental model of how their underlying machinery works.

For example, I can follow instructions to configure `pyproject.toml`, create virtual environments, install packages and run tests, but I cannot yet independently reason about every part of that machinery.

## 2. Your objective

Build an exceptionally comprehensive, technically accurate, interactive learning resource that teaches me Python engineering from the underlying execution mechanisms upward.

The first major module must cover the Python execution environment, import system, packaging, build systems, installation and dependency management.

This must not be another generic Python tutorial, beginner programming course, cheat sheet, static documentation website or conventional LMS.

It must be an interactive technical investigation environment that allows me to understand how real software works internally.

I will use this resource alongside my existing ChatGPT Project, where I will independently solve hundreds of exercises, debug programs, write configurations from memory and complete engineering assignments.

Therefore, prioritize the quality and depth of explanations, explorability and correctness over gamification, quizzes, certificates or progress dashboards.

## 3. Teaching philosophy

Teach mechanisms before abstractions.

Whenever introducing a technology, explain:

- What problem it solves.
- Why that problem exists.
- What the technology actually is.
- Whether it is a specification, executable, Python module, library, file format, protocol or data structure.
- Which component invokes it.
- Which component implements its behavior.
- What inputs it receives.
- What state it maintains.
- What outputs and side effects it produces.
- How it interacts with adjacent software components.
- What happens when it fails.
- How an engineer can observe and verify its behavior.

Never explain something by merely introducing another unfamiliar abstraction.

When a concept depends on prerequisites, establish those prerequisites first or provide an expandable, sufficiently detailed explanation.

Avoid fictional analogies. Use actual code, memory layouts, process states, filesystem structures, system calls, protocol interfaces and implementation details.

Do not merely tell me that something happens. Show how and why it happens.

## 4. Technical depth

I want the beginning of the learning experience to establish particularly strong hardware, OS and CPython foundations.

Follow execution across these layers where causally relevant:

1. Physical hardware and CPU execution
2. Machine instructions and registers
3. Virtual memory, MMU and page tables
4. Linux kernel and process management
5. Executable loading and dynamic linking
6. Native C runtime
7. CPython implementation
8. Python bytecode and Python objects
9. Python standard library
10. Third-party Python libraries
11. Developer tooling and application code

Distinguish clearly between:

- Native machine instructions executed by the CPU
- CPython interpreter instructions
- Python bytecode
- Python source code
- Declarative configuration
- Filesystem artifacts
- In-memory runtime state

Hardware-level depth is particularly important during the initial CPython and process-execution sections.

However, do not artificially drag every higher-level concept down to transistor or CPU level when that layer adds no causal explanation. Reuse the foundational mental model where appropriate.

## 5. Required curriculum for the initial module

### Part A — How a Python program actually executes

Cover in substantial detail:

- What happens when a shell executes `python script.py`.
- Shell command resolution and PATH.
- Process creation and execve.
- ELF executable structure.
- Executable segments versus sections.
- Dynamic loader and shared libraries.
- Process virtual address space.
- Stack, heap, executable mappings and shared-library mappings.
- Demand paging and page faults.
- CPU execution of CPython's native instructions.
- CPython's entry point and initialization flow.
- Interpreter state and thread state.
- How Python source is tokenized, parsed and compiled.
- AST, code objects, bytecode and execution frames.
- The evaluation loop and bytecode dispatch.
- PyObject and object representation.
- Reference counting and garbage collection.
- Python memory allocation and the relationship with native allocation and virtual memory.
- How Python function calls relate to execution frames and native execution.
- How CPython executes built-in functions and native extensions.
- The relevant differences between Python, CPython and alternative Python implementations.

Trace selected examples through real CPython source code.

Include small C programs, disassembly, Python disassembly, memory inspection and GDB experiments where they provide useful evidence.

### Part B — Python modules and imports

Cover:

- Modules versus packages versus distributions.
- Module objects and module namespaces.
- Regular packages and namespace packages.
- `__init__.py`.
- Absolute and relative imports.
- How CPython initializes `sys.path`.
- `sys.modules`.
- `sys.meta_path`.
- Finders, loaders and module specifications.
- PathFinder and FileFinder.
- Import hooks and path hooks.
- How source files, bytecode files and native extension modules are loaded.
- Module execution and caching.
- Circular imports and partially initialized modules.
- How `python -m` differs from executing a script directly.
- `__name__`, `__package__`, `__spec__` and `__file__`.
- `__pycache__` and bytecode cache invalidation.
- The role of `site.py`.
- `.pth` files and their startup behavior.
- Import shadowing.
- Why imports sometimes work from one directory but fail from another.

Use actual CPython and importlib source code, not just diagrams or API summaries.

### Part C — Python virtual environments

Cover:

- What a virtual environment actually is.
- What `python -m venv .venv` creates.
- The directory structure of a virtual environment.
- `pyvenv.cfg`.
- Interpreter copies and symbolic links.
- `sys.prefix`, `sys.base_prefix` and executable paths.
- How interpreter startup identifies virtual environments.
- How activation scripts modify shell state.
- Why activation is not itself required to use a virtual environment.
- How site-packages isolation works.
- The relationship between pip and the selected interpreter.
- Shebangs and generated executable scripts.
- Why moving or renaming virtual environments can break them.
- What a virtual environment does and does not isolate.
- Comparison with containers and OS-level isolation.

Include a detailed investigation of a relocated virtual environment whose activation script still points to the original directory.

### Part D — Python packaging fundamentals

Explain every relevant entity independently before combining them:

- pip
- setuptools
- wheel
- build
- packaging
- PyPI
- Package indexes
- Source distributions
- Built distributions
- Build frontends
- Build backends
- Distribution metadata
- Package discovery
- Entry points

For each, distinguish its purpose, actual implementation, file formats and interfaces.

Pay particular attention to the multiple meanings of the word "wheel": the distribution format, wheel archives and the historical tooling/library.

Explain why these components exist separately and how Python packaging evolved, including the relevant historical role of distutils and setup.py.

### Part E — pyproject.toml in exhaustive practical depth

Explain TOML syntax, parsing and resulting Python data structures.

Cover every commonly relevant configuration section, including:

- `[build-system]`
- `requires`
- `build-backend`
- `backend-path`
- `[project]`
- `name`
- `version`
- `description`
- `readme`
- `requires-python`
- `dependencies`
- `optional-dependencies`
- `dynamic`
- Project scripts and entry points
- `[tool.setuptools]`
- Package directory mappings
- Package discovery
- `where`, `include` and `exclude`
- Namespace-package discovery
- Package data
- Tool configurations for pytest, mypy and Ruff

For every field explain:

- Who reads it.
- Which specification or tool defines it.
- Whether it is standardized or tool-specific.
- What the value means.
- When it is consumed.
- How it changes the resulting behavior.
- What happens when it is omitted.
- What happens when it is malformed or incorrectly configured.
- How to experimentally verify its behavior.

Provide interactive configurations that allow me to change a field and inspect the consequences.

Compare flat-layout and src-layout projects, including incorrect package-discovery configurations.

Do not imply that CPython automatically understands pyproject.toml.

### Part F — The complete build and installation process

Trace these commands end to end:

- `python -m pip install .`
- `python -m pip install -e .`
- `python -m build`
- `python -m pip install some-package`
- `python -m pip install ".[dev]"`

Explain:

- How pip starts.
- How it identifies the local project or requested distribution.
- How configuration is read.
- How build-system requirements are interpreted.
- Build isolation.
- Temporary build environments.
- Backend loading.
- PEP 517 build hooks.
- PEP 660 editable build hooks.
- Metadata preparation.
- Dependency resolution.
- Package discovery.
- Wheel construction.
- Wheel installation.
- Wheel compatibility tags.
- Python version, ABI and platform compatibility.
- Source distribution fallback.
- Native extension compilation.
- Generated executable scripts.
- Installation records.
- Uninstallation.

Inspect real wheel contents, including:

- Python package directories
- Native extensions where applicable
- `.dist-info`
- `METADATA`
- `WHEEL`
- `RECORD`
- Entry-point metadata

Show the actual filesystem changes before and after installation.

Explain how editable installation works, including the different strategies backends may use. Do not incorrectly assume every editable installation uses exactly the same mechanism.

### Part G — Dependency management and reproducibility

Cover:

- Distribution names versus import names.
- Direct and transitive dependencies.
- Dependency graphs.
- Version specifiers.
- Environment markers.
- Extras.
- Build dependencies versus runtime dependencies.
- Development dependencies and dependency groups.
- Dependency resolution and backtracking.
- Incompatible requirements.
- Cyclic dependency graphs.
- Constraints files.
- requirements.txt.
- pyproject.toml dependency declarations.
- Version pinning.
- Lockfiles and their limitations.
- Hash verification.
- Platform-dependent resolution.
- Python-version-dependent resolution.
- Package indexes and caches.
- Offline installation.
- Reproducible environments.
- Why pip freeze alone is not a complete reproducibility strategy.

Compare pip, uv and other relevant modern tooling based on actual mechanisms rather than popularity. Verify current standards and tool support.

### Part H — Integrate everything

Build a small original src-layout Python package as an investigation specimen, separate from my actual Zero-to-FDE assignment.

Include typed application code, tests, runtime dependencies, optional development dependencies and a command-line entry point.

Use it to demonstrate the entire lifecycle:

Source code → configuration → package discovery → dependency resolution → build → wheel → installation → interpreter startup → module import → application execution.

Allow me to break individual components and investigate the resulting failures.

Do not complete my actual Note Store assignment or future Zero-to-FDE assignments.

## 6. Interactive experience requirements

Build a polished, locally runnable interactive web-based technical resource.

It must contain genuinely functioning educational interactions rather than static diagrams pretending to be interactive.

Include:

### Execution explorer

An interface that allows me to step forward and backward through execution.

At each meaningful step, show relevant changes to:

- Process state
- Call stack
- Python frames
- Runtime objects
- File descriptors
- Filesystem contents
- Environment variables
- Import paths
- Build environments
- Distribution metadata

### Expandable abstraction layers

Allow me to start with a high-level operation and expand its implementation progressively.

For example:

`pip install -e .`

→ pip implementation

→ backend invocation

→ setuptools implementation

→ package discovery

→ editable wheel construction

→ installed import mechanism

→ CPython import machinery

→ relevant OS operations

Each layer should retain the context of the original operation.

### Interactive import simulator

Allow me to change:

- `sys.path` ordering
- Project layout
- Working directory
- Package names
- `__init__.py` presence
- Installed packages
- Editable-install references
- Import statements

Show search order, discovered candidates, loaded modules and resulting failures.

Clearly label simulated behavior and its limitations.

### Interactive pyproject.toml explorer

Allow me to edit configuration values and inspect:

- Parsed TOML data structures
- Backend selection
- Package-discovery results
- Distribution metadata
- Build requirements
- Runtime requirements
- Expected installation artifacts
- Expected failure conditions

Where practical, provide an accompanying real experiment that validates the simulated result.

### Dependency-resolution explorer

Visualize dependency graphs, candidate versions, conflicting constraints, backtracking and selected distributions.

Allow controlled changes to dependency requirements and show why a resolution succeeds or fails.

### Wheel explorer

Provide an interactive archive viewer containing real example wheel artifacts.

Allow inspection of metadata, file records, entry points and installed package files.

Compare the contents of regular and editable wheels.

### Memory and execution visualizations

For CPython foundations, include meaningful visualizations of:

- Native process address spaces
- Python object references
- Reference counts
- Execution frames
- Bytecode instructions
- Stack state
- Function calls
- Module namespaces

Distinguish schematic addresses and simulated state from actual measured memory addresses.

### Source-code explorer

Present relevant excerpts from real implementations with:

- Repository and file paths
- Exact version, tag or commit
- Function names
- Explanations of surrounding control flow
- Links between calling and called functions
- Navigation to the original source

Do not provide enormous unexplained source-code dumps.

### Failure laboratory

Include reproducible investigations for problems such as:

- Wrong package-discovery root
- Missing build backend
- Incompatible build requirements
- Incorrect Python version
- Conflicting dependencies
- Wrong interpreter
- Broken virtual environment
- Import shadowing
- Circular imports
- Stale editable installation
- Missing package data
- Incompatible wheel platform or ABI

The laboratory should explain the failure across relevant layers.

## 7. Research and evidence requirements

Use actual official documentation, standards and implementation source code.

Primary sources should include:

- CPython source code and official documentation
- pip source code and official documentation
- setuptools source code and official documentation
- Python Packaging Authority specifications
- Relevant Python Enhancement Proposals
- Linux manual pages and relevant kernel documentation
- ELF specifications and system-level references

Use CPython 3.12.3 as the primary implementation baseline because that is my current environment.

Explicitly identify behavior that changed in newer versions. Do not mix implementation details from different versions without explaining the distinction.

For pip, setuptools and related tools, record the exact inspected and tested versions.

Do not invent source locations, function names, execution traces, memory layouts, benchmark results or terminal output.

Actually run representative experiments wherever your execution environment supports them.

Label evidence as:

- Measured execution
- Source-code inspection
- Specification-defined behavior
- Simplified simulation
- Illustrative example
- Unverified local experiment

If GDB, strace or other system-level tools cannot run in your environment, provide reproducible commands for my Linux machine and clearly disclose the limitation.

## 8. Local experiments

Provide experiments using relevant tools such as:

- Python's standard library
- `dis`
- `inspect`
- `sys`
- `sysconfig`
- `importlib`
- `importlib.metadata`
- `tomllib`
- `strace`
- `gdb`
- `readelf`
- `objdump`
- `ldd`
- `/proc`
- `unzip`
- pip's inspection and diagnostic commands

For every experiment explain:

1. The precise question being investigated.
2. The prerequisites and environment.
3. The commands.
4. What observations to inspect.
5. Why those observations occur.
6. Which assumptions are being tested.
7. What the experiment does not establish.

Prefer small controlled experiments over large applications.

Use disposable directories and environments. Never modify system Python or introduce unnecessary privileged operations.

## 9. UI and usability

The design should resemble a high-quality engineering investigation tool rather than a school learning platform.

Prioritize:

- Excellent typography and readability
- Professional technical diagrams
- Syntax-highlighted source code
- Split-pane execution inspection
- Expandable explanations
- Step-by-step state transitions
- Linked concepts
- Searchable terminology
- Navigation between related implementation layers
- Light and dark themes
- Responsive desktop layouts
- Accessible controls

Avoid superficial animations, excessive cards, badges, streaks, XP systems and decorative dashboards.

Animations should communicate execution, causality, data movement or state transitions.

The resource must remain usable without AI API keys or paid external services.

## 10. Future integration with Zero-to-FDE

Keep the initial implementation focused on Python execution, imports, virtual environments, packaging and dependency management.

Design the content structure so that later supplementary modules can cover:

- Python type annotations and static analysis
- Exception propagation and chaining
- Dataclasses and object invariants
- Pydantic and runtime validation
- Testing internals
- Git internals
- Linux streams and networking
- HTTP and FastAPI
- Databases

Do not prematurely build all of these later modules.

Preserve the Zero-to-FDE curriculum as my primary learning sequence.

Do not copy private paid course material into the application. Write original supplementary teaching material grounded in verifiable technical sources.

Do not build assignment-management, grading, course-tracking or social features. Those responsibilities remain with my ChatGPT Project.

## 11. Execution and deliverables

Work through the research, content development, implementation and testing as comprehensively as the available environment permits.

Do not stop at a proposal, UI mockup, architecture plan or a handful of demonstration pages.

Deliver:

- The functioning interactive application.
- Complete application source code.
- Comprehensive technical learning content for the initial module.
- Reproducible local investigation scripts.
- Source references with versions and revisions.
- Actual execution evidence where available.
- A README with local setup instructions.
- Tests for important educational simulations and interactions.
- A coverage report identifying implemented, partially implemented and missing topics.
- A limitations report distinguishing real execution from simulated behavior.

Before considering the work complete, review the technical explanations for accuracy, check that prerequisites are properly introduced, test the interactions, and verify that the user interface does not contain placeholder content or nonfunctional controls.

Correctness and explanatory depth take priority over the number of implemented features.

Make the resource sufficiently comprehensive that I can repeatedly explore the underlying mechanisms while independently practising Python engineering in my existing Zero-to-FDE ChatGPT Project.