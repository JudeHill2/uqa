"""Check the layouts placement_step produces for zone-to-zone moves (no routing).

Rebuilds ZAC's placement with every eligible qubit zone-moved (dropping cycles) and checks, for each
stage pair, that kept qubits stay on their slot until they move, both qubits of each gate share a
site, and no two qubits share a location.

Usage:
    .venv/bin/python scripts/check_zone_placement.py [--quick] [--circuit qft_n18_transpiled ...]"""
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
from zac.placer.vmplacer import VertexMatchingPlacer, ZoneMoveCycleError  # noqa: E402
from zac.reuse.new_reuse_function import initial_gate_layout, placement_step, zone_move_eligible  # noqa: E402
from zac.zac import ZAC  # noqa: E402

BASE = {"dependency": True, "scheduling": "asap", "routing_strategy": "maximalis_sort",
        "use_window": True, "window_size": 1000, "reuse": True, "use_verifier": False,
        "trivial_placement": True}
HPCA = sorted(str(p) for p in (REPO / "benchmark/hpca").glob("*.qasm"))
ZAP14 = sorted(str(p) for p in (REPO / "evaluation_zap/circuits").glob("*.qasm"))
HPCA_SPEC = REPO / "hardware_spec/full_architecture.json"
ZAP_SPEC = REPO / "evaluation_zap/zap_default_arch_zac.json"
QUICK = {"qft_n18_transpiled", "ising_n42", "seca_n11_transpiled", "qft_n10", "ising_n26", "vqc_n15"}

CONFIGS = [
    # name, spec, circuits, dynamic placement, keep ZAC's reuse sets, extra settings
    ("HPCA / dynamic / ZAC reuse", HPCA_SPEC, HPCA, True, True, {}),
    ("HPCA / dynamic / no reuse", HPCA_SPEC, HPCA, True, False, {}),
    ("HPCA / static / ZAC reuse", HPCA_SPEC, HPCA, False, True, {}),
    ("ZAP14 / dynamic / ZAC reuse", ZAP_SPEC, ZAP14, True, True, {"resyn": False}),
    ("ZAP14 / dynamic / no reuse", ZAP_SPEC, ZAP14, True, False, {"resyn": False}),
]


def zac_placement(spec, circuit, dynamic, extra):
    arch = Architecture(spec)
    arch.preprocessing()
    zac = ZAC()
    zac.parse_setting(dict(BASE, name=Path(circuit).stem, dynamic_placement=dynamic, **extra))
    zac.set_architecture(arch)
    with contextlib.redirect_stdout(io.StringIO()):
        zac.set_program(circuit)
        zac.qubit_mapping = []
        zac.scheduling()
        zac.collect_reuse_qubit()
        zac.place_qubit_initial()
        zac.place_qubit_intermedeiate()
    return arch, zac


def check_circuit(spec, circuit, dynamic, use_reuse, extra):
    arch, zac = zac_placement(spec, circuit, dynamic, extra)
    gates = zac.gate_scheduling
    home = [tuple(x) for x in zac.qubit_mapping[0]]
    reuse = [set(s) if use_reuse else set() for s in zac.reuse_qubit]
    placer = VertexMatchingPlacer(list(home))
    placer.architecture = arch
    errors = []
    stats = dict(moves=0, stays=0, dropped=0, deps=0, dist=0.0)

    def err(layer, msg):
        errors.append(f"pair {layer}: {msg}")

    G = initial_gate_layout(placer, home, gates)
    for l in range(len(gates)):
        R = reuse[l]
        Z = zone_move_eligible(gates, l, R)
        while True:
            try:
                S, G_next = placement_step(placer, gates, home, G, l, R, dynamic, zone_keep=Z)
                break
            except ZoneMoveCycleError as e:
                cycle = set(e.cycle)
                stats["dropped"] += len(cycle)
                Z = Z - cycle
        S = [tuple(x) for x in S]
        keep = R | Z
        # storage layout
        if len(set(S)) != len(S):
            err(l, "two qubits share a location in S")
        for q, loc in enumerate(S):
            if q in keep:
                if loc != tuple(G[q]):
                    err(l, f"kept qubit {q} moved in S ({G[q]} -> {loc})")
            elif placer.in_zone(loc):
                err(l, f"qubit {q} left in the zone in S")
            elif not dynamic and loc != home[q]:
                err(l, f"static placement: qubit {q} not at home in S")
        if G_next is None:
            continue
        G_next = [tuple(x) for x in G_next]
        # gate layout
        if len(set(G_next)) != len(G_next):
            err(l, "two qubits share a location in G")
        gate_q = set()
        for a, b in gates[l + 1]:
            gate_q |= {a, b}
            la, lb = G_next[a], G_next[b]
            if not (placer.in_zone(la) and placer.in_zone(lb)) or placer.site_of(la) != placer.site_of(lb) or la == lb:
                err(l, f"gate {(a, b)} not on one site ({la}, {lb})")
        for q in R:
            if q in gate_q and G_next[q] != S[q]:
                err(l, f"reused qubit {q} moved in G")
        for q, loc in enumerate(G_next):
            if q not in gate_q and loc != S[q]:
                err(l, f"qubit {q} has no gate in stage {l + 1} but moved")
        # stats
        moving = {q for q in Z if G_next[q] != S[q]}
        stats["moves"] += len(moving)
        stats["stays"] += len(Z) - len(moving)
        vacated = {S[q]: q for q in moving}
        stats["deps"] += sum(1 for q in gate_q if G_next[q] != S[q] and vacated.get(G_next[q], q) != q)
        stats["dist"] += sum(math.dist(arch.exact_SLM_location_tuple(S[q]), arch.exact_SLM_location_tuple(G_next[q]))
                             for q in moving)
        G = G_next
    return errors, stats


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--quick", action="store_true", help="a few qft/ising/seca/vqc circuits per configuration")
    ap.add_argument("--circuit", action="append", help="circuit stem(s) (repeatable)")
    args = ap.parse_args()
    total = failed = 0
    for name, spec_path, circuits, dynamic, use_reuse, extra in CONFIGS:
        stems = set(args.circuit) if args.circuit else (QUICK if args.quick else None)
        circuits = [c for c in circuits if stems is None or Path(c).stem in stems]
        if not circuits:
            continue
        spec = json.load(open(spec_path))
        print(f"\n{name} ({spec_path.name})")
        print(f"{'circuit':26s} {'ok':>3} {'moves':>6} {'stays':>6} {'dropped':>7} {'deps':>5} {'mean d':>7}")
        for circuit in circuits:
            errors, s = check_circuit(spec, circuit, dynamic, use_reuse, extra)
            total += 1
            failed += bool(errors)
            mean = s["dist"] / s["moves"] if s["moves"] else 0.0
            print(f"{Path(circuit).stem:26s} {'ok' if not errors else 'NO':>3} {s['moves']:6d} {s['stays']:6d} "
                  f"{s['dropped']:7d} {s['deps']:5d} {mean:7.1f}")
            for e in errors[:5]:
                print(f"    {e}")
            if len(errors) > 5:
                print(f"    ... {len(errors) - 5} more")
    print(f"\n{total - failed}/{total} pass")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
