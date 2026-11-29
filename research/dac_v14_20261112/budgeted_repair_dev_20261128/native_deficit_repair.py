"""Use physically legal free-native trees as candidates and reopen contributors to actual budget excess."""
from collections import Counter
from pathlib import Path
import subprocess
import sys
import time
import traceback
from pool import Problem, FullRouteGraphCache, from_trace, nodes, prune_sinks, read, require_publication_proof, run_dir, sha, stream_trace, write
from density_repair import totals, prepare_pool
from tree_milp import TreeMILP
from forward_select import select
from report import changes

HERE=Path(__file__).resolve().parent

def solve(case,source,native,red,out):
    start=time.monotonic()
    out.mkdir()
    reg=read(case/'registration.json')
    model=read(red/'completion.json')
    assert reg['graph_sha256']==model['sha256']
    cache=FullRouteGraphCache(model['graph'],red/'index/full_cache')
    p=Problem.__new__(Problem)
    p.cache,p.g,p.meta=cache,cache.g,{}
    p.pins={int(n):ps for n,ps in reg['scope'].items()}
    p.root_file=run_dir(source)/'routed.route'
    assert sha(p.root_file)==reg['root']
    p.original,p.background={},Counter()
    for r in stream_trace(p.root_file):
        n=r['net']
        if not r['trace']:continue
        if n in p.pins:p.original[n]=from_trace(r['trace'],p.g.switches)
        else:p.background.update({i.inode for i in r['trace']})
    p.kept={n:prune_sinks(t,p.pins[n]) for n,t in p.original.items()}
    p.pool={n:{} for n in p.pins}
    for ns,options in read(case/'pool.json').items():
        for key,row in options.items():
            t=row['tree']
            t['edges']={int(v):tuple(e) for v,e in t['edges'].items()}
            t['sinks']={int(pin):v for pin,v in t['sinks'].items()}
            assert p.add(int(ns),t,'bounded generation')==key
    old_pool_count=sum(map(len,p.pool.values()))
    native_keys={}
    receipt=Path(native['observation'])
    assert sha(run_dir(receipt)/'routed.route')==native['route_sha256']
    for rec in stream_trace(run_dir(receipt)/'routed.route'):
        n=rec['net']
        if n in p.pins:native_keys[n]=p.add(n,from_trace(rec['trace'],p.g.switches),'free native')
    assert p.pins.keys()==native_keys.keys()
    order=reg['order']
    avail,fixed,limits=prepare_pool(p,require_publication_proof(source)['resource_axes'],reg['limits'])
    baseline=[native_keys[n] for n in order]
    axes,fit=totals(p,order,baseline,fixed,avail,limits)
    assert axes==native['axes'] and not fit
    deficits=[a for a,v in axes.items() if v>limits[a]]
    scope=[n for n in order if any(option['axes'][a]<p.pool[n][native_keys[n]]['axes'][a]
               for a in deficits for option in p.pool[n].values())]
    choices={n:opts if n in scope else {native_keys[n]:opts[native_keys[n]]} for n,opts in p.pool.items()}
    seen={tuple(baseline):dict(native)}
    # Identical full-route tree tuples for the original pool use the sealed same-graph receipt.
    for role in read(case/'completion.json')['rows'].values():
        for attempt in role['attempts']:
            outcome=attempt.get('outcome')
            if not outcome:continue
            obs=Path(outcome['observation'])
            assert sha(run_dir(obs)/'routed.route')==outcome['sha256'] and require_publication_proof(obs)['resource_axes']==outcome['axes']
            seen[tuple(attempt['choice']['ids'])]=dict(outcome,reused=True)
    root_v=read(source/'endpoint_vector.json')
    rows={}
    start_count=sum(map(len,p.pool.values()))
    write(out/'scope.json',dict(native=native,original_pool_count=old_pool_count,augmented_pool_count=start_count,
          axes_over=deficits,active_nets=scope,order=order,original_pool_sha256=sha(case/'pool.json')))
    def evaluate(pick):
        ids=tuple(pick['ids'])
        axes,fit=totals(p,order,ids,fixed,avail,limits)
        assert fit
        if ids in seen:return seen[ids]
        idx=len(seen)
        route=out/f'candidate_{idx}.route';p.emit({'order':order},pick,route)
        cfg=read(case/'input_0.json');cfg['files']['route']=dict(path=str(route),sha256=sha(route))
        inp=out/f'input_{idx}.json';write(inp,cfg);obs=out/f'observation_{idx}'
        with obs.with_suffix('.log').open('x') as log:
            subprocess.run([sys.executable,'-B',HERE.parent/'structural_p1_sta_01/observer/observe.py','--inputs',inp,'--output',obs],
                           stdout=log,stderr=subprocess.STDOUT,check=True,timeout=1800)
        assert require_publication_proof(obs)['resource_axes']==axes
        v=read(obs/'endpoint_vector.json')
        diff=changes(root_v,v)
        ok=v['cpd_s']<=reg['CPD_s'] and not diff['hold_violation_regressions']
        seen[ids]=dict(status='accepted' if ok else 'timing_rejected',axes=axes,CPD_ns=v['cpd_s']*1e9,
                       endpoint=diff,sha256=sha(route),observation=str(obs),reused=False)
        return seen[ids]
    for arm,options in [('restricted_forward',choices),('restricted_exact',choices),('augmented_exact',p.pool)]:
        solver=TreeMILP(order,options,avail,fixed,limits) if arm!='restricted_forward' else None
        attempts=[]
        # A timeout is recorded as incomplete even if previously sampled tuples passed physics.
        deadline=time.monotonic()+600
        while True:
            if time.monotonic()>=deadline:
                status='case_timeout';break
            pick=solver.choose(seconds=min(120,deadline-time.monotonic())) if solver else select(order,options,avail,fixed,limits)
            attempt=dict(pick=pick);attempts.append(attempt)
            if 'ids' not in pick:
                status=pick['status'];break
            outcome=evaluate(pick);status=outcome['status']
            attempt.update(outcome=outcome,changed_nets=[n for n,key in zip(order,pick['ids'],strict=True) if key!=native_keys[n]])
            if not solver or status!='timing_rejected':break
            solver.exclude(pick['ids'])
        rows[arm]=dict(status=status,attempts=attempts)
        write(out/'rows.json',rows)
    record=dict(rows=rows,total_nets=len(order),active_nets=len(scope),new_trees=start_count-old_pool_count,complete_s=time.monotonic()-start)
    write(out/'completion.json',record)
    return record

def main(panel,direct,red,out):
    out.mkdir()
    entries=read(panel/'completion.json')['rows']
    write(out/'registration.json',dict(cases=list(entries),phase='Exploratory pool augmentation following upper-CB failures; all registered development roots in order.',
        files={str(f):sha(f) for f in (Path(__file__),HERE/'tree_milp.py',HERE/'density_repair.py',HERE/'forward_select.py',panel/'completion.json',direct/'registration.json')},
        decision='Add all independently free-native whole-net trees to the same already generated tree pool. Reopen only a net with an alternative reducing an actually overspent axis, fixing all other nets to native. Compare restricted forward/exact and full augmented exact. For CPD/hold rejections, exclude the actual tuple. Original budgets and reduced RR gates; augmented preparation costs and incremental time from sealed inputs separate.'))
    rows={}
    for tag,entry in entries.items():
        if entry['status']!='completed':
            rows[tag]=dict(status=entry['status'],root_status=entry.get('root_status'))
        else:
            while not (direct/'rows.json').exists() or tag not in read(direct/'rows.json'):time.sleep(10)
            native=read(direct/'rows.json')[tag]
            if native['status']!='envelope_rejected' or not any(k in native.get('rejected',()) for k in ('wirelength','SB_pairs','CB_sources')):
                rows[tag]=dict(status='native_within_budget' if native['status']=='accepted' else native['status'])
            else:
                try:
                    r=solve(Path(entry['result']),Path(entry['root']),native,red,out/tag)
                    rows[tag]=dict(status='completed',nets=r['total_nets'],active=r['active_nets'],added=r['new_trees'],complete_s=r['complete_s'],
                        arms={k:dict(status=v['status'],axes=v['attempts'][-1].get('outcome',{}).get('axes'),
                               changed=v['attempts'][-1].get('changed_nets'),checks=len(v['attempts'])) for k,v in r['rows'].items()})
                except Exception as e:
                    rows[tag]=dict(status='error',reason=repr(e));(out/tag/'error.txt').write_text(traceback.format_exc())
        write(out/'rows.json',rows)
    write(out/'completion.json',dict(passed=all(r['status']!='error' for r in rows.values()),rows=rows))
if __name__=='__main__':main(*(Path(v).resolve() for v in sys.argv[1:]))
