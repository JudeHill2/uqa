"""Check that idle qubits held in the entanglement zone compile correctly.

Rebuilds ZAC's placement with every allowed hold of up to h idle stages added, routes and simulates
it, and checks that held qubits never move, every Rydberg stage has the right qubits in the zone,
the verifier passes, the simulator counts the same idle qubits, and stage_cost is exact.

Usage:
    .venv/bin/python scripts/check_holds.py [--quick] [--circuit qft_n18_transpiled ...]"""
import argparse
import contextlib
import io
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from scripts.check_stage_cost import BASE, compare  # noqa: E402
from zac.ds.architecture import Architecture  # noqa: E402
from zac.placer.vmplacer import VertexMatchingPlacer  # noqa: E402
from zac.reuse.new_reuse_function import initial_gate_layout, placement_step  # noqa: E402
from zac.simulator.simulator import Simulator  # noqa: E402
from zac.zac import ZAC  # noqa: E402

# circuits where some qubit is idle between two of its gates; in the others nothing can be held
WITH_GAPS = ["knn_n31_transpiled", "multiply_n13_transpiled", "qft_n18_transpiled", "qft_n29_transpiled",
             "seca_n11_transpiled", "swap_test_n25_transpiled", "wstate_n27_transpiled"]
QUICK = ["multiply_n13_transpiled", "qft_n18_transpiled", "seca_n11_transpiled"]

CONFIGS = [
    # name, spec, dynamic placement, horizon (max idle stages), keep ZAC's reuse sets
    ("1 AOD / dynamic / h=1 / no reuse", "full_architecture.json", True, 1, False),
    ("1 AOD / dynamic / h=3 / no reuse", "full_architecture.json", True, 3, False),
    ("1 AOD / dynamic / h=3 / ZAC reuse", "full_architecture.json", True, 3, True),
    ("1 AOD / static / h=3 / no reuse", "full_architecture.json", False, 3, False),
    ("2 AOD / dynamic / h=3 / no reuse", "full_architecture_2aod.json", True, 3, False),
]


def next_gate_stage(gates):
    """nxt[l][q] = first stage > l with a gate on q (absent if none)"""
    n = len(gates)
    nxt = [dict() for _ in range(n)]
    upcoming = dict()
    for l in range(n - 1, -1, -1):
        nxt[l] = dict(upcoming)
        for gate in gates[l]:
            for q in gate:
                upcoming[q] = l
    return nxt


def compile_with_holds(spec, circuit, dynamic, horizon, use_reuse):
    arch = Architecture(spec)
    arch.preprocessing()
    zac = ZAC()
    zac.parse_setting(dict(BASE, name=Path(circuit).stem, dynamic_placement=dynamic))
    zac.set_architecture(arch)
    with contextlib.redirect_stdout(io.StringIO()):
        zac.set_program(circuit)
        zac.qubit_mapping = []
        zac.scheduling()
        zac.collect_reuse_qubit()
        zac.place_qubit_initial()
        zac.place_qubit_intermedeiate()
    gates = zac.gate_scheduling
    n = len(gates)
    reuse = [set(s) if use_reuse else set() for s in zac.reuse_qubit]
    home = zac.qubit_mapping[0]
    nxt = next_gate_stage(gates)
    gate_at = [{q: g for g in gates[l] for q in g} for l in range(n)]

    placer = VertexMatchingPlacer(list(home))
    placer.architecture = arch
    stack = [home, initial_gate_layout(placer, home, gates)]
    running = dict()      # q -> (site, release)
    holds = []            # (q, l, release)
    taken_gates = set()   # (release, gate) that take back a held qubit
    keep_sets = []
    for l in range(n):
        G = stack[-1]
        for gate in gates[l]:
            if gate[0] in reuse[l] or gate[1] in reuse[l]:
                continue  # the site stays in use by a reused qubit
            for q in gate:
                release = nxt[l].get(q)
                if release is None or not l + 2 <= release <= l + 1 + horizon:
                    continue
                g2 = gate_at[release][q]
                partner = g2[0] if g2[1] == q else g2[1]
                if (release, tuple(g2)) in taken_gates or partner in reuse[release - 1]:
                    continue
                taken_gates.add((release, tuple(g2)))
                running[q] = (placer.site_of(G[q]), release)
                holds.append((q, l, release))
                break  # one held qubit per site
        S, G_next = placement_step(placer, gates, home, G, l, reuse[l], dynamic, held=running)
        keep_sets.append(reuse[l] | set(running))
        stack += [S] if G_next is None else [S, G_next]
        running = {q: v for q, v in running.items() if v[1] > l + 1}

    zac.qubit_mapping = stack
    zac.reuse_qubit = keep_sets
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        zac.route_qubit()
        zac.verify_scheduling(zac.gate_scheduling_idx)
    verifier_ok = "[Error]" not in out.getvalue()
    instructions = zac.result_json["instructions"]
    sim = Simulator()
    sim.set_arch_spec(spec)
    sim.list_instrcution = instructions
    sim.n_qubit = len(instructions[0]["init_locs"])
    with contextlib.redirect_stdout(io.StringIO()):
        fid = sim.simulate()
    return arch, zac, instructions, sim, fid, holds, verifier_ok


def check_router(arch, zac, instructions, holds):
    """Returns (errors, held idle qubit-stages, the simulator's idle count)."""
    gates = zac.gate_scheduling
    errors = []
    is_zone = lambda slm: arch.dict_SLM[slm].entanglement_id != -1  # noqa: E731
    site = lambda loc: (arch.entanglement_zone[arch.dict_SLM[loc[0]].entanglement_id][0], loc[1], loc[2])  # noqa: E731
    loc = {q: (s, r, c) for q, s, r, c in instructions[0]["init_locs"]}
    held_site = {(q, l): site(zac.qubit_mapping[2 * l + 1][q]) for q, l, _ in holds}
    done = 0          # Rydberg stages finished
    idle_expected = idle_seen = 0
    for inst in instructions[1:]:
        if inst["type"] == "rearrangeJob":
            for q in inst["aod_qubits"]:
                for hq, l, release in holds:
                    if hq == q and l + 1 <= done <= release:
                        errors.append(f"held qubit {q} (stages {l}->{release}) moved by job {inst['id']}")
            for q, s, r, c in inst["end_locs"]:
                loc[q] = (s, r, c)
            if len(set(loc.values())) != len(loc):
                errors.append(f"two atoms share a location after job {inst['id']}")
        elif inst["type"] == "rydberg":
            m = done
            in_zone = {q for q, x in loc.items() if is_zone(x[0])}
            gate_q = {q for g in gates[m] for q in g}
            idle = {q for q, l, release in holds if l < m < release}
            if in_zone != gate_q | idle:
                errors.append(f"stage {m}: zone has {sorted(in_zone - gate_q - idle)} extra, "
                              f"{sorted(gate_q | idle - in_zone)} missing")
            for g in gates[m]:
                if not (is_zone(loc[g[0]][0]) and is_zone(loc[g[1]][0]) and site(loc[g[0]]) == site(loc[g[1]])):
                    errors.append(f"stage {m}: gate {g} not on one site")
            for q, l, release in holds:
                if release == m and site(loc[q]) != held_site[(q, l)]:
                    errors.append(f"stage {m}: released qubit {q} not on its held site")
            idle_expected += len(idle)
            idle_seen += len(in_zone) - 2 * len(gates[m])
            done += 1
    return errors, idle_expected, idle_seen


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--quick", action="store_true", help="3 small circuits per configuration")
    ap.add_argument("--circuit", action="append", help="circuit stem(s) in benchmark/hpca (repeatable)")
    args = ap.parse_args()
    stems = args.circuit or (QUICK if args.quick else WITH_GAPS)
    circuits = [str(REPO / f"benchmark/hpca/{c}.qasm") for c in stems]
    total = failed = 0
    for name, spec_file, dynamic, horizon, use_reuse in CONFIGS:
        spec = json.load(open(REPO / "hardware_spec" / spec_file))
        print(f"\n{name} ({spec_file})")
        print(f"{'circuit':26s} {'ok':>3} {'holds':>6} {'idle q-stg':>10} {'F held':>8}")
        for circuit in circuits:
            arch, zac, instructions, sim, fid, holds, verifier_ok = compile_with_holds(spec, circuit, dynamic, horizon, use_reuse)
            errors, idle_expected, idle_seen = check_router(arch, zac, instructions, holds)
            note = ""
            if not holds and not use_reuse:
                note = "  (no hold possible: tests nothing)"
            if not verifier_ok:
                errors.append("verifier reported an error")
            if idle_seen != idle_expected:
                errors.append(f"simulator idle-in-zone count {idle_seen} vs {idle_expected} held")
            errors += compare(spec, arch, zac, instructions, sim, fid)["errors"]
            total += 1
            failed += bool(errors)
            # holds are forced wherever allowed, so F held is not a fair comparison with ZAC
            print(f"{Path(circuit).stem:26s} {'y' if not errors else 'N':>3} {len(holds):6d} {idle_expected:10d} "
                  f"{fid['cir_fidelity']:8.4f}{note}")
            for e in errors[:5]:
                print(f"    {e}")
            if len(errors) > 5:
                print(f"    ... {len(errors) - 5} more")
    print(f"\n{total - failed}/{total} pass")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
