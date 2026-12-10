"""Check stage_cost against the router and the simulator on circuits compiled with ZAC.

Per circuit, the batches, leg times, 1Q layer times and transfer cost must be exact. With 1 AOD, so
must every Rydberg-to-Rydberg time and the circuit duration; with more AODs those are only reported.

Usage:
    .venv/bin/python scripts/check_stage_cost.py [--quick] [--spec full_architecture_2aod.json] [--static]"""
import argparse
import contextlib
import io
import json
import math
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from zac.ds.architecture import Architecture  # noqa: E402
from zac.router.new_batching_cost_functions import leg_time, stage_cost  # noqa: E402
from zac.simulator.simulator import Simulator  # noqa: E402
from zac.zac import ZAC  # noqa: E402

BASE = {"dependency": True, "scheduling": "asap", "routing_strategy": "maximalis_sort",
        "use_window": True, "window_size": 1000, "reuse": True, "use_verifier": False,
        "trivial_placement": True}
ALL = sorted(str(p) for p in (REPO / "benchmark/hpca").glob("*.qasm"))
QUICK = [str(REPO / f"benchmark/hpca/{n}.qasm") for n in ("bv_n14_transpiled", "qft_n18_transpiled", "ising_n42")]
TOL = 1e-6


def compile_circuit(spec, circuit, dynamic, barrier=False):
    arch = Architecture(spec)
    arch.preprocessing()
    zac = ZAC()
    zac.parse_setting(dict(BASE, name=Path(circuit).stem, dynamic_placement=dynamic, rydberg_barrier=barrier))
    zac.set_architecture(arch)
    with contextlib.redirect_stdout(io.StringIO()):
        zac.set_program(circuit)
        result = zac.solve(save_file=False)
    sim = Simulator()
    sim.set_arch_spec(spec)
    sim.list_instrcution = result["instructions"]
    sim.n_qubit = len(result["instructions"][0]["init_locs"])
    with contextlib.redirect_stdout(io.StringIO()):
        fid = sim.simulate()
    return arch, zac, result["instructions"], sim, fid


def router_legs(instructions, ent_slms, n_stage):
    """[(in-leg jobs, out-leg jobs) per stage], the Rydberg instructions, and the duration of the 1Q layer
    after each stage"""
    legs = [([], []) for _ in range(n_stage)]
    rydberg = []
    t1q = [0.0] * n_stage
    stage = 0  # in-leg jobs before Rydberg `stage`; out-leg jobs after Rydberg `stage - 1`
    for inst in instructions:
        if inst["type"] == "rydberg":
            rydberg.append(inst)
            stage += 1
        elif inst["type"] == "1qGate" and stage > 0:
            t1q[stage - 1] += inst["end_time"] - inst["begin_time"]
        elif inst["type"] == "rearrangeJob":
            # in-leg jobs end in the zone, out-leg jobs in storage
            to_zone = all(loc[1] in ent_slms for loc in inst["end_locs"])
            to_storage = not any(loc[1] in ent_slms for loc in inst["end_locs"])
            if to_zone == to_storage:
                raise SystemExit(f"job {inst['id']}: cannot tell in-leg from out-leg")
            if to_zone:
                legs[stage][0].append(inst)
            else:
                legs[stage - 1][1].append(inst)
    if len(rydberg) != n_stage:
        raise SystemExit(f"{len(rydberg)} Rydberg instructions for {n_stage} stages (more than one entanglement zone?)")
    return legs, rydberg, t1q


def job_sets(jobs):
    return [set(j["aod_qubits"]) for j in jobs]


def job_time(jobs):
    return sum(j["end_time"] - j["begin_time"] for j in jobs)


def check(spec, circuit, dynamic, barrier=False):
    return compare(spec, *compile_circuit(spec, circuit, dynamic, barrier))


def compare(spec, arch, zac, instructions, sim, fid):
    """Compare stage_cost with one compiled circuit's instructions."""
    gates, stack = zac.gate_scheduling, zac.qubit_mapping
    n = len(gates)
    assert len(stack) == 2 * n + 1, f"mapping stack length {len(stack)} for {n} stages"
    n_aod = len(spec.get("aods", [None]))
    n_qubit = sim.n_qubit
    ent_slms = {slm["id"] for zone in spec["entanglement_zones"] for slm in zone["slms"]}
    legs, rydberg, t1q = router_legs(instructions, ent_slms, n)
    route = (zac.routing_strategy, zac.use_window, zac.window_size)
    barrier = getattr(zac, "rydberg_barrier", False)
    # with the Rydberg barrier every AOD is idle at each pulse, so any number of AODs is exact
    exact_t = n_aod == 1 or barrier
    errors = []

    # the first in-leg is not part of any stage_cost
    t0, b0, _ = leg_time(arch, gates[0], stack[0], stack[1], *route)
    if b0 != job_sets(legs[0][0]):
        errors.append("stage 0 in-leg batches differ")
    if abs(t0 - job_time(legs[0][0])) > TOL:
        errors.append(f"stage 0 in-leg time {t0:.3f} vs {job_time(legs[0][0]):.3f}")
    transfer_model = 2 * sum(len(b) for b in b0) * -math.log(sim.fidelity_atom_transfer)
    coh_model = 0.0
    t_err = []     # model t - router gap, per stage
    hidden = []    # model 1Q time hidden under the legs, per stage
    duration_model = rydberg[0]["begin_time"] + n * arch.time_rydberg

    for l in range(n):
        G_next = stack[2 * l + 3] if l + 1 < n else None
        p = stage_cost(arch, gates, l, stack[2 * l + 1], stack[2 * l + 2], G_next, *route, n_aod,
                       sim.fidelity_atom_transfer, sim.time_coherence, n_qubit,
                       list_1q_gate=zac.gate_1q_scheduling, time_1q_extra=zac.common_1q, return_parts=True,
                       rydberg_barrier=barrier)
        out_jobs = legs[l][1]
        in_jobs = legs[l + 1][0] if l + 1 < n else []
        if p["batches_out"] != job_sets(out_jobs):
            errors.append(f"stage {l} out-leg batches differ")
        if p["batches_in"] != job_sets(in_jobs):
            errors.append(f"stage {l + 1} in-leg batches differ")
        for name, t, jobs in (("out", p["t_out"], out_jobs), ("in", p["t_in"], in_jobs)):
            if abs(t - job_time(jobs)) > TOL:
                errors.append(f"stage {l} {name}-leg time {t:.3f} vs {job_time(jobs):.3f}")
        if abs(p["t_1q"] - t1q[l]) > TOL:
            errors.append(f"stage {l} 1Q time {p['t_1q']:.3f} vs {t1q[l]:.3f}")
        if l + 1 < n:
            gap = rydberg[l + 1]["begin_time"] - rydberg[l]["end_time"]
        else:
            gap = fid["cir_duration"] - rydberg[l]["end_time"]
        t_err.append(p["t"] - gap)
        if exact_t and abs(t_err[-1]) > TOL:
            errors.append(f"stage {l}: model t {p['t']:.3f} vs router {gap:.3f}")
        hidden.append(p["t_1q_hidden"])
        duration_model += p["t"]
        coh_model += p["coherence"]
        transfer_model += p["transfer"]

    transfer_sim = -math.log(fid["cir_fidelity_atom_transfer"])
    if abs(transfer_model - transfer_sim) > 1e-9 * max(1.0, transfer_sim):
        errors.append(f"transfer -ln F {transfer_model:.6f} vs simulator {transfer_sim:.6f}")
    if exact_t and abs(duration_model - fid["cir_duration"]) > 1e-6 * fid["cir_duration"]:
        errors.append(f"duration {duration_model:.3f} vs simulator {fid['cir_duration']:.3f}")
    coh_exact = -math.log(fid["cir_fidelity_coherence"])
    coh_linear = sum(fid["cir_duration"] - b for b in sim.cir_qubit_busy_time) / sim.time_coherence
    return {
        "errors": errors, "n": n, "duration": fid["cir_duration"], "duration_model": duration_model,
        "t_err_min": min(t_err), "t_err_max": max(t_err),
        "t1q": sum(t1q), "hidden": sum(hidden), "n_hidden": sum(1 for h in hidden if h > TOL),
        "transfer": transfer_sim, "coh_exact": coh_exact, "coh_linear": coh_linear, "coh_model": coh_model,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--quick", action="store_true", help="3 small circuits")
    ap.add_argument("--spec", default="full_architecture.json", help="hardware spec in hardware_spec/")
    ap.add_argument("--static", action="store_true", help="static placement (default dynamic)")
    ap.add_argument("--circuit", action="append", help="circuit stem(s) in benchmark/hpca (repeatable)")
    ap.add_argument("--rydberg-barrier", action="store_true", help="router setting rydberg_barrier (no job during a pulse)")
    args = ap.parse_args()
    spec = json.load(open(REPO / "hardware_spec" / args.spec))
    circuits = ([str(REPO / f"benchmark/hpca/{c}.qasm") for c in args.circuit] if args.circuit
                else QUICK if args.quick else ALL)

    print(f"spec {args.spec}, {'static' if args.static else 'dynamic'} placement, trivial initial placement"
          f"{', Rydberg barrier' if args.rydberg_barrier else ''}")
    print(f"{'circuit':26s} {'n':>4} {'ok':>3} {'dur sim us':>11} {'dur model':>11} {'t err min/max us':>17} "
          f"{'1Q us':>7} {'hid stg':>7} {'hid us':>7} {'-lnF_tr':>8} {'-lnF_coh':>9} {'linear':>8} {'model':>8} {'mod/lin':>7}")
    failed = 0
    for circuit in circuits:
        r = check(spec, circuit, not args.static, args.rydberg_barrier)
        failed += bool(r["errors"])
        print(f"{Path(circuit).stem:26s} {r['n']:4d} {'y' if not r['errors'] else 'N':>3} {r['duration']:11.1f} "
              f"{r['duration_model']:11.1f} {r['t_err_min']:8.1f}/{r['t_err_max']:<8.1f} {r['t1q']:7.0f} "
              f"{r['n_hidden']:7d} {r['hidden']:7.0f} {r['transfer']:8.4f} {r['coh_exact']:9.4f} "
              f"{r['coh_linear']:8.4f} {r['coh_model']:8.4f} {r['coh_model'] / r['coh_linear']:7.3f}")
        for e in r["errors"][:5]:
            print(f"    {e}")
        if len(r["errors"]) > 5:
            print(f"    ... {len(r['errors']) - 5} more")
    print(f"\n{len(circuits) - failed}/{len(circuits)} circuits exact (batches, leg and 1Q times, transfer cost; 1 AOD or barrier also transition times and duration)")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
