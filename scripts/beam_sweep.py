"""Compare the beam search with ZAC's reuse policy on a set of circuits.

Compiles and simulates every circuit with ZAC and with the beam for each (B, k), in parallel, and
writes one JSON row per job: fidelity, its factors, duration, predicted cost, verifier errors and
compile time.

Usage:
    .venv/bin/python scripts/beam_sweep.py [--quick] [--circuit qft_n29_transpiled ...]
        [--bench-dir benchmark/hpca] [--B 1 4 8 16] [--k 2 5 10] [--spec full_architecture.json]
        [--static] [--jobs 10] [--out beam_sweep.json]"""
import argparse
import contextlib
import io
import json
import math
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

BASE = {"dependency": True, "scheduling": "asap", "routing_strategy": "maximalis_sort",
        "use_window": True, "window_size": 1000, "reuse": True, "use_verifier": True,
        "trivial_placement": True}
BENCH = "benchmark/hpca"
QUICK = ["bv_n14_transpiled", "qft_n18_transpiled", "ising_n42"]


def run_job(circuit, spec_name, dynamic, B, k, bench_dir=BENCH, barrier=False, zone_move=False, hold=0, crosstalk=False):
    """Compile and simulate one (circuit, config); B None = ZAC's policy."""
    from zac.ds.architecture import Architecture
    from zac.placer import vmplacer
    from zac.simulator.simulator import Simulator
    from zac.zac import ZAC

    placers = []
    if not getattr(vmplacer.VertexMatchingPlacer.run, "_keeps_placer", False):
        orig = vmplacer.VertexMatchingPlacer.run

        def run_and_keep(self, *a):
            placers.append(self)
            return orig(self, *a)
        run_and_keep._keeps_placer = True
        vmplacer.VertexMatchingPlacer.run = run_and_keep
        vmplacer._kept = placers
    placers = vmplacer._kept
    placers.clear()

    spec_path = str(REPO / "hardware_spec" / spec_name)
    spec = json.load(open(spec_path))
    arch = Architecture(spec)
    arch.preprocessing()
    setting = dict(BASE, name=circuit, dynamic_placement=dynamic, rydberg_barrier=barrier)
    if B is not None:
        options = {"beam": B, "k": k}
        if zone_move:
            options["zone_move"] = zone_move
        if hold:
            options["hold"] = hold
        if crosstalk:
            options["crosstalk"] = True
        setting.update(reuse_policy="lookahead", reuse_options=options)
    zac = ZAC()
    zac.parse_setting(setting)
    zac.set_architecture(arch)
    zac.set_architecture_spec_path(spec_path)
    out = io.StringIO()
    t = time.perf_counter()
    with contextlib.redirect_stdout(out):
        zac.set_program(str(REPO / bench_dir / f"{circuit}.qasm"))
        result = zac.solve(save_file=False)
    runtime = time.perf_counter() - t
    log = out.getvalue()

    sim = Simulator()
    sim.set_arch_spec(spec)
    sim.list_instrcution = result["instructions"]
    sim.n_qubit = len(result["instructions"][0]["init_locs"])
    with contextlib.redirect_stdout(io.StringIO()):
        fid = sim.simulate()
    # ZAC's simulator has no crosstalk: count idle qubits in the zone during each Rydberg pulse
    sys.path.insert(0, str(REPO / "evaluation_zap"))
    from compilers import zac_trace
    ent_slms = {slm["id"] for z in spec["entanglement_zones"] for slm in z["slms"]}
    n_xtalk = sum(len(ev["idle_qs"]) for ev in zac_trace(result["instructions"], ent_slms) if ev["k"] == "2q")
    best = getattr(placers[-1], "beam_result", None) if placers else None
    zone = dict()
    if best is not None:
        # zone-moved qubits that changed slot / stayed
        moves = stays = 0
        for l, z in enumerate(best.zone_sets):
            if z and 2 * l + 3 < len(best.stack):
                S, G = best.stack[2 * l + 2], best.stack[2 * l + 3]
                moves += sum(1 for q in z if tuple(G[q]) != tuple(S[q]))
                stays += sum(1 for q in z if tuple(G[q]) == tuple(S[q]))
        holds = {(q, rel) for hs in best.held_sets for q, (_, rel) in hs.items()}
        idle = sum(1 for l, hs in enumerate(best.held_sets) for _, rel in hs.values() if rel > l + 1)
        zone = {"n_zone_moves": moves, "n_zone_stay": stays, "n_holds": len(holds), "n_idle_stages": idle,
                "zone_sets": [sorted(z) for z in best.zone_sets],
                "zone_variants": [list(v) for v in best.zone_variants]}
    return {
        "circuit": circuit, "B": B, "k": k, "runtime": runtime,
        "fidelity": fid["cir_fidelity"], "duration": fid["cir_duration"],
        "n_xtalk": n_xtalk, "fidelity_xt": fid["cir_fidelity"] * sim.fidelity_2q_gate_for_idle ** n_xtalk,
        "ln_tr": -math.log(fid["cir_fidelity_atom_transfer"]),
        "ln_coh": -math.log(fid["cir_fidelity_coherence"]),
        "predicted": best.cost if best is not None else None,
        "n_reuse": sum(len(s) for s in zac.reuse_qubit),
        "reuse_sets": [sorted(s) for s in zac.reuse_qubit],
        "verifier_errors": sum(1 for line in log.splitlines() if "[Error]" in line),
        "verifier_passes": log.count("Verification: Pass"),
        **zone,
    }


def geomean(xs):
    return math.exp(sum(math.log(x) for x in xs) / len(xs)) if xs else float("nan")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--quick", action="store_true", help="3 small circuits")
    ap.add_argument("--circuit", action="append", help="circuit stem(s) in --bench-dir (repeatable)")
    ap.add_argument("--bench-dir", default=BENCH, help="folder of .qasm circuits, relative to the repo (default benchmark/hpca)")
    ap.add_argument("--B", type=int, nargs="+", default=[1, 4, 8, 16])
    ap.add_argument("--k", type=int, nargs="+", default=[2, 5, 10])
    ap.add_argument("--spec", default="full_architecture.json", help="hardware spec in hardware_spec/")
    ap.add_argument("--static", action="store_true", help="static placement (default dynamic)")
    ap.add_argument("--jobs", type=int, default=10, help="worker processes")
    ap.add_argument("--rydberg-barrier", action="store_true", help="router setting rydberg_barrier for ZAC and beam (no job during a pulse)")
    ap.add_argument("--zone-move", nargs="*", default=None, metavar="VARIANT",
                    help="beam zone moves: no value = the default variants, or some of all no_stay short")
    ap.add_argument("--hold", type=int, default=0, help="beam holds: max idle stages per hold (0 = off)")
    ap.add_argument("--crosstalk", action="store_true", help="beam scores idle qubits in the zone (crosstalk term)")
    ap.add_argument("--out", default="beam_sweep.json", help="raw results (JSON)")
    args = ap.parse_args()
    circuits = args.circuit or (QUICK if args.quick else sorted(p.stem for p in (REPO / args.bench_dir).glob("*.qasm")))
    configs = [(None, None)] + [(B, k) for k in args.k for B in args.B]
    dynamic = not args.static
    zone_move = False if args.zone_move is None else (True if not args.zone_move else list(args.zone_move))

    rows = []
    t0 = time.perf_counter()
    with ProcessPoolExecutor(args.jobs) as pool:
        futures = {pool.submit(run_job, c, args.spec, dynamic, B, k, args.bench_dir, args.rydberg_barrier, zone_move,
                               args.hold, args.crosstalk): (c, B, k) for c in circuits for B, k in configs}
        for i, f in enumerate(as_completed(futures), 1):
            c, B, k = futures[f]
            try:
                rows.append(f.result())
            except Exception as e:
                rows.append({"circuit": c, "B": B, "k": k, "error": f"{type(e).__name__}: {e}"})
            print(f"\r{i}/{len(futures)} jobs, {time.perf_counter() - t0:.0f} s", end="", file=sys.stderr, flush=True)
    print(file=sys.stderr)
    with open(args.out, "w") as f:
        json.dump({"spec": args.spec, "dynamic": dynamic, "bench_dir": args.bench_dir,
                   "rydberg_barrier": args.rydberg_barrier,
                   "zone_move": zone_move, "hold": args.hold,
                   "crosstalk": args.crosstalk, "rows": rows}, f, indent=1)

    by = {(r["circuit"], r["B"], r["k"]): r for r in rows}
    beam_cfg = configs[1:]
    print(f"spec {args.spec}, {'dynamic' if dynamic else 'static'} placement, trivial initial placement; "
          f"fidelity ratio beam / ZAC")
    print(f"{'circuit':26s} {'ZAC F':>8} " + " ".join(f"{f'B{B}k{k}':>7}" for B, k in beam_cfg)
          + f" {'best t s':>8}")
    ratios = {cfg: [] for cfg in beam_cfg}
    problems = []
    for c in circuits:
        ref = by[(c, None, None)]
        if "error" in ref:
            problems.append(f"{c} ZAC: {ref['error']}")
            continue
        line = f"{c:26s} {ref['fidelity']:8.5f} "
        cells = []
        for B, k in beam_cfg:
            r = by[(c, B, k)]
            if "error" in r:
                cells.append(f"{'ERR':>7}")
                problems.append(f"{c} B{B}k{k}: {r['error']}")
                continue
            if r["verifier_errors"] or r["verifier_passes"] < 2:
                problems.append(f"{c} B{B}k{k}: verifier {r['verifier_errors']} errors, "
                                f"{r['verifier_passes']} passes")
            ratio = r["fidelity"] / ref["fidelity"]
            ratios[(B, k)].append(ratio)
            cells.append(f"{ratio:7.4f}")
        largest = by.get((c, max(args.B), max(args.k)), {})
        line += " ".join(cells) + f" {largest.get('runtime', float('nan')):8.1f}"
        print(line)
    print(f"{'geomean':26s} {'':8s} " + " ".join(f"{geomean(ratios[cfg]):7.4f}" for cfg in beam_cfg))
    print(f"{'min':26s} {'':8s} " + " ".join(f"{min(ratios[cfg], default=float('nan')):7.4f}" for cfg in beam_cfg))
    print(f"(best t s = compile time of B{max(args.B)}k{max(args.k)}; total wall {time.perf_counter() - t0:.0f} s; "
          f"raw rows in {args.out})")
    if problems:
        print("\nproblems:")
        for p in problems:
            print(f"  {p}")
    else:
        print("\nverifier: all beam results pass, no errors")


if __name__ == "__main__":
    main()
