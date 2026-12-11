# Third-party implementation evidence

All application code, supplementary explanations, the specimen and tests were written for this deliverable. The following implementation files are retained for inspection and attribution under their upstream terms:

| Component | Revision | Retained material | License location |
| --- | --- | --- | --- |
| CPython | v3.12.3 | Selected literal source files, excerpts and SHA-256 | sources/cpython-3.12.3/LICENSE |
| pip | installed 26.2.2 | Build-environment/build/install implementation files | sources/pip-26.2.2/licenses/ |
| setuptools | installed 84.2.1 | Build hooks, discovery and editable-wheel implementation | sources/setuptools-84.2.1/licenses/ |

Full provenance is in content/sources.json. Installed-tool upstream tag URLs are navigational and not independently matched byte for byte; local retained files and hashes are authoritative for what was inspected. Most official-documentation links are living references; not every link was independently opened.

The artifact fixtures retain upstream distribution license files when present. Reconstructed fixtures are labeled in README and LIMITATIONS. Upstream build/pyproject_hooks wheels retain their included license notices. No rights to redistribute private paid course content are inferred or granted; none is included in this application.

## Revision2 additions

Additional exact CPython v3.12.3 files and the official full source archive are retained for source-correlated experiments. Their PSF/upstream notices remain in the included archive and selected-source LICENSE. Additional pip26.2.2/setuptools84.2.1 and packaging26.4 source snapshots are attributed in the walkthrough/index records and artifacts/dependency-lab/source, with their retained license notices.

Research-tool wheels downloaded through pip retain their own distribution license metadata. This includes build1.6.1, pyproject_hooks1.3.3, pytest9.2.0, mypy2.4.1, Ruff0.17.7 and supporting requirements. No license is inferred from a filename or from a hash. The downloaded pip26.2.2 wheel is distinct from the initial reconstructed setuptools/packaging fixtures.

Original synthetic dependency wheels, the dev sentinel and native trace_probe extension are generated from included assistant-authored source. They are teaching specimens, not public package provenance claims. Their bytes and expected failures are explicitly labeled in the evidence.
