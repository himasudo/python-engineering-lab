# trace-probe-lab

Original specimen for the Python Engineering Lab. The distribution name differs
from the import name intentionally. `trace-probe 3.12 '>=3.10,<4'` evaluates a
version constraint with the declared runtime dependency `packaging`. Tests use
the standard library; the dev extra also declares pytest and mypy for exploration.

Build from its parent with `python experiments/lifecycle.py`. This records actual
wheel, editable-wheel, installation and clean environment results in evidence/.
