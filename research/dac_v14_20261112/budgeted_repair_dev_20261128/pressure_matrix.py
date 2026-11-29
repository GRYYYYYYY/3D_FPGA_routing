"""Complete the stratum of single-site outages that damage multiple routed nets."""
from collections import Counter
from pathlib import Path
import os
import subprocess
import sys
import time
from pool import read, write, sha, run_dir, require_publication_proof
from forward_select import experiment
from endpoint_timing_policy_streaming_v2 import compare

def validate(graph_inputs,source,route,axes,out):
    readout=out/'forward_observation'
    inputs=read(graph_inputs)
    inputs['files']['route']=dict(path=str(route),sha256=sha(route))
    manifest=out/'forward_inputs.json'
    write(manifest,inputs)
    invoke(out,'observe_forward',[here.parent/'structural_p1_sta_01/observer/observe.py','--inputs',manifest,'--output',readout])
    assert require_publication_proof(readout)['resource_axes']==axes
    vec=read(readout/'endpoint_vector.json')
    v=read(source/'endpoint_vector.json')
    diff=compare(v,vec)
    assert diff['compatible']
    allowed=vec['cpd_s']<=v['cpd_s'] and not diff['hold_violation_regressions']
    return dict(status='accepted' if allowed else 'timing_rejected',axes=axes,observation=str(readout),CPD_ns=vec['cpd_s']*1e9)

def invoke(out,name,cmd):
    with (out/(name+'.log')).open('x') as log:
        subprocess.run([sys.executable,'-B',*cmd],check=True,timeout=1800,stdout=log,stderr=subprocess.STDOUT)

def summarize_recovery(folder):
    rows=read(folder/'completion.json')['rows']
    assert read(folder/'completion.json')['passed']
    return {r['arm']:dict(status=r['status'],outcome=r['attempts'][-1] if r['attempts'] else None) for r in rows}

def main(out):
    out.mkdir()
    anchor=here/'pressure_shared_tpu_01'
    matched=read(anchor/'completion.json')
    source=here.parent/'structural_p1_sta_01/tpu_like.small.os'
    template=read(here/'minimax_tpu_02/inputs.json')
    template['files']['binary']=read(here/'pressure_shared_recovery_01/input_0.json')['files']['binary']
    assert sha(run_dir(source)/'routed.route')==template['files']['route']['sha256']
    inputs=out/'root_inputs.json'
    write(inputs,template)
    write(out/'registration.json',dict(family=sha(anchor/'registration.json'),common_root=template['files']['route'],
          cases=matched['eligible_sites'],selection='All single-site SB omissions damaging two or more root nets, in coordinate order. Prior lexicographic first case reused. Consecutive later cases share the same fixed pool generator, budgets and controller rules. Each role gets the same partial state.',
          sources={s:sha(here/s) for s in ['pressure_matrix.py','pressure_supply_ranked.py','pressure_repair.py','forward_select.py','pool.py','expand.py','boundary_bfs.so']},description='Incremental fixed-placement development panel. Related site instances on one circuit/seed. No independent track-width or cold-start claim.'))
    first=here/'pressure_shared_recovery_01'
    first_case=summarize_recovery(first)
    first_case['forward']=read(here/'forward_01/rows.json')[first.name]
    result={'0':dict(status='completed',site=matched['site'],arms=first_case,source=str(first),reuse=True)}
    for rank in range(1,matched['eligible_sites']):
        start=time.monotonic()
        f=out/f'case_{rank}'
        f.mkdir()
        result[str(rank)]=dict(status='running')
        write(out/'rows.json',result)
        try:
            supply=f/'supply'
            invoke(f,'prepare',[here/'pressure_supply_ranked.py',inputs,source,supply,'2',str(rank)])
            model=read(supply/'completion.json')
            assert model['eligible_sites']==matched['eligible_sites']
            invoke(f,'index',[here.parent/'build_joint_graph_indexes_v1.py','--graph',model['graph'],'--output',supply/'index'])
            recovery=f/'recovery'
            invoke(f,'recover',[here/'pressure_repair.py',supply,source,inputs,recovery])
            arms=summarize_recovery(recovery)
            sel=read(recovery/'selection.json')
            reg=read(recovery/'registration.json')
            cfg=read(inputs)
            cfg['files']['graph']=dict(path=model['graph'],sha256=model['sha256'])
            full=supply/'index/full_cache'
            cfg['full_graph_cache']=dict(path=str(full),completion_sha256=sha(full/'completion.json'))
            reduced=f/'reduced_inputs.json'
            write(reduced,cfg)
            forward=experiment(source,recovery,reduced,sel['solution']['order'],reg['limits'],False,f)
            if forward['status']=='structural':
                observations=[a for row in read(recovery/'rows.json') for a in row['attempts']]
                previous=next((a for a in observations if a['returncode']==0 and sha(run_dir(Path(a['observation']))/'routed.route')==forward['sha256']),None)
                forward.update(previous or validate(reduced,source,f/'recovery.route',forward['axes'],f))
            arms['forward']=forward
            result[str(rank)]=dict(status='completed',site=model['site'],damage=model['damaged_connections'],arms=arms,
                  pool_size=len(sel['solution']['rows']),eligible=sel['exact_eligible'],complete_case_s=time.monotonic()-start)
        except Exception as e:
            result[str(rank)]=dict(status='error',type=type(e).__name__,message=str(e),complete_case_s=time.monotonic()-start)
        write(out/'rows.json',result)
    counts={arm:dict(Counter(r['arms'][arm]['status'] for r in result.values() if r['status']=='completed')) for arm in ['greedy','exact','forward']}
    write(out/'completion.json',dict(passed=all(r['status']=='completed' for r in result.values()),counts=counts,rows=result))

if __name__=='__main__':
    here=Path(__file__).resolve().parent
    main(Path(sys.argv[1]).resolve())
