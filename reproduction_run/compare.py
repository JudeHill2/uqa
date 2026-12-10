"""Compare reproduced results with the authors' saved results in result/zac/ (instructions and fidelities
must match exactly). The hIQP circuit is not in the repo, so its saved schedule is only re-simulated."""
import glob
import json
import os
import sys

REPO = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, REPO)
from zac.simulator.simulator import Simulator  # noqa: E402

REF = os.path.join(REPO, "result/zac")
NEW = os.path.join(REPO, "reproduction_run/result/zac")


def load(path):
    with open(path) as f:
        return json.load(f)


def main():
    n_ok = n_bad = n_missing = 0
    for ref_fid in sorted(glob.glob(f"{REF}/**/fidelity/*_fidelity.json", recursive=True)):
        rel = os.path.relpath(ref_fid, REF)
        if rel.startswith("logic/"):
            continue
        new_fid = os.path.join(NEW, rel)
        if not os.path.exists(new_fid):
            print(f"MISSING  {rel}")
            n_missing += 1
            continue
        ref_code = load(ref_fid.replace("/fidelity/", "/code/").replace("_fidelity.json", "_code.json"))
        new_code = load(new_fid.replace("/fidelity/", "/code/").replace("_fidelity.json", "_code.json"))
        same_code = ref_code["instructions"] == new_code["instructions"]
        same_fid = load(ref_fid) == load(new_fid)
        if same_code and same_fid:
            n_ok += 1
        else:
            n_bad += 1
            print(f"DIFF     {rel}  code={'same' if same_code else 'differs'}  fidelity={'same' if same_fid else 'differs'}")

    # hIQP case
    spec = load(os.path.join(REPO, "hardware_spec/logic_architecture.json"))
    spec["operation_duration"].pop("1qGate")
    sim = Simulator()
    sim.set_arch_spec(spec)
    sim.parse(f"{REF}/logic/code/iqp_code.json")
    logic_ok = sim.simulate() == load(f"{REF}/logic/fidelity/iqp_fidelity.json")
    print(f"logic/iqp (re-simulated reference code): {'MATCH' if logic_ok else 'DIFF'}")

    print(f"\n{n_ok} exact matches, {n_bad} differ, {n_missing} missing")
    sys.exit(0 if n_bad == n_missing == 0 and logic_ok else 1)


if __name__ == "__main__":
    main()
