"""Move batching and rearrangeJob timing used by the router (ZAC's original code as free functions)."""
import math
import subprocess
from copy import deepcopy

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


def order_in_leg(batches: list, from_mapping: list, to_mapping: list):
    """Order an in-leg's batches so that every slot is vacated before it is filled, as zone-to-zone moves
    require; a batch is split if only part of it can go next. Vacating and filling a slot within one
    job is fine. Without zone-to-zone moves the batches are returned unchanged.
    Raises ValueError on a cycle of zone moves."""
    vacater = {tuple(from_mapping[q]): q for b in batches for q in b}
    unwritten = set().union(*batches) if batches else set()
    pending = list(batches)
    ordered = []
    while pending:
        for i, b in enumerate(pending):
            ready = set(b)
            while True:
                blocked = set()
                for q in ready:
                    v = vacater.get(tuple(to_mapping[q]))
                    if v is not None and v != q and v in unwritten and v not in ready:
                        blocked.add(q)
                if not blocked:
                    break
                ready -= blocked
            if ready:
                break
        else:
            raise ValueError(f"in-leg moves cannot be ordered (cycle of zone moves among {sorted(unwritten)})")
        if len(ready) == len(b):
            ordered.append(b)
            pending.pop(i)
        else:
            ordered.append(ready)
            pending[i] = set(b) - ready
        unwritten -= ready
    return ordered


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
