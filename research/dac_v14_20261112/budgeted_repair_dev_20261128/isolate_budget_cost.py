"""Measure the actual full post-root cost of controller choices on both robot seeds."""
from pathlib import Path
import subprocess
import sys
import time
from pool import read,write,sha,run_dir,require_publication_proof
from report import changes
here=Path(__file__).resolve().parent
def main(panel,out):
    out.mkdir()
    roles=('owner_budget','joint_budget')
    jobs=read(panel/'rows.json')
    seeds=[21,23]
    write(out/'registration.json',dict(seeds=seeds,code=sha(here/'isolated_budget_arm.py'),parent=sha(here/'current_branch_repair.py'),common_rule='Same complete candidate generation, actual boundary owners and 2-step opportunity. Filter-only ablation. Each process evaluates its own candidates from its current state, including failed proposals and all fresh observations; no cross-role observation borrowing.',order=[list(roles),list(reversed(roles))],development='Paired cost follow-up on the two robot_rl transfer roots where the frozen run had invalid STA attempts. One fixed order per seed. Shared host development timings.'))
    rows={}
    for i,seed in enumerate(seeds):
        tag='robot_rl_s'+str(seed)
        assert jobs[tag]['status']=='completed'
        source=Path(jobs[tag]['root_observation'])
        original=read(source/'endpoint_vector.json')
        rows[tag]={}
        for arm in (roles if not i else roles[::-1]):
            f=out/(tag+'_'+arm)
            with (out/(f.name+'.log')).open('x') as log:
                start=time.monotonic()
                ret=subprocess.run([sys.executable,'-B',here/'isolated_budget_arm.py',source,panel/tag/'inputs.json',f,arm],stdout=log,stderr=subprocess.STDOUT,timeout=3600)
                elapsed=time.monotonic()-start
            row=dict(code=ret.returncode,complete_command_s=elapsed,status='error')
            if not ret.returncode:
                terminal=read(f/'completion.json');final=Path(terminal['final'])
                steps=[read(x) for x in sorted(f.glob('step_*/completion.json'))]
                observed=[a for step in steps for a in step['arms'][arm]['attempts']]
                row.update(status='completed',commits=terminal['commits'],final=str(final),axes=require_publication_proof(final)['resource_axes'],attempts=len(observed),rejections=[a['reason'] for a in observed if a['status']!='accepted'],route_sha256=sha(run_dir(final)/'routed.route'),endpoint_delta=changes(original,read(final/'endpoint_vector.json')))
            rows[tag][arm]=row;write(out/'rows.json',rows)
    write(out/'completion.json',dict(passed=all(r['status']=='completed' for rs in rows.values() for r in rs.values()),rows=rows))
if __name__=='__main__':main(*(Path(s).resolve() for s in sys.argv[1:]))
