#!/usr/bin/env bash
# Regression checks, main results and sensitivity runs. Steps run one after another: parallel runs
# can trip the matching timeout (zac/placer/matching.py) and change results.
# Usage: evaluation_final/run_all.sh [regressions] [main] [sensitivity]   (default: all three)
set -uo pipefail
cd "$(dirname "$0")/.."
PY=.venv/bin/python
R=evaluation_final/results
L=evaluation_final/logs
mkdir -p "$R" "$L"
phases=("$@"); [ ${#phases[@]} -eq 0 ] && phases=(regressions main sensitivity)

status() { echo "$(date +%H:%M:%S) $*" | tee -a "$L/status.txt"; }
check() {  # check NAME CMD...: run, log, record PASS/FAIL
    local name=$1; shift
    "$@" > "$L/$name.txt" 2>&1; local rc=$?
    status "$([ $rc -eq 0 ] && echo PASS || echo FAIL) $name: $(grep -v '^\s*$' "$L/$name.txt" | tail -1)"
}
sweep() {  # sweep NAME beam_sweep-args...
    local name=$1; shift
    $PY scripts/beam_sweep.py "$@" --out "$R/$name.json" > "$L/$name.txt" 2>&1
    status "done $name (exit $?)"
}
zap() {  # zap NAME run_eval-args...
    local name=$1; shift
    $PY evaluation_zap/run_eval.py "$@" --out "final_$name" > "$L/$name.txt" 2>&1
    local rc=$?
    mv evaluation_zap/results/final_$name.json evaluation_zap/results/final_$name.md "$R/" 2>/dev/null
    status "done $name (exit $rc)"
}
HPCA=(--B 8 --k 5 --rydberg-barrier)
FTQC=(--bench-dir evaluation_ftqc/circuits --B 8 --k 5 --rydberg-barrier)

status "start ${phases[*]} at commit $(git rev-parse --short HEAD)$(git diff --quiet HEAD -- zac scripts evaluation_zap || echo ' (+uncommitted changes)')"
for phase in "${phases[@]}"; do case $phase in
regressions)
    # with every option off, results must not change
    check repro_182 bash reproduction_run/run_all.sh
    check placement_step_75 $PY scripts/check_placement_step.py
    check stage_cost_18 $PY scripts/check_stage_cost.py
    check holds_35 $PY scripts/check_holds.py
    sweep reg_hpca_B8k5_nobarrier --B 8 --k 5
    check beam_36 $PY evaluation_final/compare_sweeps.py evaluation/beam_sweep/2026-11-19_full_1aod_dynamic.json "$R/reg_hpca_B8k5_nobarrier.json"
    # zone moves and holds
    check zone_placement_82 $PY scripts/check_zone_placement.py
    check zone_moves_forced $PY scripts/check_zone_moves.py --rydberg-barrier
    check zone_moves_beam_hold_128 $PY scripts/check_zone_moves.py --rydberg-barrier --beam 8 5 --hold 1
    ;;
main)
    # ablation: beam search, + zone moves, + holds (ZH0/ZH: without/with crosstalk in the cost)
    sweep hpca_B8k5 "${HPCA[@]}"
    sweep hpca_B8k5_Z "${HPCA[@]}" --zone-move
    sweep hpca_B8k5_ZH0 "${HPCA[@]}" --zone-move --hold 1
    sweep hpca_B8k5_ZH "${HPCA[@]}" --zone-move --hold 1 --crosstalk
    sweep ftqc_B8k5 "${FTQC[@]}"
    sweep ftqc_B8k5_Z "${FTQC[@]}" --zone-move
    sweep ftqc_B8k5_ZH0 "${FTQC[@]}" --zone-move --hold 1
    sweep ftqc_B8k5_ZH "${FTQC[@]}" --zone-move --hold 1 --crosstalk
    # ZAP benchmark, and ZAC without the Rydberg barrier
    zap zap14_main --compilers ZAC B8k5 B8k5+Z B8k5+ZH0 B8k5+ZH ZAP
    zap zap14_zac_nobarrier --compilers ZAC --no-barrier
    $PY evaluation_zap/zone_reentry.py --beam --zone-move --hold --out "$R/zap14_zone_reentry.json" \
        2>&1 | grep -v '%|' > "$L/zap14_zone_reentry.txt"; status "done zap14_zone_reentry (exit $?)"
    ;;
sensitivity)
    # beam width, longer holds, static placement, 2 and 4 AODs
    sweep sens_hpca_B16k10_ZH0 --B 16 --k 10 --rydberg-barrier --zone-move --hold 1
    sweep sens_hpca_B8k5_ZH0_h2 "${HPCA[@]}" --zone-move --hold 2
    sweep sens_hpca_B8k5_ZH_h2 "${HPCA[@]}" --zone-move --hold 2 --crosstalk
    sweep sens_hpca_static_B8k5 "${HPCA[@]}" --static
    sweep sens_hpca_static_B8k5_ZH0 "${HPCA[@]}" --static --zone-move --hold 1
    for a in 2 4; do
        sweep sens_hpca_${a}aod_B8k5 "${HPCA[@]}" --spec full_architecture_${a}aod.json
        sweep sens_hpca_${a}aod_B8k5_ZH0 "${HPCA[@]}" --spec full_architecture_${a}aod.json --zone-move --hold 1
    done
    sweep sens_ftqc_B16k10_ZH0 --bench-dir evaluation_ftqc/circuits --B 16 --k 10 --rydberg-barrier --zone-move --hold 1
    sweep sens_ftqc_B8k5_ZH0_h2 "${FTQC[@]}" --zone-move --hold 2
    zap sens_zap14 --compilers ZAC B16k10+ZH0 B16k10+ZH B8k5+ZH0-h2 B8k5+ZH-h2 ZAP
    ;;
*) echo "unknown phase $phase"; exit 2;;
esac; done
status "finished"
