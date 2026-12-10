"""Generate rotated surface-code memory circuits (syndrome extraction) with Stim.

Writes the full circuits to stim_qasm/, the compiler inputs to circuits/ and circuits/manifest.json
(distance, rounds, data and ancilla qubits, coordinates).

The compiler inputs have no measure, reset or barrier: ZAC's router fails when a 1Q layer has two
gates on the same qubit, which barriers and resets cause. They are therefore compiler workloads
without readout or reset time, not full QEC experiments.

Usage: .venv/bin/python evaluation_ftqc/generate_circuits.py"""
import json
import re
from pathlib import Path

import stim

HERE = Path(__file__).resolve().parent
OUT = HERE / "circuits"
OUT_STIM = HERE / "stim_qasm"
CONFIGS = [(3, 1), (3, 3), (5, 5), (7, 3)]  # (distance, rounds)


def compact_qasm(qasm: str):
    """Renumber qubits to 0..n-1 in order of first use; returns (qasm, old index list)."""
    body_start = qasm.index("qreg q[")
    used = []
    for m in re.finditer(r"q\[(\d+)\]", qasm[qasm.index(";", body_start):]):
        i = int(m.group(1))
        if i not in used:
            used.append(i)
    used.sort()
    new = {old: k for k, old in enumerate(used)}
    head, rest = qasm[:body_start], qasm[body_start:]
    decl_end = rest.index(";") + 1  # "qreg q[N];" itself is not a qubit reference
    rest = f"qreg q[{len(used)}];" + re.sub(r"q\[(\d+)\]", lambda m: f"q[{new[int(m.group(1))]}]", rest[decl_end:])
    return head + rest, used


def strip_for_zac(qasm: str):
    """Remove measure, reset and barrier statements."""
    qasm = re.sub(r"measure q\[\d+\] -> rec\[\d+\];", "", qasm)
    qasm = re.sub(r"reset q\[\d+\];", "", qasm)
    qasm = re.sub(r"barrier q;", "", qasm)
    qasm = re.sub(r"[ \t]*// decomposed MR", "", qasm)
    return re.sub(r"\n\s*\n+", "\n", qasm)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    OUT_STIM.mkdir(parents=True, exist_ok=True)
    manifest = {}
    for d, r in CONFIGS:
        circuit = stim.Circuit.generated("surface_code:rotated_memory_z", distance=d, rounds=r)
        qasm = circuit.to_qasm(open_qasm_version=2, skip_dets_and_obs=True)
        qasm, used = compact_qasm(qasm)
        new = {old: k for k, old in enumerate(used)}
        coords = circuit.get_final_qubit_coordinates()
        # ancillas: qubits measured and reset mid-circuit ("decomposed MR" lines)
        ancilla = sorted({int(m.group(1)) for m in re.finditer(r"measure q\[(\d+)\].*decomposed MR", qasm)})
        data = sorted(set(range(len(used))) - set(ancilla))
        n_cx = qasm.count("\ncx ")
        name = f"surface_z_d{d}_r{r}"
        (OUT_STIM / f"{name}.qasm").write_text(qasm)
        (OUT / f"{name}.qasm").write_text(strip_for_zac(qasm))
        manifest[name] = {
            "code": "rotated_surface", "basis": "Z", "distance": d, "rounds": r,
            "n_qubit": len(used), "n_data": len(data), "n_ancilla": len(ancilla), "n_cx": n_cx,
            "data": data, "ancilla": ancilla,
            "coords": {k: coords[old] for old, k in new.items()},
            "stim_version": stim.__version__,
        }
        print(f"{name}: {len(used)} qubits ({len(data)} data, {len(ancilla)} ancilla), {n_cx} cx")
    (OUT / "manifest.json").write_text(json.dumps(manifest, indent=1))


if __name__ == "__main__":
    main()
