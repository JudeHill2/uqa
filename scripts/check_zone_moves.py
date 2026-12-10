"""Check zone-to-zone moves through the router, verifier, simulator and stage_cost.

By default every eligible qubit is zone-moved on top of ZAC's reuse sets, as a stress test; with
--beam the beam search's own compile is checked. Checks: the verifier passes; each Rydberg stage has
the right qubits in the zone; no two atoms occupy a slot at the same time; stage_cost is exact (1
AOD or --rydberg-barrier); and no job overlaps a pulse (--rydberg-barrier).

Without the barrier, AOD jobs can overlap a pulse when a leg is empty, which stage_cost does not
model, so cost errors are expected.

Usage:
    .venv/bin/python scripts/check_zone_moves.py [--quick] [--circuit qft_n18_transpiled ...]
        [--rydberg-barrier] [--beam B k]"""
import argparse
import contextlib
import io
import json
import sys
from collections import defaultdict
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from scripts.check_stage_cost import compare  # noqa: E402
from scripts.check_zone_placement import HPCA, ZAP14, ZAP_SPEC, zac_placement  # noqa: E402
from zac.placer.vmplacer import VertexMatchingPlacer, ZoneMoveCycleError  # noqa: E402
from zac.reuse.new_reuse_function import initial_gate_layout, placement_step, zone_move_eligible  # noqa: E402
from zac.router import batching_cost_functions  # noqa: E402
from zac.simulator.simulator import Simulator  # noqa: E402

HPCA_1AOD = REPO / "hardware_spec/full_architecture.json"
HPCA_2AOD = REPO / "hardware_spec/full_architecture_2aod.json"
# ZAP's default hardware with a second AOD
ZAP_SPEC_2AOD = REPO / "evaluation_zap/zap_default_arch_zac_2aod.json"
QUICK = {"qft_n18_transpiled", "ising_n42", "seca_n11_transpiled", "qft_n10", "ising_n26", "vqc_n15"}

CONFIGS = [
    # name, spec, circuits, dynamic placement, keep ZAC's reuse sets, extra settings
    ("HPCA / 1 AOD / dynamic / ZAC reuse", HPCA_1AOD, HPCA, True, True, {}),
    ("HPCA / 1 AOD / dynamic / no reuse", HPCA_1AOD, HPCA, True, False, {}),
    ("HPCA / 1 AOD / static / ZAC reuse", HPCA_1AOD, HPCA, False, True, {}),
    ("HPCA / 2 AOD / dynamic / ZAC reuse", HPCA_2AOD, HPCA, True, True, {}),
    ("HPCA / 2 AOD / static / ZAC reuse", HPCA_2AOD, HPCA, False, True, {}),
    ("ZAP14 / 1 AOD / dynamic / ZAC reuse", ZAP_SPEC, ZAP14, True, True, {"resyn": False}),
    ("ZAP14 / 1 AOD / dynamic / no reuse", ZAP_SPEC, ZAP14, True, False, {"resyn": False}),
    ("ZAP14 / 1 AOD / static / ZAC reuse", ZAP_SPEC, ZAP14, False, True, {"resyn": False}),
    ("ZAP14 / 2 AOD / dynamic / ZAC reuse", ZAP_SPEC_2AOD, ZAP14, True, True, {"resyn": False}),
    ("ZAP14 / 2 AOD / static / ZAC reuse", ZAP_SPEC_2AOD, ZAP14, False, True, {"resyn": False}),
]

# count batches split by order_in_leg
_order_in_leg = batching_cost_functions.order_in_leg
SPLITS = [0]


def _counting_order_in_leg(batches, from_mapping, to_mapping):
    ordered = _order_in_leg(batches, from_mapping, to_mapping)
    SPLITS[0] += len(ordered) - len(batches)
    return ordered


batching_cost_functions.order_in_leg = _counting_order_in_leg


def build_stack(arch, zac, dynamic, use_reuse, zone):
    gates = zac.gate_scheduling
    home = zac.qubit_mapping[0]
    reuse = [set(s) if use_reuse else set() for s in zac.reuse_qubit]
    placer = VertexMatchingPlacer(list(home))
    placer.architecture = arch
    stack = [home, initial_gate_layout(placer, home, gates)]
    n_zone = 0
    for l in range(len(gates)):
        Z = zone_move_eligible(gates, l, reuse[l]) if zone else set()
        while True:
            try:
                S, G = placement_step(placer, gates, home, stack[-1], l, reuse[l], dynamic, zone_keep=Z)
                break
            except ZoneMoveCycleError as e:
                Z = Z - set(e.cycle)
        if G is not None:
            n_zone += sum(1 for q in Z if tuple(G[q]) != tuple(S[q]))
        stack += [S] if G is None else [S, G]
    return stack, n_zone


def route(spec, zac, stack):
    zac.qubit_mapping = stack
    zac.result_json["runtime"] = 0
    SPLITS[0] = 0
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        zac.route_qubit()
        zac.verify_scheduling(zac.gate_scheduling_idx)
    instructions = zac.result_json["instructions"]
    sim = Simulator()
    sim.set_arch_spec(spec)
    sim.list_instrcution = instructions
    sim.n_qubit = len(instructions[0]["init_locs"])
    with contextlib.redirect_stdout(io.StringIO()):
        fid = sim.simulate()
    transfers = 2 * sum(len(i["aod_qubits"]) for i in instructions if i["type"] == "rearrangeJob")
    return dict(instructions=instructions, verifier_ok="[Error]" not in out.getvalue(), splits=SPLITS[0],
                fid=fid["cir_fidelity"], duration=zac.result_json["runtime"], transfers=transfers,
                sim=sim, fid_dict=fid)


def beam_compile(spec_path, spec, circuit, dynamic, extra, B, k, hold=0):
    """Full compile with the beam and zone moves; returns (arch, zac, best BeamPath)."""
    from zac.ds.architecture import Architecture
    from zac.placer import vmplacer
    from zac.zac import ZAC
    from scripts.check_zone_placement import BASE
    kept = []
    orig = vmplacer.VertexMatchingPlacer.run

    def run_and_keep(self, *a):
        kept.append(self)
        return orig(self, *a)
    vmplacer.VertexMatchingPlacer.run = run_and_keep
    try:
        arch = Architecture(spec)
        arch.preprocessing()
        zac = ZAC()
        zac.parse_setting(dict(BASE, name=Path(circuit).stem, dynamic_placement=dynamic, reuse_policy="lookahead",
                               reuse_options={"beam": B, "k": k, "zone_move": True, "hold": hold,
                                              "crosstalk": bool(hold)}, **extra))
        zac.set_architecture(arch)
        zac.set_architecture_spec_path(str(spec_path))
        with contextlib.redirect_stdout(io.StringIO()):
            zac.set_program(circuit)
            zac.solve(save_file=False)
    finally:
        vmplacer.VertexMatchingPlacer.run = orig
    return arch, zac, kept[-1].beam_result


def check_stages(arch, gates, instructions, idle=None):
    """Zone contents and gate sites at each Rydberg stage; idle[m]: qubits held during stage m."""
    errors = []
    in_zone = lambda loc: arch.dict_SLM[loc[0]].entanglement_id != -1  # noqa: E731
    site = lambda loc: (arch.entanglement_zone[arch.dict_SLM[loc[0]].entanglement_id][0], loc[1], loc[2])  # noqa: E731
    loc = {q: (s, r, c) for q, s, r, c in instructions[0]["init_locs"]}
    stage = 0
    for inst in instructions[1:]:
        if inst["type"] == "rearrangeJob":
            for q, s, r, c in inst["end_locs"]:
                loc[q] = (s, r, c)
        elif inst["type"] == "rydberg":
            # assumes a single entanglement zone
            zone_q = {q for q, x in loc.items() if in_zone(x)}
            gate_q = {q for g in gates[stage] for q in g}
            expect = gate_q | (idle[stage] if idle else set())
            if zone_q != expect:
                errors.append(f"stage {stage}: zone extra {sorted(zone_q - expect)}, missing {sorted(expect - zone_q)}")
            for a, b in gates[stage]:
                if not (in_zone(loc[a]) and in_zone(loc[b]) and site(loc[a]) == site(loc[b])):
                    errors.append(f"stage {stage}: gate {(a, b)} not on one site")
            stage += 1
    return errors


def check_pulse_overlap(instructions, eps=1e-6):
    """No rearrangeJob or 1Q layer runs during a Rydberg pulse."""
    pulses = sorted((i["begin_time"], i["end_time"]) for i in instructions if i["type"] == "rydberg")
    errors = []
    for inst in instructions:
        if inst["type"] not in ("rearrangeJob", "1qGate"):
            continue
        for b, e in pulses:
            if inst["begin_time"] < e - eps and b < inst["end_time"] - eps:
                errors.append(f"{inst['type']} {inst['id']} [{inst['begin_time']:.2f}, {inst['end_time']:.2f}] "
                              f"overlaps pulse [{b:.2f}, {e:.2f}]")
                break
    return errors


def check_time_order(instructions, eps=1e-6):
    """No two atoms in one slot at once (conservative: leave at the last activation, arrive at the first deactivation)."""
    errors = []
    occupancy = defaultdict(list)   # slot -> [(t_from, t_to, q)]
    where = {q: ((s, r, c), 0.0) for q, s, r, c in instructions[0]["init_locs"]}
    jobs = [i for i in instructions if i["type"] == "rearrangeJob"]
    for job in sorted(jobs, key=lambda j: (j["begin_time"], j["id"])):
        acts = [d["end_time"] for d in job["insts"] if d["type"].startswith("activate")]
        deacts = [d["begin_time"] for d in job["insts"] if d["type"].startswith("deactivate")]
        leave, arrive = max(acts), min(deacts)
        for q, s, r, c in job["end_locs"]:
            slot, since = where[q]
            occupancy[slot].append((since, leave, q))
            where[q] = ((s, r, c), arrive)
    for q, (slot, since) in where.items():
        occupancy[slot].append((since, float("inf"), q))
    for slot, spans in occupancy.items():
        spans.sort()
        for (a0, a1, qa), (b0, b1, qb) in zip(spans, spans[1:]):
            if b0 < a1 - eps:
                errors.append(f"slot {slot}: qubit {qb} arrives at {b0:.2f} before qubit {qa} leaves at {a1:.2f}")
    return errors


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--quick", action="store_true", help="a few qft/ising/seca/vqc circuits per configuration")
    ap.add_argument("--circuit", action="append", help="circuit stem(s) (repeatable)")
    ap.add_argument("--rydberg-barrier", action="store_true", help="router setting rydberg_barrier (no job during a pulse)")
    ap.add_argument("--beam", type=int, nargs=2, metavar=("B", "k"), help="check the beam's zone-move compiles instead of forced Z")
    ap.add_argument("--hold", type=int, default=0, help="beam mode: holds (max idle stages) with the crosstalk term")
    args = ap.parse_args()
    if args.rydberg_barrier:
        print("Rydberg barrier on")
    total = failed = 0
    configs = CONFIGS
    if args.beam:   # the beam makes its own reuse decisions
        configs = [c for c in CONFIGS if c[4]]
        print(f"beam B{args.beam[0]}k{args.beam[1]} with zone moves; base = ZAC")
    for name, spec_path, circuits, dynamic, use_reuse, extra in configs:
        stems = set(args.circuit) if args.circuit else (QUICK if args.quick else None)
        circuits = [c for c in circuits if stems is None or Path(c).stem in stems]
        if not circuits:
            continue
        spec = json.load(open(spec_path))
        print(f"\n{name} ({spec_path.name})")
        print(f"{'circuit':26s} {'ok':>3} {'zmoves':>6} {'splits':>6} {'transfers':>13} {'duration us':>21} "
              f"{'fidelity':>17} {'model dur err':>13} {'holds':>5}")
        for circuit in circuits:
            extra_b = dict(extra, rydberg_barrier=args.rydberg_barrier)
            arch, zac = zac_placement(spec, circuit, dynamic, extra_b)
            base_stack, _ = build_stack(arch, zac, dynamic, use_reuse, zone=False)
            base = route(spec, zac, base_stack)
            if args.beam:
                arch, zac, best = beam_compile(spec_path, spec, circuit, dynamic, extra_b, *args.beam, hold=args.hold)
                n_stage = len(zac.gate_scheduling)
                idle = [set() for _ in range(n_stage)]
                for l, hs in enumerate(best.held_sets):
                    for q, (_, rel) in hs.items():
                        if rel > l + 1:
                            idle[l + 1].add(q)
                n_holds = len({(q, rel) for hs in best.held_sets for q, (_, rel) in hs.items()})
                zone_stack = zac.qubit_mapping
                n_zone = sum(1 for l, z in enumerate(best.zone_sets) if 2 * l + 3 < len(zone_stack)
                             for q in z if tuple(zone_stack[2 * l + 3][q]) != tuple(zone_stack[2 * l + 2][q]))
            else:
                zone_stack, n_zone = build_stack(arch, zac, dynamic, use_reuse, zone=True)
                n_holds = 0
            errors = []
            try:
                z = route(spec, zac, zone_stack)
            except Exception as e:  # noqa: BLE001
                errors.append(f"router: {type(e).__name__}: {e}")
                z = None
            if z is not None:
                if not z["verifier_ok"]:
                    errors.append("verifier reported an error")
                errors += check_stages(arch, zac.gate_scheduling, z["instructions"], idle if args.beam else None)
                errors += check_time_order(z["instructions"])
                if args.rydberg_barrier:
                    errors += check_pulse_overlap(z["instructions"])
                c = compare(spec, arch, zac, z["instructions"], z["sim"], z["fid_dict"])
                if args.rydberg_barrier:
                    errors += [f"cost: {e}" for e in c["errors"]]
                z["model_err"] = c["duration_model"] / c["duration"] - 1
            total += 1
            failed += bool(errors)
            if z is None:
                print(f"{Path(circuit).stem:26s} {'NO':>3} {n_zone:6d}")
            else:
                print(f"{Path(circuit).stem:26s} {'ok' if not errors else 'NO':>3} {n_zone:6d} {z['splits']:6d} "
                      f"{base['transfers']:6d}->{z['transfers']:<6d} {base['duration']:10.1f}->{z['duration']:<10.1f} "
                      f"{base['fid']:.4f}->{z['fid']:.4f} {100 * z['model_err']:12.2f}% {n_holds:5d}")
            for e in errors[:5]:
                print(f"    {e}")
            if len(errors) > 5:
                print(f"    ... {len(errors) - 5} more")
    print(f"\n{total - failed}/{total} pass")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
