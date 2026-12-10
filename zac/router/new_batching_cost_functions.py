"""Transition cost for the beam search, built on ZAC's batching and job timing.

stage_cost is the -log fidelity of one stage-pair transition, using the router's own batches, job
durations and scheduling rules. The batching functions are a copy of batching_cost_functions.py, so
the cost model can change without affecting the router."""
import heapq
import math
import subprocess
from copy import deepcopy

from zac.router.batching_cost_functions import order_in_leg

# distance of AOD row and col to some trap (um)
PARKING_DIST = 1


def sort_by_move_distance(architecture, remain_graph: list, initial_mapping: list, final_mapping: list):
    """maximalis_sort ordering: longest move first."""
    return sorted(remain_graph, key=lambda x: (math.dist(architecture.exact_SLM_location_tuple(initial_mapping[x]),
                                                         architecture.exact_SLM_location_tuple(final_mapping[x]))), reverse=True)


def move_batches(architecture, remain_graph: list, initial_mapping: list, final_mapping: list,
                 routing_strategy: str, use_window: bool, window_size: int, batch: int = 0):
    """Split one leg's moves into AOD-compatible batches, one rearrangeJob each. The order of
    remain_graph matters (greedy). `batch` is a counter for KaMIS temp file names.
    Returns (list of sets of qubits, updated counter)."""
    batches = []
    while remain_graph:
        # graph construction
        vectors = graph_construction(architecture, remain_graph, initial_mapping, final_mapping, use_window, window_size)
        # collect violation
        violations = collect_violation(vectors)
        # solve MIS
        if routing_strategy == "mis":
            moved_qubits = kamis_solve(len(vectors), violations, batch)
        else:
            moved_qubits = maximalis_solve(len(vectors), violations)
        set_aod = {remain_graph[i] for i in moved_qubits} # use to record aods per movement layer
        batches.append(set_aod)
        remain_graph = [q for q in remain_graph if q not in set_aod]
        batch += 1
    return batches, batch


def job_duration(architecture, set_aod_qubit: set, initial_mapping: list, final_mapping: list):
    """Duration (us) of the rearrangeJob for one batch; arguments as build_job."""
    return get_duration(architecture, build_job(architecture, set_aod_qubit, initial_mapping, final_mapping))


def build_job(architecture, set_aod_qubit: set, initial_mapping: list, final_mapping: list):
    """The rearrangeJob the router would write for one batch, with "insts" expanded.
    initial_mapping, final_mapping: where the batch's qubits start and end, in the direction of travel"""
    pickup_dict = dict() # key: array and row, value: a list of qubit in the same row
    for q in set_aod_qubit:
        x, y = architecture.exact_SLM_location_tuple(initial_mapping[q])
        if y in pickup_dict:
            pickup_dict[y].append(q)
        else:
            pickup_dict[y] = [q]
    aod_qubits, begin_locs, end_locs = [], [], []
    for qubits in pickup_dict.values():
        aod_qubits.append(qubits)
        begin_locs.append([[q, *initial_mapping[q]] for q in qubits])
        end_locs.append([[q, *final_mapping[q]] for q in qubits])

    inst = {"type": "rearrangeJob", "aod_qubits": aod_qubits, "begin_locs": begin_locs, "end_locs": end_locs}
    inst["insts"] = expand_arrangement(architecture, inst)
    return inst


def job_timing(architecture, set_aod_qubit: set, initial_mapping: list, final_mapping: list):
    """(duration, activate_end, deactivate_begin) of one batch's job, relative to its start. A job filling
    a site may start at (activate end of the job that left it) - (its own first deactivate begin)."""
    inst = build_job(architecture, set_aod_qubit, initial_mapping, final_mapping)
    duration = get_duration(architecture, inst)
    activate_end, deactivate_begin = 0.0, 0.0
    for step in inst["insts"]:
        if step["type"].split(":")[0] == "activate":
            activate_end = max(activate_end, step["end_time"])
    for step in inst["insts"]:
        if step["type"].split(":")[0] == "deactivate":
            deactivate_begin = step["begin_time"]
            break
    return duration, activate_end, deactivate_begin


# Stage pair (layer, layer+1) has two legs; a reused qubit is in neither:
#   out-leg  G_layer -> S_next   qubits of list_gate[layer]
#   in-leg   S_next  -> G_next   qubits of list_gate[layer+1]

def leg_moves(architecture, gates: list, from_mapping: list, to_mapping: list, routing_strategy: str):
    """Qubits of `gates` that move in one leg, ordered as the router passes them to move_batches. Gate
    order matters even when sorting by distance: the sort is stable and batching is greedy."""
    moved_qubits = []
    for gate in gates:
        for q in gate:
            if from_mapping[q] != to_mapping[q]:
                moved_qubits.append(q)
    if routing_strategy not in ("mis", "maximalis"):
        moved_qubits = sort_by_move_distance(architecture, moved_qubits, from_mapping, to_mapping)
    return moved_qubits


def leg_time(architecture, gates: list, from_mapping: list, to_mapping: list, routing_strategy: str,
             use_window: bool, window_size: int, n_aod: int = 1):
    """(time in us, batches, durations) of one leg on n_aod AODs, with the router's batching and job timing."""
    moves = leg_moves(architecture, gates, from_mapping, to_mapping, routing_strategy)
    if not moves:
        return 0.0, [], []
    batches, _ = move_batches(architecture, moves, from_mapping, to_mapping,
                              routing_strategy, use_window, window_size)
    batches = order_in_leg(batches, from_mapping, to_mapping)
    durations = [job_duration(architecture, b, from_mapping, to_mapping) for b in batches]
    if n_aod == 1:
        return sum(durations), batches, durations
    return lpt_makespan(durations, n_aod), batches, durations


def lpt_makespan(durations: list, n_aod: int):
    """Finish time of jobs run longest first, each on the AOD that is free earliest. Dependencies between
    jobs are ignored, so this can underestimate the router's time."""
    aod_free = [(0.0, i) for i in range(n_aod)]  # (time this AOD becomes free, AOD id)
    makespan = 0.0
    for d in sorted(durations, reverse=True):
        free_at, aod = heapq.heappop(aod_free)
        end = free_at + d
        makespan = max(makespan, end)
        heapq.heappush(aod_free, (end, aod))
    return makespan


def transition_schedule(out_jobs: list, in_jobs: list, qubits_1q: set, t1q: float, next_qubits, n_aod: int = 1,
                        barrier: bool = False):
    """Time (us) from the end of Rydberg stage layer to the start of stage layer+1 under the router's
    scheduling rules. Returns (t_transition, out_end, in_end, t1q_end).

    out_jobs, in_jobs: jobs of each leg in batch order, see leg_jobs
    qubits_1q, t1q:    qubits and duration of the 1Q layer after stage layer
    next_qubits:       qubits of stage layer+1, or None after the last stage
    barrier:           the router's rydberg_barrier setting

    Jobs run longest first on the AOD that is free earliest, once their qubits are ready; in-leg jobs
    also wait for their destination sites to be vacated. All AODs are assumed free at time 0, which is
    exact for 1 AOD or with the barrier. Not modelled: a 1Q layer that starts before stage layer ends."""
    aod_free = [(0.0, i) for i in range(n_aod)]
    t1q_end = t1q if qubits_1q else 0.0
    ready = {q: t1q_end for q in qubits_1q}   # qubit -> time its last instruction ends
    left_site = {}                            # site -> activate end of the job that left it

    def run(jobs, site_dep):
        # longest first, but never before a job it depends on (as Router_mixin.dependency_order)
        deps = [set() for _ in jobs]
        if site_dep:
            for j, job in enumerate(jobs):
                for i, other in enumerate(jobs):
                    if i != j and job["dst"] & other["src"]:
                        deps[j].add(i)
        pending = sorted(range(len(jobs)), key=lambda i: (jobs[i]["duration"], i), reverse=True)
        done = set()
        end_max = 0.0
        while pending:
            k = next(k for k, i in enumerate(pending) if deps[i] <= done)
            i = pending.pop(k)
            job = jobs[i]
            free_at, aod = heapq.heappop(aod_free)
            dep = max((ready.get(q, 0.0) for q in job["qubits"]), default=0.0)
            if site_dep:
                for site in job["dst"]:
                    if site in left_site:
                        dep = max(dep, left_site[site] - job["deactivate_begin"])
            begin = max(free_at, dep)
            end = begin + job["duration"]
            heapq.heappush(aod_free, (end, aod))
            for q in job["qubits"]:
                ready[q] = end
            for site in job["src"]:
                left_site[site] = begin + job["activate_end"]
            done.add(i)
            end_max = max(end_max, end)
        return end_max

    out_end = run(out_jobs, site_dep=False)
    in_end = run(in_jobs, site_dep=True)
    if next_qubits is None:
        return max(out_end, t1q_end), out_end, in_end, t1q_end
    t = max((ready.get(q, 0.0) for q in next_qubits), default=0.0)
    if barrier:
        t = max(t, out_end, in_end)
    return t, out_end, in_end, t1q_end


def leg_jobs(architecture, gates: list, from_mapping: list, to_mapping: list, routing_strategy: str,
             use_window: bool, window_size: int):
    """One leg's batches as transition_schedule jobs, in the router's write order."""
    moves = leg_moves(architecture, gates, from_mapping, to_mapping, routing_strategy)
    if not moves:
        return []
    batches, _ = move_batches(architecture, moves, from_mapping, to_mapping, routing_strategy, use_window, window_size)
    batches = order_in_leg(batches, from_mapping, to_mapping)
    jobs = []
    for b in batches:
        duration, activate_end, deactivate_begin = job_timing(architecture, b, from_mapping, to_mapping)
        jobs.append({"qubits": b, "duration": duration, "activate_end": activate_end,
                     "deactivate_begin": deactivate_begin,
                     "src": {tuple(from_mapping[q]) for q in b}, "dst": {tuple(to_mapping[q]) for q in b}})
    return jobs


def stage_cost(architecture, list_gate: list, layer: int, G_layer: list, S_next: list, G_next,
               routing_strategy: str, use_window: bool, window_size: int, n_aod: int = 1,
               fidelity_atom_transfer: float = 0.999, time_coherence: float = 1.5e6, n_qubit: int = None,
               list_1q_gate: list = None, time_1q_extra: float = 0.0, return_parts: bool = False,
               rydberg_barrier: bool = False, fidelity_idle: float = None):
    """-log F of the transition from Rydberg stage `layer` to layer+1; lower is better.

    G_layer, S_next, G_next: gate, storage and next gate layout (G_next is None after the last stage)
    fidelity_atom_transfer, time_coherence: the simulator's values
    list_1q_gate:    1Q gates [(name, q), ...] after each Rydberg stage; None = no 1Q gates
    time_1q_extra:   added to the 1Q layer's duration
    rydberg_barrier: the router's setting
    fidelity_idle:   crosstalk factor per idle qubit in the zone during stage layer+1; None = off
    return_parts:    return a dict of the cost terms, times and batches instead of the cost

    Transfers cost -log fidelity_atom_transfer per pickup and drop. Coherence uses the first-order
    idle time summed over qubits / time_coherence, with busy times as in the simulator."""
    if n_qubit is None:
        n_qubit = len(G_layer)
    route = (routing_strategy, use_window, window_size)
    out_jobs = leg_jobs(architecture, list_gate[layer], G_layer, S_next, *route)
    in_jobs, next_qubits = [], None
    if G_next is not None:
        in_jobs = leg_jobs(architecture, list_gate[layer + 1], S_next, G_next, *route)
        next_qubits = {q for gate in list_gate[layer + 1] for q in gate}
    gates_1q = list_1q_gate[layer] if list_1q_gate is not None else []
    n_1q = len(gates_1q)
    t_1q = architecture.time_1qGate * n_1q + time_1q_extra if n_1q else 0.0
    t, _, _, _ = transition_schedule(out_jobs, in_jobs, {g[1] for g in gates_1q}, t_1q, next_qubits, n_aod,
                                     barrier=rydberg_barrier)

    n_moved_out = sum(len(j["qubits"]) for j in out_jobs)
    n_moved_in = sum(len(j["qubits"]) for j in in_jobs)
    n_moved = n_moved_out + n_moved_in
    cost_transfer = 2 * n_moved * (-math.log(fidelity_atom_transfer))
    cost_coherence = (n_qubit * t - 2 * architecture.time_atom_transfer * n_moved
                      - architecture.time_1qGate * n_1q) / time_coherence

    # held qubits: in the zone during stage layer+1 but not in one of its gates
    n_idle = 0
    if G_next is not None:
        n_idle = sum(1 for q, loc in enumerate(G_next) if q not in next_qubits
                     and architecture.dict_SLM[loc[0]].entanglement_id != -1)
    cost_crosstalk = n_idle * -math.log(fidelity_idle) if fidelity_idle is not None else 0.0

    cost = cost_transfer + cost_coherence + cost_crosstalk
    if not return_parts:
        return cost
    t_out = sum(j["duration"] for j in out_jobs)
    t_in = sum(j["duration"] for j in in_jobs)
    return {"cost": cost, "transfer": cost_transfer, "coherence": cost_coherence,
            "crosstalk": cost_crosstalk, "n_idle": n_idle,
            "t": t, "t_out": t_out, "t_in": t_in, "t_1q": t_1q, "t_1q_hidden": t_out + t_in + t_1q - t,
            "n_moved_out": n_moved_out, "n_moved_in": n_moved_in, "n_1q": n_1q,
            "batches_out": [j["qubits"] for j in out_jobs], "batches_in": [j["qubits"] for j in in_jobs]}


def graph_construction(architecture, remain_graph: list, initial_mapping: list, final_mapping: list, use_window: bool, window_size: int):
    vectors = []
    if use_window:
        vector_length = min(window_size, len(remain_graph))
    else:
        vector_length = len(remain_graph)
    vectors = [(0,0,0,0, ) for _ in range(vector_length)]
    i = 0
    for i, q in enumerate(remain_graph):
        (q_x, q_y) = architecture.exact_SLM_location_tuple(initial_mapping[q])
        (site_x, site_y) = architecture.exact_SLM_location_tuple(final_mapping[q])
        vectors[i] = (q_x, site_x, q_y, site_y, )
    return vectors


def collect_violation(vectors: list):
    violations = []
    for i in range(len(vectors)):
        for j in range(i+1, len(vectors)):
            if not compatible_2D(vectors[i], vectors[j]):
                violations.append((i, j))
    return violations


def compatible_2D(a, b):
    """
    check if move a and b can be performed simultaneously
    """
    #######
    if a[0] == b[0] and a[1] != b[1]:
        return False
    if a[1] == b[1] and a[0] != b[0]:
        return False
    if a[0] < b[0] and a[1] >= b[1]:
        return False
    if a[0] > b[0] and a[1] <= b[1]:
        return False

    if a[2] == b[2] and a[3] != b[3]:
        return False
    if a[3] == b[3] and a[2] != b[2]:
        return False
    if a[2] < b[2] and a[3] >= b[3]:
        return False
    if a[2] > b[2] and a[3] <= b[3]:
        return False


    return True


def maximalis_solve(n, edges):
    """
    solve maximal independent set
    """
    # assum the vertices are sorted based on qubit distance
    is_node_conflict = [False for _ in range(n)]
    node_neighbors = {i: [] for i in range(n)}
    for edge in edges:
        node_neighbors[edge[0]].append(edge[1])
        node_neighbors[edge[1]].append(edge[0])
    result = []
    for i in range(len(is_node_conflict)):
        if is_node_conflict[i]:
            continue
        else:
            result.append(i)
            for j in node_neighbors[i]:
                is_node_conflict[j] = True
    return result


def kamis_solve(n, edges, batch):
    """
    solve maximum independent set by KaMIS
    """
    adj = [[] for _ in range(n)]
    for edge in edges:
        adj[edge[0]].append(edge[1])
        adj[edge[1]].append(edge[0])
    for i in range(n):
        adj[i].sort()
    with open(f"mis/tmp/mis_{batch}.in", "w") as f:
        f.write(f"{n} {len(edges)}\n")
        for i in range(n):
            tmp = ""
            for j in adj[i]:
                tmp += str(j+1)
                tmp += " "
            tmp += "\n"
            f.write(tmp)
    with open(f"mis/tmp/mis_{batch}.log", "w") as f:
        subprocess.run(
            ["mis/redumis", f"mis/tmp/mis_{batch}.in", "--output", f"mis/tmp/mis_{batch}.out", "--time_limit", "3600"], stdout=f)
    with open(f"mis/tmp/mis_{batch}.out", "r") as f:
        lines = f.readlines()
    return [i for i, line in enumerate(lines) if line.startswith("1")]


def expand_arrangement(architecture, inst: dict):
    details = []  # all detailed instructions

    # ---------------------- find out number of cols ----------------------
    all_col_x = [] # all the x coord of qubits
    coords = [] # coords of qubits, shape is same as "begin_locs"
    # these coords are going to be updated as we construct the detail insts

    for locs in inst["begin_locs"]:
        coords_row = []
        for loc in locs:

            exact_location = architecture.exact_SLM_location(loc[1], loc[2], loc[3])
            coords_row.append({
                "id": loc[0],
                "x": exact_location[0],
                "y": exact_location[1],
            })

            all_col_x.append(exact_location[0])

        coords.append(coords_row)

    init_coords = deepcopy(coords)

    all_col_x = sorted(all_col_x)

    # assign AOD column ids based on all x coords needed
    col_x_to_id = {all_col_x[i]: i for i in range(len(all_col_x))}
    # ---------------------------------------------------------------------

    # -------------------- activation and parking -------------------------
    all_col_idx_sofar = [] # which col has been activated
    for row_id, locs in enumerate(inst["begin_locs"]): # each row

        row_y = architecture.exact_SLM_location(
            locs[0][1],
            locs[0][2],
            locs[0][3],
        )[1]
        row_loc = [locs[0][1], locs[0][2]]

        # before activation, adjust column position. This is necessary
        # whenever cols are parked (the `parking` movement below).
        shift_back = {
            "type": "move",
            "move_type": "before",
            "row_id": [],
            "row_y_begin": [],
            "row_y_end": [],
            "row_loc_begin": [],
            "row_loc_end": [],
            "col_id": [],
            "col_x_begin": [],
            "col_x_end": [],
            "col_loc_begin": [],
            "col_loc_end": [],
            "begin_coord": deepcopy(coords),
            "end_coord": [],
        }

        # activate one row and some columns
        activate = {
            "type": "activate",
            "row_id": [row_id, ],
            "row_y": [row_y, ],
            "row_loc": [row_loc, ],
            "col_id": [],
            "col_x": [],
            "col_loc": [],
        }

        for j, loc in enumerate(locs):
            col_x = architecture.exact_SLM_location(
                loc[1],
                loc[2],
                loc[3],
            )[0]
            col_loc = [loc[1], loc[3]]
            col_id = col_x_to_id[col_x]
            if col_id not in all_col_idx_sofar:
                # the col hasn't been activated, so there's no shift back
                # and we need to activate it at `col_x`.`
                all_col_idx_sofar.append(col_id)
                activate["col_id"].append(col_id)
                activate["col_x"].append(col_x)
                activate["col_loc"].append(col_loc)
            else:
                # the col has been activated, thus parked previously and we
                # need the shift back, but we do not activate again.
                shift_back["col_id"].append(col_id)
                shift_back["col_x_begin"].append(col_x + PARKING_DIST)
                shift_back["col_x_end"].append(col_x)
                shift_back["col_loc_begin"].append([-1, -1])
                shift_back["col_loc_end"].append(col_loc)
                # since there's a shift, update the coords of the qubit
                coords[row_id][j]["x"] = col_x

        shift_back["end_coord"] = deepcopy(coords)

        if len(shift_back["col_id"]) != 0:
            details.append(shift_back)
        details.append(activate)

        if row_id < len(inst["begin_locs"]) - 1:
        # parking movement after the activation
        # parking is required if we have activated some col, and there is
        # some qubit we don't want to pick up at the intersection of this
        # col and some future row to activate. We just always park here.
        # the last parking is not needed since there's a big move after it.
            parking = {
                "type": "move",
                "move_type": "after",
                "row_id": [row_id, ],
                "row_y_begin": [row_y, ],
                "row_y_end": [row_y + PARKING_DIST],
                "row_loc_begin": [row_loc],
                "row_loc_end": [[-1, -1]],
                "col_id": [],
                "col_x_begin": [],
                "col_x_end": [],
                "col_loc_begin": [],
                "col_loc_end": [],
                "begin_coord": deepcopy(coords),
                "end_coord": [],
            }
            for j, loc in enumerate(locs):
                col_x = architecture.exact_SLM_location(
                    loc[1],
                    loc[2],
                    loc[3],
                )[0]
                col_loc = [loc[1], loc[3]]
                col_id = col_x_to_id[col_x]
                # all columns used in this row are parked after the activation
                parking["col_id"].append(col_id)
                parking["col_x_begin"].append(col_x)
                parking["col_x_end"].append(col_x + PARKING_DIST)
                parking["col_loc_begin"].append(col_loc)
                parking["col_loc_end"].append([-1, -1])
                coords[row_id][j]["x"] = parking["col_x_end"][-1]
                coords[row_id][j]["y"] = parking["row_y_end"][0]
            parking["end_coord"] = deepcopy(coords)
            details.append(parking)
    # ---------------------------------------------------------------------

    # ------------------------- big move ----------------------------------
    big_move = {
        "type": "move:big",
        "move_type": "big",
        "row_id": [],
        "row_y_begin": [],
        "row_y_end": [],
        "row_loc_begin": [],
        "row_loc_end": [],
        "col_id": [],
        "col_x_begin": [],
        "col_x_end": [],
        "col_loc_begin": [],
        "col_loc_end": [],
        "begin_coord": deepcopy(coords),
        "end_coord": [],
    }

    for row_id, (begin_locs, end_locs) in enumerate(zip(
        inst["begin_locs"], inst["end_locs"],
        )):

        big_move["row_id"].append(row_id)
        big_move["row_y_begin"].append(
            coords[row_id][0]["y"]
        )
        if init_coords[row_id][0]["y"] == coords[row_id][0]["y"]:
            # AOD row is align with SLM row
            big_move["row_loc_begin"].append([begin_locs[0][1], begin_locs[0][2]])
        else:
            big_move["row_loc_begin"].append([-1, -1])

        big_move["row_y_end"].append(
            architecture.exact_SLM_location(
                end_locs[0][1],
                end_locs[0][2],
                end_locs[0][3],
            )[1]
        )
        big_move["row_loc_end"].append([end_locs[0][1], end_locs[0][2]])

        for j, (begin_loc, end_loc) in enumerate(zip(begin_locs, end_locs)):
            col_x = architecture.exact_SLM_location(
                        begin_loc[1],
                        begin_loc[2],
                        begin_loc[3],
                    )[0]
            col_id = col_x_to_id[col_x]

            if col_id not in big_move["col_id"]:
                # the movement of this rol has not been recorded before
                big_move["col_id"].append(col_id)
                big_move["col_x_begin"].append(coords[row_id][j]["x"])
                if init_coords[row_id][j]["x"] == coords[row_id][j]["x"]:
                    # AOD col is align with SLM col
                    big_move["col_loc_begin"].append([begin_loc[1], begin_loc[3]])
                else:
                    big_move["col_loc_begin"].append([-1, -1])
                big_move["col_x_end"].append(
                    architecture.exact_SLM_location(
                        end_loc[1],
                        end_loc[2],
                        end_loc[3],
                    )[0]
                )
                big_move["col_loc_end"].append([end_loc[1], end_loc[3]])

            # whether or not the movement of this col has been considered
            # before, we need to update the coords of the qubit.
            coords[row_id][j]["x"] = architecture.exact_SLM_location(
                                        end_loc[1],
                                        end_loc[2],
                                        end_loc[3],
                                    )[0]
            coords[row_id][j]["y"] = architecture.exact_SLM_location(
                end_locs[0][1],
                end_locs[0][2],
                end_locs[0][3],
            )[1]

    big_move["end_coord"] = deepcopy(coords)
    details.append(big_move)
    # ---------------------------------------------------------------------

    # --------------------------- deactivation ----------------------------
    details.append({
            "type": "deactivate",
            "row_id": [i for i in range(len(inst["begin_locs"]))],
            "col_id": [i for i in range(len(all_col_x))],
        })
    # ---------------------------------------------------------------------

    for inst_counter, detail_inst in enumerate(details):
        detail_inst["id"] = inst_counter

    return details


def get_duration(architecture, inst: dict):
    list_detail_inst = inst["insts"]
    duration = 0

    for detail_inst in list_detail_inst:
        inst_type = detail_inst["type"].split(":")[0]
        detail_inst["begin_time"] = duration
        if inst_type == "activate" or inst_type == "deactivate":
            duration += architecture.time_atom_transfer
            detail_inst["end_time"] = duration
        elif inst_type == "move":
            move_duration = 0
            for row_begin, row_end in zip(detail_inst["row_y_begin"], detail_inst["row_y_end"]):
                for col_begin, col_end in zip(detail_inst["col_x_begin"], detail_inst["col_x_end"]):
                    tmp = architecture.movement_duration(col_begin, row_begin, col_end, row_end)
                    if move_duration < tmp:
                        move_duration = tmp
            detail_inst["end_time"] = move_duration + duration
            duration += move_duration
        else:
            raise ValueError


    return duration
