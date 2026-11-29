"""Choose among compatible expanded trees with and without delay budgets."""
from collections import defaultdict
from pathlib import Path
import csv
import json
import sys
import time
from pool import Problem, read, write, sha, prefixes, run_dir
from budget_selection import assess, margins

def main(construction,controls,expansion,minimax,observations,out):
    started=time.monotonic()
    out.mkdir()
    cases=read(controls/'plan.json')['scopes']
    reg=read(controls/'registration.json')
    assert read(controls/'completion.json')['passed'] and read(observations/'completion.json')['passed']
    write(out/'registration.json',dict(source_sha256=sha(__file__),scopes=cases,controls_sha256=sha(controls/'completion.json'),
          rules='All resource-eligible choices in the same expanded pools. Control ranks by total/SB/wire then stable IDs. Owner filter applies equal-share intervals to all owners. Joint filter sums setup and hold adverse debits by domain across all selected connections and breaks resource ties by lowest peak debit. Native Minimax uses the original default constraints.'))
    native=construction/'native'
    base=read(native/'registration.json')['roles']['joint_native']
    state=Path(base['state'])
    v=read(state/'endpoint_vector.json')
    mv=read(minimax/'root/endpoint_vector.json')
    assert read(minimax/'completion.json')['passed'] and all(v[k]==mv[k] for k in ('setup','hold','constraints_sha256','endpoint_ids','cpd_s'))
    all_pins={(int(n),p) for scope in cases for n,ps in scope.items() for p in ps}
    pins={}
    for line in (run_dir(state)/'native_sta_frontier.jsonl').open():
        r=json.loads(line)
        if r['type']=='pin' and (r['net'],r['pin']) in all_pins:
            pins[r['net'],r['pin']]=dict(native_net_delay_s=r['native_net_delay_s'],setup=margins(r,'setup',v['metrics']['least_slack_s']),hold=margins(r,'hold',0))
    intervals={}
    for r in csv.DictReader((minimax/'budgets.csv').open()):
        key=int(r['net']),int(r['pin'])
        if key in all_pins:
            assert abs(float(r['delay_s'])-pins[key]['native_net_delay_s'])<1e-14
            intervals[key]=float(r['min_s']),float(r['max_s'])
    observed={r['sha256']:r for r in read(observations/'rows.json')}
    candidates=read(expansion/'completion.json')['candidates']
    output=[]
    pending={}
    for i,scope in enumerate(cases):
        prep=time.monotonic()
        folder=out/f'scope_{i}'
        folder.mkdir()
        local={int(n):set(ps) for n,ps in scope.items()}
        extra={n:ps for n,ps in local.items() if str(n) not in base['removed_pins']}
        p=Problem(construction,native,extra)
        assert p.pins==local
        control=read(controls/'progress.json')[f'scope_{i}']
        p.role=reg['roles'][f'scope_{i}']
        p.observe('same_scope_native',run_dir(Path(control['evaluation']))/'routed.route')
        for j,c in enumerate(candidates):
            if c['scope']==scope:
                path=Path(c['candidate'])
                assert sha(path)==c['sha256']
                p.observe('expansion '+str(j),path)
        p.mix()
        write(folder/'pool.json',p.pool)
        elapsed=time.monotonic()-prep
        sol=p.solve()
        target=p.spec['selected_target']
        delta={}
        for n,rows in p.pool.items():
            before=prefixes(p.original[n])
            for key,row in rows.items():
                tree=row['tree']
                actual=prefixes(tree)
                delta[n,key]={(n,pin):actual[s]-before[s] for pin,s in tree['sinks'].items() if actual[s]!=before[s]}
        checks=[]
        start=time.monotonic()
        for row in sol['rows']:
            if not row['resource_gate']:continue
            change={}
            for n,key in zip(sol['order'],row['ids'],strict=True):change.update(delta[n,key])
            decision=assess(change,local,pins,intervals)
            owner=all(x['uniform_ok'] for x in decision['connections'] if x['net']!=target)
            checks.append(dict(row=row,unfiltered=True,owner_filter=owner,equal_share=decision['equal_share'],joint_share=decision['joint_share'],
                               minimax=decision['minimax'],peak=max((float('inf') if isinstance(f,str) else f) for f in decision['max_fraction'].values())))
        rules={}
        for name in ('unfiltered','owner_filter','equal_share','joint_share','minimax'):
            choices=[r for r in checks if r[name]]
            def rank(r):
                a=r['row']['axes']
                return a['SB_pairs']+a['CB_sources'],a['SB_pairs'],a['wirelength'],r['peak'] if name=='joint_share' else 0,r['row']['ids']
            best=min(choices,key=rank) if choices else None
            result=dict(eligible=len(choices),selected=None)
            if best:
                path=folder/(name+'.route')
                p.emit(sol,best['row'],path)
                digest=sha(path)
                prior=observed.get(digest)
                result.update(selected=digest,axes=best['row']['axes'],observed_status=prior['status'] if prior else 'pending_full_STA')
                if not prior:
                    pending[digest]=dict(sha256=digest,candidate=str(path),axes=best['row']['axes'],scope=scope)
            rules[name]=result
        record=dict(scope=scope,per_net_choices={n:len(rows) for n,rows in p.pool.items()},num_combinations=len(sol['rows']),
                    capacity_ok=sol['num_capacity_legal'],greedy=sol['greedy'],rules=rules,generation_s=elapsed,solve_s=sol['exact_s'],
                    budget_selection_and_output_s=time.monotonic()-start,pool_sha256=sha(folder/'pool.json'))
        output.append(record)
        write(folder/'completion.json',record)
    write(out/'completion.json',dict(passed=True,rows=output,candidates=list(pending.values()),complete_s=time.monotonic()-started))
if __name__=='__main__':main(*(Path(s).resolve() for s in sys.argv[1:]))
