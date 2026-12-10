"""Re-run the ZAC paper's experiments and compare with the values recovered from its plots.

Uses unmodified ZAC (tag zac-baseline) and Qiskit 1.1.2 (paper/.venv). ZAC re-transpiles every
circuit, so the Qiskit version matters: 1.2.4, which the paper states, differs from its plots on
bv_n30, seca_n11 and wstate_n27.

Usage: python3 reproduction_run/paper/run.py [--compare-only] [--python PY --name NAME]"""
import argparse
import json
import subprocess
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent
# result folder of each setting -> key in paper_values.json
KEYS = {"qasm_trivial_placement_fix_placement": "vanilla", "qasm_trivial_placement": "dynPlace",
        "qasm_trivial_placement_reuse": "dynPlace+reuse", "qasm_sa_1000_reuse": "zac",
        "full_2aod": "2aod", "full_3aod": "3aod", "full_4aod": "4aod",
        "small_single": "1zone", "small_2Ryd": "2zones"}


def compile_all(python, out):
    with tempfile.TemporaryDirectory() as tmp:
        archive = subprocess.run(["git", "archive", "zac-baseline"], cwd=REPO, capture_output=True, check=True)
        subprocess.run(["tar", "-x", "-C", tmp], input=archive.stdout, check=True)
        procs = []
        for exp in ("comparison_technique", "comparison_arch_aod", "comparison_arch_zone"):
            cfg = json.loads((Path(tmp) / f"exp_setting/{exp}.json").read_text())
            for setting in cfg["zac_setting"]:
                name = Path(setting["dir"]).name
                if name not in KEYS:  # not in the paper
                    continue
                (out / name).mkdir(parents=True, exist_ok=True)
                setting["dir"] = f"{out / name}/"
                path = Path(tmp) / f"{name}.json"
                path.write_text(json.dumps({**cfg, "zac_setting": [setting]}))
                procs.append((name, subprocess.Popen([python, "run.py", str(path)], cwd=tmp, stderr=subprocess.STDOUT,
                                                     stdout=open(out / f"{name}.log", "w"))))
        failed = [name for name, p in procs if p.wait()]
        if failed:
            raise SystemExit(f"failed: {failed} (see {out}/*.log)")


def collect(out):
    """{key: {circuit: [fidelity, duration in ms]}}"""
    res = {}
    for folder, key in KEYS.items():
        res[key] = {}
        for f in sorted((out / folder / "fidelity").glob("*.json")):
            d = json.loads(f.read_text())
            res[key][f.name.replace("_transpiled", "").replace("_fidelity.json", "")] = [d["cir_fidelity"],
                                                                                       d["cir_duration"] / 1e3]
    return res


def compare(res):
    """Print and return [(key, circuit, paper value, our value, match)]."""
    paper = json.loads((HERE / "paper_values.json").read_text())
    rows = []
    for key, values in paper["values"].items():
        # both bar ends are rounded to the PDF's coordinate step
        tol = 1.01 * paper["resolution"][key]
        ours, field = (res["zac"], 1) if key == "zac_duration" else (res[key], 0)
        part = [(key, c, v, ours[c][field], abs(ours[c][field] - v) <= tol) for c, v in values.items() if c != "GMean"]
        bad = [(c, round(v, 6), round(o, 6)) for _, c, v, o, ok in part if not ok]
        print(f"{key:18s} {len(part) - len(bad)}/{len(part)} match  largest relative difference "
              f"{max(abs(o / v - 1) for _, _, v, o, _ in part):.1e}  {bad or ''}")
        rows += part
    print(f"total {sum(r[-1] for r in rows)}/{len(rows)}")
    return rows


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--python", default=str(HERE / ".venv/bin/python"))
    ap.add_argument("--name", default="qiskit1.1.2")
    ap.add_argument("--compare-only", action="store_true")
    a = ap.parse_args()
    if not a.compare_only:
        compile_all(a.python, HERE / "result" / a.name)
        (HERE / f"reproduced_values_{a.name}.json").write_text(json.dumps(collect(HERE / "result" / a.name), indent=1) + "\n")
    values = json.loads((HERE / f"reproduced_values_{a.name}.json").read_text())
    compare(values)
    print("ising_n98, 1 -> 2 zones [fidelity, ms]:", values["1zone"], values["2zones"], "(paper: 0.041, 23.25 -> 0.047, 21.63)")
