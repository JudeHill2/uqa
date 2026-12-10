from zac.reuse import new_reuse_function, reuse_functions

# "reuse_policy" setting -> module providing collect_reuse_qubit and run_intermediate_placement
POLICIES = {
    "zac": reuse_functions,
    "lookahead": new_reuse_function,
}
