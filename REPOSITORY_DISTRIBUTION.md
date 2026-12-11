# Source repository distribution

This is the source-repository edition of the verified Python Engineering Lab deep revision dated 11 December 2026. Its current manifest describes files actually included here. The existing content/evidence reports retain the historical provenance of the full downloadable edition.

## Included

Application/content/tests, selected exact implementation sources and licenses, all captured experiment evidence, original teaching fixtures, core local pip/setuptools/packaging wheels, synthetic dependency wheels and retained original/native specimen artifacts. The reader and fixed build workbench remain usable with the included core fixtures. The updated Claude handoff contains the explicit Memory Systems Lab reuse boundary.

Private learner progress checkpoints and account-credit details are excluded from this public repository. The public technical handoff preserves the implementation scope and Memory Systems Lab reuse boundary.

## Reproducible downloads excluded from Git

The official CPython3.12.3 source archive and optional native research-tool wheelhouse are omitted to avoid storing large third-party downloads in history. `research/omitted-downloads.json` lists their exact original filenames, sizes and SHA256 values. Selected source files and source/license provenance remain included. A capture referring to a historical temporary path does not imply that path exists in this checkout.

`python research/build_cpython.py` downloads the official source archive if it is absent, verifies its expected digest and builds in the private `.research/` directory. This requires network access and a suitable C toolchain. It does not replace system Python.

To provision optional tools in the dedicated app environment, use the pinned `requirements-experiments.txt` with pip. To recreate an offline research wheelhouse on the matching Linuxx86-64/Python3.12 target:

```bash
python -m pip download --dest artifacts/research-tools -r requirements-experiments.txt
```

Compare downloaded filenames/hashes with `research/omitted-downloads.json` before describing them as the same recorded bytes. A different platform may legitimately need different artifacts; record that separately. Core app setup and offline core-wheel commands remain in README.md. Optional-tool reproduction needs downloads until its wheelhouse is restored.

The omission affects distribution convenience, not what was actually captured in the evidence. Do not relabel inherited captures as new executions.
