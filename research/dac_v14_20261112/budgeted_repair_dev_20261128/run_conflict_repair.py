"""Validate conflict-directed reopening on the fixed supply transfer cohort."""
from collections import Counter
from pathlib import Path
import json
import subprocess
import sys
import time
from pool import Problem,FullRouteGraphCache,read,write,run_dir,sha,nodes,prune_sinks,from_trace,stream_trace,require_publication_proof
from density_repair import prepare_pool,totals
from forward_select import select
from conflict_repair import repair
from report import changes
here=Path(__file__).resolve().parent
def run(case,supply,source,config,out):
    started=time.monotonic();out.mkdir()
    reg=read(case/'registration.json')
    p=Problem.__new__(Problem);graph=read(supply/'completion.json');full=supply/'index/full_cache'
    p.cache=FullRouteGraphCache(graph['graph'],full);p.g=p.cache.g;p.meta={}
    p.pins={int(n):ps for n,ps in reg['scope'].items()};p.root_file=run_dir(source)/'routed.route'
    assert sha(p.root_file)==reg['root'] and graph['sha256']==reg['graph_sha256']
    p.background=Counter();p.original={}
    for row in stream_trace(p.root_file):
        if not row['trace']:continue
        if row['net'] in p.pins:p.original[row['net']]=from_trace(row['trace'],p.g.switches)
        else:p.background.update({u.inode for u in row['trace']})
    p.kept={n:prune_sinks(t,p.pins[n]) for n,t in p.original.items()}
    p.pool={n:{} for n in p.original}
    for n,options in read(case/'pool.json').items():
        for key,row in options.items():
            t=row['tree'];t['edges']={int(v):tuple(e) for v,e in t['edges'].items()};t['sinks']={int(pin):v for pin,v in t['sinks'].items()}
            assert p.add(int(n),t,'registered')==key
    available,fixed,limits=prepare_pool(p,require_publication_proof(source)['resource_axes'],reg['limits']);order=reg['order']
    start=select(order,p.pool,available,fixed,limits)
    prev=read(case/'completion.json')
    assert start.get('prefix')==prev['rows']['forward']['attempts'][0]['choice'].get('prefix')
    if start['status']=='stuck':result=repair(order,p.pool,available,fixed,limits,start['prefix'])
    else:result=dict(start,status='selected',changed_prefix=[],cores=[],free_nets=[],locked_nets=order)
    write(out/'decision.json',result)
    outcome=dict(status=result['status'])
    if 'ids' in result:
        axes,fit=totals(p,order,result['ids'],fixed,available,limits);assert fit
        path=out/'candidate.route';p.emit({'order':order},result,path);digest=sha(path)
        prev_obs=[a['outcome'] for row in prev['rows'].values() for a in row['attempts'] if 'outcome' in a]
        observation=next((r for r in prev_obs if r.get('sha256')==digest and r['status'] in ('accepted','timing_rejected')),None)
        if observation:
            prev_path=Path(observation['observation'])
            assert sha(run_dir(prev_path)/'routed.route')==digest and require_publication_proof(prev_path)['resource_axes']==axes
            assert read(prev_path/'endpoint_vector.json')['constraints_sha256']==read(source/'endpoint_vector.json')['constraints_sha256']
            outcome=dict(observation,reused_exact_route=True)
        else:
            config=read(config);config['files']['route']=dict(path=str(path),sha256=digest)
            config['files']['graph']=dict(path=graph['graph'],sha256=graph['sha256'])
            config['full_graph_cache']=dict(path=str(full),completion_sha256=sha(full/'completion.json'))
            inp=out/'input.json';write(inp,config);obs=out/'observation'
            with (out/'observe.log').open('x') as log:
                code=subprocess.run([sys.executable,'-B',here.parent/'structural_p1_sta_01/observer/observe.py','--inputs',inp,'--output',obs],stdout=log,stderr=subprocess.STDOUT,timeout=1800).returncode
            outcome.update(status='error',code=code)
            if code==0:
                assert require_publication_proof(obs)['resource_axes']==axes
                v=read(obs/'endpoint_vector.json');diff=changes(read(source/'endpoint_vector.json'),v)
                ok=v['cpd_s']<=reg['CPD_s'] and not diff['hold_violation_regressions']
                outcome.update(status='accepted' if ok else 'timing_rejected',axes=axes,CPD_ns=v['cpd_s']*1e9,endpoint=diff,observation=str(obs))
    record=dict(passed=outcome['status']!='error',pool=sha(case/'pool.json'),forward=start['status'],prefix_length=len(start.get('prefix',[])),decision=result,outcome=outcome,complete_s=monotonic()-started)
    write(out/'completion.json',record)
    return record
from time import monotonic
def main(panel,out):
    out.mkdir()
    write(out/'registration.json',dict(policy=sha(here/'conflict_repair.py'),source_sha256=sha(__file__),parent=sha(panel/'registration.json'),scope='Every damaged legal case on the quarter-site P1 transfer. Reproduce the original forward prefix. If stuck, keep assigned trees as assumptions, identify an irreducible conflict, solve only for still unassigned nets plus reopened participants, preserve all outside occupancy. Per candidate FULL/STA or exact same input receipt.'))
    rows={};seen=set()
    while True:
        status=read(panel/'rows.json')
        ready=[(tag,r) for tag,r in status.items() if tag not in seen and r['status']=='completed']
        for tag,r in ready:
            s=Path(r['root']);c=Path(r['result']);f=panel/tag
            supply=here/'density_tpu_01/k4' if r.get('reuse') else f/'supply'
            try:
                result=run(c,supply,s,f/'inputs.json',out/tag)
                rows[tag]=dict(status=result['outcome']['status'],forward=result['forward'],prefix=result['prefix_length'],changed=result['decision'].get('changed_prefix'),free=result['decision'].get('free_nets'),axes=result['outcome'].get('axes'),seconds=result['complete_s'])
            except Exception as e:rows[tag]=dict(status='error',reason=repr(e))
            seen.add(tag);write(out/'rows.json',rows)
        if (panel/'completion.json').exists() and all(tag in seen or r['status']!='completed' for tag,r in read(panel/'rows.json').items()):break
        time.sleep(10)
    write(out/'completion.json',dict(passed=all(r['status']!='error' for r in rows.values()),rows=rows))
if __name__=='__main__':main(*(Path(s).resolve() for s in sys.argv[1:]))
