"""Figures from evaluation_final/results and evaluation_zap/results -> evaluation_final/figures.

Labels: B8k5 = beam search (B = 8, k = 5), +Z = zone moves, +ZH / +ZH0 = zone moves and holds with /
without crosstalk in the beam's cost.

Usage: .venv/bin/python evaluation_final/plot.py"""
import json
import math
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.ticker import FixedLocator, NullLocator  # noqa: E402

HERE = Path(__file__).resolve().parent
R = HERE / "results"
OUT = HERE / "figures"
SERIES = ["#257de0", "#f47230", "#00b894"]
TEXT, TEXT2, GRID = "#191919", "#666666", "#e6e6e6"

plt.rcParams.update({"font.size": 9, "axes.edgecolor": TEXT2, "axes.labelcolor": TEXT, "xtick.color": TEXT2,
                     "ytick.color": TEXT2, "text.color": TEXT, "axes.spines.top": False,
                     "axes.spines.right": False, "legend.frameon": False})


def gmean(xs):
    return math.exp(sum(map(math.log, xs)) / len(xs))


def sweep_ratios(name, field="fidelity"):
    """Fidelity relative to ZAC per circuit; field "fidelity_xt" includes crosstalk."""
    d = json.load(open(R / f"{name}.json"))
    zac = {r["circuit"]: r[field] for r in d["rows"] if r["B"] is None}
    return {r["circuit"]: r[field] / zac[r["circuit"]] for r in d["rows"] if r["B"] is not None}


def log_axis(ax, lo, hi, axis="x"):
    cand = (0.95, 1.0, 1.05, 1.1, 1.2, 1.5, 2.0, 3.0) if hi < 1.6 else (1.0, 1.2, 1.5, 2.0, 3.0)
    ticks = [t for t in cand if lo <= t <= hi]
    getattr(ax, f"set_{axis}scale")("log")
    getattr(ax, f"set_{axis}lim")(lo, hi)
    a = getattr(ax, f"{axis}axis")
    a.set_major_locator(FixedLocator(ticks))
    a.set_minor_locator(NullLocator())
    a.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:g}×"))
    ax.grid(axis=axis, color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)


def ablation(prefix, configs, title, fname, height_per=0.36, field="fidelity", xlabel="fidelity / ZAC"):
    """Horizontal grouped bars, one group per circuit plus the geomean."""
    data = {label: sweep_ratios(f"{prefix}_{suffix}", field) for label, suffix in configs}
    circuits = sorted(next(iter(data.values())), key=lambda c: data[configs[-1][0]][c])
    groups = circuits + ["geomean"]
    for label in data:
        data[label]["geomean"] = gmean([data[label][c] for c in circuits])
    n = len(configs)
    fig, ax = plt.subplots(figsize=(6.4, 0.9 + height_per * len(groups)))
    bar = 0.8 / n
    hi = max(max(v.values()) for v in data.values())
    lo = min(0.97, min(min(v.values()) for v in data.values()) / 1.01)
    for i, (label, _) in enumerate(configs):
        ys = [g + 0.4 - bar * (i + 0.5) for g in range(len(groups))]
        vals = [data[label][c] for c in groups]
        ax.barh(ys, [v - 1 for v in vals], left=1, height=bar, color=SERIES[i], edgecolor="white",
                linewidth=0.8, label=label)
        # label the geomean and the last config
        for y, v, c in zip(ys, vals, groups):
            if c == "geomean" or i == n - 1:
                ax.text(max(v, 1) * 1.006, y, f"{v:.3f}", va="center", fontsize=7,
                        color=TEXT if c == "geomean" else TEXT2, fontweight="bold" if c == "geomean" else None)
    ax.axvline(1, color=TEXT2, linewidth=1)
    ax.set_yticks(range(len(groups)))
    ax.set_yticklabels([c.replace("_transpiled", "") for c in groups])
    ax.get_yticklabels()[-1].set_fontweight("bold")
    ax.tick_params(axis="y", length=0)
    log_axis(ax, lo, hi * 1.12, "x")
    ax.set_xlabel(f"{xlabel} (log scale; ZAC = 1×)")
    ax.set_title(title, loc="left", fontsize=10)
    ax.legend(loc="lower right", fontsize=8)
    fig.tight_layout()
    for ext in ("pdf", "png"):
        fig.savefig(OUT / f"{fname}.{ext}", dpi=200)
    plt.close(fig)


ZAP14_MODELS = [("zac/noxt", "ZAC model\nno crosstalk", "B8k5+ZH0"), ("zac/xt", "ZAC model\ncrosstalk", "B8k5+ZH"),
                ("zap/noxt", "ZAP model\nno crosstalk", "B8k5+ZH0"), ("zap/xt", "ZAP model\ncrosstalk", "B8k5+ZH")]
# each simulator as published: ZAC's without crosstalk, ZAP's with
ZAP14_NATIVE = [("zac/noxt", "ZAC model", "B8k5+ZH0"), ("zap/xt", "ZAP model", "B8k5+ZH")]


def zap14(name="final_zap14_main", fname="zap14_geomean", accounting="in_place", models=ZAP14_MODELS,
          width=6.4, path=None, bench="ZAP benchmark (14 circuits)"):
    d = json.load(open(path or R / f"{name}.json"))
    by = {(r["circuit"], r["compiler"]): r for r in d["rows"]}
    circuits = list(dict.fromkeys(r["circuit"] for r in d["rows"]))
    series = [("beam + zone moves (B8k5+Z)", lambda m: "B8k5+Z"),
              ("beam + zone moves + holds, matched objective", lambda m: m[2]), ("ZAP", lambda m: "ZAP")]

    def g(comp, model):
        return gmean([by[(c, comp)]["scores"][accounting][model]["fidelity"]
                      / by[(c, "ZAC")]["scores"][accounting][model]["fidelity"] for c in circuits])
    fig, ax = plt.subplots(figsize=(width, 3.2))
    bar = 0.8 / len(series)
    allv = []
    for i, (label, pick) in enumerate(series):
        xs = [k - 0.4 + bar * (i + 0.5) for k in range(len(models))]
        vals = [g(pick(m), m[0]) for m in models]
        allv += vals
        ax.bar(xs, [v - 1 for v in vals], bottom=1, width=bar, color=SERIES[i], edgecolor="white",
               linewidth=0.8, label=label)
        for x, v in zip(xs, vals):
            ax.text(x, v * 1.002, f"{v:.3f}", ha="center", va="bottom", fontsize=7, color=TEXT)
    ax.axhline(1, color=TEXT2, linewidth=1)
    ax.set_xticks(range(len(models)))
    ax.set_xticklabels([m[1] for m in models])
    ax.tick_params(axis="x", length=0)
    log_axis(ax, 1.0, max(allv) * 1.04, "y")
    ax.yaxis.set_major_locator(FixedLocator([t for t in (1.0, 1.05, 1.1, 1.15, 1.2, 1.3, 1.4, 1.5)
                                             if t <= max(allv) * 1.04 and (max(allv) < 1.25 or t not in (1.05, 1.15))]))
    ax.set_ylabel("geomean fidelity / ZAC")
    ax.set_title(f"{bench}, {accounting.replace('_', ' ')}", loc="left", fontsize=10)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.2), ncol=1, fontsize=8)
    fig.tight_layout()
    for ext in ("pdf", "png"):
        fig.savefig(OUT / f"{fname}.{ext}", dpi=200)
    plt.close(fig)


def zap14_compile_time(path, fname="zap14_compile_time"):
    """Mean compile time relative to ZAC, one bar per compiler."""
    d = json.load(open(path))
    labels = d["compilers"][1:]
    names = {"B8k5+Z": "beam + zone moves\n(B8k5+Z)", "B8k5+ZH0": "+ holds\n(B8k5+ZH0)",
             "B8k5+ZH": "+ holds, crosstalk\nterm (B8k5+ZH)", "ZAP": "ZAP"}
    colours = {"B8k5+Z": SERIES[0], "B8k5+ZH0": SERIES[1], "B8k5+ZH": SERIES[1], "ZAP": SERIES[2]}
    vals = [sum(d["ratio"][l].values()) / len(d["ratio"][l]) for l in labels]
    fig, ax = plt.subplots(figsize=(5.2, 3.2))
    for x, (l, v) in enumerate(zip(labels, vals)):
        ax.bar(x, v - 1, bottom=1, width=0.6, color=colours[l], edgecolor="white", linewidth=0.8,
               hatch="//" if l == "B8k5+ZH" else None)
        ax.text(x, v * 1.04 if v >= 1 else v / 1.04, f"{v:.2f}×", ha="center",
                va="bottom" if v >= 1 else "top", fontsize=8, color=TEXT)
    ax.axhline(1, color=TEXT2, linewidth=1)
    ax.set_yscale("log")
    ax.set_ylim(min(vals) / 1.6, max(vals) * 1.6)
    ticks = [t for t in (0.1, 0.2, 0.5, 1, 2, 5, 10, 20, 50, 100) if min(vals) / 1.6 <= t <= max(vals) * 1.6]
    ax.yaxis.set_major_locator(FixedLocator(ticks))
    ax.yaxis.set_minor_locator(NullLocator())
    ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:g}×"))
    ax.grid(axis="y", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    ax.set_xticks(range(len(labels)))
    ax.set_xticklabels([names.get(l, l) for l in labels], fontsize=8)
    ax.tick_params(axis="x", length=0)
    ax.set_ylabel("mean compile time / ZAC (log scale)")
    ax.set_title(f"ZAP benchmark (14 circuits), compile time (median of {d['repeats']})", loc="left", fontsize=10)
    fig.tight_layout()
    for ext in ("pdf", "png"):
        fig.savefig(OUT / f"{fname}.{ext}", dpi=200)
    plt.close(fig)


def zap14_sensitivity(path, fname="zap14_sensitivity_xt_transfer"):
    """Heatmaps of the beam / ZAP fidelity ratio over transfer and crosstalk error, one per hardware model.
    Thick line: boundary between ratios above and below 1. Boxed cell: default hardware"""
    import numpy as np
    from matplotlib.colors import LogNorm
    d = json.load(open(path))
    nx, ny = len(d["e_tr"]), len(d["e_idle"])
    ix = int(np.argmin(abs(np.array(d["e_tr"]) - (1 - d["default"]["f_tr"]))))
    iy = int(np.argmin(abs(np.array(d["e_idle"]) - (1 - d["default"]["f_idle"]))))
    norm, cmap = LogNorm(0.8, 1.25), plt.get_cmap("RdBu")
    fig, axes = plt.subplots(2, 1, figsize=(86 / 25.4, 92 / 25.4), sharex=True)
    fig.subplots_adjust(left=0.125, right=0.84, top=0.955, bottom=0.095, hspace=0.12)
    for ax, (m, title) in zip(axes, (("zac", "ZAC model"), ("zap", "ZAP model"))):
        Z = np.array(d["grid_geomean_ratio"][m])
        im = ax.imshow(Z, origin="lower", aspect="auto", cmap=cmap, norm=norm)
        for j in range(ny):
            for i in range(nx):
                r, g, b, _ = cmap(norm(Z[j, i]))
                dark = 0.299 * r + 0.587 * g + 0.114 * b < 0.5
                ax.text(i, j, f"{Z[j, i]:.3f}", ha="center", va="center", fontsize=6.5,
                        color="white" if dark else TEXT, fontweight="bold" if (i, j) == (ix, iy) else None)
                if i + 1 < nx and (Z[j, i] > 1) != (Z[j, i + 1] > 1):
                    ax.plot([i + 0.5] * 2, [j - 0.5, j + 0.5], color=TEXT, linewidth=1.6, solid_capstyle="projecting")
                if j + 1 < ny and (Z[j, i] > 1) != (Z[j + 1, i] > 1):
                    ax.plot([i - 0.5, i + 0.5], [j + 0.5] * 2, color=TEXT, linewidth=1.6, solid_capstyle="projecting")
        ax.add_patch(plt.Rectangle((ix - 0.42, iy - 0.4), 0.84, 0.8, fill=False, edgecolor=TEXT, linewidth=0.8))
        ax.set_xlim(-0.5, nx - 0.5)
        ax.set_ylim(-0.5, ny - 0.5)
        ax.set_title(title, fontsize=8, pad=3)
        ax.set_yticks(range(ny), [f"{e * 1e3:.3g}" for e in d["e_idle"]])
        ax.set_ylabel("Crosstalk error (10$^{-3}$)", fontsize=7.5, labelpad=2)
        ax.tick_params(length=0, labelsize=7, pad=2)
        ax.spines[:].set_visible(False)
    axes[1].set_xticks(range(nx), [f"{e * 1e3:.3g}" for e in d["e_tr"]])
    axes[0].tick_params(labelbottom=False)
    axes[1].set_xlabel("Transfer error (10$^{-3}$)", fontsize=7.5, labelpad=2)
    cb = fig.colorbar(im, cax=fig.add_axes([0.865, 0.28, 0.022, 0.49]), extend="both")
    cb.set_ticks([0.8, 0.9, 1, 1.1, 1.25], labels=["0.8", "0.9", "1", "1.1", "1.25"])
    cb.ax.yaxis.set_minor_locator(NullLocator())
    cb.ax.tick_params(labelsize=6.5, length=2, pad=1.5)
    cb.set_label("Fidelity, beam / ZAP", fontsize=7, labelpad=1)
    for ext in ("pdf", "png"):
        fig.savefig(OUT / f"{fname}.{ext}", dpi=400)
    plt.close(fig)


def main():
    OUT.mkdir(exist_ok=True)
    abl = [("lookahead (B8k5)", "B8k5"), ("+ zone moves", "B8k5_Z"), ("+ holds (B8k5+ZH0)", "B8k5_ZH0")]
    done = []
    for prefix, title, fname in (("hpca", "HPCA benchmark (18 circuits), 1 AOD", "hpca_ablation"),
                                 ("ftqc", "Surface-code memory circuits, 1 AOD", "ftqc_ablation")):
        if all((R / f"{prefix}_{s}.json").exists() for _, s in abl):
            ablation(prefix, abl, title, fname)
            done.append(fname)
    # the same scored with crosstalk
    abl_xt = [("lookahead (B8k5)", "B8k5"), ("+ zone moves", "B8k5_Z"), ("+ holds (B8k5+ZH)", "B8k5_ZH")]
    for prefix, title, fname in (("hpca", "HPCA benchmark (18 circuits), 1 AOD, ZAC model with crosstalk", "hpca_ablation_xt"),
                                 ("ftqc", "Surface-code memory circuits, 1 AOD, ZAC model with crosstalk", "ftqc_ablation_xt")):
        if all((R / f"xt_{prefix}_{s}.json").exists() for _, s in abl_xt):
            ablation(f"xt_{prefix}", abl_xt, title, fname, field="fidelity_xt",
                     xlabel="fidelity / ZAC, crosstalk on")
            done.append(fname)
    if (R / "final_zap14_main.json").exists():
        zap14()
        zap14(fname="zap14_geomean_final_return", accounting="final_return")
        zap14(fname="zap14_geomean_native", models=ZAP14_NATIVE, width=4.6)
        done += ["zap14_geomean", "zap14_geomean_final_return", "zap14_geomean_native"]
    ftqc_zap = HERE.parent / "evaluation_zap" / "results" / "ftqc_zap_comparison.json"
    if ftqc_zap.exists():
        zap14(fname="ftqc_zap_geomean_native", models=ZAP14_NATIVE, width=4.6, path=ftqc_zap,
              bench="Surface codes (4 circuits)")
        zap14(fname="ftqc_zap_geomean", path=ftqc_zap, bench="Surface codes (4 circuits)")
        done += ["ftqc_zap_geomean_native", "ftqc_zap_geomean"]
    ct = HERE.parent / "evaluation_zap" / "results" / "zap14_compile_time.json"
    if ct.exists():
        zap14_compile_time(ct)
        done.append("zap14_compile_time")
    sens = HERE.parent / "evaluation_zap" / "results" / "zap14_sensitivity_xt_transfer.json"
    if sens.exists():
        zap14_sensitivity(sens)
        done.append("zap14_sensitivity_xt_transfer")
    print("wrote", ", ".join(done) or "nothing (results missing)")


if __name__ == "__main__":
    main()
