#!/usr/bin/env bash
# Reproduce the authors' saved results in result/zac/ and compare. They need Qiskit 1.0.2
# (requirements.txt, installed in reproduction_run/.venv) and specs without the 1Q gate time.
set -euo pipefail
cd "$(dirname "$0")/.."
rm -rf reproduction_run/result reproduction_run/logs
mkdir -p reproduction_run/logs
for cfg in reproduction_run/exp_setting/*.json; do
    name=$(basename "$cfg" .json)
    reproduction_run/.venv/bin/python run.py "$cfg" > "reproduction_run/logs/$name.log" 2>&1 &
done
wait
reproduction_run/.venv/bin/python reproduction_run/compare.py
