"""Parity figure: reproduced results vs the authors' saved results (result/zac/).

Run run_all.sh first. Usage: .venv/bin/python reproduction_run/plot.py"""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

HERE = Path(__file__).resolve().parent
REF, NEW, OUT = HERE.parent / "result/zac", HERE / "result/zac", HERE / "figures"
TEXT, TEXT2, GRID = "#191919", "#666666", "#e6e6e6"
GROUPS = [("aod", "AOD count (2, 3, 4 AODs)", "#257de0", "o", 34),
          ("tech", "Compiler ablation (1 AOD)", "#f47230", "D", 17),
          ("zone", "One vs two entanglement zones", "#00b894", "s", 42)]
PANELS = [("cir_fidelity", 1, "Circuit fidelity", (1e-7, 2)),
          ("cir_duration", 1e-3, "Circuit duration (ms)", (0.5, 400))]

plt.rcParams.update({"font.size": 9, "axes.edgecolor": TEXT2, "axes.labelcolor": TEXT, "xtick.color": TEXT2,
                     "ytick.color": TEXT2, "text.color": TEXT, "axes.spines.top": False,
                     "axes.spines.right": False, "legend.frameon": False})


def load_pairs():
    """[(group, reference fidelity dict, reproduced fidelity dict, schedules identical)]"""
    pairs = []
    for ref in sorted(REF.glob("*_eval/**/fidelity/*_fidelity.json")):
        rel = ref.relative_to(REF)
        new = NEW / rel
        group = "tech" if rel.parts[0] == "tech_eval" else "zone" if rel.parts[1] == "zone" else "aod"
        code = [json.loads((f.parent.parent / "code" / f.name.replace("_fidelity", "_code")).read_text())
                ["instructions"] for f in (ref, new)]
        pairs.append((group, json.loads(ref.read_text()), json.loads(new.read_text()), code[0] == code[1]))
    return pairs


def main():
    pairs = load_pairs()
    n = len(pairs)
    print(f"{n} results: {sum(s for *_, s in pairs)} identical schedules, "
          f"{sum(r == q for _, r, q, _ in pairs)} with every fidelity field identical")
    fig, axes = plt.subplots(1, 2, figsize=(6.4, 3.75))
    for ax, (field, scale, label, lim) in zip(axes, PANELS):
        ax.plot(lim, lim, color=TEXT2, linewidth=0.8, zorder=1)
        for key, name, colour, marker, size in GROUPS:
            pts = [(r[field] * scale, q[field] * scale) for g, r, q, _ in pairs if g == key]
            ax.scatter(*zip(*pts), s=size, marker=marker, facecolor=colour, edgecolor="white", linewidth=0.6,
                       label=f"{name}, n = {len(pts)}", zorder=2)
        same = sum(r[field] == q[field] for _, r, q, _ in pairs)
        worst = max(abs(q[field] / r[field] - 1) for _, r, q, _ in pairs)
        ax.text(0.05, 0.95, f"{same} / {n} identical\nlargest difference: {worst:g}", transform=ax.transAxes,
                va="top", fontsize=8.5, linespacing=1.4)
        ax.set(xscale="log", yscale="log", xlim=lim, ylim=lim, aspect="equal", title=label,
               xlabel="ZAC authors' saved result", ylabel="Our reproduction")
        ax.title.set_fontsize(10)
        ax.set_yticks(ax.get_xticks())
        ax.minorticks_off()
        ax.set(xlim=lim, ylim=lim)
        ax.grid(color=GRID, linewidth=0.8)
        ax.set_axisbelow(True)
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="lower center", ncol=2, fontsize=8, handletextpad=0.3, columnspacing=1.5)
    fig.tight_layout(rect=(0, 0.12, 1, 1), w_pad=2)
    OUT.mkdir(exist_ok=True)
    for ext in ("pdf", "png"):
        fig.savefig(OUT / f"reproduction_parity.{ext}", dpi=200)


if __name__ == "__main__":
    main()
