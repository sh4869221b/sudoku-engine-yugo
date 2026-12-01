#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
if [[ -z ${YUGOC:-} && -f build/toolchain/env.sh ]]; then source build/toolchain/env.sh; fi
compiler=${YUGOC:-yugoc}
solver=${Z3:-z3}
link=()
if [[ -n ${YUGO_LINKER:-} ]]; then link=(--linker "$YUGO_LINKER"); fi
"$compiler" --version | grep -F 'yugoc 0.1.0 '
"$solver" --version | grep -F 'Z3 version 4.15.4 '
"$compiler" check --frozen
"$compiler" build --frozen -O2 "${link[@]}"
"$compiler" verify --frozen --verify-solver "$solver"
python3 tests/test_cli.py build/debug/sudoku_engine_yugo
python3 tests/test_commands.py build/debug/sudoku_engine_yugo
