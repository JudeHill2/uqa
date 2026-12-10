"""Multi-stage lookahead reuse policy (setting "reuse_policy": "lookahead").

reuse_options {"beam": B, "k": k} selects the beam search: at each stage pair every path is expanded
into a no-reuse child and up to k reuse sets (Murty's k-best matchings), optionally with zone-to-zone
moves ("zone_move") and idle holds ("hold"), scored with stage_cost, and the B cheapest are kept.
Without "beam" the entry points behave as ZAC's policy in reuse_functions.py.

`placer` is a zac.placer.vmplacer.VertexMatchingPlacer. Layouts alternate storage and gate mappings,
[S0, G0, S1, G1, ...]."""
import heapq
import itertools
import json
import math
import os
import warnings
from copy import deepcopy
from dataclasses import dataclass, field
from zac.router.new_batching_cost_functions import stage_cost

import numpy as np
from scipy.optimize import linear_sum_assignment
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import maximum_bipartite_matching

from zac.simulator.simulator import Simulator

# bonus factor for reuse in filter_mapping
COST_ATOM_TRANSFER = 0.9999


def collect_reuse_qubit(gate_scheduling: list, n_q: int):
    """
    collect qubits that will remain in Rydberg zone between two Rydberg stages
    """
    reuse_qubit = []
    qubit_is_used = [[-1 for i in range(n_q)] for j in range(len(gate_scheduling))]
    for gate_idx, gate in enumerate(gate_scheduling[0]):
        for q in gate:
            qubit_is_used[0][q] = gate_idx
    
    extra_reuse_qubit = 0
    for i in range(1, len(gate_scheduling)):
        # matrix[j][k] = 1 if gate j can reuse a qubit of previous gate k
        reuse_qubit.append(set())
        matrix = [[0 for k in range(len(gate_scheduling[i - 1]))] for j in range(len(gate_scheduling[i]))] 
        for gate_idx, gate in enumerate(gate_scheduling[i]):
            if qubit_is_used[i - 1][gate[0]] != -1 and qubit_is_used[i - 1][gate[0]] == qubit_is_used[i - 1][gate[1]]:
                reuse_qubit[-1].add(gate[0])
                reuse_qubit[-1].add(gate[1])
            else:
                for q in gate:
                    if qubit_is_used[i - 1][q] > -1:
                        matrix[gate_idx][qubit_is_used[i - 1][q]] = 1
                        extra_reuse_qubit += 1
            for q in gate:
                qubit_is_used[i][q] = gate_idx
        sparse_matrix = csr_matrix(matrix)
        matching = maximum_bipartite_matching(sparse_matrix, perm_type='column')
        for gate_idx, reuse_gate in enumerate(matching):
            if reuse_gate == -1:
                continue
            extra_reuse_qubit -= 1
            gate = gate_scheduling[i][gate_idx]
            for q in gate:
                if qubit_is_used[i - 1][q] == reuse_gate:
                    reuse_qubit[-1].add(q)
    assert(extra_reuse_qubit >= 0)
    reuse_qubit.append(set())
    return reuse_qubit, extra_reuse_qubit


# cost used for "no edge" / forbidden entries in the assignment matrix
_BIG = 1e9


def reuse_graph(prev_stage: list, cur_stage: list):
    """Bipartite reuse graph between two consecutive stages. Returns (forced, edges):
      forced: qubits of gates that repeat a pair from prev_stage (always reused)
      edges:  (j, g, q, p): current gate j takes over the site of previous gate g by keeping qubit q
              in place; p is q's partner in gate j"""
    prev_gate_of = dict()
    for g, gate in enumerate(prev_stage):
        for q in gate:
            prev_gate_of[q] = g
    forced = set()
    edges = []
    for j, gate in enumerate(cur_stage):
        g0 = prev_gate_of.get(gate[0], -1)
        g1 = prev_gate_of.get(gate[1], -1)
        if g0 != -1 and g0 == g1:
            forced.update(gate)
            continue
        if g0 != -1:
            edges.append((j, g0, gate[0], gate[1]))
        if g1 != -1:
            edges.append((j, g1, gate[1], gate[0]))
    return forced, edges


def k_best_matchings(weight, k: int):
    """Murty's k-best assignment, adapted to (not necessarily maximum) bipartite matchings.
    weight[j, g]: gain if current gate j reuses previous gate g's site (nan = no edge)
    Returns up to k (gain, {j: g}) in decreasing gain, including partial and empty matchings."""
    n_cur, n_prev = weight.shape
    # columns: previous gates, then one private "no reuse" column per current gate.
    # (private dummies make each matching correspond to exactly one assignment)
    base = np.full((n_cur, n_prev + n_cur), _BIG)
    base[:, :n_prev] = np.where(np.isnan(weight), _BIG, -weight)
    base[np.arange(n_cur), n_prev + np.arange(n_cur)] = 0.0

    def solve(forced, forbidden):
        cost = base.copy()
        for j, c in forbidden:
            cost[j, c] = _BIG
        for j, c in forced:
            keep = cost[j, c]
            cost[j, :] = _BIG
            cost[:, c] = _BIG
            cost[j, c] = keep
        rows, cols = linear_sum_assignment(cost)
        if cost[rows, cols].max() >= _BIG:
            return None
        return cost[rows, cols].sum(), cols

    tie = itertools.count()
    cost0, cols0 = solve([], [])
    heap = [(cost0, next(tie), cols0, [], [])]
    result = []
    while heap and len(result) < k:
        cost, _, cols, forced, forbidden = heapq.heappop(heap)
        result.append((-cost, {j: int(c) for j, c in enumerate(cols) if c < n_prev}))
        # partition the rest of this subproblem's solution space:
        # child j keeps the earlier rows fixed and forbids row j's current choice
        fixed = list(forced)
        for j in range(n_cur):
            if (j, cols[j]) in forced:
                continue
            child_forbidden = forbidden + [(j, cols[j])]
            sub = solve(fixed, child_forbidden)
            if sub is not None:
                heapq.heappush(heap, (sub[0], next(tie), sub[1], fixed, child_forbidden))
            fixed = fixed + [(j, cols[j])]
    return result


def stage_candidates(prev_stage: list, cur_stage: list, i: int, k: int, edge_weight=None):
    """Up to k candidate reuse sets for the stage pair (i-1, i), as [(gain, reuse_set), ...], best first.
    edge_weight(i, j, g, q, p) -> gain of edge (j, g, q, p); default 1.0 (ZAC's cardinality objective)."""
    forced, edges = reuse_graph(prev_stage, cur_stage)
    weight = np.full((len(cur_stage), len(prev_stage)), np.nan)
    reused_qubit = dict()
    for j, g, q, p in edges:
        weight[j, g] = 1.0 if edge_weight is None else edge_weight(i, j, g, q, p)
        reused_qubit[(j, g)] = q
    result = []
    for gain, matching in k_best_matchings(weight, k):
        reuse_set = set(forced)
        reuse_set.update(reused_qubit[(j, g)] for j, g in matching.items())
        result.append((gain, reuse_set))
    return result


def collect_reuse_candidates(gate_scheduling: list, k: int, edge_weight=None):
    """stage_candidates for every stage pair; entry i is the pair (i, i+1), the last entry is [(0.0, set())]"""
    candidates = [stage_candidates(gate_scheduling[i - 1], gate_scheduling[i], i, k, edge_weight)
                  for i in range(1, len(gate_scheduling))]
    candidates.append([(0.0, set())])
    return candidates


def weight_murty(architecture, mapping: list, eps: float = 1e-4):
    """Edge weight 1 + eps * dist, where dist is the sqrt-distance saved by reusing q:

        dist = sqrt d(G_prev[q], S[q]) + sqrt d(S[q], G_cur[q])     q skips its round trip
             + sqrt d(S[p], G_cur[p]) - sqrt d(S[p], G_prev[q])     p goes to q's site instead

    Candidates are ranked by number of reused qubits first; eps * dist only breaks ties, which needs
    eps < 1 / sum |dist| over a stage pair's edges.
    mapping: layout stack that dist is measured against"""
    def d(x, y):
        return math.sqrt(architecture.distance(*x, *y))
    
    def dist(i, q, p):
        G_prev, S, G_cur = mapping[2*i-1], mapping[2*i], mapping[2*i+1]
        dist_e = d(G_prev[q], S[q]) + d(S[q], G_cur[q]) + d(S[p], G_cur[p]) - d(S[p], G_prev[q])
        return dist_e   
    
    def edge_weight(i, j, g, q, p):
        w_e = 1.0 + eps * dist(i, q, p)
        return w_e
    return edge_weight


def initial_gate_layout(placer, home_mapping: list, list_gate: list):
    """Gate layout G0 of the first Rydberg stage."""
    return placer.gate_layout(home_mapping, None, list_gate[0:2], set(), set())


def check_held(placer, list_gate: list, layer: int, gate_mapping: list, reuse_set, held: dict):
    """Raise ValueError unless `held` is valid for the stage pair (layer, layer+1).

    A held qubit stays idle on its site after a gate until its next gate at stage `release`, which is
    placed on the same site.
    held: {q: (site, release)}, site in placer.site_of form"""
    if not held:
        return
    if layer + 1 >= len(list_gate):
        raise ValueError(f"held qubits {sorted(held)} after the last stage")
    next_gate_of = {q: gate for gate in list_gate[layer + 1] for q in gate}
    sites = dict()
    for q, (site, release) in held.items():
        if release <= layer:
            raise ValueError(f"qubit {q}: release stage {release} not after stage {layer}")
        if q in reuse_set:
            raise ValueError(f"qubit {q} is both held and in the reuse set")
        if placer.architecture.dict_SLM[gate_mapping[q][0]].entanglement_id == -1 or placer.site_of(gate_mapping[q]) != site:
            raise ValueError(f"qubit {q}: at {gate_mapping[q]} after stage {layer}, not on its held site {site}")
        if site in sites:
            raise ValueError(f"qubits {sites[site]} and {q} held on the same site {site}")
        sites[site] = q
        if release == layer + 1:
            gate = next_gate_of.get(q)
            if gate is None:
                raise ValueError(f"qubit {q}: released at stage {release} but has no gate there")
            partner = gate[0] if gate[1] == q else gate[1]
            if partner in reuse_set or partner in held:
                raise ValueError(f"gate {gate} of stage {release}: both qubits already in the zone")
        elif q in next_gate_of:
            raise ValueError(f"qubit {q}: held through stage {layer + 1} but has a gate there")
    for q in reuse_set:
        if gate_mapping[q] is not None and placer.architecture.dict_SLM[gate_mapping[q][0]].entanglement_id != -1 \
                and placer.site_of(gate_mapping[q]) in sites and sites[placer.site_of(gate_mapping[q])] != q:
            raise ValueError(f"reused qubit {q} shares site with held qubit {sites[placer.site_of(gate_mapping[q])]}")


def zone_move_eligible(list_gate: list, layer: int, reuse_set, held=None):
    """Qubits with a gate in both stage `layer` and layer+1 that are neither reused nor held."""
    if layer + 1 >= len(list_gate):
        return set()
    now = {q for gate in list_gate[layer] for q in gate}
    nxt = {q for gate in list_gate[layer + 1] for q in gate}
    return (now & nxt) - set(reuse_set) - set(held or ())


def check_zone_keep(placer, list_gate: list, layer: int, gate_mapping: list, reuse_set, held: dict, zone_keep):
    """Raise ValueError unless `zone_keep` is a valid zone-move set for the stage pair (layer, layer+1).

    A zone-moved qubit stays in the entanglement zone after stage `layer` and moves directly to its
    next gate's site (2 transfers instead of a round trip through storage)."""
    if not zone_keep:
        return
    if layer + 1 >= len(list_gate):
        raise ValueError(f"zone-move qubits {sorted(zone_keep)} after the last stage")
    nxt = {q for gate in list_gate[layer + 1] for q in gate}
    held = held or dict()
    for q in zone_keep:
        if q in reuse_set:
            raise ValueError(f"qubit {q} is both zone-moved and in the reuse set")
        if q in held:
            raise ValueError(f"qubit {q} is both zone-moved and held")
        if q not in nxt:
            raise ValueError(f"zone-move qubit {q} has no gate in stage {layer + 1}")
        if gate_mapping[q] is None or not placer.in_zone(gate_mapping[q]):
            raise ValueError(f"zone-move qubit {q}: at {gate_mapping[q]} after stage {layer}, not in the zone")


def check_zone_cycles(storage: list, gate_mapping: list, zone_keep):
    """Raise ZoneMoveCycleError if zone moves fill each other's vacated slots in a cycle, so that no
    order vacates every slot before it is filled. Conservative: a cycle inside one AOD job would be
    fine, but the batching is not known here."""
    from zac.placer.vmplacer import ZoneMoveCycleError  # circular import
    moving = {q for q in zone_keep if storage[q] != gate_mapping[q]}
    vacated_by = {storage[q]: q for q in moving}
    done = set()
    for start in moving:
        path = []
        q = start
        while q is not None and q not in done:
            if q in path:
                cycle = path[path.index(q):]
                error = ZoneMoveCycleError(f"zone moves form a cycle: {cycle}")
                error.cycle = cycle
                raise error
            path.append(q)
            q = vacated_by.get(gate_mapping[q])
        done.update(path)


def placement_step(placer, list_gate: list, home_mapping: list, gate_mapping: list, layer: int,
                   reuse_set, dynamic_placement: bool, hint=frozenset(), held=None, zone_keep=frozenset()):
    """Storage layout S after stage `layer` and gate layout G of stage layer+1 (None after the last
    stage) for a given reuse decision. Does not modify the placer.

    home_mapping: initial storage mapping
    gate_mapping: gate layout of stage `layer`
    reuse_set:    qubits that keep their site from stage layer to layer+1
    hint:         qubits expected to stay after stage layer+1; only used if reuse_set is non-empty
    held:         {q: (site, release)}, see check_held
    zone_keep:    zone-moved qubits, see check_zone_keep
    Raises InsufficientSitesError if the candidate is infeasible, ValueError if held or zone_keep is
    invalid."""
    reuse_set = set(reuse_set)
    held = held or dict()
    zone_keep = set(zone_keep)
    check_held(placer, list_gate, layer, gate_mapping, reuse_set, held)
    check_zone_keep(placer, list_gate, layer, gate_mapping, reuse_set, held, zone_keep)
    keep = reuse_set | set(held) | zone_keep
    if dynamic_placement:
        storage = placer.storage_layout(home_mapping, gate_mapping, list_gate[layer:], keep)
    else:
        # static placement: every qubit returns home, except the kept ones
        storage = deepcopy(home_mapping)
        for q in keep:
            storage[q] = gate_mapping[q]
    if layer + 1 >= len(list_gate):
        return storage, None
    gates = list_gate[layer+1:layer+3]
    next_hint = set(hint) if reuse_set and len(gates) > 1 else set()
    arriving = {q for q, (_, release) in held.items() if release == layer + 1}
    blocked = frozenset(site for site, release in held.values() if release > layer + 1)
    gate = placer.gate_layout(storage, gate_mapping, gates, reuse_set | arriving, next_hint, blocked)
    if zone_keep:
        check_zone_cycles(storage, gate, zone_keep)
    return storage, gate


def replay_placement(placer, list_gate: list, home_mapping: list, reuse_sets: list,
                     dynamic_placement: bool, hints=None, held=None, zone_keeps=None):
    """Full layout stack [S0, G0, S1, G1, ..., Sn] for a sequence of reuse decisions; entry `layer` of
    reuse_sets, hints, held and zone_keeps is placement_step's argument for that stage pair."""
    stack = [home_mapping, initial_gate_layout(placer, home_mapping, list_gate)]
    for layer in range(len(list_gate)):
        hint = hints[layer] if hints is not None else frozenset()
        held_l = held[layer] if held is not None else None
        zone_l = zone_keeps[layer] if zone_keeps is not None else frozenset()
        storage, gate = placement_step(placer, list_gate, home_mapping, stack[-1], layer,
                                       reuse_sets[layer], dynamic_placement, hint, held_l, zone_l)
        stack.append(storage)
        if gate is not None:
            stack.append(gate)
    return stack


@dataclass
class BeamPath:
    """One partial sequence of reuse decisions. Entry l of the per-pair lists is the pair (l, l+1).

    stack:         layouts so far; shared with the parent path, so never modify them in place
    reuse_sets:    reused qubits per pair
    cost:          sum of stage_cost over the decided pairs
    held_sets:     held qubits per pair, {q: (site, release)}
    held:          holds still running after the last decided pair
    zone_sets:     zone-moved qubits per pair
    zone_variants: which variants produced each pair's decision (for analysis)"""
    stack: list
    reuse_sets: list = field(default_factory=list)
    cost: float = 0.0
    held_sets: list = field(default_factory=list)
    held: dict = field(default_factory=dict)
    zone_sets: list = field(default_factory=list)
    zone_variants: list = field(default_factory=list)


# which idle qubits expand_path holds:
#   free  only on sites whose other qubit is not reused
#   all   on every possible site, giving up the other qubit's reuse
HOLD_VARIANTS = ("free", "all")
DEFAULT_HOLD_VARIANTS = HOLD_VARIANTS


def hold_variants(option):
    """Validated reuse_options["hold_variants"] (None = default)"""
    if option is None:
        return DEFAULT_HOLD_VARIANTS
    unknown = set(option) - set(HOLD_VARIANTS)
    if unknown:
        raise ValueError(f"unknown hold variants {sorted(unknown)}; expected some of {HOLD_VARIANTS}")
    return tuple(v for v in HOLD_VARIANTS if v in option)

# which eligible qubits expand_path zone-moves:
#   all      every one
#   no_stay  all except those placed back on their own slot
#   short    all except those whose direct move is not shorter than the trip through storage
ZONE_MOVE_VARIANTS = ("all", "no_stay", "short")
DEFAULT_ZONE_MOVE_VARIANTS = ("all",)


def zone_move_variants(option):
    """Variants for reuse_options["zone_move"]: falsy = off, True = default, or a list"""
    if not option:
        return ()
    if option is True:
        return DEFAULT_ZONE_MOVE_VARIANTS
    unknown = set(option) - set(ZONE_MOVE_VARIANTS)
    if unknown:
        raise ValueError(f"unknown zone_move variants {sorted(unknown)}; expected some of {ZONE_MOVE_VARIANTS}")
    return tuple(v for v in ZONE_MOVE_VARIANTS if v in option)


def place_zone(placer, list_gate: list, home_mapping: list, gate_mapping: list, layer: int, reuse_set,
               dynamic_placement: bool, held, zone_keep):
    """placement_step that drops the qubits of any zone-move cycle and retries; returns (S, G, zone_keep used)"""
    from zac.placer.vmplacer import ZoneMoveCycleError
    zone_keep = set(zone_keep)
    while True:
        try:
            S, G = placement_step(placer, list_gate, home_mapping, gate_mapping, layer, reuse_set,
                                  dynamic_placement, held=held, zone_keep=zone_keep)
            return S, G, zone_keep
        except ZoneMoveCycleError as e:
            zone_keep -= set(e.cycle)


def simulator_params(spec_path):
    """Fidelity and timing parameters as the simulator reads them from the architecture spec file.
    fidelity_idle is the crosstalk factor of an idle qubit in the zone during a pulse: the spec's
    "operation_fidelity" "idle_crosstalk" if present, else 1 - (1 - f_2Q) / 2."""
    if spec_path is None:
        raise ValueError("beam search needs the architecture spec path for the simulator parameters; "
                         "call ZAC.set_architecture_spec_path(path) before solve()")
    with open(spec_path) as f:
        spec = json.load(f)
    sim = Simulator()
    sim.set_arch_spec(spec)
    fidelity_idle = spec.get("operation_fidelity", {}).get("idle_crosstalk", sim.fidelity_2q_gate_for_idle)
    return {"fidelity_atom_transfer": sim.fidelity_atom_transfer, "time_coherence": sim.time_coherence,
            "time_atom_transfer": sim.time_atom_transfer, "time_1q_gate": sim.time_1q_gate,
            "fidelity_idle": fidelity_idle}


def make_stage_cost_fn(architecture, list_gate: list, settings: dict, sim_params: dict, crosstalk: bool = False):
    """cost(layer, G_layer, S_next, G_next): stage_cost with the circuit-wide settings bound.
    crosstalk: also charge held qubits fidelity_idle per Rydberg stage"""
    def cost(layer, G_layer, S_next, G_next):
        return stage_cost(architecture, 
                          list_gate, 
                          layer, 
                          G_layer, 
                          S_next, 
                          G_next, 
                          settings["routing_strategy"], 
                          settings["use_window"], 
                          settings["window_size"],
                          settings["n_aod"],
                          sim_params["fidelity_atom_transfer"],
                          sim_params["time_coherence"],
                          settings["n_qubit"],
                          settings["list_1q_gate"],
                          settings["time_1q_extra"],
                          rydberg_barrier=settings.get("rydberg_barrier", False),
                          fidelity_idle=sim_params["fidelity_idle"] if crosstalk else None)
    return cost
    


def initial_beam(placer, home_mapping: list, list_gate: list):
    """The single path before any decision."""
    G0 = initial_gate_layout(placer, home_mapping, list_gate)
    return [BeamPath([home_mapping, G0])]


def expand_path(placer, path: BeamPath, layer: int, list_gate: list, home_mapping: list,
                dynamic_placement: bool, k: int, eps: float, cost_fn, zone_move=(), hold: int = 0,
                hold_vars=DEFAULT_HOLD_VARIANTS):
    """Children of one path at the stage pair (layer, layer+1): the no-reuse child and one child per
    Murty candidate, each also with zone moves (zone_move: variants to try) and with new holds of up
    to `hold` idle stages (hold_vars: variants to try). Infeasible candidates are skipped."""
    from zac.placer.vmplacer import InsufficientSitesError

    G_layer = path.stack[-1]
    running = path.held
    # partners of held qubits released at layer+1 must not be reused: both would already be in the zone
    arriving = {q for q, (_, release) in running.items() if release == layer + 1}
    blocked_partners = set()
    if arriving and layer + 1 < len(list_gate):
        for gate in list_gate[layer + 1]:
            if gate[0] in arriving:
                blocked_partners.add(gate[1])
            elif gate[1] in arriving:
                blocked_partners.add(gate[0])

    def new_holds(r, variant):
        """Holds starting at this pair, {q: (site, release)}: at most one per site and per release gate."""
        last = min(len(list_gate), layer + 2 + hold)
        gate_at = {st: {q: g for g in list_gate[st] for q in g} for st in range(layer + 1, last)}
        held_q = set(running)
        taken = set()   # release gates that already take a held qubit
        for q, (_, rel) in running.items():
            if rel in gate_at and q in gate_at[rel]:
                taken.add((rel, tuple(gate_at[rel][q])))
        out = dict()
        for a, b in list_gate[layer]:
            for h, o in ((a, b), (b, a)):
                rel = next((st for st in range(layer + 1, last) if h in gate_at[st]), None)
                if rel is None or rel < layer + 2:
                    continue
                g = tuple(gate_at[rel][h])
                partner = g[0] if g[1] == h else g[1]
                if (rel, g) in taken or partner in held_q or partner in out:
                    continue
                if variant == "free" and o in r:
                    continue
                out[h] = (placer.site_of(G_layer[h]), rel)
                taken.add((rel, g))
                break   # one held qubit per site
        return out

    def hold_children(r):
        """Children of reuse set r that start new holds."""
        out = []
        seen = set()
        for variant in hold_vars:
            new = new_holds(r, variant)
            key = frozenset(new)
            if not new or key in seen:
                continue
            seen.add(key)
            # the other qubit of a held site has to leave
            leaving = {o for a, b in list_gate[layer] for h, o in ((a, b), (b, a)) if h in new}
            r2 = set(r) - leaving
            held = dict(running)
            held.update(new)
            z = zone_move_eligible(list_gate, layer, r2, held) if zone_move else set()
            try:
                out.append(make_child(r2, held, z, ("hold_" + variant,)))
            except (InsufficientSitesError, ValueError):
                continue
        return out

    def make_child(r, held, z=frozenset(), labels=("none",)):
        if z:
            S, G, z = place_zone(placer, list_gate, home_mapping, G_layer, layer, r, dynamic_placement, held, z)
        else:
            S, G = placement_step(placer, list_gate, home_mapping, G_layer, layer, r, dynamic_placement, held=held)
        return BeamPath(path.stack + ([S] if G is None else [S, G]), path.reuse_sets + [set(r)],
                        path.cost + cost_fn(layer, G_layer, S, G), path.held_sets + [dict(held)],
                        {q: v for q, v in held.items() if v[1] > layer + 1},
                        path.zone_sets + [set(z)], path.zone_variants + [tuple(labels)])

    def zone_children(r, base):
        """Zone-move variants of reuse set r; base is its child without zone moves."""
        eligible = zone_move_eligible(list_gate, layer, r, running)
        if not eligible:
            return []
        arch = placer.architecture
        d = lambda a, b: math.dist(arch.exact_SLM_location_tuple(a), arch.exact_SLM_location_tuple(b))  # noqa: E731
        try:
            all_child = make_child(r, running, eligible, ("all",))
        except InsufficientSitesError:
            return []
        z_all = all_child.zone_sets[-1]
        S_b, G_b = base.stack[-2:]
        S_a, G_a = all_child.stack[-2:]
        variants = {}   # frozenset(Z) -> labels, in ZONE_MOVE_VARIANTS order
        if "all" in zone_move:
            variants.setdefault(frozenset(z_all), []).append("all")
        if "no_stay" in zone_move:
            z = frozenset(q for q in z_all if G_a[q] != S_a[q])
            variants.setdefault(z, []).append("no_stay")
        if "short" in zone_move:
            z = frozenset(q for q in z_all if d(S_a[q], G_a[q]) < d(G_layer[q], S_b[q]) + d(S_b[q], G_b[q]))
            variants.setdefault(z, []).append("short")
        out = []
        for z, labels in variants.items():
            if not z:
                continue   # same as the Z = {} child
            if z == frozenset(z_all):
                all_child.zone_variants[-1] = tuple(labels)
                out.append(all_child)
                continue
            try:
                out.append(make_child(r, running, z, labels))
            except InsufficientSitesError:
                continue
        return out

    child = make_child(set(), running)
    S0, G0 = child.stack[-2:] if layer + 1 < len(list_gate) else (child.stack[-1], None)
    children = [child]
    if layer + 1 < len(list_gate):
        edge_weight = weight_murty(placer.architecture, path.stack + [S0, G0], eps)
        candidates = stage_candidates(list_gate[layer], list_gate[layer+1], layer+1, k, edge_weight)
        for _, r in candidates:
            if not r or r & blocked_partners:
                continue
            try:
                children.append(make_child(r, running))
            except InsufficientSitesError:
                continue
        bases = list(children)   # Z = {}, no new holds
        if zone_move:
            for base in bases:
                children.extend(zone_children(base.reuse_sets[-1], base))
        if hold:
            for base in bases:
                children.extend(hold_children(base.reuse_sets[-1]))
    return children

        

def layout_key(path: BeamPath):
    """Key for merging paths in the same state. Running holds are included because the layouts do not
    show when a held qubit is released."""
    layouts = tuple(tuple(tuple(loc) for loc in layout) for layout in path.stack[-2:])
    return layouts, tuple(sorted(path.held.items()))


def select_beam(children: list, B: int):
    """The B cheapest children, keeping only the cheapest of those with equal layout_key."""
    layout_keys = set()
    beam = []
    children.sort(key=lambda b: b.cost)
    for c in children:
        key = layout_key(c)
        if key in layout_keys:
            continue
        layout_keys.add(key)
        beam.append(c)
        if len(beam) >= B:
            break
    return beam
    




def beam_search(placer, list_gate: list, home_mapping: list, dynamic_placement: bool,
                B: int, k: int, eps: float, cost_fn, zone_move=(), hold: int = 0,
                hold_vars=DEFAULT_HOLD_VARIANTS):
    """Cheapest path found by a beam search of width B over all stage pairs."""
    beam = initial_beam(placer, home_mapping, list_gate)
    for layer in range(len(list_gate)):
        children = [c for path in beam for c in expand_path(placer, path, layer, list_gate, home_mapping,
                                                            dynamic_placement, k, eps, cost_fn, zone_move, hold,
                                                            hold_vars)]
        beam = select_beam(children, B)
    return min(beam, key=lambda b: b.cost)


def run_beam_placement(placer, architecture, qubit_mapping, list_gate, dynamic_placement, list_reuse_qubits):
    """run_intermediate_placement in beam mode.

    reuse_options: "beam" (B), "k" (default 5), "eps" (weight_murty tie-break, default 1e-4),
    "zone_move" (default off), "hold" (max idle stages, default 0), "hold_variants", "crosstalk"
    (default False).
    Sets placer.mapping, list_reuse_qubits (in place) and placer.beam_result."""
    placer.architecture = architecture
    options = getattr(placer, "reuse_options", None) or dict()
    B = options["beam"]
    k = options.get("k", 5)
    eps = options.get("eps", 1e-4)
    zone_move = zone_move_variants(options.get("zone_move", False))
    hold = int(options.get("hold", 0))
    hold_vars = hold_variants(options.get("hold_variants"))
    crosstalk = bool(options.get("crosstalk", False))
    if zone_move and not placer.beam_settings.get("rydberg_barrier", False):
        # AOD jobs may then overlap a Rydberg pulse, which stage_cost does not model
        warnings.warn("zone moves without the rydberg_barrier setting: stage_cost is not exact for them")
    sim_params = simulator_params(placer.beam_settings["arch_spec_path"])
    if (sim_params["time_atom_transfer"] != architecture.time_atom_transfer
            or sim_params["time_1q_gate"] != architecture.time_1qGate):
        warnings.warn(
            f"beam score busy times differ from the simulator's: atom transfer "
            f"{architecture.time_atom_transfer} vs {sim_params['time_atom_transfer']} us, 1Q gate "
            f"{architecture.time_1qGate} vs {sim_params['time_1q_gate']} us")
    cost_fn = make_stage_cost_fn(architecture, list_gate, placer.beam_settings, sim_params, crosstalk)
    best = beam_search(placer, list_gate, qubit_mapping[0], dynamic_placement, B, k, eps, cost_fn, zone_move, hold,
                       hold_vars)
    placer.mapping = best.stack
    for l, reuse_set in enumerate(best.reuse_sets):
        list_reuse_qubits[l] = set(reuse_set) | set(best.held_sets[l])
    placer.beam_result = best


def run_intermediate_placement(placer, architecture, qubit_mapping, list_gate, dynamic_placement, list_reuse_qubits):
    """Intermediate placement: the beam search if reuse_options["beam"] is set, else ZAC's greedy loop.

    Options of the greedy loop:
      murty         choose each reuse set by weight_murty on the no-reuse layout (default False)
      k, eps        Murty candidates kept (default 1), weight_murty tie-break (default 1e-4)
      hint          "upfront" (as ZAC) or "none": hint for the next stage's gate layout
      decision_log  directory for a per-stage log, see write_decision_log"""
    options = getattr(placer, "reuse_options", None) or dict()
    if options.get("beam"):
        return run_beam_placement(placer, architecture, qubit_mapping, list_gate, dynamic_placement, list_reuse_qubits)
    placer.architecture = architecture
    placer.list_reuse_qubit = list_reuse_qubits
    use_murty = options.get("murty", False)
    murty_k = options.get("k", 1)
    murty_eps = options.get("eps", 1e-4)
    placer.reuse_candidates = [[] for _ in list_gate]
    log_dir = options.get("decision_log")
    hint_mode = options.get("hint", "upfront")
    if hint_mode not in ("upfront", "none"):
        raise ValueError(f"reuse_options hint: {hint_mode!r}, expected 'upfront' or 'none'")
    decisions = []
    print("[INFO] ZAC: Minimum-weight-full-matching-based intermediate placement: Start")
    if placer.print_detail:
        print("[INFO]               Gate placement: Start")
    placer.place_gate(qubit_mapping, list_gate[0:2], 0, False)
    for layer in range(len(list_gate)):
        row = {"layer": layer, "upfront": sorted(list_reuse_qubits[layer]), "candidates": None,
               "chosen": None, "hint": None, "filter": None, "final": None}
        # the case that don't reuse qubits
        if dynamic_placement:
            if placer.print_detail:
                print("[INFO]               Qubit placement: Start")
            placer.place_qubit(list_gate[layer:], layer, False)
        else:
            placer.mapping.append(deepcopy(placer.mapping[0]))  # keep the initial mapping for static placement
        if layer + 1 < len(list_gate):
            if placer.print_detail:
                print("[INFO]               Gate placement: Start")
            placer.place_gate(placer.mapping[-2:], list_gate[layer+1:layer+3], layer+1, False)
        # choose this stage pair's reuse set from the no-reuse layout just computed
        if use_murty and layer + 1 < len(list_gate):
            assert len(placer.mapping) == 2 * layer + 4
            edge_weight = weight_murty(architecture, placer.mapping, murty_eps)
            cands = stage_candidates(list_gate[layer], list_gate[layer+1], layer+1, murty_k, edge_weight)
            placer.reuse_candidates[layer] = cands
            list_reuse_qubits[layer] = set(cands[0][1])
            row["candidates"] = [[gain, len(reuse_set)] for gain, reuse_set in cands]
        row["chosen"] = sorted(list_reuse_qubits[layer])
        # the case that reuse qubits
        if len(list_reuse_qubits[layer]) > 0:
            if dynamic_placement:
                if placer.print_detail:
                    print("[INFO]               Qubit placement: Start")
                placer.place_qubit(list_gate[layer:], layer, True)
            else:
                placer.mapping.append(deepcopy(placer.mapping[0]))  # keep the initial mapping for static placement
                for q in list_reuse_qubits[layer]:
                    placer.mapping[-1][q] = placer.mapping[-4][q] 
            if layer + 1 < len(list_gate):
                if placer.print_detail:
                    print("[INFO]               Gate placement: Start")
                saved_hint = list_reuse_qubits[layer + 1]
                if hint_mode == "none":
                    list_reuse_qubits[layer + 1] = set()
                if layer + 2 < len(list_gate):
                    row["hint"] = sorted(list_reuse_qubits[layer + 1])
                placer.place_gate([placer.mapping[-4], placer.mapping[-1]], list_gate[layer+1:layer+3], layer+1, True)
                list_reuse_qubits[layer + 1] = saved_hint
                # keep the mapping with shorter distance
                cost_no_reuse, cost_reuse, kept = filter_mapping(placer, layer)
                row["filter"] = {"cost_no_reuse": cost_no_reuse, "cost_reuse": cost_reuse, "kept": kept}
        row["final"] = sorted(list_reuse_qubits[layer])
        decisions.append(row)

    if log_dir:
        write_decision_log(log_dir, getattr(placer, "circuit_name", "circuit"), decisions)
    print("[INFO] ZAC: Minimum-weight-full-matching-based intermediate placement: Finish")


def write_decision_log(log_dir, name, decisions):
    """Write <name>_decisions.json, one row per stage pair:
      upfront     ZAC's up-front reuse set
      candidates  [[gain, size], ...] from Murty
      chosen      reuse set tried
      hint        hint used for stage layer+1
      filter      filter_mapping's costs and verdict
      final       reuse set after filter_mapping"""
    os.makedirs(log_dir, exist_ok=True)
    with open(os.path.join(log_dir, f"{name}_decisions.json"), "w") as f:
        json.dump(decisions, f, indent=1)


def filter_mapping(placer, layer):
    # cost for mapping without reuse
    last_gate_mapping = placer.mapping[-5]
    qubit_mapping = placer.mapping[-4]
    gate_mapping = placer.mapping[-3]
    cost_no_reuse = 0
    movement_parallel_movement_1 = dict()
    movement_parallel_movement_2 = dict()
    
    for q in range(len(last_gate_mapping)):
        if last_gate_mapping[q] != gate_mapping[q]:
            # ! gate mapping slm idx
            slm_idx1 = placer.architecture.dict_SLM[last_gate_mapping[q][0]].entanglement_id
            slm_idx2 = placer.architecture.dict_SLM[qubit_mapping[q][0]].entanglement_id
            key = (slm_idx1, last_gate_mapping[q][1], slm_idx2, qubit_mapping[q][1])
            dis = placer.architecture.distance(last_gate_mapping[q][0], last_gate_mapping[q][1], last_gate_mapping[q][2], qubit_mapping[q][0], qubit_mapping[q][1], qubit_mapping[q][2])
            if key in movement_parallel_movement_1:
                movement_parallel_movement_1[key] = max(movement_parallel_movement_1[key], dis)
            else:
                movement_parallel_movement_1[key] = dis
        if qubit_mapping[q] != gate_mapping[q]:
            slm_idx1 = placer.architecture.dict_SLM[gate_mapping[q][0]].entanglement_id
            slm_idx2 = placer.architecture.dict_SLM[qubit_mapping[q][0]].entanglement_id
            key = (slm_idx2, qubit_mapping[q][1], slm_idx1, gate_mapping[q][1])
            dis = placer.architecture.distance(qubit_mapping[q][0], qubit_mapping[q][1], qubit_mapping[q][2], gate_mapping[q][0], gate_mapping[q][1], gate_mapping[q][2])
            if key in movement_parallel_movement_2:
                movement_parallel_movement_2[key] = max(movement_parallel_movement_2[key], dis)
            else:
                movement_parallel_movement_2[key] = dis
    for key in movement_parallel_movement_1:
        cost_no_reuse += math.sqrt(movement_parallel_movement_1[key])
    for key in movement_parallel_movement_2:
        cost_no_reuse += math.sqrt(movement_parallel_movement_2[key])
    # cost for mapping with reuse
    gate_mapping = placer.mapping[-1]
    qubit_mapping = placer.mapping[-2]
    cost_reuse = 0
    movement_parallel_movement_1 = dict()
    movement_parallel_movement_2 = dict()
    for q in range(len(last_gate_mapping)):
        if last_gate_mapping[q] != gate_mapping[q]:
            slm_idx1 = placer.architecture.dict_SLM[last_gate_mapping[q][0]].entanglement_id
            slm_idx2 = placer.architecture.dict_SLM[qubit_mapping[q][0]].entanglement_id
            key = (slm_idx1, last_gate_mapping[q][1], slm_idx2, qubit_mapping[q][1])
            dis = placer.architecture.distance(last_gate_mapping[q][0], last_gate_mapping[q][1], last_gate_mapping[q][2], qubit_mapping[q][0], qubit_mapping[q][1], qubit_mapping[q][2])
            if key in movement_parallel_movement_1:
                movement_parallel_movement_1[key] = max(movement_parallel_movement_1[key], dis)
            else:
                movement_parallel_movement_1[key] = dis
        if qubit_mapping[q] != gate_mapping[q]:
            slm_idx1 = placer.architecture.dict_SLM[gate_mapping[q][0]].entanglement_id
            slm_idx2 = placer.architecture.dict_SLM[qubit_mapping[q][0]].entanglement_id
            key = (slm_idx2, qubit_mapping[q][1], slm_idx1, gate_mapping[q][1])
            dis = placer.architecture.distance(qubit_mapping[q][0], qubit_mapping[q][1], qubit_mapping[q][2], gate_mapping[q][0], gate_mapping[q][1], gate_mapping[q][2])
            if key in movement_parallel_movement_2:
                movement_parallel_movement_2[key] = max(movement_parallel_movement_2[key], dis)
            else:
                movement_parallel_movement_2[key] = dis
    for key in movement_parallel_movement_1:
        cost_reuse += math.sqrt(movement_parallel_movement_1[key])
    for key in movement_parallel_movement_2:
        cost_reuse += math.sqrt(movement_parallel_movement_2[key])
    kept = not (COST_ATOM_TRANSFER * pow((1 - cost_no_reuse/1.5e6), placer.n_qubit) >  pow((1 - cost_reuse/1.5e6), placer.n_qubit))
    if not kept:
        placer.list_reuse_qubit[layer] = []
        placer.mapping.pop(-1)
        placer.mapping.pop(-1)
    else:
        placer.mapping.pop(-3)
        placer.mapping.pop(-3)
    return cost_no_reuse, cost_reuse, kept
