"""Check that replay_placement reproduces ZAC's intermediate placement exactly from its reuse decisions.

Usage:
    .venv/bin/python scripts/check_placement_step.py [--quick]"""
import argparse
import contextlib
import copy
import io
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from zac.ds.architecture import Architecture  # noqa: E402
from zac.placer.vmplacer import VertexMatchingPlacer  # noqa: E402
from zac.reuse.new_reuse_function import replay_placement  # noqa: E402
from zac.zac import ZAC  # noqa: E402

BASE = {"dependency": True, "scheduling": "asap", "routing_strategy": "maximalis_sort",
        "use_window": True, "window_size": 1000, "reuse": True, "use_verifier": False}
ALL = sorted(str(p) for p in (REPO / "benchmark/hpca").glob("*.qasm"))
SMALL = [str(REPO / f"benchmark/hpca/{n}.qasm") for n in ("bv_n14_transpiled", "qft_n18_transpiled", "ising_n42")]

CONFIGS = [
    # name, arch spec, setting overrides, circuits
    ("full / trivial / dynamic / zac", "full_architecture.json",
     {"trivial_placement": True, "dynamic_placement": True}, ALL),
    ("full / trivial / static / zac", "full_architecture.json",
     {"trivial_placement": True, "dynamic_placement": False}, ALL),
    ("full / trivial / dynamic / murty k=5", "full_architecture.json",
     {"trivial_placement": True, "dynamic_placement": True, "reuse_policy": "lookahead",
      "reuse_options": {"murty": True, "k": 5}}, ALL),
    ("full / trivial / dynamic / murty, no hint", "full_architecture.json",
     {"trivial_placement": True, "dynamic_placement": True, "reuse_policy": "lookahead",
      "reuse_options": {"murty": True, "hint": "none"}}, ALL),
    ("small 2-zone / SA / dynamic / zac", "small_architecture_2Ryd.json",
     {"trivial_placement": False, "dynamic_placement": True}, SMALL),
]


def compile_placement(spec, setting, circuit):
    arch = Architecture(json.load(open(REPO / "hardware_spec" / spec)))
    arch.preprocessing()
    zac = ZAC()
    zac.parse_setting(dict(BASE, name=Path(circuit).stem, **setting))
    zac.set_architecture(arch)
    with contextlib.redirect_stdout(io.StringIO()):
        zac.set_program(circuit)
        zac.qubit_mapping = []
        zac.scheduling()
        zac.collect_reuse_qubit()
        upfront = copy.deepcopy(zac.reuse_qubit)
        zac.place_qubit_initial()
        zac.place_qubit_intermedeiate()
    # updated in place by the placement loop
    return arch, zac, upfront, [set(s) for s in zac.reuse_qubit], zac.qubit_mapping


def check(spec, setting, circuit):
    arch, zac, upfront, final, stack = compile_placement(spec, setting, circuit)
    hint_mode = setting.get("reuse_options", {}).get("hint", "upfront")
    n = len(zac.gate_scheduling)
    hints = [set(upfront[layer + 1]) if hint_mode == "upfront" and layer + 1 < n else set() for layer in range(n)]
    placer = VertexMatchingPlacer(copy.deepcopy(stack[0]))
    placer.architecture = arch
    replayed = replay_placement(placer, zac.gate_scheduling, stack[0], final, setting["dynamic_placement"], hints)
    if len(replayed) != len(stack):
        return f"stack length {len(replayed)} vs {len(stack)}"
    for k, (a, b) in enumerate(zip(replayed, stack)):
        if [tuple(x) for x in a] != [tuple(x) for x in b]:
            return f"layout {k} differs"
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--quick", action="store_true", help="3 small circuits per configuration")
    args = ap.parse_args()
    total = failed = 0
    for name, spec, setting, circuits in CONFIGS:
        circuits = SMALL if args.quick else circuits
        bad = []
        for circuit in circuits:
            err = check(spec, setting, circuit)
            total += 1
            if err:
                bad.append(f"{Path(circuit).stem}: {err}")
        failed += len(bad)
        print(f"{name:45s} {len(circuits) - len(bad):3d}/{len(circuits)} exact" + "".join(f"\n    {b}" for b in bad))
    print(f"\n{total - failed}/{total} exact")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
