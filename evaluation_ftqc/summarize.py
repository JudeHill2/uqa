"""Summarise a scripts/beam_sweep.py run on the surface-code circuits.

Per circuit and config: fidelity ratio to ZAC, QEC cycle time (duration / rounds), atom transfers,
reuse decisions on data / ancilla qubits and compile time.

Usage: .venv/bin/python evaluation_ftqc/summarize.py RESULTS.json"""
import json
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent


def main(path):
    sweep = json.load(open(path))
    manifest = json.load(open(HERE / "circuits" / "manifest.json"))
    spec = json.load(open(REPO / "hardware_spec" / sweep["spec"]))
    ln_f = -math.log(spec["operation_fidelity"]["atom_transfer"])
    rows = [r for r in sweep["rows"] if "error" not in r]
    for r in sweep["rows"]:
        if "error" in r:
            print(f"ERROR {r['circuit']} B{r['B']}k{r['k']}: {r['error']}")
    by = {(r["circuit"], r["B"], r["k"]): r for r in rows}
    configs = sorted({(r["B"], r["k"]) for r in rows if r["B"] is not None}, key=lambda c: (c[1], c[0]))
    print(f"spec {sweep['spec']}, {'dynamic' if sweep['dynamic'] else 'static'} placement")
    for name in sorted({r["circuit"] for r in rows}, key=lambda n: (manifest[n]["distance"], manifest[n]["rounds"])):
        info = manifest[name]
        anc = set(info["ancilla"])
        ref = by.get((name, None, None))
        print(f"\n{name}: d={info['distance']}, {info['rounds']} rounds, {info['n_qubit']} qubits "
              f"({info['n_data']} data, {info['n_ancilla']} ancilla), {info['n_cx']} CX")
        print(f"  {'config':8s} {'F':>9s} {'F ratio':>8s} {'cycle us':>9s} {'transfers':>9s} "
              f"{'reuse d/a':>10s} {'compile s':>9s} {'verifier':>8s}")
        for B, k in [(None, None)] + configs:
            r = by.get((name, B, k))
            if r is None:
                continue
            n_anc = sum(1 for s in r["reuse_sets"] for q in s if q in anc)
            n_data = r["n_reuse"] - n_anc
            ok = "ok" if r["verifier_errors"] == 0 and r["verifier_passes"] >= 2 else "FAIL"
            ratio = r["fidelity"] / ref["fidelity"] if ref else float("nan")
            label = "ZAC" if B is None else f"B{B}k{k}"
            print(f"  {label:8s} {r['fidelity']:9.5f} {ratio:8.4f} {r['duration'] / info['rounds']:9.0f} "
                  f"{r['ln_tr'] / ln_f:9.0f} {f'{n_data}/{n_anc}':>10s} {r['runtime']:9.1f} {ok:>8s}")


if __name__ == "__main__":
    main(sys.argv[1])
