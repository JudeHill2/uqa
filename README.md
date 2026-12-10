# Multi-stage lookahead for qubit reuse in zoned neutral-atom compilation

This project extends [ZAC](https://github.com/UCLA-VAST/ZAC), a compiler for zoned neutral-atom architectures. ZAC decides which qubits stay in the entanglement zone between Rydberg stages one stage pair at a time. Here that decision is made by a beam search that looks across stages and scores each option with the compiler's own routing and timing model.

## What is added

- **Beam search over reuse decisions** (`zac/reuse/new_reuse_function.py`). Each path is expanded with the *k* best reuse matchings (Murty's algorithm), and the *B* cheapest paths are kept.
- **Transition cost model** (`zac/router/new_batching_cost_functions.py`): the −log fidelity of the step between two Rydberg stages, using the router's batching and scheduling rules.
- **Zone-to-zone moves**: a qubit can move directly between gate sites instead of returning to storage.
- **Holds**: an idle qubit can wait in the entanglement zone for its next gate, optionally with crosstalk included in the cost.

With the default settings the compiler behaves as the original ZAC.

## Results

Geometric-mean fidelity relative to ZAC, scored with ZAC's fidelity model without crosstalk, 1 AOD, B = 8, k = 5:

| Benchmark | Beam search | + zone moves | + holds |
|---|---|---|---|
| ZAC benchmark (18 circuits) | 1.037 | 1.105 | 1.114 |
| Surface-code circuits (4) | 1.299 | 1.342 | 1.388 |

Holds gain little once crosstalk is scored: 1.106 and 1.350 respectively, with crosstalk in the beam's cost. Comparisons with [ZAP](https://github.com/BAQIS-Quantum/neutral-atom-compilation) and the sensitivity studies are in `evaluation_final/figures/` and `evaluation_zap/results/`.

## Setup

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

Tested with Python 3.12. [ffmpeg](https://www.ffmpeg.org) is needed only for animations. Regenerating the surface-code circuits also needs `stim`; running ZAP needs `tqdm`, `qiskit_qasm3_import` and a clone of its repository (see `evaluation_zap/compilers.py`).

## Usage

```bash
.venv/bin/python run.py exp_setting/lookahead.json
```

The beam search is selected in the experiment settings:

```json
"reuse_policy": "lookahead",
"reuse_options": {"beam": 8, "k": 5, "zone_move": true, "hold": 1, "crosstalk": true},
"rydberg_barrier": true
```

| Option | Meaning |
|---|---|
| `beam`, `k` | beam width, and reuse candidates per path |
| `zone_move` | allow zone-to-zone moves; use with `rydberg_barrier` |
| `hold` | longest hold, in idle stages (0 = off) |
| `crosstalk` | charge held qubits for crosstalk in the cost |
| `rydberg_barrier` | no atom movement or 1Q gates during a Rydberg pulse |

The other settings are described in `exp_setting/README.md`, and architectures in `hardware_spec/README.md`.

## Repository

- `zac/`: the compiler
- `benchmark/`, `hardware_spec/`, `exp_setting/`: circuits, architectures and experiment settings
- `scripts/`: correctness checks (`check_*.py`) and the beam search sweep
- `evaluation_final/`: main results and figures; `run_all.sh` re-runs them
- `evaluation_zap/`, `evaluation_ftqc/`: ZAP comparison and surface-code circuits
- `reproduction_run/`: reproduction of ZAC's published results
- `result/`: the ZAC authors' saved results

## Credit

Built on ZAC by Wan-Hsuan Lin, Daniel Bochen Tan and Jason Cong (UCLA VAST Lab), used under the BSD 3-Clause license (see `LICENSE`). The tag `zac-baseline` marks the original code.

```
@inproceedings{lin2025reuse,
  title={Reuse-aware compilation for zoned quantum architectures based on neutral atoms},
  author={Lin, Wan-Hsuan and Tan, Daniel Bochen and Cong, Jason},
  booktitle={2025 IEEE International Symposium on High Performance Computer Architecture (HPCA)},
  pages={127--142},
  year={2025},
  organization={IEEE}
}
```
