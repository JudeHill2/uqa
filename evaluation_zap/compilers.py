"""Run ZAC, the beam search or ZAP on a prepared circuit and return a common trace for common_eval.py.

A trace is a list of events in execution order:
  {"k": "xfer", "qs": [...], "count": c, "seq": s}   c SLM<->AOD transfers per qubit
  {"k": "move", "dur": {q: t}, "seq": s}             movement time per qubit
  {"k": "1q", "qs": [...]}                           one 1Q layer (qs may repeat)
  {"k": "2q", "gate_qs": [...], "idle_qs": [...]}    one Rydberg stage; idle_qs: in the zone, not in a gate
"seq" is the event's length when events run one after another. ZAC's final return to storage is
marked "tail": True.

ZAP is expected in evaluation_zap/external/neutral-atom-compilation, a clone of
github.com/BAQIS-Quantum/neutral-atom-compilation at commit ba75e94 (needs tqdm, qiskit_qasm3_import)."""
import contextlib
import io
import json
import os
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
ZAP_REPO = HERE / "external" / "neutral-atom-compilation"
CIRCUITS = HERE / "circuits"
ZAC_SPEC = HERE / "zap_default_arch_zac.json"
ZAP_ARCH = ZAP_REPO / "architecture" / "default.json"
# benchmark -> (prepared circuits, ZAC spec, ZAP architecture). "ftqc" needs ZAP's larger architecture:
# surface_z_d7_r3 has 97 qubits, default.json 80 storage sites
BENCHES = {"zap14": (HERE / "circuits", HERE / "zap_default_arch_zac.json", ZAP_REPO / "architecture" / "default.json"),
           "ftqc": (HERE / "circuits_ftqc", HERE / "zap_scale100_arch_zac.json",
                    ZAP_REPO / "architecture" / "scale_to_100.json")}


def configure(bench):
    """Select one of BENCHES."""
    global CIRCUITS, ZAC_SPEC, ZAP_ARCH
    CIRCUITS, ZAC_SPEC, ZAP_ARCH = BENCHES[bench]


def compile_zac(name, beam=None, k=None, zone_move=False, barrier=True, hold=0, crosstalk=False):
    """ZAC without resynthesis; beam=None is ZAC's own policy. zone_move, hold and crosstalk are the beam's
    reuse_options, barrier the router's rydberg_barrier setting."""
    sys.path.insert(0, str(REPO))
    from zac.ds.architecture import Architecture
    from zac.zac import ZAC

    spec = json.load(open(ZAC_SPEC))
    arch = Architecture(spec)
    arch.preprocessing()
    setting = {"name": name, "dependency": True, "scheduling": "asap", "routing_strategy": "maximalis_sort",
               "use_window": True, "window_size": 1000, "reuse": True, "use_verifier": True,
               "trivial_placement": True, "dynamic_placement": True, "resyn": False,
               "rydberg_barrier": barrier}
    if beam is not None:
        options = {"beam": beam, "k": k}
        if zone_move:
            options["zone_move"] = zone_move
        if hold:
            options["hold"] = hold
        if crosstalk:
            options["crosstalk"] = True
        setting.update(reuse_policy="lookahead", reuse_options=options)
    zac = ZAC()
    zac.parse_setting(setting)
    zac.set_architecture(arch)
    zac.set_architecture_spec_path(str(ZAC_SPEC))
    out = io.StringIO()
    t = time.perf_counter()
    with contextlib.redirect_stdout(out):
        zac.set_program(str(CIRCUITS / f"{name}.qasm"))
        result = zac.solve(save_file=False)
    runtime = time.perf_counter() - t
    log = out.getvalue()
    ent_slms = {slm["id"] for zone in spec["entanglement_zones"] for slm in zone["slms"]}
    instructions = result["instructions"]
    tail = tail_ids(instructions)
    return {"trace": zac_trace(instructions, ent_slms, tail),
            "native_duration": max(ins["end_time"] for ins in instructions),
            "native_duration_no_tail": max(ins["end_time"] for ins in instructions if ins["id"] not in tail),
            # zone-to-zone moves
            "n_zone_moves": sum(1 for ins in instructions if ins["type"] == "rearrangeJob"
                                for b, e in zip(ins["begin_locs"], ins["end_locs"]) if b[1] in ent_slms and e[1] in ent_slms),
            "n_tail_transfers": 2 * sum(len(ins["aod_qubits"]) for ins in instructions if ins["id"] in tail),
            "n_qubit": len(result["instructions"][0]["init_locs"]),
            "runtime": runtime,
            "verifier_errors": sum(1 for line in log.splitlines() if "[Error]" in line),
            "verifier_passes": log.count("Verification: Pass"),
            "instructions": result["instructions"]}


def tail_ids(instructions):
    """Ids of the rearrangeJobs after the last Rydberg instruction."""
    last = max((i for i, ins in enumerate(instructions) if ins["type"] == "rydberg"), default=-1)
    return {ins["id"] for ins in instructions[last + 1:] if ins["type"] == "rearrangeJob"}


def zac_trace(instructions, ent_slms, tail=frozenset()):
    """ZAC instructions -> common trace; jobs in `tail` are marked."""
    trace = []
    in_zone = set()
    for ins in instructions:
        if ins["type"] == "init":
            in_zone = {loc[0] for loc in ins["init_locs"] if loc[1] in ent_slms}
        elif ins["type"] == "rearrangeJob":
            qs = ins["aod_qubits"]
            move_t = sum(d["end_time"] - d["begin_time"] for d in ins["insts"] if d["type"].startswith("move"))
            is_tail = ins["id"] in tail
            trace.append({"k": "xfer", "qs": qs, "count": 2, "seq": ins["end_time"] - ins["begin_time"], "tail": is_tail})
            trace.append({"k": "move", "dur": {q: move_t for q in qs}, "seq": 0.0, "tail": is_tail})  # already in the job's seq
            for q, slm, *_ in ins["end_locs"]:
                (in_zone.add if slm in ent_slms else in_zone.discard)(q)
        elif ins["type"] == "rydberg":
            gate_qs = [q for g in ins["gates"] for q in (g["q0"], g["q1"])]
            if gate_qs:
                trace.append({"k": "2q", "gate_qs": gate_qs, "idle_qs": sorted(in_zone - set(gate_qs))})
        elif ins["type"] == "1qGate":
            if ins["gates"]:
                trace.append({"k": "1q", "qs": [g["q"] for g in ins["gates"]]})
        else:
            raise ValueError(ins["type"])
    return trace


def zap_architecture():
    arch = json.load(open(ZAP_ARCH))
    setting = json.load(open(ZAP_REPO / "setting" / "tqe.json"))
    arch.setdefault("routing", {}).update(setting.get("routing_cfg", {}))
    return arch


def compile_zap(name, work_dir, f_tr=None, f_idle=None):
    """ZAP with the settings of its paper, without its own transpilation. Runs in work_dir, since ZAP reads
    its benchmark from a relative path. f_tr, f_idle: override the fidelities ZAP's placer weighs"""
    sys.path.insert(0, str(ZAP_REPO))
    import zap.zap as zapmod
    from zap.placer.placer import Placer
    from zap.simulator.simulator import Simulator

    zapmod.transpile = lambda circuit, **kwargs: circuit  # already transpiled
    if not hasattr(Placer, "_orig_init"):
        Placer._orig_init = Placer.__init__

        def init(self, *a, **kw):
            Placer._orig_init(self, *a, **kw)
            if Placer._f_idle is not None:
                self.fidelity_2q_idle = Placer._f_idle
        Placer.__init__ = init
    Placer._f_idle = f_idle
    bench = Path(work_dir) / "benchmark" / "eval"
    bench.mkdir(parents=True, exist_ok=True)
    (bench / f"{name}.qasm").write_text((CIRCUITS / f"{name}.qasm").read_text())
    arch = zap_architecture()
    if f_tr is not None:
        arch["operation_fidelity"]["atom_transfer"] = f_tr
    cwd = os.getcwd()
    os.chdir(work_dir)
    try:
        out = io.StringIO()
        t = time.perf_counter()
        with contextlib.redirect_stdout(out):
            z = zapmod.Zap(benchmark=f"eval/{name}.qasm", architecture=arch, initial_mapping=[],
                           output_dir="eval")
            z.solve(simulation=False, animation=False)
        runtime = time.perf_counter() - t
        with contextlib.redirect_stdout(io.StringIO()):
            sim = Simulator(results_code=z.results_code, architecture=arch)
    finally:
        os.chdir(cwd)
    code = z.results_code
    native = {"fidelity": sim.cir_fidelity, "duration": sim.total_duration, "f_1q": sim.cir_fidelity_1q_gate,
              "f_2q": sim.cir_fidelity_2q_gate, "f_xtalk": sim.cir_fidelity_2q_gate_for_idle,
              "f_transfer": sim.cir_fidelity_atom_transfer, "f_coherence": sim.cir_fidelity_coherence}
    return {"trace": zap_trace(code["instructions"]), "native": native, "n_qubit": code["n_q"],
            "n_1q": code["n_1q_gate"], "n_2q": code["n_2q_gate"], "runtime": runtime,
            "instructions": code["instructions"]}


def zap_trace(instructions):
    trace = []
    for ins in instructions:
        kind = ins["type"]
        if kind == "Init":
            continue
        if kind in ("Activate", "Deactivate"):
            trace.append({"k": "xfer", "qs": list(ins["qs"]), "count": 1, "seq": max(ins["duration"])})
        elif kind in ("BigMove", "Park"):
            trace.append({"k": "move", "dur": dict(zip(ins["qs"], ins["duration"])), "seq": max(ins["duration"])})
        elif kind == "1qGate":
            trace.append({"k": "1q", "qs": list(ins["qs"])})
        elif kind == "2qGate":
            trace.append({"k": "2q", "gate_qs": list(ins["qs"]), "idle_qs": []})
        elif kind == "Crosstalk":  # follows its 2qGate
            assert trace and trace[-1]["k"] == "2q"
            trace[-1]["idle_qs"] = list(ins["qs"])
        else:
            raise ValueError(kind)
    return trace
