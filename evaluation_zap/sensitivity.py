"""Sensitivity of the beam search (B8k5+ZH) / ZAP fidelity ratio to crosstalk and transfer error.

Both compilers are re-run at every grid point with that point's f_idle and f_tr in their cost
models, and scored at the same values with crosstalk on. Setup as run_eval.py. The default point must
reproduce evaluation_final/results/final_zap14_main.json.

Usage: .venv/bin/python evaluation_zap/sensitivity.py [--jobs 11] [--out zap14_sensitivity_xt_transfer]"""
import argparse
import json
import math
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
import common_eval  # noqa: E402
import compilers  # noqa: E402

F2 = 0.995
E_IDLE = [1e-4, 2.5e-4, 5e-4, 1e-3, None, 5e-3, 1e-2]   # 1 - f_idle; None = default (1 - F2)/2 = 2.5e-3
E_TR = [1e-4, 2.5e-4, 5e-4, None, 2.5e-3, 5e-3]          # 1 - f_tr; None = default 1e-3
DEFAULT_F_IDLE, DEFAULT_F_TR = 1 - (1 - F2) / 2, 0.999   # as in the simulators
MODELS = ["zac", "zap"]


def f_idle_of(e):
    return DEFAULT_F_IDLE if e is None else 1 - e


def f_tr_of(e):
    return DEFAULT_F_TR if e is None else 1 - e


def job(name, label, f_idle, f_tr):
    common_eval.P["f_idle"], common_eval.P["f_tr"] = f_idle, f_tr
    with tempfile.TemporaryDirectory() as work:
        if label == "ZAP":
            c = compilers.compile_zap(name, work, f_tr=f_tr, f_idle=f_idle)
        else:
            spec = json.load(open(compilers.BENCHES["zap14"][1]))
            spec["operation_fidelity"]["atom_transfer"] = f_tr
            spec["operation_fidelity"]["idle_crosstalk"] = f_idle
            path = Path(work) / "spec.json"
            path.write_text(json.dumps(spec))
            compilers.ZAC_SPEC = path
            c = compilers.compile_zac(name, 8, 5, zone_move=True, barrier=True, hold=1, crosstalk=True)
    scores = {m: common_eval.evaluate(c, m, True, final_return=False) for m in MODELS}
    return {"circuit": name, "compiler": label, "f_idle": f_idle, "f_tr": f_tr, "runtime": c["runtime"],
            "verifier_errors": c.get("verifier_errors"),
            "fidelity": {m: s["fidelity"] for m, s in scores.items()},
            "n_transfer": scores["zac"]["n_transfer"], "n_xtalk": scores["zac"]["n_xtalk"]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--jobs", type=int, default=11)
    ap.add_argument("--out", default="zap14_sensitivity_xt_transfer")
    args = ap.parse_args()
    compilers.configure("zap14")
    circuits = list(json.load(open(compilers.CIRCUITS / "manifest.json")))
    points = [(f_idle_of(ei), f_tr_of(et)) for ei in E_IDLE for et in E_TR]
    with ProcessPoolExecutor(args.jobs) as pool:
        futures = [pool.submit(job, c, l, fi, ft) for fi, ft in points for c in circuits for l in ("B8k5+ZH", "ZAP")]
        rows = [f.result() for f in futures]

    by = {(r["f_idle"], r["f_tr"], r["circuit"], r["compiler"]): r for r in rows}
    grid = {m: [[math.exp(sum(math.log(by[(fi, ft, c, "B8k5+ZH")]["fidelity"][m] / by[(fi, ft, c, "ZAP")]["fidelity"][m])
                              for c in circuits) / len(circuits))
                 for ft in map(f_tr_of, E_TR)] for fi in map(f_idle_of, E_IDLE)] for m in MODELS}

    # the default point must reproduce the main run
    ref = {(r["circuit"], r["compiler"]): r for r in
           json.load(open(HERE.parent / "evaluation_final" / "results" / "final_zap14_main.json"))["rows"]}
    problems = []
    for c in circuits:
        for l in ("B8k5+ZH", "ZAP"):
            r = by[(DEFAULT_F_IDLE, DEFAULT_F_TR, c, l)]
            for m in MODELS:
                want = ref[(c, l)]["scores"]["in_place"][f"{m}/xt"]["fidelity"]
                if abs(r["fidelity"][m] - want) > 1e-12 * want:
                    problems.append(f"default point {c} {l} {m}: {r['fidelity'][m]:.6g} != final {want:.6g}")
    problems += [f"{r['circuit']} {r['compiler']} f_idle {r['f_idle']} f_tr {r['f_tr']}: verifier {r['verifier_errors']} errors"
                 for r in rows if r["verifier_errors"]]

    res = HERE / "results"
    json.dump({"f2": F2, "e_idle": [1 - f_idle_of(e) for e in E_IDLE], "e_tr": [1 - f_tr_of(e) for e in E_TR],
               "default": {"f_idle": DEFAULT_F_IDLE, "f_tr": DEFAULT_F_TR}, "grid_geomean_ratio": grid,
               "problems": problems, "rows": rows}, open(res / f"{args.out}.json", "w"), indent=1)
    out = ["B8k5+ZH / ZAP, geomean over the 14 circuits, in place, crosstalk on; both recompiled at every point.\n"]
    for m in MODELS:
        out.append(f"\n### {m.upper()} hardware model\n")
        out.append("| 1 - f_idle \\ 1 - f_tr | " + " | ".join(f"{1 - f_tr_of(e):.2g}" for e in E_TR) + " |")
        out.append("|---" * (1 + len(E_TR)) + "|")
        for i, ei in enumerate(E_IDLE):
            out.append(f"| {1 - f_idle_of(ei):.2g} | " + " | ".join(
                (f"**{v:.3f}**" if (ei is None and et is None) else f"{v:.3f}") for v, et in zip(grid[m][i], E_TR)) + " |")
    out.append("\nBold: the default point (f_idle 0.9975, f_tr 0.999).")
    out.append("\n### Checks\n\n" + ("\n".join(f"- {p}" for p in problems) if problems else
                                     "- default point reproduces final_zap14_main exactly; verifier passes everywhere"))
    (res / f"{args.out}.md").write_text("\n".join(out) + "\n")
    print("\n".join(out))


if __name__ == "__main__":
    main()
