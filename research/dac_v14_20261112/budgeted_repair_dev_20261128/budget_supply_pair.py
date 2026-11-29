"""Independent post-damage commands for timing failures observed in the frozen panel."""
from pathlib import Path
import subprocess
import sys
import time
from pool import read,write,sha
here=Path(__file__).resolve().parent

def main(panel,out):
    out.mkdir()
    # Apply to all legal reduced-supply cases. Alternate order without peeking at outcomes.
    labels=read(panel/'registration.json')['families']
    seeds=read(panel/'registration.json')['seeds']
    tags=[f'{name}_s{seed}' for name in labels for seed in seeds]
    program=here/'budgeted_density_repair.py'
    write(out/'registration.json',dict(cohort=tags,source={str(p):sha(p) for p in (program,here/'supply_timing_budget.py',
        here/'tree_milp.py',here/'lazy_path_budget.py',here/'path_budget.py',here/'current_timing_topology.py')},
        scope='Follow-up development after observing repeated CPD rejection on CLSTM seed 25. Regenerate the whole pool independently and compare ordinary finite ILP with path-budget-first ILP. Negative charges cannot finance positive charges; constrain only the budget-first phase with deletion-reduced conflicting choices. Restore all physical choices in an explicit fallback, excluding only actual FULL/STA failures. Freshly check submissions on actual reduced graph.'))
    rows={}
    for i,tag in enumerate(tags):
        while True:
            entry=read(panel/'rows.json')[tag]
            if entry['status'] not in ('running','queued'):break
            time.sleep(10)
        if entry['status']!='completed':
            rows[tag]=dict(status=entry['status'],root_status=entry.get('root_status'))
        else:
            f=out/tag;f.mkdir()
            original=Path(entry['result'])
            roles={}
            for arm in (['budget','exact'] if i%2==0 else ['exact','budget']):
                t=time.monotonic()
                with (f/(arm+'.log')).open('x') as log:
                    cmd=[sys.executable,'-B',str(program),arm,panel/tag/'supply',entry['root'],panel/tag/'inputs.json',f/arm]
                    code=subprocess.run(cmd,timeout=1800,stdout=log,stderr=subprocess.STDOUT).returncode
                r=dict(code=code,complete_command_s=time.monotonic()-t,status='error')
                if not code:
                    result=read(f/arm/'completion.json')
                    assert result['pool']==sha(original/'pool.json')
                    last=result['decisions'][-1]
                    screens=read(f/arm/'budget_choices.json') if (f/arm/'budget_choices.json').exists() else []
                    r.update(status=result['status'],fresh_checks=sum('observation' in v for v in result['decisions']),
                             axes=last.get('axes'),CPD_ns=last.get('CPD_ns'),route=last.get('sha256'),endpoint=last.get('endpoint'),
                             fallback=last['choice'].get('phase')=='unfiltered_fallback',generation_s=result['generation_s'],
                             timing_cuts=[c['choices'] for c in screens if c['phase']=='budget_conflict'])
                roles[arm]=r
                rows[tag]=dict(status='running',roles=roles)
                write(out/'rows.json',rows)
            rows[tag]['status']='completed' if all(x['code']==0 for x in roles.values()) else 'error'
        write(out/'rows.json',rows)
    write(out/'completion.json',dict(rows=rows,passed=all(r['status']!='error' for r in rows.values())))
if __name__=='__main__':main(*(Path(x).resolve() for x in sys.argv[1:]))
