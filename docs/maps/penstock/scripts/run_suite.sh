#!/usr/bin/env bash
# Build and check one PENSTOCK version end to end: 3v3, 6v6 and the five invalid controls.
#   run_suite.sh OUT_DIR        (writes OUT_DIR/penstock_{3v3,6v6}.blend, OUT_DIR/runs/*.json, OUT_DIR/judgment.{md,json})
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
out="$(mkdir -p "$1" && cd "$1" && pwd)"
mkdir -p "$out/runs" "$out/controls" "$out/logs"
cd "$here"
blender -b --python build_penstock.py -- --out "$out/penstock_3v3.blend" > "$out/logs/build_3v3.log" 2>&1
blender -b --python build_penstock.py -- --out "$out/penstock_6v6.blend" --variant 6v6 > "$out/logs/build_6v6.log" 2>&1
blender -b "$out/penstock_3v3.blend" --python penstock_checks.py -- "$out/runs/3v3-none.json" > "$out/logs/check_3v3.log" 2>&1
blender -b "$out/penstock_6v6.blend" --python penstock_checks.py -- "$out/runs/6v6-none.json" > "$out/logs/check_6v6.log" 2>&1
for c in seal_B plant_B_on_crown ledge_15 ledge_11 well_skylight; do
  blender -b --python build_penstock.py -- --out "$out/controls/$c.blend" --control "$c" > "$out/logs/build_$c.log" 2>&1
  blender -b "$out/controls/$c.blend" --python penstock_checks.py -- "$out/runs/3v3-$c.json" > "$out/logs/check_$c.log" 2>&1
done
python3 judge.py "$out/runs" "$out/judgment.md" "$out/judgment.json"
