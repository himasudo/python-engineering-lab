# Third-party implementation evidence

All application code, supplementary explanations, the specimen and tests were written for this deliverable. The following implementation files are retained for inspection and attribution under their upstream terms:

| Component | Revision | Retained material | License location |
| --- | --- | --- | --- |
| CPython | v3.12.3 | Selected literal source files, excerpts and SHA-256 | sources/cpython-3.12.3/LICENSE |
| pip | installed 26.2.2 | Build-environment/build/install implementation files | sources/pip-26.2.2/licenses/ |
| pip (Debian/Ubuntu) | python3-pip 24.0+dfsg-1ubuntu1.3 | `utils/misc.py`, `utils/virtualenv.py`, `commands/install.py`, `commands/uninstall.py`, `req/req_uninstall.py`, `exceptions.py`, `build_env.py`, `utils/subprocess.py`, `cli/base_command.py`, `cli/status_codes.py`, `resolution/resolvelib/provider.py`, `reporter.py` and `factory.py`, the vendored pyproject_hooks 1.0.0 `_impl.py` and `_in_process/`, and the vendored resolvelib 1.0.1 `__init__.py`, `resolvers.py` and `reporters.py`, copied from the installed package (PEP 668, uninstall, build-environment, hook-exchange and resolver walkthroughs); hashes in `SOURCE.json` | sources/pip-24.0-debian/licenses/copyright |
| setuptools | installed 84.2.1 | Build hooks, discovery and editable-wheel implementation | sources/setuptools-84.2.1/licenses/ |

Full provenance is in content/sources.json. Installed-tool upstream tag URLs are navigational and not independently matched byte for byte; local retained files and hashes are authoritative for what was inspected. Most official-documentation links are living references; not every link was independently opened.

The artifact fixtures retain upstream distribution license files when present. Reconstructed fixtures are labeled in README and LIMITATIONS. Upstream build/pyproject_hooks wheels retain their included license notices. No rights to redistribute private paid course content are inferred or granted; none is included in this application.

## Revision2 additions

Additional exact CPython v3.12.3 files are retained for source-correlated experiments, with the PSF license in `sources/cpython-3.12.3/LICENSE`. The official full source archive is not in this repository (REPOSITORY_DISTRIBUTION.md, `research/omitted-downloads.json`). Additional pip26.2.2/setuptools84.2.1 and packaging26.4 source snapshots are attributed in the walkthrough/index records and artifacts/dependency-lab/source, with their retained license notices.

Research-tool wheels downloaded through pip retain their own distribution license metadata. This includes build1.6.1, pyproject_hooks1.3.3, pytest9.2.0, mypy2.4.1, Ruff0.17.7 and supporting requirements. No license is inferred from a filename or from a hash. The downloaded pip26.2.2 wheel is distinct from the initial reconstructed setuptools/packaging fixtures.

Original synthetic dependency wheels, the dev sentinel and native trace_probe extension are generated from included assistant-authored source. They are teaching specimens, not public package provenance claims. Their bytes and expected failures are explicitly labeled in the evidence.

## Native trace additions (11 December 2026)

`evidence/native-trace.json` and `evidence/native-trace/*.txt` contain output of tools run against Ubuntu 24.04 packages: `python3.12-minimal` and `python3.12-dbg` 3.12.3-1ubuntu0.18 (PSF license; Ubuntu's patched build of v3.12.3), strace 6.8, GDB 15.1 and GNU binutils 2.42. No package binaries are redistributed; the records contain command output only, including symbol and library names the tools printed. The Ubuntu package carries distribution patches on top of v3.12.3, so line-level source claims refer to the retained upstream files in `sources/cpython-3.12.3`; the structure layouts used in A21 were read from the Ubuntu debug build's DWARF information rather than assumed from the upstream header.

The Memory Systems Lab (github.com/himasudo/memory-system-interactive, commit d336063c826703d6550d64098499ff29f9e65ee1) is referenced by route and title only; none of its text, code or data is copied into this repository.

## GIL sources and Ubuntu patch audit (11 December 2026, second pass)

Added upstream CPython v3.12.3 files (PSF license, `sources/cpython-3.12.3/LICENSE`): `Python/ceval_gil.c`, `Python/condvar.h`, `Python/thread_pthread.h`, `Python/ceval_macros.h`, `Include/internal/pycore_gil.h`. They were taken from the original tarball inside Ubuntu's `python3.12_3.12.3.orig.tar.xz`, whose SHA-256 equals that of python.org's `Python-3.12.3.tar.xz`.

`sources/ubuntu-python3.12-3.12.3-1ubuntu0.18/` holds seven Debian/Ubuntu patches from that source package, the six files they produce (`patched/`), the package's `debian/copyright` (`copyright`), `patch-impact.json`, and `installed/EXTERNALLY-MANAGED` (the PEP 668 marker file as installed by `libpython3.12-stdlib`). The patches and patched files are distributed under the Python license as stated in that copyright file. No Ubuntu binaries are redistributed.

## Independent-review additions (11 December 2026)

`sources/remediation-provenance.json` records eleven added files, their license paths, origins and SHA-256 hashes. Eight CPython files were retrieved at official tag `v3.12.3` and matched against the GitHub-returned Git blob IDs: dispatch targets/cases, import/native loading, C callable implementation, ZIP imports and `PyTypeObject`. Three setuptools configuration-consumer files were extracted from the retained 84.2.1 wheel. Their license locations are unchanged. These checks authenticate retrieved bytes against the stated source identifiers; they do not establish every source explanation as correct or every source link as reachable.
