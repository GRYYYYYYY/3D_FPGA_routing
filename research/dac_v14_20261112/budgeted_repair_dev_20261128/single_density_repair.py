"""Time independent end-to-end exact and prefix-repair jobs on the same damaged roots."""
from collections import Counter
from pathlib import Path
import subprocess
import sys
import time
from density_repair import (FullRouteGraphCache, Problem, TreeMILP, changes, forward, from_trace, generate,
                            here, nodes, prepare_pool, prune_sinks, read, require_publication_proof, root_envelope,
                            run_dir, sha, stream_trace, totals, write)
from conflict_repair import repair
from single_supply_budget import SingleBudgetSelection as BudgetTreeSelection

def solve(role, supply, source, config, out):
    start=time.monotonic()
    out.mkdir()
    inp=read(config)
    spec=read(supply/'completion.json')
    index=supply/'index'
    assert read(index/'completion.json')['graph_sha256']==spec['sha256']
    cache=FullRouteGraphCache(spec['graph'], index/'full_cache')
    p=Problem.__new__(Problem)
    p.cache=cache
    p.g=cache.g
    p.meta={}
    p.pins={int(n):ps for n,ps in spec['damaged_connections'].items()}
    p.root_file=run_dir(source)/'routed.route'
    assert sha(p.root_file)==inp['files']['route']['sha256']
    p.original={}
    p.background=Counter()
    for rec in stream_trace(p.root_file):
        if not rec['trace']:continue
        n=rec['net']
        if n in p.pins:p.original[n]=from_trace(rec['trace'],p.g.switches)
        else:p.background.update({u.inode for u in rec['trace']})
    assert p.original.keys()==p.pins.keys()
    p.kept={n:prune_sinks(tree,p.pins[n]) for n,tree in p.original.items()}
    for t in p.kept.values():p.g.require_edges([(u,v,s) for v,(u,s,_) in t['edges'].items()])
    p.pool={n:{} for n in p.original}
    order=sorted(p.pins)
    anchor,caps=root_envelope(source)
    root_axes=require_publication_proof(source)['resource_axes']
    old=read(source/'endpoint_vector.json')
    begin=time.monotonic()
    work,queries=generate(p,caps)
    gen_s=time.monotonic()-begin
    write(out/'pool.json',p.pool)
    write(out/'generation.json',dict(queries=queries,work=work,seconds=gen_s))
    capacity,fixed,limits=prepare_pool(p,root_axes,caps)
    inp['files']['graph']=dict(path=spec['graph'],sha256=spec['sha256'])
    full=index/'full_cache'
    inp['full_graph_cache']=dict(path=str(full),completion_sha256=sha(full/'completion.json'))
    original_config=read(config)
    model=TreeMILP(order,p.pool,capacity,fixed,limits) if role=='exact' else None
    if role=='budget':
        model=BudgetTreeSelection(p,order,capacity,fixed,limits,source,original_config,out)
    decisions=[]
    while True:
        if model:pick=model.choose()
        else:
            pick=forward(order,p.pool,capacity,fixed,limits)
            if pick['status']=='stuck':
                pick=repair(order,p.pool,capacity,fixed,limits,pick['prefix'])
        row=dict(choice=pick)
        decisions.append(row)
        if 'ids' not in pick:
            status=pick['status']
            break
        axes,fit=totals(p,order,pick['ids'],fixed,capacity,limits)
        assert fit
        idx=len(decisions)
        route=out/f'candidate_{idx}.route'
        p.emit(dict(order=order),pick,route)
        inp['files']['route']=dict(path=str(route),sha256=sha(route))
        manifest=out/f'input_{idx}.json'
        write(manifest,inp)
        obs=out/f'observation_{idx}'
        with obs.with_suffix('.log').open('x') as log:
            subprocess.run([sys.executable,'-B',here.parent/'structural_p1_sta_01/observer/observe.py','--inputs',manifest,'--output',obs],
                           check=True,timeout=1800,stdout=log,stderr=subprocess.STDOUT)
        assert axes==require_publication_proof(obs)['resource_axes']
        v=read(obs/'endpoint_vector.json')
        diff=changes(old,v)
        status='accepted' if v['cpd_s']<=anchor['CPD_s'] and not diff['hold_violation_regressions'] else 'timing_rejected'
        row.update(observation=str(obs),axes=axes,CPD_ns=v['cpd_s']*1e9,endpoint=diff,sha256=sha(route),status=status)
        if status=='accepted' or model is None:break
        model.exclude(pick['ids'])
    write(out/'completion.json',dict(status=status,decisions=decisions,generation_s=gen_s,pool=sha(out/'pool.json'),
                                     searches=len(queries),full_work_s=time.monotonic()-start))

if __name__=='__main__':solve(sys.argv[1],*(Path(x).resolve() for x in sys.argv[2:]))
