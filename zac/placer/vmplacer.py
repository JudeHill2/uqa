from zac.ds.architecture import Architecture
import numpy as np
from scipy.sparse import coo_matrix
from zac.placer.matching import min_weight_matching
import math
from copy import deepcopy
from zac.reuse import reuse_functions


class InsufficientSitesError(Exception):
    """Not enough Rydberg sites for the gates of a stage."""


class ZoneMoveCycleError(InsufficientSitesError):
    """The zone moves of a stage pair fill each other's vacated slots in a cycle; .cycle lists its qubits."""


class VertexMatchingPlacer:
    """class to find a qubit layout via SA."""

    def __init__(self, mapping: list, l2: bool = False, reuse_policy=reuse_functions):
        self.mapping = [mapping]
        self.l2 = l2
        self.print_detail = False
        self.n_qubit = len(mapping)
        # module from zac.reuse.POLICIES
        self.reuse_policy = reuse_policy
        self.reuse_options = dict()

    def run(self, architecture, qubit_mapping, list_gate, dynamic_placement, list_reuse_qubits):
        self.reuse_policy.run_intermediate_placement(self, architecture, qubit_mapping, list_gate, dynamic_placement, list_reuse_qubits)

    def place_gate(self, list_qubit_mapping: list, list_two_gate_layer: list, layer: int, test_reuse: bool):
        """gate_layout for ZAC's policy: uses self.list_reuse_qubit, appends the result to self.mapping
        list_qubit_mapping: [qubit_mapping] for layer 0, else [gate_mapping, qubit_mapping]"""
        if layer > 0:
            gate_mapping = list_qubit_mapping[0]
            qubit_mapping = list_qubit_mapping[1]
        else:
            gate_mapping = None
            qubit_mapping = list_qubit_mapping[0]
        reuse_in = self.list_reuse_qubit[layer - 1] if test_reuse else set()
        hint = self.list_reuse_qubit[layer] if test_reuse and len(list_two_gate_layer) > 1 else set()
        self.mapping.append(self.gate_layout(qubit_mapping, gate_mapping, list_two_gate_layer, reuse_in, hint))

    def site_of(self, location):
        """Rydberg site (left SLM, row, column) of an entanglement-zone location; both slots map to the same site."""
        slm_idx = self.architecture.entanglement_zone[self.architecture.dict_SLM[location[0]].entanglement_id][0]
        return (slm_idx, location[1], location[2])

    def in_zone(self, location):
        """True if the location is in an entanglement zone."""
        return self.architecture.dict_SLM[location[0]].entanglement_id != -1

    def storage_anchor(self, location):
        """The location itself if in storage, else its nearest storage site."""
        if not self.in_zone(location):
            return location
        return self.architecture.nearest_storage_site(location[0], location[1], location[2])

    def gate_layout(self, qubit_mapping: list, gate_mapping: list, list_two_gate_layer: list, reuse_in, hint,
                    blocked=frozenset(), _window=None):
        """generate gate mapping based on minimum weight matching; does not modify the placer
        qubit_mapping: the storage mapping before the Rydberg stage
        gate_mapping: the gate mapping of the previous Rydberg stage (only read for qubits in reuse_in)
        list_two_gate_layer: [gates of the current Rydberg stage, gates of the next stage (optional)]
        reuse_in: qubits that stayed in the Rydberg zone from the previous stage; their gates keep the site
        hint: qubits expected to stay in the Rydberg zone after this stage; their next-stage partner
              is added to the site cost
        blocked: sites occupied by held qubits, not available for gates
        _window: gate count used to size each gate's candidate window
        raises InsufficientSitesError if the gates do not fit"""
        if blocked and _window is None:
            # blocked sites can exhaust the window: retry with larger ones
            n0 = len(list_two_gate_layer[0]) + len(blocked)
            for i, window in enumerate((n0, 4 * n0, 16 * n0)):
                try:
                    return self.gate_layout(qubit_mapping, gate_mapping, list_two_gate_layer, reuse_in, hint,
                                            blocked, _window=window)
                except InsufficientSitesError:
                    if i == 2:
                        raise
        # construct the sparse matrix A for scipy to find minimum weight matching
        # use list_row_coo, list_col_coo, and data to represent A where A[list_i[k], list_j[k]] = data[k]
        # ! when having multiple entangling zone, we may not collect enough sites
        list_gate = list_two_gate_layer[0]
        dict_reuse_qubit_neighbor = dict()
        if len(list_two_gate_layer) > 1:
            for q in hint:
                for gate in list_two_gate_layer[1]:
                    if q == gate[0]:
                        dict_reuse_qubit_neighbor[q] = gate[1]
                        break
                    elif q == gate[1]:
                        dict_reuse_qubit_neighbor[q] = gate[0]
                        break

        site_Rydberg_to_idx = dict()
        list_Rydberg = []
        list_row_coo = []
        list_col_coo = []
        list_data = []
        # store data in coo form
        # row: rydberg site
        # col: gate id
        # sample_slm = self.architecture.dict_SLM[self.architecture.entanglement_zone[0][0]]
        # count blocked sites so they do not crowd out the sites a gate can use
        n_window = _window if _window is not None else len(list_gate) + len(blocked)
        expand_factor = math.ceil(math.sqrt(n_window) / 2)
        # print("expand_factor = {}".format(expand_factor))
        for i, gate in enumerate(list_gate):
            q1 = gate[0]
            q2 = gate[1]
            set_nearby_site = set()

            if q1 in reuse_in:
                location = gate_mapping[q1]
                slm_idx = self.architecture.entanglement_zone[self.architecture.dict_SLM[location[0]].entanglement_id][0]
                set_nearby_site.add((slm_idx, location[1], location[2]))
            elif q2 in reuse_in:
                location = gate_mapping[q2]
                slm_idx = self.architecture.entanglement_zone[self.architecture.dict_SLM[location[0]].entanglement_id][0]
                set_nearby_site.add((slm_idx, location[1], location[2]))
            else:
                # print("Gate {}: {}->{}, {}->{}".format(i, q1, qubit_mapping[q1], q2, qubit_mapping[q2]))
                # the nearest-site tables only cover storage, so anchor zone-moved qubits there
                a1 = self.storage_anchor(qubit_mapping[q1])
                a2 = self.storage_anchor(qubit_mapping[q2])
                slm = self.architecture.dict_SLM[a1[0]]
                list_nearest_site = self.architecture.nearest_entanglement_site(a1[0], a1[1], a1[2], a2[0], a2[1], a2[2])
                list_nearest_site += self.architecture.nearest_entanglement_site(a1[0], 0, a1[2], a2[0], 0, a2[2])
                list_nearest_site += self.architecture.nearest_entanglement_site(a1[0], slm.n_r - 1, a1[2], a2[0], slm.n_r - 1, a2[2])
                # print("nearest_site: {}".format(nearest_site))
                # collect nearby sites
                list_set = set(list_nearest_site)
                for nearest_site in list_nearest_site:
                    set_nearby_site.add(nearest_site)
                    slm_idx = nearest_site[0]
                    slm = self.architecture.dict_SLM[slm_idx]
                    slm_r = nearest_site[1]
                    slm_c = nearest_site[2]
                    low_r = max(0, slm_r - expand_factor)
                    high_r = min(slm.n_r, slm_r + expand_factor + 1)
                    low_c = max(0, slm_c - expand_factor)
                    high_c = min(slm.n_c, slm_c + expand_factor + 1)
                    if high_c - low_c < 2 * expand_factor:
                        height_gap = math.ceil(n_window // (high_c - low_c)) - expand_factor
                        low_r = max(0, low_r - height_gap // 2)
                        high_r = min(slm.n_r, low_r + height_gap + expand_factor)
                    if high_r - low_r < 2 * expand_factor:
                        width_gap = math.ceil(n_window / (high_r - low_r)) - expand_factor
                        low_c = max(0, low_c - width_gap // 2)
                        high_c = min(slm.n_c, low_c + width_gap + expand_factor)
                    for r in range(low_r, high_r):
                        for c in range(low_c, high_c):
                            set_nearby_site.add((slm_idx, r, c))
                # print(expand_factor)
                # print((low_r, high_r, low_c, high_c))
                # a zone-moved qubit's own site may lie outside the window
                for q in (q1, q2):
                    if self.in_zone(qubit_mapping[q]):
                        set_nearby_site.add(self.site_of(qubit_mapping[q]))
                if blocked:
                    set_nearby_site -= blocked
                    if not set_nearby_site:
                        raise InsufficientSitesError("gate {} has no unblocked candidate site".format(gate))
            # print("set_nearby_site: {}".format(set_nearby_site))
            for site in set_nearby_site:
                if site not in site_Rydberg_to_idx:
                    site_Rydberg_to_idx[site] = len(list_Rydberg)
                    list_Rydberg.append(site)
                idx_rydberg = site_Rydberg_to_idx[site]
                dis1 = self.architecture.distance(qubit_mapping[q1][0], qubit_mapping[q1][1], qubit_mapping[q1][2], site[0], site[1], site[2])
                dis2 = self.architecture.distance(qubit_mapping[q2][0], qubit_mapping[q2][1], qubit_mapping[q2][2], site[0], site[1], site[2])
                dis3 = 0
                q3 = -1
                if q1 in dict_reuse_qubit_neighbor:
                    q3 = dict_reuse_qubit_neighbor[q1]
                elif q2 in dict_reuse_qubit_neighbor:
                    q3 = dict_reuse_qubit_neighbor[q2]
                if q3 > -1:
                    dis3 = self.architecture.distance(qubit_mapping[q3][0], qubit_mapping[q3][1], qubit_mapping[q3][2], site[0], site[1], site[2])
                list_row_coo.append(idx_rydberg)
                list_col_coo.append(i)
                # print("add edge site {} to gate {}".format(idx_rydberg, i))
                if qubit_mapping[q1][1] == qubit_mapping[q2][1] and qubit_mapping[q1][0] == qubit_mapping[q2][0]:
                    list_data.append(math.sqrt(max(dis1, dis2)) + math.sqrt(dis3))
                else:
                    list_data.append(math.sqrt(dis1) + math.sqrt(dis2) + math.sqrt(dis3))
                
        # input()
        # if there is no enough site for all gates
        if len(list_Rydberg) < len(list_gate):
            raise InsufficientSitesError("[Error] ZAC: Minimum-weight-full-matching-based intermediate placement: No enough sites for gates ({} vs {}). reuse_in: {}".format(len(list_Rydberg), len(list_gate), reuse_in))
        # print("[Error] ZAC: Minimum-weight-full-matching-based intermediate placement: No enough sites for gates ({} vs {}).".format(len(list_Rydberg), len(list_gate)))
        # print(list_Rydberg)
        # print(list_gate)
        np_data = np.array(list_data)
        np_col_coo = np.array(list_col_coo)
        np_row_coo = np.array(list_row_coo)
        matrix = coo_matrix((np_data, (np_row_coo, np_col_coo)), shape=(len(list_Rydberg), len(list_gate)))
        # solve minimal matching by scipy
        if blocked:
            try:
                site_ind, gate_ind = min_weight_matching(matrix)
            except ValueError as e:  # no full matching once the blocked sites are removed
                raise InsufficientSitesError(str(e)) from e
        else:
            site_ind, gate_ind = min_weight_matching(matrix)
        cost = matrix.toarray()[site_ind, gate_ind].sum()
        if self.print_detail:
            print("[INFO]               Gate placement cost: {}".format(cost))
        # process the solution
        tmp_mapping = deepcopy(qubit_mapping)
        for idx_rydberg, idx_gate in zip(site_ind, gate_ind):
            q0 = list_gate[idx_gate][0]
            q1 = list_gate[idx_gate][1]
            site = list_Rydberg[idx_rydberg]
            if q0 in reuse_in:
                tmp_mapping[q0] = gate_mapping[q0]
                if site == gate_mapping[q0]:
                    tmp_mapping[q1] = (site[0]+1, site[1], site[2])
                else:
                    tmp_mapping[q1] = site
            elif q1 in reuse_in:
                tmp_mapping[q1] = gate_mapping[q1]
                if site == gate_mapping[q1]:
                    tmp_mapping[q0] = (site[0]+1, site[1], site[2])
                else:
                    tmp_mapping[q0] = site
            elif self.in_zone(qubit_mapping[q0]) and self.site_of(qubit_mapping[q0]) == site:
                # a zone-moved qubit placed on its own site keeps its slot
                tmp_mapping[q0] = qubit_mapping[q0]
                tmp_mapping[q1] = (site[0]+1, site[1], site[2]) if qubit_mapping[q0] == site else site
            elif self.in_zone(qubit_mapping[q1]) and self.site_of(qubit_mapping[q1]) == site:
                tmp_mapping[q1] = qubit_mapping[q1]
                tmp_mapping[q0] = (site[0]+1, site[1], site[2]) if qubit_mapping[q1] == site else site
            elif self.in_zone(qubit_mapping[q0]) or self.in_zone(qubit_mapping[q1]):
                # column indices of zone and storage SLMs are not comparable
                x0 = self.architecture.exact_SLM_location_tuple(qubit_mapping[q0])[0]
                x1 = self.architecture.exact_SLM_location_tuple(qubit_mapping[q1])[0]
                if x0 < x1:
                    tmp_mapping[q0] = site
                    tmp_mapping[q1] = (site[0]+1, site[1], site[2])
                else:
                    tmp_mapping[q0] = (site[0]+1, site[1], site[2])
                    tmp_mapping[q1] = site
            else:
                # check if q0.c < q1.c, then q0 can be in the left SLM array, and q1 should be in the right SLM array of the Rydberg site
                if qubit_mapping[q0][2] < qubit_mapping[q1][2]:
                    tmp_mapping[q0] = site
                    tmp_mapping[q1] = (site[0]+1, site[1], site[2])
                else:
                    tmp_mapping[q0] = (site[0]+1, site[1], site[2])
                    tmp_mapping[q1] = site
        return tmp_mapping

    def place_qubit(self, list_gate: list, layer: int, test_reuse: bool):
        """storage_layout for ZAC's policy: uses self.list_reuse_qubit if test_reuse, appends the result to self.mapping"""
        last_gate_mapping = self.mapping[-3] if test_reuse else self.mapping[-1]
        keep = self.list_reuse_qubit[layer] if test_reuse else set()
        self.mapping.append(self.storage_layout(self.mapping[0], last_gate_mapping, list_gate, keep))

    def storage_layout(self, home_mapping: list, last_gate_mapping: list, list_gate: list, keep):
        """generate qubit mapping based on minimum weight matching; does not modify the placer
        home_mapping: the initial storage mapping, used to bound the candidate storage sites
        last_gate_mapping: the gate mapping of the Rydberg stage just executed
        list_gate: list_gate[0]: gates to be executed in the current Rydberg stage. list_gate[1:] is the list of unexecuted gates
        keep: qubits that stay in the Rydberg zone"""
        # construct a Boolean array to record the sites occupied by the qubits
        qubit_mapping = home_mapping
        is_empty_storage_site = dict()
        qubit_to_place = []
        for slm_id in self.architecture.storage_zone:
            slm = self.architecture.dict_SLM[slm_id]
            is_empty_storage_site[slm_id] = [[True for j in range(slm.n_c)] for i in range(slm.n_r)]
        # print("current mapping before inter qubit placement")
        # print(self.mapping[-1])
        for q, mapping in enumerate(last_gate_mapping):
            array_id = mapping[0]
            if array_id in is_empty_storage_site:
                is_empty_storage_site[array_id][mapping[1]][mapping[2]] = False
            elif q not in keep:
                qubit_to_place.append(q)
        # print(qubit_to_place)
        common_site = set()
        for q, mapping in enumerate(home_mapping):
            array_id = mapping[0]
            if array_id in is_empty_storage_site:
                if is_empty_storage_site[array_id][mapping[1]][mapping[2]]:
                    common_site.add((array_id, mapping[1], mapping[2]))
            else:
                is_empty_storage_site[array_id] = [[True for j in range(slm.n_c)] for i in range(slm.n_r)]
                common_site.add((array_id, mapping[1], mapping[2]))
        # print(is_empty_storage_site[0][9][0])
        dict_qubit_interaction = dict()
        for q in qubit_to_place:
            dict_qubit_interaction[q] = []
        

        if len(list_gate) > 1:
            for gate in list_gate[1]:
                if gate[0] in dict_qubit_interaction and (gate[1] not in keep):
                    dict_qubit_interaction[gate[0]].append(gate[1])
                if gate[1] in dict_qubit_interaction and (gate[0] not in keep):
                    dict_qubit_interaction[gate[1]].append(gate[0])
        expand_factor = 1

        # print("reuse qubit")
        # print(self.list_reuse_qubit[layer])
        # print("qubit to be placed:")
        # print(qubit_to_place)
        # # print("initial mapping: ")
        # # print(qubit_mapping)
        # # print("gate mapping:")
        # # print(self.mapping[0])
        # print("qubit interaction:")
        # print(dict_qubit_interaction)
    
        # construct the sparse matrix A for scipy to find minimal weight matching
        # use list_row_coo, list_col_coo, and data to represent A where A[list_i[k], list_j[k]] = data[k]
        site_storage_to_idx = dict()
        list_storage = []
        list_row_coo = []
        list_col_coo = []
        list_data = []
        # store data in coo form
        # row: rydberg site
        # col: gate id

        for i, q in enumerate(qubit_to_place):
            # add qubit's original location to the site candidate
            # print("generate candidate location for qubit {}".format(q))
            dict_bouding_box = dict()
            slm = self.architecture.dict_SLM[qubit_mapping[q][0]]
            lower_row = qubit_mapping[q][1]
            upper_row = qubit_mapping[q][1]
            left_col = qubit_mapping[q][2] 
            right_col = qubit_mapping[q][2]
            exact_loc_q = self.architecture.exact_SLM_location_tuple(qubit_mapping[q])
            exact_loc_gate = self.architecture.exact_SLM_location_tuple(home_mapping[q])
            if exact_loc_gate[1] < exact_loc_q[1]:
                lower_row = 0
            else:
                upper_row = slm.n_r

            # find the bounding box of the set of points q and the other qubits that have two-qubit gates with q
            slm = self.architecture.dict_SLM[qubit_mapping[q][0]]
            dict_bouding_box[qubit_mapping[q][0]] = [lower_row, upper_row, left_col, right_col] 
            for neighbor_q in dict_qubit_interaction[q]:
                tmp_slm_idx = last_gate_mapping[neighbor_q][0] 
                is_storage_slm = (self.architecture.dict_SLM[tmp_slm_idx].entanglement_id == -1)
                if is_storage_slm:
                    neighbor_q_location = last_gate_mapping[neighbor_q]
                else:
                    neighbor_q_location = self.architecture.nearest_storage_site(last_gate_mapping[neighbor_q][0], last_gate_mapping[neighbor_q][1], last_gate_mapping[neighbor_q][2])

                if neighbor_q_location[0] in dict_bouding_box:
                    dict_bouding_box[neighbor_q_location[0]][0] = min(neighbor_q_location[1], dict_bouding_box[neighbor_q_location[0]][0])
                    dict_bouding_box[neighbor_q_location[0]][1] = max(neighbor_q_location[1], dict_bouding_box[neighbor_q_location[0]][1])
                    dict_bouding_box[neighbor_q_location[0]][2] = min(neighbor_q_location[2], dict_bouding_box[neighbor_q_location[0]][2])
                    dict_bouding_box[neighbor_q_location[0]][3] = max(neighbor_q_location[2], dict_bouding_box[neighbor_q_location[0]][3])
                else:
                    slm = self.architecture.dict_SLM[neighbor_q_location[0]]
                    lower_row = neighbor_q_location[1]
                    upper_row = neighbor_q_location[1]
                    left_col = neighbor_q_location[2] 
                    right_col = neighbor_q_location[2]
                    exact_loc_neightbor_q = self.architecture.exact_SLM_location_tuple(neighbor_q_location)
                    if exact_loc_gate[1] < exact_loc_neightbor_q[1]:
                        lower_row = 0
                    else:
                        upper_row = slm.n_r
                    dict_bouding_box[neighbor_q_location[0]] = [lower_row, upper_row, left_col, right_col] 
            # consider the nearest storage site for the rydberg
            gate_location = last_gate_mapping[q]
            nearest_storage_site = self.architecture.nearest_storage_site(gate_location[0], gate_location[1], gate_location[2])
            ratio = 3
            if nearest_storage_site[0] in dict_bouding_box:
                dict_bouding_box[nearest_storage_site[0]][0] = min(nearest_storage_site[1] - ratio, dict_bouding_box[nearest_storage_site[0]][0])
                dict_bouding_box[nearest_storage_site[0]][1] = max(nearest_storage_site[1] + ratio, dict_bouding_box[nearest_storage_site[0]][1])
                dict_bouding_box[nearest_storage_site[0]][2] = min(nearest_storage_site[2] - ratio, dict_bouding_box[nearest_storage_site[0]][2])
                dict_bouding_box[nearest_storage_site[0]][3] = max(nearest_storage_site[2] + ratio, dict_bouding_box[nearest_storage_site[0]][3])
            else:
                dict_bouding_box[nearest_storage_site[0]] = [nearest_storage_site[1] - ratio, nearest_storage_site[1] + ratio,\
                                                         nearest_storage_site[2] - ratio, nearest_storage_site[2] + ratio]
            # print("bound box:")
            # print(dict_bouding_box)

            # according to the bounding box, find the valid location
            set_nearby_site = deepcopy(common_site)
            if is_empty_storage_site[qubit_mapping[q][0]][qubit_mapping[q][1]][qubit_mapping[q][2]]:
                set_nearby_site.add(qubit_mapping[q])
            
            for slm_id in dict_bouding_box:
                slm = self.architecture.dict_SLM[slm_id]
                bounding_box = dict_bouding_box[slm_id]
                bounding_box[0] = max(bounding_box[0] - expand_factor, 0)
                bounding_box[1] = min(bounding_box[1] + expand_factor + 1, slm.n_r)
                bounding_box[2] = max(bounding_box[2] - expand_factor, 0)
                bounding_box[3] = min(bounding_box[3] + expand_factor + 1, slm.n_c)
                for r in range(bounding_box[0], bounding_box[1]):
                    for c in range(bounding_box[2], bounding_box[3]):
                        if slm_id not in is_empty_storage_site or is_empty_storage_site[slm_id][r][c]:
                            set_nearby_site.add((slm_id, r, c))
            
            # print("possible sites:")
            # print(set_nearby_site)
            # input()
            
            for site in set_nearby_site:
                if site not in site_storage_to_idx:
                    site_storage_to_idx[site] = len(list_storage)
                    list_storage.append(site)
                idx_storage = site_storage_to_idx[site]
                # calculate cost 
                dis = self.architecture.distance(gate_location[0], gate_location[1], gate_location[2], site[0], site[1], site[2])
                lookahead_cost = 0
                for neighbor_q in dict_qubit_interaction[q]:
                    site_neighbor_q = last_gate_mapping[neighbor_q]
                    if self.architecture.dict_SLM[site_neighbor_q[0]].entanglement_id == -1:
                        # encourage them to be put in the same row
                        lookahead_cost += self.architecture.nearest_entanglement_site_dis(site[0], site[1], site[2], site_neighbor_q[0], site_neighbor_q[1], site_neighbor_q[2])
                    else:
                        exact_loc_neightbor_q = self.architecture.exact_SLM_location_tuple(last_gate_mapping[neighbor_q])
                        lookahead_cost += math.sqrt(math.dist(exact_loc_neightbor_q, exact_loc_q))
                cost = math.sqrt(dis) + 0.1 * lookahead_cost
                list_row_coo.append(idx_storage)
                list_col_coo.append(i)
                list_data.append(cost)
            # input()

        np_data = np.array(list_data)
        np_col_coo = np.array(list_col_coo)
        np_row_coo = np.array(list_row_coo)
        matrix = coo_matrix((np_data, (np_row_coo, np_col_coo)), shape=(len(list_storage), len(qubit_to_place)))
        # solve minimal matching by scipy
        site_ind, qubit_ind = min_weight_matching(matrix)
        cost = matrix.toarray()[site_ind, qubit_ind].sum()
        if self.print_detail:
            print("[INFO]               Qubit placement cost: {}".format(cost))
        # process the solution
        tmp_mapping = deepcopy(last_gate_mapping)
        assert(len(qubit_to_place) == len(site_ind))
        for idx_storage, idx_qubit in zip(site_ind, qubit_ind):
            tmp_mapping[qubit_to_place[idx_qubit]] = list_storage[idx_storage]
            # qubit_mapping[qubit_to_place[idx_qubit]] = list_storage[idx_storage]
        return tmp_mapping


        # raise NotImplementedError