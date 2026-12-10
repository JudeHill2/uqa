"""Check that two scripts/beam_sweep.py results have identical rows; exit code 1 if not.

Usage: .venv/bin/python evaluation_final/compare_sweeps.py OLD.json NEW.json"""
import json, sys
old = json.load(open(sys.argv[1]))['rows']; new = json.load(open(sys.argv[2]))['rows']
key = lambda r: (r['circuit'], r['B'], r['k'])
o = {key(r): r for r in old}
F = ['fidelity', 'duration', 'ln_tr', 'ln_coh', 'predicted', 'n_reuse', 'verifier_errors']
same = 0
for r in new:
    p = o.get(key(r))
    if p is None:
        print('MISSING', key(r)); continue
    if all(r.get(f) == p.get(f) for f in F): same += 1
    else:
        print('DIFF', key(r), ' '.join(f"{f}:{p[f]:.6g}->{r[f]:.6g}" for f in F if r.get(f) != p.get(f) and isinstance(p.get(f), (int, float))))
print(same, 'identical of', len(new))
sys.exit(0 if same == len(new) else 1)
