#!/usr/bin/env bash
set -euo pipefail

if [[ $# -ne 3 ]]; then
    echo "Usage: bash $0 MODEL NATIVE_DE_FILE NEW_OUTPUT_DIR" >&2
    exit 2
fi
model=$1
native=$(realpath "$2")
output=$3
comparison_dir=$(cd "$(dirname "$0")" && pwd)
mkdir -p "$output"

export SATKIT_OFFLINE=1 OPENBLAS_NUM_THREADS=1
uv run "$comparison_dir/native-de-to-spk.py" \
    "$native" "$output/native-de$model.bsp" "$output/de${model}_coefficients.csv"

script="$comparison_dir/compare-jpl-ephemerides.py"
for mode in calendar tdb-midnight; do
    SATKIT_JPLEPHEM_FILE="$native" uv run "$script" satkit "$model" "$mode" "$output"
    uv run "$script" skyfield "$model" "$mode" "$output" \
        --spk "$output/native-de$model.bsp" --matched-coefficients
    uv run "$script" compare "$model" "$mode" "$output"
done
