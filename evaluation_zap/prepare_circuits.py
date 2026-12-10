"""Transpile the benchmark circuits once with ZAP's procedure, so that every compiler sees the same gates.

Writes OpenQASM 2 circuits and manifest.json to evaluation_zap/circuits (the 14 circuits of the ZAP
paper) or evaluation_zap/circuits_ftqc (--bench ftqc, the surface codes). The compilers then run with
their own transpilation turned off.

Usage: .venv/bin/python evaluation_zap/prepare_circuits.py [--bench zap14|ftqc]"""
import argparse
import json
from pathlib import Path

from qiskit import QuantumCircuit, transpile, qasm2
from qiskit_qasm3_import import parse

HERE = Path(__file__).resolve().parent
ZAP_REPO = HERE / "external" / "neutral-atom-compilation"
OUT = HERE / "circuits"


def zap_opt_level(n):
    return 3 if n <= 24 else 2 if n <= 64 else 1 if n <= 128 else 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bench", default="zap14", choices=["zap14", "ftqc"])
    args = ap.parse_args()
    if args.bench == "zap14":
        out = OUT
        setting = json.load(open(ZAP_REPO / "setting" / "tqe.json"))
        sources = [(rel, ZAP_REPO / "benchmark" / rel, {}) for rel in setting["benchmark"]]
    else:
        out = HERE / "circuits_ftqc"
        src = HERE.parent / "evaluation_ftqc" / "circuits"
        meta = json.load(open(src / "manifest.json"))
        sources = [(f"evaluation_ftqc/circuits/{n}.qasm", src / f"{n}.qasm",
                    {k: v for k, v in meta[n].items() if k not in ("coords",)}) for n in meta]
    out.mkdir(exist_ok=True)
    manifest = {}
    for rel, path, extra in sources:
        text = path.read_text()
        circuit = QuantumCircuit.from_qasm_str(text) if "OPENQASM 2" in text else parse(text)
        while circuit.data[-1].operation.name == "swap":  # as Zap.set_program
            circuit.data.pop()
        level = zap_opt_level(circuit.num_qubits)
        cz = transpile(circuit, basis_gates=["cz", "id", "u2", "u1", "u3"], optimization_level=level, seed_transpiler=0)
        cz.remove_final_measurements(inplace=True)
        # use a single register: ZAP indexes qubits within their register, so qubits of different
        # registers collide under Qiskit 1.2.4
        flat = QuantumCircuit(cz.num_qubits)
        flat.compose(cz, qubits=range(cz.num_qubits), inplace=True)
        cz = flat
        ops = [ins for ins in cz.data if ins.operation.name not in ("measure", "barrier")]
        n2 = sum(1 for ins in ops if ins.operation.num_qubits == 2)
        n1 = sum(1 for ins in ops if ins.operation.num_qubits == 1)
        name = Path(rel).stem
        (out / f"{name}.qasm").write_text(qasm2.dumps(cz))
        manifest[name] = {**extra, "source": f"benchmark/{rel}" if args.bench == "zap14" else rel,
                          "n_qubit": cz.num_qubits, "n_1q": n1, "n_2q": n2, "opt_level": level}
        print(f"{name:16s} {cz.num_qubits:3d} qubits  {n1:5d} 1Q  {n2:5d} 2Q  (opt {level})")
    (out / "manifest.json").write_text(json.dumps(manifest, indent=1))


if __name__ == "__main__":
    main()
