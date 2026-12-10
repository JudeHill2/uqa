"""Figures comparing our re-run of ZAC with the paper -> ../figures/{fig_repro,paper_reproduction}

Usage: .venv/bin/python reproduction_run/paper/plot.py"""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from run import HERE, compare  # noqa: E402

OUT = HERE.parent / "figures"
BLUE, ORANGE, GREEN = "#257de0", "#f47230", "#00b894"
TEXT, TEXT2, GRID = "#191919", "#666666", "#e6e6e6"
ABLATION, AOD = ("vanilla", "dynPlace", "dynPlace+reuse", "zac"), ("2aod", "3aod", "4aod")

plt.rcParams.update({"font.size": 9, "axes.edgecolor": TEXT2, "axes.labelcolor": TEXT, "xtick.color": TEXT2,
                     "ytick.color": TEXT2, "text.color": TEXT, "axes.spines.top": False,
                     "axes.spines.right": False, "legend.frameon": False})


def parity(ax, groups, lim, ticks, title):
    ax.plot(lim, lim, color=TEXT2, linewidth=0.8, zorder=1)
    for label, rows, colour, marker, size in groups:
        ax.scatter([r[2] for r in rows], [r[3] for r in rows], s=size, marker=marker, facecolor=colour,
                   edgecolor="white", linewidth=0.6, label=label, zorder=2)
    rows = [r for g in groups for r in g[1]]
    ax.text(0.05, 0.95, f"{sum(r[-1] for r in rows)} / {len(rows)} match", transform=ax.transAxes, va="top")
    ax.set(xscale="log", yscale="log", xlim=lim, ylim=lim, aspect="equal", xlabel="ZAC paper", ylabel="Our re-run")
    ax.set_title(title, fontsize=10)
    for a in (ax.xaxis, ax.yaxis):
        a.set_major_locator(matplotlib.ticker.FixedLocator(ticks))
        a.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:g}"))
        a.set_minor_locator(matplotlib.ticker.NullLocator())
    ax.grid(color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    ax.legend(loc="lower right", fontsize=8, handletextpad=0.2)


def column_figure(rows):
    """Paper (open markers) and re-run (filled) for the Vanilla and full ZAC settings."""
    plt.rcParams.update({"font.size": 7, "axes.linewidth": 0.6, "xtick.major.width": 0.6, "ytick.major.width": 0.6,
                         "xtick.major.size": 2, "ytick.major.size": 2})
    paper = json.loads((HERE / "paper_values.json").read_text())["values"]
    circuits = [c for c in paper["zac"] if c != "GMean"]
    fig, ax = plt.subplots(figsize=(86 / 25.4, 42 / 25.4))
    for key, name, colour, marker, dx in (("vanilla", "Vanilla", ORANGE, "s", -0.2), ("zac", "ZAC", BLUE, "o", 0.2)):
        ours = {r[1]: r[3] for r in rows if r[0] == key}
        x = [i + dx for i in range(len(circuits))]
        ax.scatter(x, [paper[key][c] for c in circuits], s=15, marker=marker, facecolor="none", edgecolor=colour,
                   linewidth=0.8, label=f"{name}, paper", zorder=2)
        ax.scatter(x, [ours[c] for c in circuits], s=3, marker=marker, facecolor=TEXT, linewidth=0,
                   label=f"{name}, ours", zorder=3)
    ax.set(yscale="log", ylim=(0.003, 1.4), xlim=(-0.6, len(circuits) - 0.4))
    ax.set_ylabel("Circuit fidelity", labelpad=1)
    ax.set_xticks(range(len(circuits)), circuits, rotation=50, ha="right", rotation_mode="anchor", fontsize=6)
    ax.tick_params(pad=1.5)
    ax.yaxis.set_major_locator(matplotlib.ticker.FixedLocator([0.01, 0.1, 1]))
    ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:g}"))
    ax.yaxis.set_minor_locator(matplotlib.ticker.NullLocator())
    ax.grid(axis="y", color=GRID, linewidth=0.5)
    ax.set_axisbelow(True)
    ax.legend(loc="lower left", ncol=2, fontsize=6, handletextpad=0.1, columnspacing=0.8, labelspacing=0.3,
              borderaxespad=0.2)
    fig.subplots_adjust(left=0.125, right=0.995, top=0.975, bottom=0.355)
    for ext in ("pdf", "png"):
        fig.savefig(OUT / f"fig_repro.{ext}", dpi=400)


def main():
    old, new = (compare(json.loads((HERE / f"reproduced_values_qiskit{v}.json").read_text()))
                for v in ("1.1.2", "1.2.4"))
    fig = plt.figure(figsize=(6.4, 6.3))
    grid = fig.add_gridspec(2, 2, height_ratios=(1.15, 1))
    parity(fig.add_subplot(grid[0, 0]),
           [("AOD count (2, 3, 4)", [r for r in old if r[0] in AOD], BLUE, "o", 34),
            ("Ablation (1 AOD)", [r for r in old if r[0] in ABLATION], ORANGE, "D", 17)],
           (0.003, 1.3), (0.01, 0.1, 1), "Circuit fidelity")
    parity(fig.add_subplot(grid[0, 1]), [("ZAC (1 AOD)", [r for r in old if r[0] == "zac_duration"], GREEN, "s", 26)],
           (3, 50), (5, 10, 20, 40), "Circuit duration (ms)")

    ax = fig.add_subplot(grid[1, :])
    circuits = list(dict.fromkeys(r[1] for r in old))
    for rows, colour, marker, dx, label in ((new, ORANGE, "D", 0.17, "Qiskit 1.2.4 (stated in the paper)"),
                                            (old, BLUE, "o", -0.17, "Qiskit 1.1.2 (our reproduction)")):
        pts = [(circuits.index(r[1]) + dx, max(abs(r[3] / r[2] - 1), 1e-10)) for r in rows if r[0] != "zac_duration"]
        ax.scatter(*zip(*pts), s=20 if marker == "o" else 14, marker=marker, facecolor=colour, edgecolor="white",
                   linewidth=0.4, label=label, zorder=2, clip_on=False)
    ax.set(yscale="log", ylim=(1e-10, 3e-2), xlim=(-0.6, len(circuits) - 0.4),
           ylabel="Relative difference\nfrom the paper")
    ax.set_title("Fidelity difference per circuit, all 7 settings", fontsize=10)
    ax.set_xticks(range(len(circuits)), circuits, rotation=45, ha="right", rotation_mode="anchor", fontsize=8)
    ax.yaxis.set_major_locator(matplotlib.ticker.FixedLocator([1e-10, 1e-8, 1e-6, 1e-4, 1e-2]))
    ax.yaxis.set_minor_locator(matplotlib.ticker.NullLocator())
    ax.grid(axis="y", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    ax.legend(loc="upper left", bbox_to_anchor=(0, 0.8), fontsize=8, handletextpad=0.2)
    fig.tight_layout(h_pad=1.5)
    OUT.mkdir(exist_ok=True)
    for ext in ("pdf", "png"):
        fig.savefig(OUT / f"paper_reproduction.{ext}", dpi=200)
    column_figure(old)


if __name__ == "__main__":
    main()
