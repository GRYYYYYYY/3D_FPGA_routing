"""Compare single-pass, forward-budget, and exact selection on identical reduced supplies."""
from collections import Counter
from pathlib import Path
import subprocess
import sys
import time
from pool import Problem, FullRouteGraphCache, read, write, sha, from_trace, prune_sinks, nodes, stream_trace, run_dir, require_publication_proof
from expand import Search
from current_owner_transaction_v1 import root_envelope
from forward_select import select as forward
from tree_milp import TreeMILP
from report import changes
here=Path(__file__).resolve().parent

def generate(p,caps):
    eng=Search(p)
    work=[]
    for n,t in p.original.items():
        others={m:y for m,y in p.kept.items() if m!=n}
        roots=p.resources(p.kept[n])
        both={k:caps[k] for k in ('SB_pairs','CB_sources')}
        restrictions=[('free',both),('no_new_SB',dict(both,SB_pairs=roots['SB_pairs'])),('no_new_CB',dict(both,CB_sources=roots['CB_sources']))]
        deviations=set()
        kept=nodes(p.kept[n])
        for name,limit in restrictions:
            tree,_=eng.reconnect(t,p.pins[n],n,others,eng.background,limit)
            work.append(dict(net=n,mode=name,constructed=tree is not None))
            if tree is None:continue
            p.add(n,tree,name)
            for pin in p.pins[n]:
                v=tree['sinks'][pin];channels=[]
                while v not in kept:
                    if p.metadata(v)['kind'] in ('CHANX','CHANY'):channels.append(v)
                    v=tree['edges'][v][0]
                if channels:deviations.add(channels[len(channels)//2])
        for v in sorted(deviations):
            bg=eng.background.copy();bg[v]=eng.capacity[v]
            tree,_=eng.reconnect(t,p.pins[n],n,others,bg,both)
            work.append(dict(net=n,forbid=v,constructed=tree is not None))
            if tree is not None:p.add(n,tree,'avoid '+str(v))
    return work,eng.queries

def prepare_pool(p,root,caps):
    fixed=dict(root)
    capacity={}
    for n,rows in p.pool.items():
        base=p.resources(p.original[n])
        for k in fixed:fixed[k]-=base[k]
        for row in rows.values():
            row['rr']=nodes(row['tree'])
            for v in row['rr']:capacity[v]=int(p.g.nodes[v,0])-p.background[v]
            a=row['axes'];a['total_crossings']=a['SB_pairs']+a['CB_sources']
    fixed['total_crossings']=fixed['SB_pairs']+fixed['CB_sources']
    limits=dict(caps,total_crossings=caps['SB_pairs']+caps['CB_sources'])
    return capacity,fixed,limits

def totals(p,order,ids,fixed,capacity,limits):
    used=Counter();axes=fixed.copy()
    for n,key in zip(order,ids,strict=True):
        row=p.pool[n][key];used.update(row['rr'])
        for k in axes:axes[k]+=row['axes'][k]
    assert all(k<=capacity[v] for v,k in used.items())
    fits=all(axes[k]<=v for k,v in limits.items());del axes['total_crossings']
    return axes,fits

def greedy(order,pool,capacity):
    used=Counter();ids=[]
    for n in order:
        def rank(r):
            a=r['axes'];return a['total_crossings'],a['SB_pairs'],a['wirelength'],r['id']
        for row in sorted(pool[n].values(),key=rank):
            if all(used[v]<capacity[v] for v in row['rr']):
                ids.append(row['id']);used.update(row['rr']);break
        else:return dict(status='stuck',prefix=ids)
    return dict(status='selected',ids=ids)

def run(supply,source,config,out):
    start=time.monotonic();out.mkdir()
    inp=read(config);model=read(supply/'completion.json');index=read(supply/'index/completion.json')
    assert model['sha256']==index['graph_sha256'] and index['passed']
    full=supply/'index/full_cache';graph=Path(model['graph'])
    p=Problem.__new__(Problem);p.cache=FullRouteGraphCache(graph,full);p.g=p.cache.g;p.meta={}
    p.pins={int(n):ps for n,ps in model['damaged_connections'].items()}
    p.original={};p.background=Counter();p.root_file=run_dir(source)/'routed.route'
    assert sha(p.root_file)==inp['files']['route']['sha256']
    for row in stream_trace(p.root_file):
        if not row['trace']:continue
        n=row['net']
        if n in p.pins:p.original[n]=from_trace(row['trace'],p.g.switches)
        else:p.background.update({v.inode for v in row['trace']})
    assert set(p.original)==set(p.pins)
    p.kept={n:prune_sinks(t,p.pins[n]) for n,t in p.original.items()}
    for tree in p.kept.values():p.g.require_edges([(u,v,s) for v,(u,s,_) in tree['edges'].items()])
    p.pool={n:{} for n in p.original};order=sorted(p.pins)
    anchor,caps=root_envelope(source);root_axes=require_publication_proof(source)['resource_axes']
    write(out/'registration.json',dict(source_sha256={str(f):sha(f) for f in [Path(__file__).resolve(),here/'tree_milp.py',here/'forward_select.py',here/'expand.py',here/'boundary_bfs.so']},graph_sha256=model['sha256'],root=sha(p.root_file),scope=p.pins,order=order,limits=caps,CPD_s=anchor['CPD_s'],generation='Same original fixed background, retained-sink subtrees, free/retained-SB/retained-CB search and one midpoint deviation per initial suffix in every arm. No path delay or wire footprint pruning.',arms=['greedy','forward','exact'],solver='One complete tree per net. Joint residual integer capacities, physical wire/SB/CB limits, lexicographic total crossings, SB, wire and per-net stable digest. Each timing rejection adds an exact-tuple exclusion before selecting again. 120 seconds per lexicographic choice, 1800 s outer case.'))
    work,queries=generate(p,caps);write(out/'pool.json',p.pool)
    write(out/'generation.json',dict(work=work,queries=queries,generation_s=time.monotonic()-start,counts={n:len(rows) for n,rows in p.pool.items()},timeouts=sum(q['result']==-2 for q in queries)))
    capacity,fixed,limits=prepare_pool(p,root_axes,caps)
    inp['files']['graph']=dict(path=str(graph),sha256=model['sha256'])
    inp['full_graph_cache']=dict(path=str(full),completion_sha256=sha(full/'completion.json'))
    root_vector=read(source/'endpoint_vector.json')
    seen={};rows={}
    milp=TreeMILP(order,p.pool,capacity,fixed,limits)
    for arm in ['greedy','forward','exact']:
        case=dict(status='running',attempts=[]);rows[arm]=case
        while True:
            t=time.monotonic()
            if arm=='greedy':pick=greedy(order,p.pool,capacity)
            elif arm=='forward':pick=forward(order,p.pool,capacity,fixed,limits)
            else:pick=milp.choose()
            attempt=dict(choice=pick,choice_s=time.monotonic()-t)
            case['attempts'].append(attempt)
            if 'ids' not in pick:
                case['status']=pick['status'];break
            key=tuple(pick['ids']);axes,fits=totals(p,order,key,fixed,capacity,limits)
            if not fits:
                assert arm=='greedy'
                case.update(status='resource_rejected',axes=axes);break
            if key not in seen:
                idx=len(seen);route=out/f'choice_{idx}.route'
                p.emit({'order':order},pick,route)
                inp['files']['route']=dict(path=str(route),sha256=sha(route))
                manifest=out/f'input_{idx}.json';write(manifest,inp)
                obs=out/f'observation_{idx}';t=time.monotonic()
                with (out/f'observation_{idx}.log').open('x') as log:
                    code=subprocess.run([sys.executable,'-B',here.parent/'structural_p1_sta_01/observer/observe.py','--inputs',manifest,'--output',obs],stdout=log,stderr=subprocess.STDOUT,timeout=1800).returncode
                rep=dict(code=code,status='error',seconds=time.monotonic()-t,axes=axes,sha256=sha(route))
                if not code:
                    assert require_publication_proof(obs)['resource_axes']==axes
                    v=read(obs/'endpoint_vector.json');diff=changes(root_vector,v)
                    ok=v['cpd_s']<=anchor['CPD_s'] and not diff['hold_violation_regressions']
                    rep.update(status='accepted' if ok else 'timing_rejected',CPD_ns=v['cpd_s']*1e9,endpoint=diff,observation=str(obs))
                seen[key]=rep
            attempt['outcome']=seen[key];case['status']=seen[key]['status']
            if arm!='exact' or case['status']!='timing_rejected':break
            milp.exclude(key)
            write(out/'rows.json',rows)
        write(out/'rows.json',rows)
    write(out/'completion.json',dict(passed=all(r['status'] not in ('error','solver_error') for r in rows.values()),rows=rows,scope_nets=len(order),scope_pins=sum(map(len,p.pins.values())),model=dict(milp.stats),native_observations=len(seen),complete_paired_s=time.monotonic()-start))
if __name__=='__main__':run(*(Path(s).resolve() for s in sys.argv[1:]))
