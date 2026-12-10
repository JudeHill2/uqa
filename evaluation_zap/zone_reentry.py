"""Classify how qubits get from one 2Q gate to the next under ZAP, ZAC and the beam search.

Each interval between consecutive gates of a qubit is a "stay" (never picked up), a "zone-move"
(moved within the entanglement zone) or a "storage" round trip, grouped by the number of stages
between the gates. Also counts idle qubits in the zone and transfers.

Usage:
    .venv/bin/python evaluation_zap/zone_reentry.py [--beam] [--zone-move] [--hold] [--no-barrier]
        [--circuit ising_n26 ...] [--out FILE.json]"""
import argparse
import json
import sys
import tempfile
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from compilers import CIRCUITS, ZAC_SPEC, compile_zac, compile_zap  # noqa: E402

CIRCUIT_NAMES = sorted(p.stem for p in CIRCUITS.glob("*.qasm"))

ZAP_ZONE_Y = 52  # start of the entanglement zone in ZAP's default.json


class Tracker:
    """Per-qubit interval bookkeeping."""

    def __init__(self, n_qubit, in_zone):
        self.in_zone = set(in_zone)
        self.last_gate = [None] * n_qubit
        self.left = [False] * n_qubit      # left the zone since the last gate
        self.picked = [0] * n_qubit        # pick-ups since the last gate
        self.idle = [0] * n_qubit          # idle-in-zone stages since the last gate
        self.stage = 0
        self.intervals = Counter()         # (category, gap bucket) -> count
        self.idle_by = Counter()           # category -> idle-in-zone qubit-stages
        self.transfers = 0

    def pick(self, qs):
        for q in qs:
            self.picked[q] += 1
        self.transfers += len(qs)

    def drop(self, qs):
        self.transfers += len(qs)

    def place(self, q, zone):
        if zone:
            self.in_zone.add(q)
        else:
            self.in_zone.discard(q)
            self.left[q] = True

    def rydberg(self, gate_qs):
        if self.stage == 0:
            self.xfer_first = self.transfers  # transfers before the first Rydberg stage
        gate_qs = set(gate_qs)
        for q in self.in_zone - gate_qs:
            self.idle[q] += 1
        for q in gate_qs:
            if self.last_gate[q] is not None:
                cat = "storage" if self.left[q] else ("zone-move" if self.picked[q] else "stay")
                gap = self.stage - self.last_gate[q]
                self.intervals[(cat, "1" if gap == 1 else ">=2")] += 1
                self.idle_by[cat] += self.idle[q]
            self.last_gate[q] = self.stage
            self.left[q], self.picked[q], self.idle[q] = False, 0, 0
        self.stage += 1
        self.xfer_upto_last = self.transfers  # transfers up to the last Rydberg stage seen so far


def zap_stats(instructions):
    init = instructions[0]
    assert init["type"] == "Init"
    n = len(init["locs"])
    t = Tracker(n, [loc["id"] for loc in init["locs"] if loc["y"] >= ZAP_ZONE_Y])
    for ins in instructions[1:]:
        kind = ins["type"]
        if kind == "Activate":
            t.pick(ins["qs"])
        elif kind == "Deactivate":
            t.drop(ins["qs"])
            for loc in ins["locs"]:
                t.place(loc["id"], loc["y"] >= ZAP_ZONE_Y)
        elif kind in ("BigMove", "Park"):
            for loc in ins["locs"]:
                t.place(loc["id"], loc["y_end"] >= ZAP_ZONE_Y)
        elif kind == "2qGate":
            t.rydberg([q for g in ins["gates"] for q in g])
    return t


def zac_stats(instructions, ent_slms):
    init = instructions[0]
    n = len(init["init_locs"])
    t = Tracker(n, [loc[0] for loc in init["init_locs"] if loc[1] in ent_slms])
    for ins in instructions[1:]:
        if ins["type"] == "rearrangeJob":
            t.pick(ins["aod_qubits"])
            t.drop(ins["aod_qubits"])
            for q, slm, *_ in ins["end_locs"]:
                t.place(q, slm in ent_slms)
        elif ins["type"] == "rydberg":
            gate_qs = [q for g in ins["gates"] for q in (g["q0"], g["q1"])]
            if gate_qs:
                t.rydberg(gate_qs)
    return t


def summary(t):
    iv = {f"{c} {g}": t.intervals[(c, g)] for c in ("stay", "zone-move", "storage") for g in ("1", ">=2")}
    phases = [t.xfer_first, t.xfer_upto_last - t.xfer_first, t.transfers - t.xfer_upto_last]
    return {"stages": t.stage, "transfers": t.transfers, "phases": phases, "intervals": iv, "idle_by": dict(t.idle_by)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--circuit", action="append")
    ap.add_argument("--beam", action="store_true", help="also the beam, B8k5")
    ap.add_argument("--zone-move", action="store_true", help="also the beam with zone moves, B8k5 (\"bmz\")")
    ap.add_argument("--hold", action="store_true", help="also the beam with zone moves and holds, B8k5+ZH0 (\"bmzh\")")
    ap.add_argument("--no-barrier", action="store_true", help="ZAC/beam without rydberg_barrier")
    ap.add_argument("--out", help="write the per-circuit numbers as JSON")
    args = ap.parse_args()
    ent_slms = {slm["id"] for zone in json.load(open(ZAC_SPEC))["entanglement_zones"] for slm in zone["slms"]}
    barrier = not args.no_barrier
    rows = []
    with tempfile.TemporaryDirectory() as work:
        for name in args.circuit or CIRCUIT_NAMES:
            row = {"circuit": name,
                   "zap": summary(zap_stats(compile_zap(name, work)["instructions"])),
                   "zac": summary(zac_stats(compile_zac(name, barrier=barrier)["instructions"], ent_slms))}
            if args.beam:
                row["beam"] = summary(zac_stats(compile_zac(name, beam=8, k=5, barrier=barrier)["instructions"], ent_slms))
            if args.zone_move:
                row["bmz"] = summary(zac_stats(compile_zac(name, beam=8, k=5, zone_move=True, barrier=barrier)["instructions"],
                                               ent_slms))
            if args.hold:
                row["bmzh"] = summary(zac_stats(compile_zac(name, beam=8, k=5, zone_move=True, hold=1, barrier=barrier)
                                                ["instructions"], ent_slms))
            rows.append(row)
    cols = ["stay 1", "stay >=2", "zone-move 1", "zone-move >=2", "storage 1", "storage >=2"]
    print("intervals between consecutive gates of a qubit, by what it did in between and the stage gap")
    print(f"{'circuit':16s} {'who':4s} {'stages':>6} {'xfers':>6} {'first/mid/last':>15} " + " ".join(f"{c:>13s}" for c in cols)
          + f" {'idle(stay)':>10} {'idle(zmove)':>11}")
    for row in rows:
        for who in ("zap", "zac", "beam", "bmz", "bmzh"):
            if who not in row:
                continue
            s = row[who]
            print(f"{row['circuit']:16s} {who:4s} {s['stages']:6d} {s['transfers']:6d} {'/'.join(map(str, s['phases'])):>15} "
                  + " ".join(f"{s['intervals'][c]:13d}" for c in cols)
                  + f" {s['idle_by'].get('stay', 0):10d} {s['idle_by'].get('zone-move', 0):11d}")
    if args.out:
        json.dump(rows, open(args.out, "w"), indent=1)


if __name__ == "__main__":
    main()
