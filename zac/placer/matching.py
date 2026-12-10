"""Minimum-weight full bipartite matching for the placer, guarded against a SciPy hang.

scipy.sparse.csgraph.min_weight_full_bipartite_matching (SciPy 1.14.1) never returns on some inputs.
It therefore runs in a helper process; after TIMEOUT seconds the helper is killed and
linear_sum_assignment is used instead. The latter is not the default because it breaks ties
differently, which changes ZAC's results.

Environment variables (read at import):
  ZAC_MATCHING_TIMEOUT   seconds per call (default 10)
  ZAC_MATCHING_GUARD=0   call SciPy directly, without the helper"""
import multiprocessing
import os
import sys

import numpy as np
from scipy.optimize import linear_sum_assignment
from scipy.sparse.csgraph import min_weight_full_bipartite_matching

TIMEOUT = float(os.environ.get("ZAC_MATCHING_TIMEOUT", "10"))
GUARD = os.environ.get("ZAC_MATCHING_GUARD", "1") != "0"

# calls that fell back to linear_sum_assignment
fallback_count = 0


def lsa_matching(matrix):
    """The same problem solved with linear_sum_assignment; absent entries are not edges."""
    coo = matrix.tocoo()
    dense = coo.toarray()  # duplicate entries are summed, as in the sparse solver
    is_edge = np.zeros(coo.shape, dtype=bool)
    is_edge[coo.row, coo.col] = True
    dense[~is_edge] = np.inf
    return linear_sum_assignment(dense)  # ValueError if no full matching exists


def _worker(conn):
    while True:
        try:
            matrix = conn.recv()
        except EOFError:
            return
        try:
            conn.send(("ok", min_weight_full_bipartite_matching(matrix)))
        except Exception as e:  # re-raised in the caller
            conn.send(("err", e))


class _Helper:
    def __init__(self):
        self.proc = None
        self.conn = None
        self.pid = None  # owner: a forked child must start its own helper

    def _start(self):
        ctx = multiprocessing.get_context("fork")
        parent_conn, child_conn = ctx.Pipe()
        proc = ctx.Process(target=_worker, args=(child_conn,), daemon=True)
        proc.start()
        child_conn.close()
        self.proc, self.conn, self.pid = proc, parent_conn, os.getpid()

    def _stop(self):
        if self.proc is not None and self.pid == os.getpid():
            self.proc.kill()
            self.proc.join()
            self.conn.close()
        self.proc = self.conn = self.pid = None

    def solve(self, matrix, timeout):
        """SciPy's result, or None on timeout; re-raises what SciPy raised."""
        if self.pid != os.getpid() or self.proc is None or not self.proc.is_alive():
            self.proc = self.conn = self.pid = None  # inherited by fork, or dead
            self._start()
        self.conn.send(matrix)
        if not self.conn.poll(timeout):
            self._stop()
            return None
        status, value = self.conn.recv()
        if status == "err":
            raise value
        return value


_helper = _Helper()


def min_weight_matching(matrix):
    """Drop-in for scipy.sparse.csgraph.min_weight_full_bipartite_matching, with the timeout fallback.
    Raises ValueError if no full matching exists."""
    global fallback_count
    if not GUARD:
        return min_weight_full_bipartite_matching(matrix)
    matrix = matrix.tocsr()
    try:
        result = _helper.solve(matrix, TIMEOUT)
    except (AssertionError, OSError):
        # daemonic workers cannot start a helper
        return min_weight_full_bipartite_matching(matrix)
    if result is not None:
        return result
    fallback_count += 1
    print(f"[Warning] ZAC: SciPy matching timed out after {TIMEOUT:g} s on a {matrix.shape} matrix; "
          f"using linear_sum_assignment (fallback {fallback_count})", file=sys.stderr, flush=True)
    return lsa_matching(matrix)
