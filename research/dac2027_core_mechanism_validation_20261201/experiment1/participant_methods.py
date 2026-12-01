"""All ranking features are measured on the original full-supply root."""
import random
from pathlib import Path
from study import direct, prior_queries

SEEDS=list(range(20261201,20261221))

def features(ctx,p):
    _,_,queries=prior_queries(Path(ctx['source']),p.pins)
    return {n:dict(criticality=max(q['raw_criticality'] for q in queries if q['net']==n),
                   fanout=len(t['sinks'])) for n,t in p.original.items()}

def participants(method,seed,order,k,ranking,deficit):
    if method=='D1':return list(deficit)
    if method=='D4':return list(order)
    if method=='D3':
        picked=random.Random(seed).sample(order,k)
    else:
        key={'D2critical':'criticality','D2fanout':'fanout'}[method]
        picked=sorted(order,key=lambda n:(-ranking[n][key],n))[:k]
    return [n for n in order if n in picked]

def methods():
    return [(m,None) for m in ('D1','D2critical','D2fanout','D4')]+[('D3',s) for s in SEEDS]
