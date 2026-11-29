"""Cross-check the tree ILP and tuple exclusions against independently enumerated pools."""
from collections import Counter
from pathlib import Path
import sys
import time
from pool import FullRouteGraphCache, Problem, from_trace, nodes, stream_trace, run_dir, read, write, sha
from tree_milp import TreeMILP
from density_repair import prepare_pool,totals
here=Path(__file__).resolve().parent
def main(matrix,root,inputs,out):
    out.mkdir();start=time.monotonic()
    folders=[here/'pressure_shared_recovery_01']+[matrix/f'case_{i}/recovery' for i in range(1,len(read(matrix/'completion.json')['rows']))]
    file=read(inputs);cache=FullRouteGraphCache(file['files']['graph']['path'],file['full_graph_cache']['path'])
    all_nets={n for folder in folders for n in read(folder/'selection.json')['solution']['order']}
    occupied=Counter();trees={}
    for r in stream_trace(run_dir(root)/'routed.route'):
        if not r['trace']:continue
        occupied.update({v.inode for v in r['trace']})
        if r['net'] in all_nets:trees[r['net']]=from_trace(r['trace'],cache.g.switches)
    rows=[]
    write(out/'registration.json',dict(sources={str(f):sha(f) for f in [Path(__file__).resolve(),here/'tree_milp.py',here/'density_repair.py']},policy='Enumerate every resource-eligible tuple using existing independent complete product at each shared-damage site. Check the ILP optimal tuple, repeated exclusion order and final infeasible/empty state. Capacities and RR indices unchanged by edge-only thinnings.'))
    for f in folders:
        ref=read(f/'selection.json')['solution'];order=ref['order']
        reg=read(f/'registration.json');caps=reg['limits'];orig={k:reg['anchor'][k] for k in caps}
        p=Problem.__new__(Problem);p.g=cache.g;p.cache=cache;p.meta={}
        p.background=occupied.copy();p.original={n:trees[n] for n in order}
        for tree in p.original.values():p.background.subtract(nodes(tree))
        p.pool={int(n):opts for n,opts in read(f/'pool.json').items()}
        for opts in p.pool.values():
            for r in opts.values():
                tree=r['tree'];tree['edges']={int(v):e for v,e in tree['edges'].items()}
        available,fixed,limits=prepare_pool(p,orig,caps)
        model=TreeMILP(order,p.pool,available,fixed,limits)
        def rank(row):
            a=row['axes'];return a['SB_pairs']+a['CB_sources'],a['SB_pairs'],a['wirelength'],row['ids']
        valid=sorted((r for r in ref['rows'] if r['capacity_ok'] and all(r['axes'][k]<=v for k,v in caps.items())),key=rank)
        for r in valid:
            pick=model.choose()
            assert pick['status']=='selected' and pick['ids']==r['ids'],(f,pick,r)
            a,fits=totals(p,order,pick['ids'],fixed,available,limits)
            assert a==r['axes'] and fits
            model.exclude(pick['ids'])
        end=model.choose()
        assert end['status'] in ('empty_tree_pool','infeasible_in_finite_pool')
        rows.append(dict(pool=str(f),pool_sha256=sha(f/'pool.json'),tuples=len(ref['rows']),eligible=len(valid),final=end['status'],model=dict(model.stats)))
        write(out/'rows.json',rows)
    write(out/'completion.json',dict(passed=True,rows=rows,seconds=time.monotonic()-start))
if __name__=='__main__':main(*(Path(s).resolve() for s in sys.argv[1:]))
