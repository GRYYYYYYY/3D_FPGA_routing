"""Evaluate the frozen candidate pools under the explicitly matched clock requirements."""
from pathlib import Path
import json
import subprocess
import sys
import time
from pool import read,write,sha,run_dir,require_publication_proof
from current_owner_transaction_v1 import root_envelope
from multiobjective_acceptance_v2 import decide
from report import changes
here=Path(__file__).resolve().parent
def validate(exp,choices,out):
    start=time.monotonic()
    out.mkdir()
    exp_results=read(exp/'completion.json')
    assert exp_results['passed']
    model=exp/'export/root'
    original,limits=root_envelope(model)
    root=read(model/'endpoint_vector.json')
    axes=require_publication_proof(model)['resource_axes']
    cfg=read(exp/'inputs.json')
    write(out/'registration.json',dict(explicit_sdc=cfg['files']['sdc'],root_metrics=root['metrics'],expected_matched_CPD_s=original['CPD_s'],limits=limits,
          candidates_sha256=sha(choices),binary_sha256=cfg['files']['binary']['sha256'],scope='Fresh supplied-route FULL, independent physical counts and STA under the matched SDC. Compare against that SDC root without tolerances. The small numerical difference of nominal and effective root-period STA is retained. Same resource-Pareto rule and original wire allowance.'))
    rows=[]
    for i,(c,r) in enumerate(zip(read(choices),exp_results['rows'],strict=True)):
        assert sha(c['candidate'])==r['sha256']==c['sha256']
        cfg['files']['route']=dict(path=c['candidate'],sha256=c['sha256'])
        inputs=out/f'input_{i}.json';write(inputs,cfg)
        obs=out/f'observation_{i}';t=time.monotonic()
        with (out/f'observer_{i}.log').open('x') as log:
            code=subprocess.run([sys.executable,'-B',here.parent/'structural_p1_sta_01/observer/observe.py','--inputs',inputs,'--output',obs],stdout=log,stderr=subprocess.STDOUT,timeout=1800).returncode
        row=dict(sha256=c['sha256'],code=code,observation_s=time.monotonic()-t,preselection={k:r[k] for k in ('minimax','equal_share','joint_share')},status='error')
        if not code:
            actual=require_publication_proof(obs)['resource_axes'];v=read(obs/'endpoint_vector.json')
            if 'axes' in c:assert actual==c['axes']
            decision=decide('resources_under_timing',root,v,axes,actual,cpd_limit_s=original['CPD_s'],resource_limits=limits,native_valid=True,transaction_complete=True,resource_objectives=('SB_pairs','CB_sources'))
            row.update(status='accepted' if decision['accepted'] else 'rejected',reason=decision['reason'],axes=actual,CPD_ns=v['cpd_s']*1e9,endpoint_delta=changes(root,v))
        rows.append(row);write(out/'rows.json',rows)
    write(out/'completion.json',dict(passed=all(r['code']==0 for r in rows),rows=rows,complete_s=time.monotonic()-start))
if __name__=='__main__':validate(*(Path(s).resolve() for s in sys.argv[1:]))
