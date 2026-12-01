"""One fixed-pool selector invocation per method/draw, before any observations."""
from itertools import combinations
import resource
from time import monotonic
from study import *
from experiment1.participant_methods import features, participants, methods

def screen():
    cases={}
    for tag in E1:
        ctx,p,keys=load_pool(tag)
        params=pool_constraints(ctx,p)
        active=direct(ctx,p,keys,params)
        assert active==INDEX[tag]['active']
        ranking=features(ctx,p)
        draws=[]
        for method,seed in methods():
            scope=participants(method,seed,ctx['order'],len(active),ranking,active)
            start=monotonic();cpu=resource.getrusage(resource.RUSAGE_SELF)
            pick=choose(ctx,p,keys,scope,params)
            end=resource.getrusage(resource.RUSAGE_SELF)
            draws.append(dict(method=method,seed=seed,active=scope,pick=pick,selection_s=monotonic()-start,
                cpu_user=end.ru_utime-cpu.ru_utime,cpu_system=end.ru_stime-cpu.ru_stime))
        census=[dict(scope=s,pick=choose(ctx,p,keys,s,params)) for s in combinations(ctx['order'],len(active))]
        cases[tag]=dict(ranking=ranking,draws=draws,census=census)
        print(tag,[(d['method'],d['active'],d['pick']['status']) for d in draws[:4]],flush=True)
    write(ROOT/'experiment1/selection_details.json',cases)
if __name__=='__main__':screen()
