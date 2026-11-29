"""Explain and repair an incompatible sequential prefix within a fixed reduced-graph pool."""
from collections import Counter,defaultdict
import itertools
import sys
import subprocess
import time
from pathlib import Path
import numpy as np
from pool import Problem,FullRouteGraphCache,read,write,sha,run_dir,stream_trace,nodes,prune_sinks,from_trace,require_publication_proof
from density_repair import prepare_pool,totals
from forward_select import select
from tree_milp import TreeMILP
from report import changes
here=Path(__file__).resolve().parent

def study(supply,case,root,cfg,out):
    start=time.monotonic();out.mkdir()
    reg=read(case/'registration.json');prev=read(case/'completion.json');cfg=read(cfg)
    assert prev['passed'] and read(supply/'completion.json')['sha256']==reg['graph_sha256']
    write(out/'registration.json',dict(pool_sha256=sha(case/'pool.json'),original_reg=sha(case/'registration.json'),source_sha256=sha(__file__),plans=['fixed original','reverse fixed order','fewest trees then greatest shared RR conflict degree','prefix infeasibility under the same full resource constraints','minimize the number of assigned trees changed; then minimize physical objective'],interpretation='Core is an irreducible set of incompatible prefix assignments with all remaining nets free in this pool. Native validation required for each unique selected route.'))
    gfile=Path(read(supply/'completion.json')['graph'])
    p=Problem.__new__(Problem);p.cache=FullRouteGraphCache(gfile,supply/'index/full_cache');p.g=p.cache.g;p.meta={}
    scope={int(n):ps for n,ps in reg['scope'].items()};order=reg['order']
    p.pool={n:{} for n in scope};p.pins=scope;p.original={};p.background=Counter()
    p.root_file=run_dir(root)/'routed.route'
    assert sha(p.root_file)==reg['root']
    for r in stream_trace(p.root_file):
        if not r['trace']:continue
        if r['net'] in scope:p.original[r['net']]=from_trace(r['trace'],p.g.switches)
        else:p.background.update({x.inode for x in r['trace']})
    p.kept={n:prune_sinks(t,scope[n]) for n,t in p.original.items()}
    for n,options in read(case/'pool.json').items():
        for key,row in options.items():
            t=row['tree'];t['edges']={int(v):tuple(e) for v,e in t['edges'].items()};t['sinks']={int(pin):v for pin,v in t['sinks'].items()}
            assert p.add(int(n),t,'frozen')==key
    orig=require_publication_proof(root)['resource_axes']
    available,fixed,caps=prepare_pool(p,orig,reg['limits'])
    def solve(assume,limit=caps,hamming=False):
        model=TreeMILP(order,p.pool,available,fixed,limit)
        if hamming:
            # One rollback dominates any possible difference in total crossings.
            bound=sum(max(r['axes']['total_crossings'] for r in opts.values()) for opts in p.pool.values())+1
            penalty=np.array([int(n in assume and r['id']!=assume[n]) for n,r in model.options])
            model.objectives['total_crossings']=model.objectives['total_crossings']+bound*penalty
        else:
            for n,key in assume.items():
                model.matrix.append({model.key[n,key]:1});model.lower.append(1);model.upper.append(1)
        return model.choose()
    selected=prev['rows']['forward']['attempts'][0]['choice']
    prefix=dict(zip(order,selected['prefix']))
    assert selected['status']=='stuck' and prefix
    assert solve(prefix)['status']=='infeasible_in_finite_pool'
    lo,hi=0,len(prefix)
    while hi-lo>1:
        mid=(lo+hi)//2;r=solve(dict(list(prefix.items())[:mid]))
        assert r['status'] in ('selected','infeasible_in_finite_pool')
        if r['status']=='selected':lo=mid
        else:hi=mid
    core=dict(list(prefix.items())[:hi])
    for n in list(core):
        reduced={m:key for m,key in core.items() if m!=n};r=solve(reduced)
        assert r['status'] in ('selected','infeasible_in_finite_pool')
        if r['status']=='infeasible_in_finite_pool':core=reduced
    assert all(solve({m:key for m,key in core.items() if m!=n})['status']=='selected' for n in core)
    relaxed={}
    for axis in ('wirelength','SB_pairs','CB_sources'):
        limits=dict(caps);limits[axis]+=sum(max(r['axes'][axis] for r in opts.values()) for opts in p.pool.values())
        limits['total_crossings']=limits['SB_pairs']+limits['CB_sources']
        r=solve(core,limits)
        rr=dict(status=r['status'])
        if r['status']=='selected':rr['axes']=totals(p,order,r['ids'],fixed,available,limits)[0]
        relaxed[axis]=rr
    rollback=solve(prefix,hamming=True)
    assert rollback['status']=='selected'
    restored=dict(zip(order,rollback['ids'],strict=True))
    swapped=[n for n,key in prefix.items() if key!=restored[n]]
    write(out/'core.json',dict(prefix=prefix,first_provably_dead_prefix_length=hi,first_stuck_net=selected['blocked_net'],first_dead_net=order[hi-1],irreducible_fixed_assignments=core,minimum_rollback_count=len(swapped),selected_rollbacks=swapped,relax_one_axis=relaxed))
    potential=defaultdict(set)
    for n,opts in p.pool.items():
        for r in opts.values():
            for v in r['rr']:potential[v].add(n)
    degree=Counter()
    for v,ns in potential.items():
        if len(ns)>available[v]:degree.update(ns)
    orders={'reverse':order[::-1],'fewest_options':sorted(order,key=lambda n:(len(p.pool[n]),-degree[n],n))}
    candidates={}
    for name,seq in orders.items():
        pick=select(seq,p.pool,available,fixed,caps)
        if 'ids' in pick:
            by_net=dict(zip(seq,pick['ids'],strict=True));pick['ids']=[by_net[n] for n in order]
        candidates[name]=pick
    candidates['minimum_rollback']=rollback
    rows={}
    observed={}
    reference=read(root/'endpoint_vector.json')
    for row in prev['rows'].values():
        for attempt in row['attempts']:
            r=attempt.get('outcome')
            if r and r['status'] in ('accepted','timing_rejected'):observed[r['sha256']]=r
    cfg['files']['graph']=dict(path=str(gfile),sha256=reg['graph_sha256'])
    cache=supply/'index/full_cache';cfg['full_graph_cache']=dict(path=str(cache),completion_sha256=sha(cache/'completion.json'))
    for arm,r in candidates.items():
        result=dict(choice=r,status=r['status'])
        if 'ids' in r:
            axes,fit=totals(p,order,r['ids'],fixed,available,caps)
            assert fit
            path=out/(arm+'.route');p.emit({'order':order},r,path);digest=sha(path)
            if digest not in observed:
                obs=out/(arm+'_observation')
                cfg['files']['route']=dict(path=str(path),sha256=digest);inputs=out/(arm+'.json');write(inputs,cfg)
                t=time.monotonic()
                with (out/(arm+'.log')).open('x') as log:
                    code=subprocess.run([sys.executable,'-B',here.parent/'structural_p1_sta_01/observer/observe.py','--inputs',inputs,'--output',obs],stdout=log,stderr=subprocess.STDOUT,timeout=1800).returncode
                item=dict(status='error',code=code,axes=axes,seconds=time.monotonic()-t)
                if code==0:
                    assert require_publication_proof(obs)['resource_axes']==axes
                    v=read(obs/'endpoint_vector.json');diff=changes(reference,v)
                    allowed=v['cpd_s']<=reg['CPD_s'] and not diff['hold_violation_regressions']
                    item.update(status='accepted' if allowed else 'timing_rejected',CPD_ns=v['cpd_s']*1e9,endpoint=diff,observation=str(obs))
                observed[digest]=item
            result.update(status=observed[digest]['status'],receipt=observed[digest],sha256=digest)
        rows[arm]=result;write(out/'rows.json',rows)
    write(out/'completion.json',dict(passed=all(v['status']!='error' for v in rows.values()),rows=rows,complete_s=time.monotonic()-start))
if __name__=='__main__':study(*(Path(s).resolve() for s in sys.argv[1:]))
