"""Lossless per-sink representation and deterministic one-connection exchanges."""
from collections import Counter
import sys
from study import branch, merge, nodes, choose

def path_key(edges):
    return tuple((v,u,s) for v,(u,s,_) in edges.items())

def rebuild(p,native,active):
    stats={}
    for n,source in list(p.pool.items()):
        templates={k:{pin:branch(row['tree'],pin) for pin in row['tree']['sinks']} for k,row in source.items()}
        p.pool[n]={}
        unique={}
        for paths in templates.values():
            for pin,path in paths.items():
                unique.setdefault(pin,{})[path_key(path)]=path
        for k,paths in templates.items():
            restored=merge(p.kept[n],p.original[n],paths.values())
            assert restored==source[k]['tree']
            assert p.add(n,restored,'identical source paths')==k
        attempts=invalid=duplicates=0
        if n in active:
            for paths in templates.values():
                for pin,choices in unique.items():
                    if len(choices)<2:continue
                    others=[edges for j,edges in paths.items() if j!=pin]
                    own=path_key(paths[pin])
                    for key,replacement in choices.items():
                        if key==own:continue
                        attempts+=1
                        candidate=merge(p.kept[n],p.original[n],[*others,replacement])
                        if candidate is None:
                            invalid+=1
                            continue
                        size=len(p.pool[n])
                        p.add(n,candidate,'one connection exchange')
                        duplicates+=len(p.pool[n])==size
        stats[n]=dict(source_trees=len(source),sink_paths=sum(map(len,templates.values())),
            distinct_paths=sum(map(len,unique.values())),exchanges=attempts,multiple_parent=invalid,
            duplicates=duplicates,additional=len(p.pool[n])-len(source),round_trip_ids=sorted(source))
        assert attempts==invalid+duplicates+stats[n]['additional']
    return dict(decomposition=stats)

def shared(tree):
    refs=Counter((v,u,s) for pin in tree['sinks'] for v,(u,s,_) in branch(tree,pin).items())
    return {edge for edge,count in refs.items() if count>1}

def retention(ctx,p,native,pick):
    stats={}
    for n,k in zip(ctx['order'],pick['ids']):
        old=shared(p.pool[n][native[n]]['tree'])
        new=shared(p.pool[n][k]['tree'])
        stats[n]=dict(native_shared=len(old),still_shared=len(old&new),selected_shared=len(new),
                      sink_count=len(p.pool[n][k]['tree']['sinks']))
    return stats

def select_counted(ctx,p,keys,active,params):
    # Observe the actual selector's capacity predicate. No second selection.
    rejected=Counter()
    calls=0
    def trace(frame,event,value):
        nonlocal calls
        if event=='return' and value is False and frame.f_code.co_name=='fits' and frame.f_code.co_filename.endswith('forward_select.py'):
            calls+=1
            f=frame.f_locals
            rejected.update(v for v in f['r']['rr'] if f['usage'][v]>=params[0][v])
    sys.setprofile(trace)
    try:pick=choose(ctx,p,keys,active,params)
    finally:sys.setprofile(None)
    return pick,dict(capacity_rejected_calls=calls,overloaded_nodes=dict(rejected))
