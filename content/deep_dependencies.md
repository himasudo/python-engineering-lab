# Dependency resolution and reproducibility: from declarations to installed bytes

This module uses an original offline catalog of tiny distributions. Each catalog entry is a real wheel with METADATA, WHEEL, importable code and a correctly generated RECORD. Names beginning with `fde-` are teaching fixtures, not claims about public packages. The catalog lives under `artifacts/dependency-lab/wheelhouse/`; its source generator is `experiments/dependencies_deep.py`. The recorded run used CPython 3.12.16, pip 26.2.2, packaging 26.4 and uv 0.13.13. That run is captured historical evidence. The resolver traces in “pip's resolver loop, measured” were recorded separately on Ubuntu's python3.12 (3.12.3) with Ubuntu's pip 24.0 and with pip 26.2.2. Exact tool versions matter because an interface specification, a library's matching behavior and an installer's candidate-selection policy are different things.

The browser's finite-catalog model can expose search decisions. Actual pip reports and installations establish behavior for the recorded tool and catalog. Neither should be substituted for the other. Use the examples in `content/dependency_examples.json` to change a bound, target environment or selected extra. Then compare the predicted result with the corresponding real experiment record.

### A requirement is a structured instruction to another component

Consider this requirement string:

```text
fde-feature[fast]>=1.0,<2; python_version < "3.13"
```

It contains a distribution name, a set of selected extras, a version predicate and an environment predicate. A requirement parser turns this syntax into a Requirement object; it does not install the distribution. A version parser and specifier matcher decide how a candidate version relates to the version predicate. A marker evaluator decides whether this requirement is active for a chosen environment. A resolver must then choose a candidate from available files and combine its dependencies with all other active requirements. An installer places the resulting artifact into an environment. Five different operations are hidden when all of this is described as “Python installs a package.”

| Input component | Representation | Consumer | Observable result |
| --- | --- | --- | --- |
| `fde-feature` | Distribution/project name string | Candidate finder and metadata layer | Candidate records for one normalized identity |
| `[fast]` | Set of extra names | Resolver/dependency metadata evaluation | Additional requirement edges become active |
| `>=1.0,<2` | Version specifier set | Candidate matching | Some available versions are rejected |
| `python_version < "3.13"` | Marker expression tree | Target-environment evaluation | Entire requirement can be inactive |
| Candidate wheel METADATA | Headers including Requires-Dist and Requires-Python | Resolver and installer | New dependency edges and interpreter restrictions |

A comma in a version specifier expresses intersection: the candidate must satisfy every clause. Requirements arriving from different parents also intersect for the same distribution identity. Their origin still matters for diagnostics. A useful representation is not just `codec: <3`; it is a list of constraints carrying the parent candidate that introduced each one. Otherwise the tool can report failure without explaining which decisions made it inevitable.

A direct URL requirement such as `project @ file:///path/project.whl` adds artifact-origin information. It is not interchangeable with a broad name/version lookup through an index. Requirements files can also contain pip-specific options and references to other files; those files are not merely lists of strings that every resolver accepts through the same API.

### Distribution identity, import identity and normalization

A project name identifies a distribution in packaging metadata and candidate lookup. An import name identifies a module in a running interpreter. A command name identifies a wrapper selected through shell lookup. These namespaces can differ: the existing specimen's distribution is `trace-probe-lab`, its Python package is `trace_probe`, and its command is `trace-probe`. No general algorithm can derive every import name from a distribution name. Some distributions provide multiple import packages; namespace-package portions can come from multiple distributions.

For packaging-name normalization, runs of hyphens, underscores and dots are treated in a normalized, case-insensitive form. Tools use normalized names to avoid treating `FDE_Feature` and `fde-feature` as different dependency identities. This is a lookup rule for distribution names, not a transformation performed on a Python import statement. Python module lookup follows its own name and path machinery.

Inspect an installed distribution independently from its import:

```python
import importlib.metadata as metadata
import importlib.util

print(metadata.version('trace-probe-lab'))
print(importlib.util.find_spec('trace_probe'))
print(metadata.distribution('trace-probe-lab').read_text('METADATA'))
```

The first query can succeed even when a broken wheel omitted the intended package code. The second can find a checkout shadowing the installed distribution. Comparing both results and the module origin tells you more than either result alone. A requirements file names distributions, so a failure involving `Requires-Dist: some-name` should not be “fixed” by guessing that an identically spelled import package must exist.

The synthetic catalog deliberately keeps import packages simple: each wheel provides a normalized underscore-named directory containing only a version constant. Dependency effects are expressed by metadata, rather than by importing a dependency from fixture application code. This isolates resolver behavior from Python import failures. Later, a behavioral test of a real application must assess both its metadata and actual imports.

### A dependency graph changes when a candidate changes

A project name alone does not determine all its dependencies. A particular version's metadata does. In the fixture catalog, different `fde-app` candidates declare different codec requirements:

| Candidate | Requires-Python | Requires-Dist |
| --- | --- | --- |
| fde-app 3.0.0 | `>=99` | `fde-codec>=4` |
| fde-app 2.0.0 | `>=3.10` | `fde-codec>=3,<4` |
| fde-app 1.5.0 | `>=3.10` | `fde-codec>=2,<3` |
| fde-db 2.0.0 | `>=3.10` | `fde-codec>=2,<3` |

Requesting `fde-app>=1` and `fde-db>=2` does not initially specify one fixed complete graph. The resolver must discover candidate metadata and make decisions. App 3.0.0 is incompatible with the actual interpreter. App 2.0.0 can run on that interpreter, but its codec range conflicts with db 2.0.0. App 1.5.0 supplies another graph whose codec range overlaps the database requirement. Available stable codec 2.5.1 satisfies both.

The actual pip `backtracking` record ends with app 1.5.0, db 2.0.0 and codec 2.5.1. It also shows processing candidates that are later rejected and the informational message about looking at multiple versions. That output is evidence of real candidate reconsideration. The browser can display an explanatory search trace, but it must not label its own deterministic decision order as pip's internal log.

A direct dependency is one declared by the current project or user request. A transitive dependency is introduced by a selected dependency candidate. The same project can be direct and transitive simultaneously. “Transitive” is relative to the starting request, not an intrinsic property of the package. Build-time and runtime graphs are separate contexts: the setuptools required to build a source project need not become a runtime requirement in the wheel it produces.

### Version ordering is a defined comparison, not lexical sorting

Lexical string comparison puts `10.0` before `2.0`, which is unsuitable for package versions. Converting the first component to an integer loses prereleases, epochs, local labels and post/dev releases. The `packaging.version.Version` implementation parses these components into comparable state according to supported version semantics.

The `real-pep440-and-requirement-grammar` experiment records this sorted sequence under packaging 26.4:

```text
1.0.dev1
1.0a1
1.0b1
1.0rc1
1.0
1.0+local.1
1.0.post1
2.0
1!0.1
```

The last entry has an epoch of one, so it sorts above an epoch-zero 2.0 despite its release part being 0.1. A development release precedes the associated release progression; alpha, beta and release-candidate stages are distinct. A local label distinguishes a local build in version ordering, while its treatment in matching depends on the kind of specifier. A post-release and a new feature release are not identical operations just because both sort after an earlier final release.

Inspect the parser's output instead of memorizing one sorting example:

```python
from packaging.version import Version

v = Version('1!2.5.0rc2.post1.dev3+lab.7')
print(v.epoch, v.release, v.pre, v.post, v.dev, v.local)
print(v.is_prerelease, v.is_postrelease, v.is_devrelease)
```

This is an illustrative local query; the displayed sorted sequence above has a captured run. Invalid input raises an error rather than silently receiving a convenient order. A metadata version can therefore fail validation before application code is imported.

Version ordering still does not answer which file to install. Candidate eligibility also depends on Requires-Python, artifact compatibility and policy. A pure-Python `py3-none-any` wheel can have a Requires-Python bound that excludes your interpreter. A highly ranked native wheel can have the wrong ABI or platform tag. Treat ordering, requirement matching, artifact compatibility and preference as successive questions.

### Specifier matching and installer policy are separate layers

The recorded matcher experiment compares compatible-release clauses. `~=2.5` accepts the tested 2.5, 2.5.1 and 2.9 while rejecting 3.0. `~=2.5.0` accepts 2.5 and 2.5.1 while rejecting 2.6. The number of specified release components affects the implied compatible range. Do not reduce both expressions to “same major version.”

| Specifier | Practical question | Inspect with |
| --- | --- | --- |
| `>=2,<3` | Is a candidate in the intersection? | SpecifierSet.contains |
| `~=2.5.0` | Does it meet the lower bound and compatible prefix? | SpecifierSet and actual candidate list |
| `==1.0.*` | Does its release prefix match? | Wildcard-aware matcher |
| `!=2.5.1` | Is this otherwise eligible version explicitly excluded? | Combined specifier set |
| `==1.0` | How are matching local labels handled? | Version/specifier implementation |
| `<2.5` | Does exclusive-bound handling admit this prerelease? | Exact library version plus installer policy |

An important measured detail in this workspace is that packaging 26.4's default `SpecifierSet('<2.5').contains('2.4.0rc1')` returned True. That did not make pip select the prerelease under its normal candidate policy. Real pip selected stable codec 2.3.0 for `fde-codec<2.5`; adding `--pre` selected 2.4.0rc1. Explicitly asking for `fde-codec==2.4.0rc1` also selected that candidate. These are captured cases, not assumptions from an older packaging implementation.

The exclusive bound `<2.5` rejected `2.5rc1` in the recorded matching query even when prereleases were explicitly enabled. This is another reason a generic numeric less-than comparison is insufficient. Read the version-specifier rules and the installed implementation for fine details, then test the actual frontend command whose behavior you need.

A teaching resolver should expose its prerelease policy explicitly. Calling a library matcher with default arguments and assuming it exactly reproduces an installer's policy creates misleading results. Likewise, choosing the highest matching version without considering the installed environment or upgrade strategy is a different policy from a normal incremental installation. The controlled suite uses `--ignore-installed` for resolution-only cases to keep previous installations out of that comparison.

### Markers evaluate requirements for a target environment

An environment marker controls whether a dependency edge is active. The fixture `fde-target` declares a Linux helper only for `sys_platform == "linux"`, a Windows helper only for `sys_platform == "win32"`, and different codec bounds for Python versions below or at least 3.13. The same top-level request can therefore produce different selected distributions.

For the measured Linux CPython 3.12.16 target, pip selected the Linux helper and codec 2.5.1. For uv's resolution-only Windows/Python 3.13 target, the output selected the Windows helper and codec 3.2.0. No Windows binary or Python 3.13 program was executed. The catalog's artifacts are pure Python, and the cross-target result establishes conditional dependency selection rather than runtime portability.

| Target field | What it describes | Common source of confusion |
| --- | --- | --- |
| python_version | Major/minor interpreter version | It is not the full patch-level version |
| python_full_version | Full interpreter version | It is distinct from a project's version |
| sys_platform | Runtime platform naming convention | Linux is `linux`; Windows is commonly `win32` |
| implementation_name | Python implementation identifier | CPython and PyPy can differ on the same OS |
| platform_machine | Machine architecture field | It is not a complete wheel tag |
| extra | Extra being evaluated in dependency metadata context | It is not a process-wide “dev mode” switch |

The standard marker grammar is a constrained expression language, not arbitrary Python eval. It has defined variables, operators and value rules. String containment operators have their own semantics; writing a comma-delimited string is not equivalent to inventing a Python list literal. The current specification and installed parser version should govern subtle comparisons. The app should parse markers through packaging rather than evaluate editor text as Python.

When constructing a target environment dictionary, include the fields actually used by the expression. A library may fill missing fields from the host's defaults, which can accidentally create a mixed target. Explicit Windows/platform markers paired with the host's architecture/implementation defaults are not automatically a coherent cross-compilation configuration. The browser should show which fields are controlled and which defaults remain.

### Extras and dependency groups have different metadata lifetimes

An extra names optional dependencies of a distributable project. Selecting `fde-feature[fast]` retains its base codec requirement and adds the accelerator requirement whose METADATA marker refers to `extra == "fast"`. It does not create a second isolated copy of the project. Selecting two extras does not permit installing two incompatible versions of the same distribution side by side in one normal environment.

The actual `extra-off` and `extra-on` reports differ by the accelerator. Both still include the base codec. Pip's inspected `ExtrasCandidate` implementation wraps a base candidate, gives the extra-qualified identity its own resolver node, and adds a requirement on that exact base. This prevents separate extras from silently choosing different base versions. Its `iter_dependencies` also checks which requested extras the distribution advertises. Unsupported extras can be warned about rather than interpreted as arbitrary dependency-group names.

A dependency group is local workflow input kept in pyproject.toml. It can collect development tools or other environment provisioning requirements without publishing them as the project's runtime extras. The suite writes a temporary project with a `dev` group requesting `fde-feature[fast]`. The real pip `--group` dry-run selected feature, codec and accelerator without installing the project `fde-local-workflow` itself. The assertion verifies that difference in the report.

```toml
[project]
name = "fde-local-workflow"
version = "1.0.0"
requires-python = ">=3.10"

[dependency-groups]
dev = ["fde-feature[fast]==1.0.0"]
```

This is not equivalent to `[project.optional-dependencies] dev = [...]`. One describes a published extra and the other local provisioning input. Tools can support group includes or lockfile group selection, but the exact command syntax and default groups belong to the tool/workflow. Inspect help for the installed version; a standard table does not guarantee that every old pip or backend understands the same command-line option.

A resolver that receives an extra-qualified requirement later in its search must revisit that project's active dependency edges. It cannot conclude that a cached candidate's dependency set is forever complete after an earlier base-only request. This is a useful failure case for the finite-catalog model: select the project first, then add a transitive request for its extra and verify that the new edge participates in conflict checking.

### Backtracking is revision of a candidate assignment

A minimal explanatory resolver state needs at least these components: selected candidates; active requirements with their origins; accumulated constraints per identity; requested extras; candidate exclusions learned from failed choices; and pending identities whose requirements have changed. Its search algorithm chooses an unresolved identity, tries an eligible candidate, adds that candidate's active dependencies and checks consistency. A failure revises an earlier choice and removes state that depended on that choice.

The following is a simplified explanatory trace over the real fixture data. It is not the exact event ordering of pip's internal resolver; the measured ordering for two pip versions follows in “pip's resolver loop, measured”:

| Step | Tentative selection | Newly relevant condition | Result |
| --- | --- | --- | --- |
| 1 | app 3.0.0 | Requires-Python >=99 | Reject for the controlled target |
| 2 | app 2.0.0 | codec >=3,<4 | Keep provisionally |
| 3 | db 2.0.0 | codec >=2,<3 | No codec can satisfy both parents |
| 4 | app 1.5.0, db 2.0.0 | Both need codec >=2,<3 | Compatible intersection |
| 5 | codec 2.5.1 | Candidate exists and meets target/policy | Consistent assignment |

The requirement `fde-app>=1` allows changing the app candidate, so backtracking can produce a solution. Replacing it with `fde-app==2.0.0` removes that option. With db constrained to at least 2, no available assignment satisfies the codec requirements. The captured conflict diagnostic identifies the parent versions and their incompatible ranges. It does not establish that codec is “broken”; it establishes that the selected declarations are incompatible for that candidate set.

Adding constraints can reduce the search space, but indiscriminately widening every bound changes the requested contract. A good diagnosis first identifies the conflicting edges and whether the user controls the root requirement, candidate metadata, target interpreter or available artifacts. A missing artifact and an empty semantic intersection can both lead to no candidate, yet require different remedies.

Search complexity can grow quickly because candidate selection changes downstream metadata. Real implementations add preferences, caches, lazy metadata retrieval and conflict information. A small finite model is valuable precisely because it exposes enough state to explain a branch without pretending to reproduce all production heuristics.

### Read the actual pip provider boundary

The inspected source version is pip 26.2.2. In `_internal/resolution/resolvelib/resolver.py`, `Resolver.resolve` collects root requirements through its factory, constructs a PipProvider, chooses a reporter and creates a resolvelib resolver. The provider supplies the operations that connect a general resolution algorithm to pip's candidates and installation requirements. The resulting candidate mapping is later converted into pip's RequirementSet and reinstall decisions.

In `_internal/resolution/resolvelib/provider.py`, `PipProvider.get_preference` computes an ordering for which requirement group to consider. In this inspected version the returned tuple includes conflict promotion, directness, pinnedness, upper-boundedness, user request order, whether the requirement is constrained, and a stable identity ordering. Therefore “pip always processes the command-line names left to right” is not a reliable implementation description.

`find_matches` chooses the relevant constraint, determines whether installed candidates should be preferred according to upgrade strategy, and delegates candidate construction to the factory. Its `is_satisfied_by` callback delegates to the requirement object. This separation matters: the algorithm asks whether a candidate satisfies a requirement; pip-specific code decides what candidate information exists and how metadata is interpreted.

In `_internal/resolution/resolvelib/candidates.py`, `ExtrasCandidate` provides an exact-base dependency so extra-qualified nodes agree on one base distribution. `RequiresPythonCandidate` is another internal representation involved in expressing interpreter compatibility. These are resolver objects, not extra installed Python packages or standalone wheel files.

The source snippets retained with the dependency artifacts include exact paths, line locations, file hashes and installed versions. Follow the caller into provider/factory code and compare the captured `--report` result. The report is a selected installation plan, not a transcript of every failed branch. Pip's `PIP_RESOLVER_DEBUG` can expose additional diagnostic details for a controlled local run, but this lab does not require that unstable debug interface for its assertions.

### pip's resolver loop, measured

`experiments/resolver_trace.py` runs each controlled example with `pip install --dry-run --ignore-installed --no-index --find-links <wheelhouse> --report` in a venv made by Ubuntu's python3.12 (3.12.3). It runs Ubuntu's pip 24.0 (resolvelib 1.0.1) and pip 26.2.2 (resolvelib 1.2.1, imported from its wheel file). A driver replaces pip's reporter with a subclass and wraps `PipProvider.get_preference`, `narrow_requirement_selection` and resolvelib's `_backjump`, `_save_state` and `_rollback_states`. Every wrapper calls the original and records arguments and results; none changes them. Each pip run was repeated with the same arguments and produced the same event sequence and the same preference tuples. Evidence: `evidence/resolver-trace.json` (Measured execution, ASSISTANT_RUN). The `marker313win` example targets Windows and Python 3.13; pip evaluates markers for the interpreter it runs in, so that example is recorded as skipped with that reason and only the teaching search evaluates it.

**State.** resolvelib keeps a stack of states. Each state holds a mapping of pinned candidates (in pin order), one criterion per identifier with its candidates, the requirements and parents that produced it and its known incompatibilities, and the backtrack causes of the last conflict. Each round pins exactly one identifier. pip adds two kinds of identifier that are not distributions: `<Python from Requires-Python>`, pinned to the running interpreter's version, and one identifier per requested extra. The `extra` example ends with both `fde-feature` and `fde-feature[fast]` at 1.0.0 in pip's mapping; the installation report lists only `fde-feature`.

**Which identifier is pinned next.** Both versions take the identifier with the smallest preference tuple. The tuples differ:

| | Ubuntu pip 24.0 | pip 26.2.2 |
| --- | --- | --- |
| Fields | not requires_python, not direct, not pinned, not backtrack_cause, inferred_depth, requested_order, not unfree, identifier | not conflict_promoted, not direct, not pinned, not upper_bounded, requested_order, not unfree, identifier |
| Before scoring | All unsatisfied identifiers are scored | `narrow_requirement_selection` keeps Requires-Python alone, then current backtrack causes, then names promoted after 5 unpinned conflict appearances |
| fde-db>=2 vs fde-codec>=3,<4 (backtrack example) | `(…, 1.0, 1, …)` vs `(…, 2.0, inf, …)`: db first by depth | db `(True, True, True, True, 1, …)` vs codec `(True, True, True, False, inf, …)`: codec first, because it has an upper bound |
| Requires-Python check for fde-app 3.0.0 | Rejected for `fde-codec>=4` | Rejected for `Python >=99`; in this trace pip 26 adds the candidate's Requires-Python before its other dependencies |

**A counterexample inside pip 24.0.** Its provider computes `candidate, ireqs = zip(*lookups)` and then `direct = candidate is not None`. `zip` returns a tuple, so `candidate` is `(None,)` for a plain version range and `direct` is True for every identifier that has information. In every recorded pip 24.0 tuple the second field is False, including `fde-codec`, which no requirement names by URL. The field exists in the tuple and orders nothing. pip 26.2.2 computes it with `isinstance(r, ExplicitRequirement)`. This is why reading the field list in a docstring is not enough to predict the order.

**Backtracking example (`fde-app>=1`, `fde-db>=2`).**

| Round | Ubuntu pip 24.0 | pip 26.2.2 |
| --- | --- | --- |
| 0 | Reject app 3.0.0; pin app 2.0.0 | Reject app 3.0.0; pin app 2.0.0 |
| 1 | Pin Python 3.12.3 | Pin Python 3.12.3 (narrowed to it alone) |
| 2 | Try db 2.0.0: its codec range does not meet app 2.0.0's. Conflict; backjump from 4 states to 2 | Pin codec 3.2.0 |
| 3 | Reject app 3.0.0; pin app 1.5.0 | Try db 2.0.0: conflict. Optimistic backjump from 5 states to 2; stack saved |
| 4 to 6 (pip 24.0) / 4 to 7 (pip 26.2.2) | Python, db 2.0.0, codec 2.5.1 | app 1.5.0, Python, codec 2.5.1 (now promoted), db 2.0.0 |

Both end with app 1.5.0, db 2.0.0 and codec 2.5.1, which is also the teaching search's answer. Different order, same assignment: the order is policy, the assignment is constrained by the metadata.

**Conflict example (`fde-app==2.0.0`, `fde-db>=2`).** pip 24.0 meets the conflict in round 2, its one backjump returns False and pip exits 1. pip 26.2.2 meets the same conflict in rounds 3, 6 and 10. Its first backjump runs in optimistic mode (ratio 0.1): it saves the stack, pops past states that do not mention the conflicting packages and fails. Because a saved stack exists, resolvelib does not give up; `_rollback_states` restores the saved stack and sets the ratio to 0.0. The second backjump, in safe mode, succeeds and resolution starts again from an empty mapping; the only app candidate is again 2.0.0, and the third backjump returns False. Both versions then raise `ResolutionImpossible` with the same two causes and print the same message. On this unsatisfiable input pip 26.2.2 used 11 rounds against pip 24.0's 3 and met the conflict three times; the rollback and the second, safe backjump account for the repeats. The fixture catalog has no case where a longer jump would help, so any benefit is not measured here.

**What this does not show.** `--dry-run` stops after resolution: download, build and install are not exercised. The wheelhouse is a local directory, so candidate discovery and metadata fetching are cheap and no lazy-wheel or index behaviour is involved. The wrappers observe pip's Python-level calls; they do not time anything. The source walks `resolver-loop-ubuntu-pip24` and `resolver-loop-pip26` tie each statement above to a retained source line and to the recorded value.

### Cycles are graph structure, not automatic inconsistency

The catalog has `fde-cycle-a==1.0.0` requiring B 1.0.0 and B 1.0.0 requiring A 1.0.0. There is a finite satisfying assignment containing both distributions. Real pip resolves the pair in the captured `consistent-cycle` case. No new version choice is required each time the graph returns to A; the existing selected A already meets B's requirement.

A naive recursive implementation can loop forever if it expands an already-satisfied identity without tracking state. Another incorrect implementation can reject every revisit and falsely label all cycles as conflicts. The relevant question is whether the accumulated requirements can agree on selected versions and active extras, not whether a graph traversal encounters a repeated node.

Change the fixture mentally so B requires A 2.0.0 while the root pins A 1.0.0. Now the contradiction comes from those version requirements. The cycle makes the path back to A visible, but the same empty intersection could arise in an acyclic graph with two parents. Trace the origin of both conditions when explaining failure.

A dependency-graph cycle also differs from a runtime import cycle. Distribution metadata can form a consistent cycle while application module initialization still fails on a partially defined name. Conversely, an application can have imports crossing package boundaries in ways not correctly declared in metadata. Resolver acceptance, successful installation and successful runtime behavior remain separate evidence dimensions.

Installation order in a cyclic graph has constraints of its own. An installer may have to break a cycle for ordering; metadata cycle acceptance does not mean arbitrary install-time side effects are safe. The synthetic fixtures contain no install scripts or imports requiring a particular peer to be initialized, so the test isolates dependency selection.

### Candidate availability includes sources and artifact compatibility

A requirement asks for acceptable distributions; a candidate finder needs sources of actual files. An index offers project/file discovery. A `--find-links` location can expose local wheels or a page of links. Direct artifact paths name a file explicitly. `--no-index` disables index lookup, but it does not itself manufacture missing files or mean that every other configured location is necessarily offline.

The suite combines `--no-index`, a fixed local wheelhouse and `--only-binary :all:`. Every candidate is an original pure-Python wheel. If `fde-package-not-in-wheelhouse==1.0` is requested, pip reports that no matching distribution exists in that controlled available set. This does not say such a project can never exist anywhere; it says the configured sources do not provide an eligible candidate.

For a real project, a source distribution can be a fallback when no acceptable wheel is available and the policy permits building. Obtaining source metadata may itself require executing a backend in a build context before runtime resolution completes. This is why resolver logs can interleave candidate work with build-environment provisioning. A runtime dependency graph does not enumerate every compiler, system header or build dependency needed to obtain metadata/artifacts from source.

Wheel tags describe interpreter/ABI/platform compatibility, while Requires-Python constrains supported interpreter versions. A file can satisfy one test and fail the other. Index metadata can also identify yanked files: availability policy may avoid them except under specific explicit requests. Yanking is not equivalent to removing all bytes, and exact installer policy belongs to the tool version. The no-index fixture catalog does not measure yanked-link handling, remote index priority or HTTP cache validation.

Record candidate origin alongside version and hash. Two sources can offer artifacts with the same project/version filename but different bytes. A lock that records only `name==version` cannot distinguish them. This is a concrete reason to inspect the artifact plan and configured sources instead of treating package names as globally unique file identities.

### Constraints narrow decisions without requesting installation

A requirement requests a distribution. A constraint restricts a distribution if it participates in the active graph. In the measured constraints file, `fde-codec<2.5` changes the selected codec from 2.5.1 to stable 2.3.0. The same file also names `fde-not-requested==8.0`, but no active requirement asks for it, so that distribution is not installed or even required to exist in the wheelhouse for this run.

```text
# constraints.txt used by the experiment
fde-codec<2.5
fde-not-requested==8.0
```

This distinguishes constraints from a requirements file whose entries are all installation requests. Combining them through one dictionary that treats every name as a root can produce an incorrect graph and spurious missing-package errors. The finite-catalog resolver should keep root requirements and constraints as separate inputs, while still applying constraints to transitive dependencies when they become active.

Requirements files additionally support installer-specific syntax such as included files, index options and hashes. A raw line can therefore be more than a PEP 508 requirement. A parser for an interactive requirement field should explicitly restrict its accepted grammar rather than accidentally accept a pip options file as a project dependency array. The pyproject dependencies field uses distribution requirement strings, not arbitrary pip command-line switches.

Build constraints, when supported by a frontend version, apply in the build context and differ from target runtime constraints. They can restrict backend/tool versions during isolated provisioning without declaring those tools as application dependencies. Verify the installed tool's help and actual build logs; support and exact interaction with build isolation are version sensitive.

Constraints are useful experiment controls. They make an indirect condition explicit while allowing the same root request to remain unchanged. They are not evidence that the resulting version set was tested with your application. Once a different version is selected, run behavioral tests appropriate to the changed dependency contract.

### Reproducibility has several distinct objects to preserve

A source declaration such as `dependencies = ["codec>=2,<3"]` preserves acceptable intent for users of a project. A resolved environment snapshot records a selected version set. A lock can additionally encode artifacts, hashes, target conditions and source origins. An installed environment contains actual files, wrappers, bytecode caches and possibly unrelated distributions. These are related representations, but none fully reconstructs all the others.

`pip freeze` records installed distribution requirements in a form useful for a later pip input. It does not recover why a distribution was installed, which extra originally activated it, all resolver alternatives, the full original top-level specification, OS development packages or every source build condition. In the fixture target, freeze can list app, db and codec. The original intent requested app>=1 and db>=2; the codec pin came from resolution. That distinction is visible when comparing the retained `requirements.in`, report and freeze output.

| Reproducibility layer | Example to preserve | What remains outside it |
| --- | --- | --- |
| Project intent | pyproject dependencies / requirements.in | Exact selected candidate versions |
| Resolution | Locked versions and active conditions | Artifact byte identity if no hashes |
| Artifact plan | Origin, filename, hash, compatible tags | Source build toolchain unless represented |
| Python runtime | Implementation/version/build details | Kernel and external libraries |
| OS/build context | Compiler, headers, native libraries, architecture | External service data or application state |
| Behavioral validation | Tests run against the reconstructed environment | Untested inputs and deployment conditions |

An exact version pin reduces candidate drift. It does not identify which of several platform wheels was installed. A source build can change with compiler options or backend dependencies even when the project's version is fixed. Building a wheelhouse once can avoid local recompilation during later installs, but only for compatible targets with all needed artifacts present.

Reproducibility goals should be stated precisely. “The same dependency versions for Linux CPython 3.12” is weaker than “the same hashed wheel files in a clean environment,” which is still weaker than “identical complete deployment behavior.” Choose evidence matching the goal and state the residual assumptions. Do not treat a successful `pip check` as proof of all layers: it checks installed dependency metadata relationships, not every import, resource file or external integration.

### Hash verification constrains accepted bytes

The fixture generator writes a deterministic wheel and records its SHA-256. The hash-pinned requirements file enumerates the complete selected app/db/codec closure with exact versions and hashes. Pip installs it into a clean temporary target using `--require-hashes` and the fixed wheelhouse, after which `pip check` and explicit distribution-version queries succeed.

The tampering case copies the codec wheel and appends an extra ZIP member. The result is still a parseable wheel archive with the same filename and metadata version, but its bytes differ. A dry-run request with the original trusted hash rejects it. The captured diagnostic prints both expected and actual SHA-256 values. This establishes artifact-integrity enforcement for that supplied hash plan; it does not establish that the original publisher was trustworthy.

```bash
python experiments/dependencies_deep.py
```

Inspect `artifacts/dependency-lab/requirements-hashed.txt`, the corresponding wheel hash in catalog.json and the `tampered-artifact-rejected` record. The retained tamper record uses a temporary path that no longer exists; rerunning the script creates a new controlled tampered copy. The normal wheelhouse remains untouched.

Hash-checking mode needs a complete and appropriately pinned requirement set for the intended operation. Otherwise a transitive dependency could be selected without the artifact identity you meant to control. Multiple allowed artifact hashes can represent permitted wheels for different target systems, but their inclusion still needs a policy. An sdist hash constrains the source archive; it does not by itself constrain the output wheel produced by an unspecified toolchain.

RECORD hashes inside a wheel serve a related but different purpose. They describe archive/installed members under a manifest supplied with the artifact. A whole-wheel hash from a separately preserved plan constrains the archive bytes themselves. Appending an additional file can change the archive hash even when existing member contents remain unchanged. Keep those two verification boundaries distinct.

### Lockfiles are formats with target and tool semantics

The recorded pip version supports `pip lock` and labels it experimental. The suite actually invokes it against the local catalog and retains `pylock.pip.toml`. Installed help states that the generated plan is guaranteed for the current Python version and platform. That is an observed interface limitation of this version, not a universal restriction on every pylock file a different tool may create.

The standardized pylock format can represent resolved packages and artifact information with environment conditions and groups. A format's expressive capacity differs from the subset a particular producer emits or consumer accepts. Merely renaming requirements.txt to pylock.toml does not produce a valid lock, and a successful TOML parse does not establish correct lock semantics.

The uv suite uses `uv pip compile` to emit both a hash-bearing requirements file and `pylock.uv.toml`. It also creates an original non-package project with a restricted supported Python range and runs the actual `uv lock` project workflow, retaining its `uv.lock`. It then uses `uv pip sync --require-hashes` in a separate clean environment and runs `uv pip check`. These are measured commands in the retained log. The selected versions agree with pip for this controlled graph. The emitted files can have different organization and origin representations while still describing compatible selections.

The files retain local paths or URLs from the experiment. Those source locations are historical or checkout-specific; copying the lock to another machine without adjusting a deliberately local artifact source can make it unusable. A portable fixture recipe regenerates the wheelhouse and plan together. This is not a reason to discard origin information; it is a reason to distinguish a local teaching lock from a deployment lock whose sources are intentionally stable.

### Installing from the committed locks in a new checkout, measured

Records `lock-*` in `evidence/gap-probes.json` (Measured execution, ASSISTANT_RUN; uv 0.11.32 from record `uv-version`, not the uv 0.13.13 that wrote the files) test the previous paragraph instead of asserting it. Each install targets a fresh venv with `--offline --no-index`.

| Record | Input | Exit | Result |
| --- | --- | --- | --- |
| `lock-pylock-as-recorded` | `pylock.pip.toml` as committed | 1 | uv cannot read `/workspace/scratch/.../wheelhouse/fde_app-1.5.0-py3-none-any.whl`: `No such file or directory`. Nothing installed. |
| `lock-pylock-relocated` | the same file with that directory rewritten to this checkout's wheelhouse | 0 | `fde-app==1.5.0`, `fde-codec==2.5.1`, `fde-db==2.0.0` installed, the versions the lock pins |
| `lock-pylock-wrong-hash` | relocated, with `fde-app`'s sha256 replaced by zeros | 1 | `Hash mismatch for fde-app==1.5.0`, showing the expected zeros and the computed `508c4f5e…`. Nothing installed. |
| `lock-uv-sync-frozen` | the committed `uv-project` with `uv sync --frozen` | 1 | the same missing-file error: `uv.lock` also names the wheelhouse by absolute path |

The lock is checked by content as well as by location: once the path is fixed, uv still compares every file with its recorded hash and refuses the whole install on one mismatch. uv reads `pylock.toml` only behind `--preview-features pylock` in this version and only from a file whose name starts with `pylock.` and ends with `.toml`; the committed name `pylock.pip.toml` qualifies.

A universal lock workflow can consider multiple marker environments and preserve conditional branches. That does not guarantee every possible wheel for every platform exists or that arbitrary native binaries work there. The official uv documentation distinguishes marker-based universality from wheel-tag support. For this module, cross-target conditional compilation is measured with pure-Python fixtures; a full multi-platform binary test matrix is not claimed.

### Offline operation and caches answer different questions

An offline installation succeeds when every required operation can be completed from local resources under the chosen flags. For the fixture installs, those resources are the complete wheelhouse and selected interpreter. `--no-index` prevents querying package indexes; a local `--find-links` directory supplies artifacts. Restricting candidates to wheels avoids an unplanned source build requiring missing backend dependencies.

The suite directs pip to an isolated temporary cache and then inspects `pip cache info` and `pip cache list`. After local-wheel operations, the captured result has zero HTTP cache files and zero locally built wheels. That is expected for this controlled path: local existing wheel use does not imply a download cache or a built-wheel cache was populated. The wheelhouse itself remains the reproducibility resource.

A cache can speed repeated operations, but it is not automatically a complete artifact repository. HTTP cache entries may be conditional or expire; a built-wheel cache may cover only the source/target combinations actually built. Removing one required wheel from the fixture wheelhouse demonstrates a missing candidate independent of network reachability. A cold/warm benchmark would need separate controlled cache states and repetitions, which this suite does not claim.

For source-only offline builds, provision build requirements as well as runtime requirements. The project sdist may depend on a backend distribution, compiler and OS headers that are absent from a runtime wheelhouse. A runtime lock alone can therefore be insufficient to rebuild a project. If your intended operation is only installing previously built wheels, state that restriction explicitly and verify artifact completeness for the target tags.

A practical offline acceptance test uses a new environment, a known complete local source of artifacts, explicit no-network/index policy and a command that actually performs the required installation. Merely seeing “Requirement already satisfied” in a populated environment cannot prove that a clean offline reconstruction works. The fixture suite includes genuine fresh-target installation and sync steps to avoid that ambiguity.

### Compare pip and uv through the operations actually measured

Pip's install-oriented workflow resolves requirements and installs selected distributions; its build and lock interfaces have their own contracts. The inspected Python source connects pip's provider/factory objects to resolvelib's algorithm. Uv provides a pip-oriented command family and separate project workflows; its implementation and policy are not established by importing pip or inspecting pip's resolver code.

| Controlled operation | pip 26.2.2 observation | uv 0.13.13 observation |
| --- | --- | --- |
| Finite offline graph | Dry-run/report chooses app1.5/db2/codec2.5.1 | Compile selects the same versions |
| Conflicting pinned roots | Actual resolution failure captured | Not independently compared in this suite |
| Hash plan | Real clean install accepts allowed wheels; tampered wheel rejected | Hash-generating compile followed by hash-checked sync succeeds |
| Lock output | Actual experimental pip lock produces pylock | Actual compile produces requirements and pylock |
| Conditional target | Host Linux/Python3.12 markers measured | Windows/Python3.13 marker resolution measured without execution |
| Cache measurement | Isolated local-wheel use leaves HTTP/build caches empty | No comparative cache-performance claim |

These observations support a compatibility discussion for the tested inputs. They do not establish a universal ranking in speed, reliability or package support. Elapsed durations in the evidence are diagnostic records; the experiments were not designed as a controlled performance comparison. Network, filesystem, cache state and metadata acquisition would need to be controlled separately before interpreting timings.

The official uv resolver documentation describes a different resolution implementation and marker-oriented workflows. Its current documented defaults should be checked alongside `uv --version` and command help. The suite preserves the exact command interfaces that worked here. Avoid transferring a current uv option to an older install or assuming every pip-compatible option has identical policy.

For your Python/FastAPI work, the useful engineering capability is explaining a selected environment, reconstructing it and diagnosing why a change altered it. Choosing one CLI cannot replace that understanding. Begin with a small graph you can verify, then add extras, markers, source builds and native constraints one at a time. Keep the source declarations, resolved plan, artifacts and behavioral evidence connected.

### A repeatable investigation protocol

Use this module's fixture catalog as a controlled specimen before applying conclusions to a large application. Start with the backtracking preset and write down the expected intersection of codec requirements. Change app>=1 to app==2.0.0, identify which earlier choice is no longer available, and compare the actual diagnostic. Restore the root and apply codec<2.5 as a constraint; predict the stable candidate. Add the fast extra to feature and identify the additional edge while preserving the base graph.

Then change the target from Linux3.12 to Windows3.13 in the explanatory model. Verify that the marker evaluator receives a coherent target and that Requires-Python is checked separately. Compare with the retained uv cross-target compile result. Explain why that result does not constitute a foreign-platform runtime test.

For each real command, preserve argv, working directory, interpreter/tool versions, stdout, stderr and exit status. Keep expected failures in the evidence rather than deleting them. A valid negative experiment demonstrates that a particular guard rejects a controlled input. It should not be reported as an unexpected application test failure, nor silently counted as a successful installation.

Finally compare requirements.in, the selected report, the hash plan and installed metadata. Explain what each file owns and what cannot be inferred from it. This explanation is an independent learning task for the ChatGPT Project; the companion does not award mastery or implement the learner's Note Store. The synthetic packages and their generator are assistant-authored investigation material.

### Primary sources and verification boundaries

The current PyPA Version specifiers and Dependency specifiers specifications define interoperable data semantics. The dependency-groups and pylock specifications define their respective file structures and metadata boundaries. These are living specifications; source snapshots and exact installed tool behavior remain separately identified.

The installed implementation locations inspected for this module are pip 26.2.2's `resolver.py`, `provider.py`, `candidates.py` and `package_finder.py` under `_internal/resolution/resolvelib/` or `_internal/index/`, plus packaging 26.4's version/specifier/requirement/marker implementations. The dependency catalog metadata includes retained source-location/hash records. Upstream tag URLs are navigational; the included bytes and recorded installed version identify what was inspected.

Official reference URLs:

- https://packaging.python.org/en/latest/specifications/version-specifiers/
- https://packaging.python.org/en/latest/specifications/dependency-specifiers/
- https://packaging.python.org/en/latest/specifications/dependency-groups/
- https://packaging.python.org/en/latest/specifications/pylock-toml/
- https://pip.pypa.io/en/stable/topics/dependency-resolution/
- https://pip.pypa.io/en/stable/topics/repeatable-installs/
- https://pip.pypa.io/en/stable/topics/secure-installs/
- https://docs.astral.sh/uv/concepts/resolution/
- https://docs.astral.sh/uv/reference/resolver-internals/

The measured suite currently records 32 commands and 14 assertions. Four commands intentionally return nonzero for conflicting roots, unsupported Python, an absent offline candidate and a tampered artifact. Remaining limitations include public-index/yanked behavior, native-wheel compatibility across real platforms, arbitrary dynamic source metadata and a controlled pip-versus-uv performance comparison. None of those is replaced by invented output.
