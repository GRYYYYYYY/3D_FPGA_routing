"""Classify actual budget-sensitive proposals using VPR Minimax at the matched clock period."""
from pathlib import Path
import subprocess
import sys
from pool import read,write,sha,run_dir
here=Path(__file__).resolve().parent
def main(transfer,out):
    out.mkdir()
    write(out/'registration.json',dict(panel=sha(transfer/'registration.json'),method=sha(here/'matched_minimax.py'),rule='All actually observed proposals on both robot_rl roots, at every accepted-state epoch with a proposal. No tuning or historical best selection. Compare stock matched-period Minimax, equal shares and joint shares to original fresh STA.'))
    results={}
    for label in ['robot_rl_s21','robot_rl_s23']:
        case=transfer/label
        for step in sorted((case/'repair').glob('step_*/completion.json')):
            result=read(step);f=out/(label+'_'+step.parent.name)
            f.mkdir()
            source,anchor=map(Path,(result['root'],result['anchor']))
            assert read(source/'endpoint_vector.json')['cpd_s']==read(anchor/'endpoint_vector.json')['cpd_s']
            seen={}
            for arm in result['arms'].values():
                for a in arm['attempts']:seen[a['sha256']]=a
            if not seen:results[f.name]=dict(status='no_observed_proposal');continue
            cfg=read(case/'inputs.json');route=run_dir(source)/'routed.route'
            cfg['files']['route']=dict(path=str(route),sha256=sha(route))
            inputs=f/'inputs.json';write(inputs,cfg)
            items=[dict(candidate=str(run_dir(Path(a['observation']))/'routed.route'),sha256=digest,scope=a['scope']) for digest,a in seen.items()]
            choices=f/'choices.json';write(choices,items)
            with (f/'matched.log').open('x') as log:
                code=subprocess.run([sys.executable,'-B',here/'matched_minimax.py',source,inputs,choices,f/'matched'],stdout=log,stderr=subprocess.STDOUT,timeout=1800).returncode
            record=dict(code=code,status='error')
            if code==0:
                comp=read(f/'matched/completion.json')
                record.update(status='completed',period_ns=comp['root_period_ns'],rows=[dict(r,observed=seen[r['sha256']]['status'],reason=seen[r['sha256']]['reason']) for r in comp['rows']])
            results[f.name]=record;write(out/'rows.json',results)
    write(out/'completion.json',dict(passed=all(v['status']!='error' for v in results.values()),rows=results))
if __name__=='__main__':main(*(Path(s).resolve() for s in sys.argv[1:]))
