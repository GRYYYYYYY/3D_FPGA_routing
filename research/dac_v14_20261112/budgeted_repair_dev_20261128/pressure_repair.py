"""Recover the common damaged branches on the physically reduced RR graph."""
from collections import Counter
import itertools
from pathlib import Path
import subprocess
import sys
import time
from pool import Problem, FullRouteGraphCache, prune_sinks, nodes, from_trace, stream_trace, require_publication_proof, read, write, sha, run_dir
from expand import Search
from endpoint_timing_policy_streaming_v2 import compare
from current_owner_transaction_v1 import root_envelope

def main(supply, source, config, out):
    start=time.monotonic()
    out.mkdir()
    model=read(supply/'completion.json')
    data=read(config)
    assert read(supply/'index/completion.json')['graph_sha256']==model['sha256']
    graph=Path(model['graph'])
    data['files']['graph']=dict(path=str(graph),sha256=model['sha256'])
    full=supply/'index/full_cache'
    data['full_graph_cache']=dict(path=str(full),completion_sha256=sha(full/'completion.json'))
    p=Problem.__new__(Problem)
    p.cache=FullRouteGraphCache(graph,full)
    p.g=p.cache.g
    p.meta={}
    p.root_file=run_dir(source)/'routed.route'
    assert sha(p.root_file)==data['files']['route']['sha256']
    anchor,limits=root_envelope(source)
    p.root_axes=require_publication_proof(source)['resource_axes']
    p.pins={int(n):ps for n,ps in model['damaged_connections'].items()}
    p.role=dict(queries=[dict(net=n,pin=pin) for n in sorted(p.pins) for pin in p.pins[n]],fixed_resource_limits=limits)
    p.background=Counter()
    p.original={}
    for row in stream_trace(p.root_file):
        if not row['trace']:continue
        if row['net'] in p.pins:p.original[row['net']]=from_trace(row['trace'],p.g.switches)
        else:p.background.update({t.inode for t in row['trace']})
    assert p.pins.keys()==p.original.keys()
    p.kept={n:prune_sinks(t,p.pins[n]) for n,t in p.original.items()}
    for t in p.kept.values():p.g.require_edges([(u,v,s) for v,(u,s,_) in t['edges'].items()])
    p.pool={n:{} for n in p.original}
    write(out/'registration.json',dict(source=sha(__file__),graph_sha256=model['sha256'],root_sha256=sha(p.root_file),
          partial_scope=p.pins,initial_retained_trees=p.kept,anchor=anchor,limits=limits,
          pool='BFS under full remaining wire/vertical ceiling, retained-only SB or CB, plus one deviation at the midpoint of each initial replacement suffix. Identical pool/rank for both arms.'))
    eng=Search(p)
    work=[]
    for n,t in p.original.items():
        others={m:y for m,y in p.kept.items() if m!=n}
        axes=p.resources(t)
        kept_axes=p.resources(p.kept[n])
        baseline=[]
        for mode,caps in [('free',{k:limits[k] for k in ('SB_pairs','CB_sources')}),
                          ('no_new_SB',dict(SB_pairs=kept_axes['SB_pairs'],CB_sources=limits['CB_sources'])),
                          ('no_new_CB',dict(SB_pairs=limits['SB_pairs'],CB_sources=kept_axes['CB_sources']))]:
            tree,_=eng.reconnect(t,p.pins[n],n,others,eng.background,caps)
            work.append(dict(net=n,mode=mode,constructed=tree is not None))
            if tree is not None:
                p.add(n,tree,mode)
                baseline.append(tree)
        deviations=set()
        for tree in baseline:
            for pin in p.pins[n]:
                path=[]
                v=tree['sinks'][pin]
                while v not in nodes(p.kept[n]):
                    if p.metadata(v)['kind'] in ('CHANX','CHANY'):path.append(v)
                    v=tree['edges'][v][0]
                if path:deviations.add(path[len(path)//2])
        for v in sorted(deviations):
            bg=eng.background.copy()
            bg[v]=eng.capacity[v]
            tree,_=eng.reconnect(t,p.pins[n],n,others,bg,{k:limits[k] for k in ('SB_pairs','CB_sources')})
            work.append(dict(net=n,forbid=v,constructed=tree is not None))
            if tree is not None:p.add(n,tree,f'avoid {v}')
    write(out/'pool.json',p.pool)
    generated=time.monotonic()-start
    sol=p.solve()
    def fit(row):return row.get('capacity_ok',False) and all(row['axes'][k]<=v for k,v in limits.items())
    def rank(row):
        a=row['axes']
        return a['SB_pairs']+a['CB_sources'],a['SB_pairs'],a['wirelength'],row['ids']
    eligible=sorted((r for r in sol['rows'] if fit(r)),key=rank)
    write(out/'selection.json',dict(solution=sol,work=work,pool_generation_seconds=generated,
          trials=eng.queries,exact_eligible=len(eligible),pool_sha256=sha(out/'pool.json')))
    checked={}
    rows=[]
    for arm,choices in [('greedy',[sol['greedy']] if fit(sol['greedy']) else []),('exact',eligible)]:
        row=dict(arm=arm,status='no_combination_within_resources',attempts=[])
        for pick in choices:
            key=tuple(pick['ids'])
            if key not in checked:
                tag=str(len(checked))
                candidate=out/f'choice_{tag}.route'
                p.emit(sol,pick,candidate)
                data['files']['route']=dict(path=str(candidate),sha256=sha(candidate))
                input_path=out/f'input_{tag}.json'
                write(input_path,data)
                obs=out/f'observation_{tag}'
                native_start=time.monotonic()
                with (out/f'observation_{tag}.log').open('x') as log:
                    ret=subprocess.run([sys.executable,'-B',Path(__file__).resolve().parents[1]/'structural_p1_sta_01/observer/observe.py',
                                       '--inputs',input_path,'--output',obs],stdout=log,stderr=subprocess.STDOUT)
                report=dict(status='error',returncode=ret.returncode,observation=str(obs),seconds=time.monotonic()-native_start)
                if ret.returncode==0:
                    actual=require_publication_proof(obs)['resource_axes']
                    assert actual==pick['axes']
                    v=read(obs/'endpoint_vector.json')
                    diff=compare(read(source/'endpoint_vector.json'),v)
                    assert diff['compatible']
                    allowed=not diff['hold_violation_regressions'] and v['cpd_s']<=anchor['CPD_s']
                    report.update(status='accepted' if allowed else 'timing_rejected',CPD_ns=v['cpd_s']*1e9,
                                  axes=actual,endpoint={k:v for k,v in diff.items() if k!='changes'})
                checked[key]=report
            row['attempts'].append(checked[key])
            row['status']=checked[key]['status']
            if row['status'] in ('accepted','error'):break
        rows.append(row)
        write(out/'rows.json',rows)
    write(out/'completion.json',dict(passed=all(r['status']!='error' for r in rows),rows=rows,complete_paired_seconds=time.monotonic()-start,
          shared_observations=len(checked),interpretation='Incremental recovery from identical partial trees. Same exact route shares a fresh observation; pair wall is measured, separate cold per-arm times unavailable.'))
if __name__=='__main__':main(*(Path(s).resolve() for s in sys.argv[1:]))
