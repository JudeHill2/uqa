"""Compare ZAC, the beam search and ZAP on the ZAP benchmark (or the surface codes, --bench ftqc).

Every result is scored with common_eval.py under the ZAC and ZAP hardware models, with and without
crosstalk, and with and without ZAC's final return to storage. Checks that each model reproduces its
own simulator, that the ZAC verifier passes and that all compilers see the same gate counts.

Run prepare_circuits.py first. Writes evaluation_zap/results/<out>.json and <out>.md.

Usage: .venv/bin/python evaluation_zap/run_eval.py [--bench zap14|ftqc] [--jobs 10] [--out NAME]
           [--no-barrier] [--compilers ZAC B8k5 B8k5+Z ZAP]"""
import argparse
import contextlib
import io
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

# label -> (beam, k, zone_move, hold, crosstalk term)
# +Z: zone moves; +ZH: zone moves and holds, with crosstalk in the beam's cost; +ZH0: without it
ALL_COMPILERS = {"ZAC": (None, None, False, 0, False), "B8k5": (8, 5, False, 0, False),
                 "B8k5+Z": (8, 5, True, 0, False), "B8k5+ZH": (8, 5, True, 1, True),
                 "B8k5+ZH0": (8, 5, True, 1, False),
                 "B16k10": (16, 10, False, 0, False), "B16k10+Z": (16, 10, True, 0, False),
                 # wider beam, longer holds
                 "B16k10+ZH": (16, 10, True, 1, True), "B16k10+ZH0": (16, 10, True, 1, False),
                 "B8k5+ZH-h2": (8, 5, True, 2, True), "B8k5+ZH0-h2": (8, 5, True, 2, False),
                 "ZAP": (None, None, False, 0, False)}
DEFAULT_COMPILERS = ["ZAC", "B8k5", "B8k5+Z", "ZAP"]
SETTINGS = [("zac", False), ("zac", True), ("zap", False), ("zap", True)]
ACCOUNTINGS = [("in_place", False), ("final_return", True)]   # name, common_eval final_return


def job(name, label, beam, k, zone_move, hold, crosstalk, barrier, bench="zap14"):
    compilers.configure(bench)
    if label == "ZAP":
        with tempfile.TemporaryDirectory() as work:
            c = compilers.compile_zap(name, work)
        check = {"native_fidelity": c["native"]["fidelity"]}
    else:
        c = compilers.compile_zac(name, beam, k, zone_move=zone_move, barrier=barrier, hold=hold, crosstalk=crosstalk)
        from zac.simulator.simulator import Simulator
        sim = Simulator()
        sim.set_arch_spec(json.load(open(compilers.ZAC_SPEC)))
        sim.list_instrcution = c["instructions"]
        sim.n_qubit = c["n_qubit"]
        with contextlib.redirect_stdout(io.StringIO()):
            check = {"native_fidelity": sim.simulate()["cir_fidelity"]}
    c.pop("instructions")
    scores = {acct: {f"{m}/{'xt' if x else 'noxt'}": common_eval.evaluate(c, m, x, final_return=ret)
                     for m, x in SETTINGS} for acct, ret in ACCOUNTINGS}
    # each model must reproduce its own simulator
    own = scores["final_return"]["zap/xt"] if label == "ZAP" else scores["final_return"]["zac/noxt"]
    check["native_fidelity"] = float(check["native_fidelity"])
    check["reproduces_native"] = bool(abs(own["fidelity"] - check["native_fidelity"]) < 1e-9)
    return {"circuit": name, "compiler": label, "runtime": c["runtime"], "n_qubit": c["n_qubit"],
            "verifier_errors": c.get("verifier_errors"), "verifier_passes": c.get("verifier_passes"),
            "n_zone_moves": c.get("n_zone_moves", 0), "n_tail_transfers": c.get("n_tail_transfers", 0),
            "scores": scores, "check": check, "trace": c["trace"]}


def geomean(xs):
    return math.exp(sum(math.log(x) for x in xs) / len(xs))


def tables(rows, manifest, labels):
    by = {(r["circuit"], r["compiler"]): r for r in rows}
    circuits = list(manifest)
    out = []
    for acct, _ in ACCOUNTINGS:
        out.append(f"\n## Accounting: {acct}"
                   + (" (no final return to storage; fair rule)" if acct == "in_place" else " (ZAC's final return charged)"))
        out += score_tables(by, circuits, labels, acct)
    out.append("\n### Counts (identical in every model)\n")
    out.append("Transfers under in_place (tail = ZAC's final return, excluded there); zone moves = qubits moved zone-to-zone.\n")
    out.append("| circuit | qubits | 1Q | 2Q | " + " | ".join(f"transfers {l}" for l in labels) + " | "
               + " | ".join(f"tail {l}" for l in labels if l != "ZAP") + " | "
               + " | ".join(f"zone moves {l}" for l in labels if l != "ZAP") + " | "
               + " | ".join(f"idle-in-zone {l}" for l in labels) + " | " + " | ".join(f"compile s {l}" for l in labels) + " |")
    n_zac = sum(1 for l in labels if l != "ZAP")
    out.append("|---" * (4 + 3 * len(labels) + 2 * n_zac) + "|")
    for c in circuits:
        s = {l: by[(c, l)]["scores"]["in_place"]["zac/xt"] for l in labels}
        out.append(f"| {c} | {manifest[c]['n_qubit']} | {s[labels[0]]['n_1q']} | {s[labels[0]]['n_2q']} | "
                   + " | ".join(str(s[l]["n_transfer"]) for l in labels) + " | "
                   + " | ".join(str(by[(c, l)]["n_tail_transfers"]) for l in labels if l != "ZAP") + " | "
                   + " | ".join(str(by[(c, l)]["n_zone_moves"]) for l in labels if l != "ZAP") + " | "
                   + " | ".join(str(s[l]["n_xtalk"]) for l in labels) + " | "
                   + " | ".join(f"{by[(c, l)]['runtime']:.2f}" for l in labels) + " |")
    return "\n".join(out)


def score_tables(by, circuits, labels, acct):
    out = []
    ref = labels[0]
    for m, x in SETTINGS:
        key = f"{m}/{'xt' if x else 'noxt'}"
        out.append(f"\n### {m.upper()} hardware model, crosstalk {'on' if x else 'off'} ({acct})\n")
        out.append(f"Fidelity, and ratio to {ref}; duration in ms.\n")
        out.append(f"| circuit | {ref} F | " + " | ".join(f"{l} / {ref}" for l in labels[1:]) + " | best | "
                   + " | ".join(f"dur {l}" for l in labels) + " |")
        out.append("|---" * (3 + len(labels) - 1 + len(labels)) + "|")
        ratios = {l: [] for l in labels[1:]}
        wins = {l: 0 for l in labels}
        for c in circuits:
            f = {l: by[(c, l)]["scores"][acct][key]["fidelity"] for l in labels}
            best = max(labels, key=lambda l: f[l])
            wins[best] += 1
            for l in labels[1:]:
                ratios[l].append(f[l] / f[ref])
            out.append(f"| {c} | {f[ref]:.4f} | " + " | ".join(f"{f[l] / f[ref]:.3f}" for l in labels[1:])
                       + f" | {best} | " + " | ".join(f"{by[(c, l)]['scores'][acct][key]['duration'] / 1e3:.2f}" for l in labels) + " |")
        out.append("| **geomean** | | " + " | ".join(f"**{geomean(ratios[l]):.3f}**" for l in labels[1:])
                   + " | | " + " | ".join("" for _ in labels) + " |")
        out.append("\nBest compiler per circuit: " + ", ".join(f"{l} {wins[l]}" for l in labels))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--jobs", type=int, default=10)
    ap.add_argument("--out", default="zap_comparison_v2")
    ap.add_argument("--no-barrier", action="store_true", help="ZAC/beam without rydberg_barrier")
    ap.add_argument("--bench", default="zap14", choices=list(compilers.BENCHES),
                    help="zap14: the ZAP paper's circuits on ZAP's default.json; ftqc: the surface codes on scale_to_100.json")
    ap.add_argument("--compilers", nargs="+", default=DEFAULT_COMPILERS, choices=list(ALL_COMPILERS))
    args = ap.parse_args()
    barrier = not args.no_barrier
    labels = list(args.compilers)
    compilers.configure(args.bench)
    manifest = json.load(open(compilers.CIRCUITS / "manifest.json"))
    with ProcessPoolExecutor(args.jobs) as pool:
        futures = [pool.submit(job, name, label, *ALL_COMPILERS[label], barrier, args.bench) for name in manifest for label in labels]
        rows = [f.result() for f in futures]

    problems = []
    for r in rows:
        tag = f"{r['circuit']} {r['compiler']}"
        if not r["check"]["reproduces_native"]:
            problems.append(f"{tag}: common evaluator does not reproduce the native simulator")
        if r["compiler"] != "ZAP" and (r["verifier_errors"] or r["verifier_passes"] < 2):
            problems.append(f"{tag}: ZAC verifier {r['verifier_errors']} errors, {r['verifier_passes']} passes")
        s = r["scores"]["in_place"]["zac/xt"]
        m = manifest[r["circuit"]]
        if (s["n_1q"], s["n_2q"]) != (m["n_1q"], m["n_2q"]):
            problems.append(f"{tag}: gate counts {s['n_1q']}/{s['n_2q']} != circuit {m['n_1q']}/{m['n_2q']}")

    res = HERE / "results"
    res.mkdir(exist_ok=True)
    json.dump({"bench": args.bench, "zac_spec": compilers.ZAC_SPEC.name, "zap_arch": compilers.ZAP_ARCH.name,
               "compilers": {l: ALL_COMPILERS[l] for l in labels}, "settings": SETTINGS,
               "accountings": ACCOUNTINGS, "rydberg_barrier": barrier, "params": common_eval.P, "rows": rows},
              open(res / f"{args.out}.json", "w"), indent=1)
    text = (f"Benchmark: {args.bench} (ZAC spec {compilers.ZAC_SPEC.name}, ZAP architecture {compilers.ZAP_ARCH.name})\n"
            f"Rydberg barrier for ZAC/beam: {'on' if barrier else 'off'}\n" + tables(rows, manifest, labels))
    text += "\n\n### Checks\n\n" + ("\n".join(f"- {p}" for p in problems) if problems else
                                     "- all checks pass (native simulators reproduced, verifier, gate counts)")
    (res / f"{args.out}.md").write_text(text + "\n")
    print(text)


if __name__ == "__main__":
    main()
