"""Compile times of ZAC, the beam variants and ZAP on the ZAP benchmark (14 circuits).

Same setup as run_eval.py, but one compile at a time; reports the median over --repeats runs.

Usage: .venv/bin/python evaluation_zap/compile_time.py [--repeats 3] [--out zap14_compile_time]"""
import argparse
import json
import math
import statistics
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
import compilers  # noqa: E402
from run_eval import ALL_COMPILERS  # noqa: E402

DEFAULT = ["ZAC", "B8k5+Z", "B8k5+ZH0", "B8k5+ZH", "ZAP"]


def compile_once(name, label):
    if label == "ZAP":
        with tempfile.TemporaryDirectory() as work:
            return compilers.compile_zap(name, work)["runtime"]
    beam, k, zone_move, hold, crosstalk = ALL_COMPILERS[label]
    return compilers.compile_zac(name, beam, k, zone_move=zone_move, barrier=True, hold=hold,
                                 crosstalk=crosstalk)["runtime"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repeats", type=int, default=3)
    ap.add_argument("--out", default="zap14_compile_time")
    ap.add_argument("--compilers", nargs="+", default=DEFAULT, choices=list(ALL_COMPILERS))
    args = ap.parse_args()
    manifest = json.load(open(compilers.CIRCUITS / "manifest.json"))
    circuits = list(manifest)
    labels = list(args.compilers)
    for label in labels:  # warm-up
        compile_once(circuits[0], label)
    times = {l: {} for l in labels}
    for c in circuits:
        for l in labels:
            times[l][c] = [compile_once(c, l) for _ in range(args.repeats)]
            print(f"{c:16s} {l:9s} " + " ".join(f"{t:7.2f}" for t in times[l][c]), flush=True)
    med = {l: {c: statistics.median(times[l][c]) for c in circuits} for l in labels}
    ref = labels[0]
    ratio = {l: {c: med[l][c] / med[ref][c] for c in circuits} for l in labels}
    res = HERE / "results"
    json.dump({"repeats": args.repeats, "compilers": labels, "times": times, "median": med, "ratio": ratio},
              open(res / f"{args.out}.json", "w"), indent=1)
    rows = [f"Compile time, s (median of {args.repeats}, one compile at a time); ratio to {ref}.\n",
            "| circuit | " + " | ".join(f"{l} s" for l in labels) + " | " + " | ".join(f"{l} / {ref}" for l in labels[1:]) + " |",
            "|---" * (1 + 2 * len(labels) - 1) + "|"]
    for c in circuits:
        rows.append(f"| {c} | " + " | ".join(f"{med[l][c]:.3f}" for l in labels) + " | "
                    + " | ".join(f"{ratio[l][c]:.2f}" for l in labels[1:]) + " |")
    rows.append("| **total s** | " + " | ".join(f"**{sum(med[l].values()):.2f}**" for l in labels) + " |"
                + " |" * (len(labels) - 1))
    rows.append("| **arith. mean ratio** | " + " |" * len(labels) + " "
                + " | ".join(f"**{statistics.mean(ratio[l].values()):.2f}**" for l in labels[1:]) + " |")
    rows.append("| **geomean ratio** | " + " |" * len(labels) + " "
                + " | ".join(f"**{math.exp(statistics.mean(map(math.log, ratio[l].values()))):.2f}**" for l in labels[1:]) + " |")
    (res / f"{args.out}.md").write_text("\n".join(rows) + "\n")
    print("\n".join(rows))


if __name__ == "__main__":
    main()
