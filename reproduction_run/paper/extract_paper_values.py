"""Recover per-circuit values from the ZAC paper's plots -> paper_values.json

The arXiv source (2411.11784) has the plots as vector PDFs, so bar heights can be read from the
drawing coordinates to about 7 digits. "resolution" is the value of one coordinate rounding step.

Needs mutool (mupdf-tools) and the unpacked source (https://arxiv.org/e-print/2411.11784) in DIR.
Usage: python extract_paper_values.py DIR"""
import json
import re
import subprocess
import sys
from pathlib import Path

GREEN, SALMON, GRAY, BLUE = (34, 139, 34), (255, 160, 122), (128, 128, 128), (65, 105, 225)
FIGS = {
    "comparison-technique": {"vanilla": GREEN, "dynPlace": SALMON, "dynPlace+reuse": GRAY, "zac": BLUE},
    "comparison-aod": {"1aod": GREEN, "2aod": SALMON, "3aod": GRAY, "4aod": BLUE},
    "comparison-duration": {"zac_duration": BLUE},
}


def parse(pdf):
    """Filled rectangles (colour, clip, x0, y0, x1, y1) and text labels (text, x, y)."""
    raw = subprocess.run(["mutool", "show", "-b", str(pdf), "pages/1/Contents"], capture_output=True,
                         check=True).stdout.decode("latin1")
    stack, path, rects, labels = [], [], [], []
    colour = clip = None
    origin = (0, 0)
    for t in re.findall(r"\((?:\\.|[^\\)])*\)|[^\s\[\]]+", raw):
        if t[0] in "(/" or re.fullmatch(r"[-+.\d]+", t):
            stack.append(t)
            continue
        if t == "rg":
            colour = tuple(round(float(x) * 255) for x in stack[-3:])
        elif t == "g":
            colour = (round(float(stack[-1]) * 255),) * 3
        elif t == "re":
            clip = tuple(map(float, stack[-4:]))
        elif t == "m":
            path = [tuple(map(float, stack[-2:]))]
        elif t == "l":
            path.append(tuple(map(float, stack[-2:])))
        elif t == "h" and len(path) == 4:
            rects.append((colour, clip, *path[0], *path[2]))
        elif t == "cm":
            origin = tuple(map(float, stack[-2:]))
        elif t in ("TJ", "Tj"):
            labels.append(("".join(s[1:-1] for s in stack if s[0] == "("), *origin))
        stack = []
    return rects, labels


def extract(pdf, series):
    rects, labels = parse(pdf)
    ticks = [(float(t), y) for t, _, y in labels if re.fullmatch(r"[\d.]+", t)]
    scale = (ticks[-1][1] - ticks[0][1]) / (ticks[-1][0] - ticks[0][0])     # pt per unit
    names = [t for t, *_ in labels if re.fullmatch(r"[a-z_]+_n\d+|GMean", t)]
    out = {}
    for key, colour in series.items():
        bars = sorted((x0, y1 - y0) for c, clip, x0, y0, _, y1 in rects
                      if c == colour and clip and abs(y0 - clip[1]) < 1e-3)     # skip legend swatches
        assert len(bars) == len(names), (pdf, key, len(bars), len(names))
        out[key] = {n: h / scale for n, (_, h) in zip(names, bars)}
    return out, 1e-6 / scale


def main():
    values, resolution = {}, {}
    for fig, series in FIGS.items():
        v, res = extract(next(Path(sys.argv[1]).rglob(f"{fig}.pdf")), series)
        values.update(v)
        resolution.update({k: res for k in v})
    one = values.pop("1aod")
    assert all(abs(one[c] - v) < 5e-8 for c, v in values["zac"].items())
    resolution.pop("1aod")
    # values printed in the paper's text
    assert round(values["zac"]["GMean"], 4) == 0.3689 and int(values["zac_duration"]["ising_n42"] * 1e3) == 10439
    out = Path(__file__).with_name("paper_values.json")
    out.write_text(json.dumps({"source": "arXiv 2411.11784, vector plots in the LaTeX source",
                               "resolution": resolution, "values": values}, indent=1) + "\n")
    print({k: len(v) for k, v in values.items()})


if __name__ == "__main__":
    main()
