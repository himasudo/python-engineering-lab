#!/usr/bin/env bash
set -eu
lab_tmp=$(mktemp -d -t fde-relocation-XXXXXX)
trap 'rm -rf "$lab_tmp"' EXIT
python -m venv --without-pip "$lab_tmp/before"
mv "$lab_tmp/before" "$lab_tmp/after"
printf 'Literal activation setting after rename:\n'
rg 'VIRTUAL_ENV=' "$lab_tmp/after/bin/activate" || sed -n '/VIRTUAL_ENV=/p' "$lab_tmp/after/bin/activate"
printf 'Explicit relocated interpreter (can still work):\n'
"$lab_tmp/after/bin/python" -c 'import sys; print(sys.executable, sys.prefix, sys.base_prefix)'
printf 'Activation still prepends old path in a subshell:\n'
(
 set +u
 . "$lab_tmp/after/bin/activate"
 printf '%s\n' "$VIRTUAL_ENV"
 type -a python
 python -c 'import sys; print(sys.executable)'
)
