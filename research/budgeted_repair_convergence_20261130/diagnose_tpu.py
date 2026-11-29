"""Small exhaustive footprint diagnostic on the sealed TPU25 resource pool."""
import time
from collections import Counter
from common import *
from routing import *

def main():
    start=time.monotonic();tag='tpu_like.small.os_s25'
    ctx=dev_context(tag);_,case,_=historical(tag)
    p=problem(ctx);load_original(p,case/'pool.json')
    native=read(PANEL/'direct_native'/tag/'completion.json')
    keys=augment(p,run_dir(Path(native['observation']))/'routed.route')
    avail,fixed,limits=prepare_pool(p,require_publication_proof(Path(ctx['source']))['resource_axes'],ctx['limits'])
    order=ctx['order']; footprints={}
    uses=Counter(v for n in order for v in set.union(*(row['rr'] for row in p.pool[n].values())))
    contested={v for v,count in uses.items() if count>avail[v]}
    for n,rows in p.pool.items():
        footprints[n]=[dict(id=row['id'],axes=row['axes'],contested_nodes=sorted(row['rr']&contested),native=keys[n]==row['id']) for row in rows.values()]
    axes=list(ctx['limits']);best={};count=0;feasible=0
    def explore(i,usage,acc):
        nonlocal count,feasible
        if i==len(order):
            count+=1
            feasible+=all(acc[k]<=limits[k] for k in axes)
            for k in axes:
                if all(acc[j]<=limits[j] for j in axes if j!=k):best[k]=min(best.get(k,acc[k]),acc[k])
            return
        for row in footprints[order[i]]:
            nodes=row['contested_nodes']
            if all(usage[v]<avail[v] for v in nodes):
                usage.update(nodes)
                explore(i+1,usage,{k:acc[k]+row['axes'][k] for k in axes})
                usage.subtract(nodes)
    explore(0,Counter(),fixed)
    assert feasible==0
    write(HERE/'receipts/tpu25_footprints.json',dict(case=tag,axes=axes,limits=ctx['limits'],fixed=fixed,
        contested={v:avail[v] for v in contested},trees=footprints,capacity_feasible_combinations=count,
        fully_resource_feasible=feasible,minimum_axis_given_other_two=best,elapsed_s=time.monotonic()-start))
if __name__=='__main__':main()
