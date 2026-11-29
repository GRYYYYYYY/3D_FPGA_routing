"""Close the measured post-root comparison and isolate a resource divergence if needed."""
import fcntl
import os
import subprocess
import sys
import time
from pathlib import Path
from pool import read,write,sha,run_dir,require_publication_proof
from endpoint_timing_policy_streaming_v2 import compare
from attempt_details import details
here=Path(__file__).resolve().parent
queue=here/'bnn_postroot_01'
def summarize(row,case,root):
    assert read(case/'measurement/completion.json')['passed']
    state=Path(row['final_state'])
    axes=require_publication_proof(state)['resource_axes']
    vec=read(state/'endpoint_vector.json')
    assert axes==row['resources'] and row['CPD_ns']==vec['cpd_s']*1e9
    flow=case/'flow'
    cumulative=details(flow,read(flow/'resource/attempts.json'),read(flow/'timing/attempts.json'))
    v=compare(read(root/'endpoint_vector.json'),vec)
    assert v['compatible']
    t=None
    target=read(here/'registration.json')['common_target']
    for phase in ('resource','timing'):
        for decision in read(flow/phase/'steps.json'):
            dest=Path(decision['committed_evaluation'] if phase=='resource' else decision['evaluation'])
            after=require_publication_proof(dest)['resource_axes']
            cpd=read(dest/'endpoint_vector.json')['cpd_s']*1e9
            if cpd<=target['CPD_ns'] and after['SB_pairs']<=target['SB_pairs'] and after['CB_sources']<=target['CB_sources']:
                t=decision['elapsed_postroot_s']
                break
        if t is not None:break
    return dict(final=str(state),CPD_ns=row['CPD_ns'],axes=axes,resource_steps=row['resource_steps'],timing_steps=row['timing_steps'],complete_s=row['seconds'],common_target_s=t,aggregate_work=cumulative[-1]['work_to_decision'] if cumulative else {},endpoint={k:x for k,x in v.items() if k!='changes'})
def main(out):
    out.mkdir()
    reg=read(here/'registration.json')
    write(out/'registration.json',dict(source_sha256=sha(__file__),queue_registration_sha256=sha(here/'registration.json'),scope='Compare all three terminal commands and independent physical/STA states. If fixed lambda misses the common quality target reached by Domain, run Domain on the exact lambda current state at the first accepted group having different cross-layer counts. Reuse the matching lambda receipt. Counterfactual is never committed to a measured trajectory.',startup=time.time(),owner_pid=os.getpid()))
    while not (queue/'completion.json').exists():
        ident=read(queue/'owner.json')
        try:alive=Path('/proc',str(ident['pid']),'stat').read_text().split(') ')[1].split()[19]==ident['start_ticks']
        except FileNotFoundError:alive=False
        if not alive:
            write(out/'completion.json',dict(passed=False,status='interrupted_queue',arms=read(queue/'results.json')))
            return
        time.sleep(60)
    result=read(queue/'completion.json')
    if not result['passed']:
        write(out/'completion.json',dict(passed=False,status='terminal_execution_failure',arms=result['rows']))
        return
    root=Path(reg['root'])
    rows={k:summarize(row,queue/k,root) for k,row in result['rows'].items()}
    l,d=rows['lambda2'],rows['domain']
    assert all(read(queue/k/'flow/completion.json')['initial_state']==str(root) for k in rows)
    v=compare(read(Path(d['final'])/'endpoint_vector.json'),read(Path(l['final'])/'endpoint_vector.json'))
    assert v['compatible']
    answer=dict(passed=True,rows=rows,lambda_minus_domain=dict(CPD_ns=l['CPD_ns']-d['CPD_ns'],**{k:l['axes'][k]-d['axes'][k] for k in l['axes']}),endpoint_comparison={k:x for k,x in v.items() if k!='changes'},
          timing_qualification='Each command measured whole from supplied shared root. Other low-priority development work overlapped the first arm. Report observed elapsed times and target hits, no formal isolated speed claim.')
    write(out/'paired.json',answer)
    if l['common_target_s'] is not None or d['common_target_s'] is None:
        answer['post_pair_action']='Use complete target-time and endpoint rows to evaluate simpler cost; exact search counterfactual unnecessary for a quality shortfall.'
    else:
        steps=[read(queue/k/'flow/resource/steps.json') for k in ['lambda2','domain']]
        matched=None
        for i,(x,y) in enumerate(zip(*steps)):
            a,b=[s['roles'][s['accepted_role']]['resources'] for s in [x,y]]
            if any(a[k]!=b[k] for k in ['SB_pairs','CB_sources']):
                matched=(i,x,y);break
        if matched is None:
            answer['post_pair_action']='Resource counts match throughout the shared accepted prefix. Inspect the divergence in stopping or terminal timing using the full decision tables.'
        else:
            i,x,y=matched
            src=Path(x['transaction'])
            alternate=out/'same_state_domain'
            alternate.mkdir()
            tx=read(src/'registration.json')
            ref=tx['roles']['reuse_on']
            assert ref['vertical_cost_weight']==2 and not ref['crossing_reuse_enabled'] and ref['domain_failure_release']
            ref.update(vertical_cost_weight=0,crossing_reuse_enabled=True)
            tx['source_sha256'][str(src/'registration.json')]=sha(src/'registration.json')
            write(alternate/'registration.json',tx)
            env=os.environ|reg['environment']|dict(PYTHONPATH=str(here.parent))
            with (out/'same_state_domain.log').open('x') as log:
                code=subprocess.run([sys.executable,'-B',here/'src/run_serial_lazy_resource_transactions_stream_v1.py','--batch',alternate],env=env,stdout=log,stderr=subprocess.STDOUT,timeout=7200).returncode
            alt=read(alternate/'completion.json') if (alternate/'completion.json').exists() else {}
            alternate_rows=alt.get('roles',{})
            answer['same_state_counterfactual']=dict(round=i+1,state=x['current_state'],request_sha256=sha(src/'request.txt'),candidate_pins=x['removed_pins'],lambda2=x['roles'][x['accepted_role']],domain=alternate_rows,code=code,passed=code==0 and alt.get('passed',False),outer_workflow_s=alt.get('complete_orchestrator_seconds'))
            answer['passed']=answer['same_state_counterfactual']['passed']
    write(out/'completion.json',answer)
if __name__=='__main__':main(Path(sys.argv[1]).resolve())
