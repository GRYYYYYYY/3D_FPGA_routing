"""Measure all decisions from the same sealed post-route root."""
import os
import resource
import shutil
import subprocess
import sys
import time
from pathlib import Path

started = time.monotonic()
here = Path(__file__).resolve().parent
sys.path.insert(0,str(here.parent))
from retained_prefix_workflow import D, read, write, sha, route_body
from endpoint_timing_policy_streaming_v2 import compare
from state_resource_assurance import require_publication_proof
from run_native_scope_policy_v4 import run_dir

def run(arm, out):
    p = read(here/'registration.json')
    assert arm in p['order']
    out.mkdir()
    resource.setrlimit(resource.RLIMIT_AS,(64*1024**3,)*2)
    os.environ.update(p['environment'], PYTHONPATH=str(D), POSTROOT_START=str(started))
    for key in list(os.environ):
        if key.startswith('VPR_'):
            del os.environ[key]
    initial, indexes = map(Path,(p['root'],p['indexes']))
    full = indexes/'full_cache'
    root_vec = read(initial/'endpoint_vector.json')
    assert all(sha(f)==h for f,h in p['source_sha256'].items())
    assert sha(run_dir(initial)/'native_sta_frontier.jsonl.constraints.echo')==root_vec['constraints_sha256']
    assert read(initial/'completion.json')['route_body_sha256']==route_body(run_dir(initial)/'routed.route')
    cache=read(indexes/'completion.json')
    assert cache['passed'] and sha(cache['graph'])==cache['graph_sha256']
    assert all(sha(indexes/f)==h for f,h in cache['artifact_sha256'].items())
    def stage(tag, script, *args):
        assert shutil.disk_usage(out).free >= 80*1024**3
        cmd = list(map(str,[sys.executable,script,*args]))
        write(out/'active_child.json',dict(phase=tag,command=cmd,elapsed_s=time.monotonic()-started))
        with (out/(tag+'.log')).open('x') as log:
            subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT,check=True)
    repair=out/'resource'
    stage('resource', here/'src/run_serial_lazy_resource_repair_stream_v1.py',
          '--initial-state',initial,'--batch',repair,'--full-graph-cache',full,'--bundle-size',8,
          '--domain-mode',{'domain':'paired','native':'unrestricted','lambda2':'lambda2'}[arm],
          '--seed-order','delay_rr_id',*(['--domain-feedback'] if arm!='native' else []))
    result=read(repair/'completion.json')
    assert result['passed'] and result['operator_stop']=='no_admissible_candidate_in_registered_current_scope_probe'
    state=Path(result['final_state'])
    axes=require_publication_proof(state)['resource_axes']
    limits=dict(read(repair/'registration.json')['resource_limits'],SB_pairs=axes['SB_pairs'],CB_sources=axes['CB_sources'])
    assert axes['wirelength']<=limits['wirelength']
    write(out/'absolute_timing_limits.json',limits)
    handoff=out/'timing_initial'
    stage('handoff',D/'run_serial_census_state_analysis_stream_v1.py','--source',run_dir(state),'--batch',handoff,
          '--full-graph-cache',full,'--timing-echo','--fresh-physical-audit')
    assert require_publication_proof(handoff)['resource_axes']==axes
    assert route_body(run_dir(handoff)/'routed.route')==route_body(run_dir(state)/'routed.route')
    x,y=[read(d/'endpoint_vector.json') for d in (state,handoff)]
    assert all(x[k]==y[k] for k in ['cpd_s','setup','hold','endpoint_ids','constraints_sha256'])
    timing=out/'timing'
    stage('timing',here/'src/run_complete_flow_critical_portfolio_stream_v1.py','--initial-state',handoff,
          '--batch',timing,'--query-graph',indexes/'query_graph','--audit-cache',indexes/'audit_cache',
          '--full-graph-cache',full,'--policy','timing_under_resources','--budget-mode','explicit_absolute',
          '--fixed-limits',out/'absolute_timing_limits.json','--fraction',0.9)
    end=read(timing/'completion.json')
    assert end['passed'] and end['operator_stop']=='no_admissible_candidate_in_current_portfolio'
    final=Path(end['final_state'])
    vec=read(final/'endpoint_vector.json')
    diff=compare(root_vec,vec)
    assert diff['compatible']
    write(out/'own_root_endpoints.json',diff)
    write(out/'completion.json',dict(passed=True,initial_state=str(initial),resource_final_state=str(state),
          final_state=str(final),resources=require_publication_proof(final)['resource_axes'],CPD_ns=vec['cpd_s']*1e9,
          resource_steps=result['accepted_steps'],timing_steps=end['accepted_steps'],arm=arm))
if __name__=='__main__':
    run(sys.argv[1],Path(sys.argv[2]))
