"""Native validation of every proposal at its preregistered envelope."""
import argparse
import os
from pathlib import Path
import subprocess
import sys
import time
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
from retained_prefix_workflow import D,read,write,sha
from multiobjective_acceptance_v2 import decide
from state_resource_assurance import require_publication_proof
from run_native_scope_policy_v4 import run_dir

def main(construction, template, proposals, out):
    out.mkdir()
    source=Path(read(construction/'completion.json')['state'])
    role=read(construction/'native/registration.json')['roles']['joint_native'] if (construction/'native').exists() else read(proposals/'role.json')
    assert Path(role['state'])==source
    root=read(source/'endpoint_vector.json')
    axes=require_publication_proof(source)['resource_axes']
    candidates=read(proposals/'completion.json')['candidates']
    write(out/'registration.json',dict(input_manifest=sha(template),proposals_sha256=sha(proposals/'completion.json'),
          anchor=role['original_budget'],limits=role['fixed_resource_limits'],n=len(candidates),
          order='Generated order, every structurally passing candidate. One serial native observer on a separate CPU. Timing on shared host is descriptive.'))
    rows=[]
    for i,c in enumerate(candidates):
        start=time.monotonic()
        assert sha(c['candidate'])==c['sha256']
        config=read(template)
        for k,name in [('packed','packed.net'),('placement','placed.place')]:
            assert sha(run_dir(source)/name)==config['files'][k]['sha256']
        config['files']['route']={'path':c['candidate'],'sha256':c['sha256']}
        config_path=out/f'input_{i}.json'
        write(config_path,config)
        obs=out/f'observation_{i}'
        with (out/f'observation_{i}.log').open('x') as log:
            code=subprocess.run([sys.executable,'-B',D/'structural_p1_sta_01/observer/observe.py','--inputs',config_path,'--output',obs],
                                stdout=log,stderr=subprocess.STDOUT).returncode
        row=dict(idx=i,status='error',code=code,scope=c['scope'],sha256=c['sha256'])
        if code==0:
            actual=require_publication_proof(obs)['resource_axes']
            assert actual==c['axes']
            assert sha(run_dir(obs)/'routed.route')==c['sha256']
            after=read(obs/'endpoint_vector.json')
            decision=decide('resources_under_timing',root,after,axes,actual,cpd_limit_s=role['original_budget']['CPD_s'],
                  resource_limits=role['fixed_resource_limits'],native_valid=True,transaction_complete=True,resource_objectives=('SB_pairs','CB_sources'))
            write(out/f'decision_{i}.json',decision)
            row.update(status='accepted' if decision['accepted'] else 'rejected',resources=actual,CPD_ns=after['cpd_s']*1e9,
                       reason=decision['reason'],endpoint={k:v for k,v in decision['endpoint_comparison'].items() if k!='changes'})
        row['seconds']=time.monotonic()-start
        rows.append(row)
        write(out/'rows.json',rows)
    write(out/'completion.json',dict(passed=all(r['status']!='error' for r in rows),rows=rows))

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    for key in ('construction','template','proposals','output'):parser.add_argument('--'+key,type=Path,required=True)
    a=parser.parse_args()
    main(*(v.resolve() for v in (a.construction,a.template,a.proposals,a.output)))
