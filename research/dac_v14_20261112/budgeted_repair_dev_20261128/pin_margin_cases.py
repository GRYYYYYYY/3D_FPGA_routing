"""Explain actual exclusions using certified native connection delay changes."""
from pathlib import Path
import json
import math
import sys
from collections import defaultdict
from budget_selection import margins
from pool import read,write,run_dir
def load(state,wanted):
    records={}
    with (run_dir(state)/'native_sta_frontier.jsonl').open() as f:
        for line in f:
            row=json.loads(line)
            if row['type']=='pin' and (row['net'],row['pin']) in wanted:records[row['net'],row['pin']]=row
    assert records.keys()==wanted
    return records
def main(panel,out):
    out.mkdir()
    evidence=[]
    for tag,role in read(panel/'completion.json')['rows'].items():
        if role['status']!='completed':continue
        for step in sorted((panel/tag/'repair').glob('step_*/completion.json')):
            rec=read(step);ref=Path(rec['root']);root=read(ref/'endpoint_vector.json')
            picks=rec['arms']['owner_budget']['attempts']
            safe={r['sha256'] for r in rec['arms']['joint_budget']['attempts']}
            for pick in picks:
                if pick['sha256'] in safe:continue
                wanted={(int(n),pin) for n,ps in pick['scope'].items() for pin in ps}
                before,after=load(ref,wanted),load(Path(pick['observation']),wanted)
                rows=[]
                for (n,pin),b in before.items():
                    a=after[n,pin];delta=a['native_net_delay_s']-b['native_net_delay_s']
                    if not delta:continue
                    kind='setup' if delta>0 else 'hold'
                    bud=margins(b,kind,root['metrics']['least_slack_s'] if kind=='setup' else 0)
                    rows.append(dict(net=n,pin=pin,kind=kind,delta_s=delta,atoms=[dict(pin=x['id'] if 'id' in x else x.get('tnode_external'),tnode=x['tnode_external'],atom_net=x['net']) for x in b['atoms']],domains=[dict(pair=list(domain),budget_s=slack,fraction=abs(delta)/slack if slack else 'zero_margin') for domain,slack in bud.items()]))
                evidence.append(dict(case=tag,stage=step.parent.name,sha256=pick['sha256'],decision=pick['status'],reason=pick['reason'],root=str(ref),scope=pick['scope'],pins=rows))
                write(out/'rows.json',evidence)
    write(out/'completion.json',dict(passed=True,rows=evidence))
if __name__=='__main__':main(*(Path(a).resolve() for a in sys.argv[1:]))
