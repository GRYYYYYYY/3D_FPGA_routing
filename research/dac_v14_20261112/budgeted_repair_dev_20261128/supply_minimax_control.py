"""Compare existing VPR Minimax and individual headroom on all actually submitted seed-25 tuples."""
from pathlib import Path
import subprocess
import sys
import time
from pool import read,write,sha,run_dir
here=Path(__file__).resolve().parent
def main(panel,out):
    out.mkdir()
    cases=read(panel/'completion.json')['rows']
    write(out/'registration.json',dict(cohort=list(cases),input=sha(panel/'completion.json'),source=sha(__file__),
          scope='Every actual FULL/STA proposal from all three frozen density policies. One matched-period native Minimax export per original root. Reduced-supply candidates share RR IDs and delays, check the original and reduced input digests. Check pins alone as a cheap ablation. Compare signs with real reduced-graph STA.'))
    rows={}
    for tag,entry in cases.items():
        if entry['status']!='completed':
            rows[tag]=dict(status=entry['status'],root_status=entry.get('root_status'))
        else:
            t=time.monotonic()
            f=out/tag;f.mkdir()
            case=Path(entry['result'])
            scope=read(case/'registration.json')['scope']
            seen={}
            for arm in read(case/'completion.json')['rows'].values():
                for attempt in arm['attempts']:
                    r=attempt.get('outcome')
                    if r:seen[r['sha256']]=r
            root=Path(entry['root'])
            items=[dict(candidate=str(run_dir(Path(r['observation']))/'routed.route'),sha256=h,scope=scope) for h,r in seen.items()]
            write(f/'choices.json',items)
            with (f/'matched.log').open('x') as log:
                code=subprocess.run([sys.executable,'-B',here/'matched_minimax.py',root,panel/tag/'inputs.json',f/'choices.json',f/'matched'],
                                    timeout=1800,stdout=log,stderr=subprocess.STDOUT).returncode
            row=dict(code=code,status='error',complete_s=time.monotonic()-t)
            if not code:
                selected=read(f/'matched/selection/completion.json')['rows']
                data=[]
                for r in selected:
                    # With explicit setup period the measured slack variation is checked by matched_minimax.
                    alone=not r['no_finite_tag']
                    for c in r['connections']:
                        axis='setup' if c['delta_s']>0 else 'hold'
                        part=(c['interval_equal_share_s'][1]-c['original_delay_s'] if axis=='setup'
                              else c['original_delay_s']-c['interval_equal_share_s'][0])
                        room=part*sum(map(len,scope.values()))
                        alone &= abs(c['delta_s'])<=room
                    h=r['sha256']
                    data.append(dict(sha256=h,minimax=r['minimax'],domain_sum=r['joint_share'],per_connection=alone,
                                observed=seen[h]['status'],CPD_ns=seen[h]['CPD_ns']))
                row.update(status='completed',proposals=data)
            rows[tag]=row
        write(out/'rows.json',rows)
    write(out/'completion.json',dict(passed=all(r['status']!='error' for r in rows.values()),rows=rows))
if __name__=='__main__':main(*(Path(s).resolve() for s in sys.argv[1:]))
