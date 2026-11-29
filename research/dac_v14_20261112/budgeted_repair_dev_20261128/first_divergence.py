"""Explain the first material count difference at the same request."""
from pathlib import Path
import collections
import sys
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parent))
from retained_prefix_workflow import read,write,sha
from resource_opportunity_census import stream_trace,wire_units
from coordinated_repair_tree import from_trace,prune_sinks
from endpoint_timing_policy_streaming_v2 import compare

def inspect(candidate):
    reg=read(candidate/'registration.json')['roles']['reuse_on']
    pins={int(n):ps for n,ps in reg['removed_pins'].items()}
    def trees(path,cut):
        result={}
        for row in stream_trace(path):
            n=row['net']
            if n not in pins:continue
            t=from_trace(row['trace'],collections.defaultdict(float))
            if cut:t=prune_sinks(t,pins[n])
            points={v.inode:v for v in row['trace']}
            sb=set()
            cb=set()
            for v,(u,_,_) in t['edges'].items():
                a,b=points[u],points[v]
                if a.low[2]!=b.low[2]:
                    if a.kind=='OPIN':cb.add(u)
                    else:sb.add(tuple(sorted((u,v))))
            result[n]=dict(sb=sorted(sb),cb=sorted(cb))
        return result
    accepted=Path(read(candidate/'progress.json')['reuse_on']['evaluation'])
    retained=trees(Path(reg['source'])/'routed.route',True)
    final=trees(accepted/'runs/state/routed.route',False)
    return reg,accepted,{n:dict(retained=retained[n],final=final[n],new={k:[v for v in final[n][k] if v not in retained[n][k]] for k in ('sb','cb')}) for n in pins}
if __name__=='__main__':
    base=here/'bnn_postroot_01/lambda2/flow/resource'
    ref=here.parent/'BNN_interleaved_timing_03/domain_0/flow/resource_flow/repair'
    out=here/'first_divergence.json'
    for a,b in zip(read(base/'steps.json'),read(ref/'steps.json')):
        if tuple(a['roles'][a['accepted_role']]['resources'][k] for k in ('SB_pairs','CB_sources'))==tuple(b['roles'][b['accepted_role']]['resources'][k] for k in ('SB_pairs','CB_sources')):continue
        l,d=map(lambda row:Path(row['transaction']),(a,b))
        lr,ls,lx=inspect(l)
        dr,ds,dx=inspect(d)
        endpoint=compare(read(ds/'endpoint_vector.json'),read(ls/'endpoint_vector.json'))
        assert endpoint['compatible']
        write(out,dict(round=a['round'],same_query=lr['queries']==dr['queries'],same_pins=lr['removed_pins']==dr['removed_pins'],
              same_retained_resources=all(lx[n]['retained']==dx[n]['retained'] for n in lx),lambda2=lx,domain=dx,
              domain_releases=read(d/'reuse_on_domain_audit.json')['released_queries'],endpoints={k:v for k,v in endpoint.items() if k!='changes'},
              lambda_state=str(ls),domain_state=str(ds),qualification='Own-current states after different preceding routes. Same request is identifiable, causal effects of state and search are not independently isolated.'))
        break
