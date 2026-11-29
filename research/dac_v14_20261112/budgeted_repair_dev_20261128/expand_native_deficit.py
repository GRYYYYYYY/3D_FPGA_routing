"""Reopen passive owners when freeing only direct deficit contributors is insufficient."""
from collections import Counter
from pathlib import Path
import subprocess
import sys
import time
import traceback
from native_deficit_repair import HERE, Problem, FullRouteGraphCache, from_trace, nodes, prune_sinks, read, require_publication_proof, run_dir, sha, stream_trace, write, totals, prepare_pool, changes
from conflict_repair import repair

def run(case,source,red,prior,native,out):
    t=time.monotonic()
    out.mkdir()
    spec=read(case/'registration.json')
    old=read(prior/'scope.json')
    assert sha(case/'pool.json')==old['original_pool_sha256']
    p=Problem.__new__(Problem)
    graph=read(red/'completion.json')
    assert graph['sha256']==spec['graph_sha256']
    p.cache=FullRouteGraphCache(graph['graph'],red/'index/full_cache')
    p.g,p.meta=p.cache.g,{}
    p.root_file=run_dir(source)/'routed.route'
    assert sha(p.root_file)==spec['root']
    p.pins={int(n):pins for n,pins in spec['scope'].items()}
    p.original,p.background={},Counter()
    for rec in stream_trace(p.root_file):
        net=rec['net']
        if net in p.pins:p.original[net]=from_trace(rec['trace'],p.g.switches)
        else:p.background.update({n.inode for n in rec['trace']})
    p.kept={n:prune_sinks(tree,p.pins[n]) for n,tree in p.original.items()}
    p.pool={n:{} for n in p.pins}
    for ns,options in read(case/'pool.json').items():
        for key,row in options.items():
            tr=row['tree']
            tr['edges']={int(v):tuple(e) for v,e in tr['edges'].items()}
            tr['sinks']={int(pin):v for pin,v in tr['sinks'].items()}
            assert p.add(int(ns),tr,'bounded')==key
    base={}
    path=run_dir(Path(native['observation']))/'routed.route'
    assert sha(path)==native['route_sha256']
    for rec in stream_trace(path):
        if rec['net'] in p.pins:
            n=rec['net'];base[n]=p.add(n,from_trace(rec['trace'],p.g.switches),'free native')
    assert sum(map(len,p.pool.values()))==old['augmented_pool_count']
    cap,fixed,limits=prepare_pool(p,require_publication_proof(source)['resource_axes'],spec['limits'])
    active=old['active_nets']
    passive=[n for n in old['order'] if n not in active]
    order=passive+active
    result=repair(order,p.pool,cap,fixed,limits,[base[n] for n in passive])
    write(out/'choice.json',result)
    record=dict(status=result['status'],initial_active=active,passive=passive)
    if 'ids' in result:
        selected=dict(zip(order,result['ids'],strict=True))
        axes,fit=totals(p,order,result['ids'],fixed,cap,limits)
        assert fit
        effects={}
        for n in result['changed_prefix']:
            restored=selected|{n:base[n]}
            occupancy=Counter()
            for net,key in restored.items():occupancy.update(p.pool[net][key]['rr'])
            over=[dict(rr=v,selected_nets=[net for net,key in restored.items() if v in p.pool[net][key]['rr']],
                       available=cap[v],usage=count) for v,count in occupancy.items() if count>cap[v]]
            mixed={a:axes[a]+p.pool[n][base[n]]['axes'][a]-p.pool[n][selected[n]]['axes'][a] for a in axes}
            effects[n]=dict(native_tree=p.pool[n][base[n]]['axes'],selected_tree=p.pool[n][selected[n]]['axes'],
                            restoring_this_tree_exceeds_capacity=over,restored_axes=mixed,
                            exceeded_budgets=[a for a,j in mixed.items() if j>limits[a]])
        route=out/'candidate.route'
        p.emit({'order':old['order']},{'ids':[selected[n] for n in old['order']]},route)
        cfg=read(case/'input_0.json');cfg['files']['route']=dict(path=str(route),sha256=sha(route))
        inp=out/'input.json';write(inp,cfg)
        obs=out/'observation'
        with (out/'observe.log').open('x') as log:
            subprocess.run([sys.executable,'-B',HERE.parent/'structural_p1_sta_01/observer/observe.py','--inputs',inp,'--output',obs],
                check=True,timeout=1800,stdout=log,stderr=subprocess.STDOUT)
        assert require_publication_proof(obs)['resource_axes']==axes
        vec=read(obs/'endpoint_vector.json');diff=changes(read(source/'endpoint_vector.json'),vec)
        ok=vec['cpd_s']<=spec['CPD_s'] and not diff['hold_violation_regressions']
        record.update(status='accepted' if ok else 'timing_rejected',free=result['free_nets'],
            changed_passive=result['changed_prefix'],axes=axes,CPD_ns=vec['cpd_s']*1e9,endpoint=diff,
            effects=effects,observation=str(obs),route=sha(route))
    record['complete_s']=time.monotonic()-t
    write(out/'completion.json',record)
    return record
def main(panel,direct,red,previous,out):
    out.mkdir()
    write(out/'registration.json',dict(inputs=sha(previous/'registration.json'),
        files={str(p):sha(p) for p in (Path(__file__),HERE/'conflict_repair.py',HERE/'tree_milp.py')},
        trigger='Every case whose restricted physical ILP proves finite-pool infeasibility. Keep passive native trees as assumptions. Reopen members of the reduced conflict only. Full reduced-graph native validation and actual unmodified ceilings. For each changed passive tree check what happens if only that tree is restored.'))
    all_cases=read(panel/'completion.json')['rows']
    results={}
    while True:
        states=read(previous/'rows.json')
        for tag,r in states.items():
            if tag in results:continue
            if r.get('arms',{}).get('restricted_exact',{}).get('status')!='infeasible_in_finite_pool':
                results[tag]=dict(status='trigger_absent',previous=r['status'])
            else:
                entry=all_cases[tag]
                try:
                    value=run(Path(entry['result']),Path(entry['root']),red,previous/tag,read(direct/'rows.json')[tag],out/tag)
                    results[tag]={k:value.get(k) for k in ('status','changed_passive','free','initial_active','axes','CPD_ns','complete_s')}
                except Exception as e:
                    results[tag]=dict(status='error',reason=repr(e));(out/tag/'error.txt').write_text(traceback.format_exc())
            write(out/'rows.json',results)
        if (previous/'completion.json').exists() and set(results)==set(all_cases):break
        time.sleep(10)
    write(out/'completion.json',dict(passed=all(r['status']!='error' for r in results.values()),rows=results))
if __name__=='__main__':main(*(Path(v).resolve() for v in sys.argv[1:]))
