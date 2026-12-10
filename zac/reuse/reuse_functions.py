"""ZAC's qubit-reuse policy: maximum matchings computed up front, then a greedy per-stage choice
between a reuse and a no-reuse layout (filter_mapping).

`placer` is a zac.placer.vmplacer.VertexMatchingPlacer."""
import math
from copy import deepcopy

from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import maximum_bipartite_matching

# bonus factor for reuse in filter_mapping (was VertexMatchingPlacer.cost_atom_transfer)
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
        # m_j_k = gate j can use qubit of gate k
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


def run_intermediate_placement(placer, architecture, qubit_mapping, list_gate, dynamic_placement, list_reuse_qubits):
    placer.architecture = architecture
    placer.list_reuse_qubit = list_reuse_qubits
    print("[INFO] ZAC: Minimum-weight-full-matching-based intermediate placement: Start")
    if placer.print_detail:
        print("[INFO]               Gate placement: Start")
    placer.place_gate(qubit_mapping, list_gate[0:2], 0, False)
    for layer in range(len(list_gate)):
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
                placer.place_gate([placer.mapping[-4], placer.mapping[-1]], list_gate[layer+1:layer+3], layer+1, True)
                # keep the mapping with shorter distance
                filter_mapping(placer, layer)

    print("[INFO] ZAC: Minimum-weight-full-matching-based intermediate placement: Finish")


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
    if COST_ATOM_TRANSFER * pow((1 - cost_no_reuse/1.5e6), placer.n_qubit) >  pow((1 - cost_reuse/1.5e6), placer.n_qubit):
        placer.list_reuse_qubit[layer] = []
        placer.mapping.pop(-1)
        placer.mapping.pop(-1)
    else:
        placer.mapping.pop(-3)
        placer.mapping.pop(-3)

