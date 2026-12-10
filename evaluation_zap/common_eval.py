"""Score a compilers.py trace with one hardware model, so all compilers share the same assumptions.

Both models use F = f1^n1 * f2^n2 * f_idle^N_xtalk * f_tr^N_tr * prod_q coherence(idle_q) with the
same parameters, and each reproduces its own simulator exactly. They differ in:

                 "zac" (ZAC's simulator)            "zap" (ZAP's simulator)
  1Q layer       52 us per gate                     52 us per layer
  moving qubit   decoheres                          does not decohere
  coherence      1 - idle/T                         exp(-idle/T)
  schedule       ZAC: as emitted; ZAP: sequential   sequential

Crosstalk (f_idle) can be switched on or off in either model."""
import math

P = {"f1": 0.9997, "f2": 0.995, "f_tr": 0.999, "T": 1.5e6, "t_tr": 15.0, "t_ryd": 0.36, "t_1q": 52.0}
P["f_idle"] = 1 - (1 - P["f2"]) / 2

MODELS = {
    "zac": {"one_q": "per_gate", "move_busy": False, "coherence": "linear", "native_makespan": True},
    "zap": {"one_q": "per_layer", "move_busy": True, "coherence": "exp", "native_makespan": False},
}


def evaluate(compiled: dict, model: str, crosstalk: bool, final_return: bool = False):
    """Fidelity, its factors, duration and counts of one compiled circuit (compile_zac / compile_zap).
    final_return: include ZAC's return of every qubit to storage after the last gate. ZAP has none, so
    the default scores every compiler without it."""
    m = MODELS[model]
    n = compiled["n_qubit"]
    busy = [0.0] * n
    n1 = n2 = n_tr = n_xt = 0
    seq = 0.0
    for ev in compiled["trace"]:
        if ev.get("tail") and not final_return:
            continue
        k = ev["k"]
        if k == "xfer":
            n_tr += ev["count"] * len(ev["qs"])
            for q in ev["qs"]:
                busy[q] += ev["count"] * P["t_tr"]
            seq += ev["seq"]
        elif k == "move":
            if m["move_busy"]:
                for q, t in ev["dur"].items():
                    busy[int(q)] += t
            seq += ev["seq"]
        elif k == "1q":
            n1 += len(ev["qs"])
            for q in ev["qs"]:
                busy[q] += P["t_1q"]
            seq += P["t_1q"] * (len(ev["qs"]) if m["one_q"] == "per_gate" else 1)
        elif k == "2q":
            n2 += len(ev["gate_qs"]) // 2
            n_xt += len(ev["idle_qs"])
            for q in ev["gate_qs"] + ev["idle_qs"]:
                busy[q] += P["t_ryd"]
            seq += P["t_ryd"]
    native = "native_duration" if final_return else "native_duration_no_tail"
    duration = compiled[native] if (m["native_makespan"] and native in compiled) else seq
    if m["coherence"] == "linear":
        f_coh = math.prod(1 - (duration - b) / P["T"] for b in busy)
    else:
        f_coh = math.prod(math.exp(-(duration - b) / P["T"]) for b in busy)
    f = {"f_1q": P["f1"] ** n1, "f_2q": P["f2"] ** n2, "f_xtalk": P["f_idle"] ** n_xt if crosstalk else 1.0,
         "f_transfer": P["f_tr"] ** n_tr, "f_coherence": f_coh}
    return {"fidelity": math.prod(f.values()), **f, "duration": duration, "n_1q": n1, "n_2q": n2,
            "n_transfer": n_tr, "n_xtalk": n_xt}
