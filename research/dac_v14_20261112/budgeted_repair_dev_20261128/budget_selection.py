"""Compare root-derived connection budgets on frozen joint candidates."""
from collections import defaultdict
import csv
import json
import math
from pathlib import Path
import sys
import time
from pool import read, write, sha, stream_trace, run_dir, FullRouteGraphCache
from coordinated_repair_tree import from_trace,prefixes

def pin_delays(path,scope,g):
    out={}
    for row in stream_trace(path):
        net=row['net']
        if net in scope:
            t=from_trace(row['trace'],g.switches)
            d=prefixes(t)
            for pin,sink in t['sinks'].items():out[net,pin]=d[sink]
    return out

def margins(record,kind,floor):
    # Untagged atoms are a separate status even when other atoms have tags.
    margins={}
    for atom in record['atoms']:
        tags=atom[kind+'_tags']
        if not tags:return {}
        for tag in tags:
            s=tag['slack_s']
            if not isinstance(s,(int,float)) or not math.isfinite(s):return {}
            domain=(tag['launch'],tag['capture'])
            margin=max(0,s-floor)
            margins[domain]=min(margins.get(domain,margin),margin)
    return margins

def assess(deltas,scope,pins,intervals):
    loads={k:defaultdict(float) for k in ('setup','hold')}
    equal=True
    fixed=True
    untagged=[]
    root_outside=[]
    rows=[]
    for key,delta in deltas.items():
        n,p=key
        if delta==0:continue
        assert p in scope.get(n,[])
        native=pins[key]['native_net_delay_s']
        minimum,maximum=intervals[key]
        direction='setup' if delta>0 else 'hold'
        tags=pins[key][direction]
        uniform=True
        if not tags:
            untagged.append([n,p,direction])
            uniform=False
        for group,remaining in tags.items():
            charge=abs(delta)/remaining if remaining else float('inf')
            loads[direction][group]+=charge
            uniform &= charge*sum(map(len,scope.values()))<=1
        equal &= uniform
        if not minimum<=native<=maximum:root_outside.append([n,p])
        fixed &= minimum<=native+delta<=maximum and bool(tags)
        rows.append(dict(net=n,pin=p,delta_s=delta,original_delay_s=native,minimax_s=[minimum,maximum],
                         interval_equal_share_s=[native-min(pins[key]['hold'].values(),default=0)/sum(map(len,scope.values())),
                                                 native+min(pins[key]['setup'].values(),default=0)/sum(map(len,scope.values()))],
                         uniform_ok=uniform))
    peak={k:max(groups.values(),default=0) for k,groups in loads.items()}
    return dict(equal_share=equal,minimax=fixed,joint_share=not untagged and all(v<=1 for v in peak.values()),
                max_fraction={k:v if math.isfinite(v) else 'over_zero_margin' for k,v in peak.items()},
                no_finite_tag=untagged,changed_root_outside_minimax=root_outside,connections=rows)

def run(spec,root,config,minimum,out):
    started=time.monotonic()
    assert not out.exists()
    out.mkdir()
    plan=read(spec)
    write(out/'registration.json',dict(source=sha(__file__),candidates=sha(spec),rules=[
          'Existing structural choices; registered absolute CPD/hold/physical policy.',
          'Native load-stage VPR Minimax min/max against its original constraints.',
          'Root-relative equal share per selected connection: finite eligible setup slack above original worst, finite hold slack above zero.',
          'Joint debit: for each launch/capture domain, sum adverse delay changes divided by their respective margins, separately for setup and hold, at most one. No credit for beneficial changes. Conservative even for disjoint paths. Missing tags freeze adverse changes.']))
    v=read(root/'endpoint_vector.json')
    assert v['metrics']['hold_TNS_s']==0
    cache_spec=read(config)
    cache=FullRouteGraphCache(cache_spec['files']['graph']['path'],cache_spec['full_graph_cache']['path'])
    original=run_dir(root)/'routed.route'
    assert sha(original)==cache_spec['files']['route']['sha256']
    assert read(minimum/'completion.json')['passed']
    native_vec=read(minimum/'root/endpoint_vector.json')
    assert all(v[k]==native_vec[k] for k in ['constraints_sha256','cpd_s','setup','hold','endpoint_ids'])
    wanted={(int(n),p) for c in plan for n,ps in c['scope'].items() for p in ps}
    root_d=pin_delays(original,{n for n,_ in wanted},cache.g)
    pins={}
    for line in (run_dir(root)/'native_sta_frontier.jsonl').open():
        r=json.loads(line)
        if r['type']=='pin' and (r['net'],r['pin']) in wanted:
            assert r['route_tree_present'] and not r['driver']
            pins[r['net'],r['pin']]=dict(native_net_delay_s=r['native_net_delay_s'],
                setup=margins(r,'setup',v['metrics']['least_slack_s']),hold=margins(r,'hold',0))
    assert pins.keys()==wanted
    intervals={}
    for r in csv.DictReader((minimum/'budgets.csv').open()):
        key=int(r['net']),int(r['pin'])
        if key in wanted:
            base=pins[key]['native_net_delay_s']
            assert abs(float(r['delay_s'])-base)<1e-14 and abs(root_d[key]-base)<1e-14
            intervals[key]=float(r['min_s']),float(r['max_s'])
    assert intervals.keys()==wanted
    results=[]
    for candidate in plan:
        path=Path(candidate['candidate'])
        assert sha(path)==candidate['sha256']
        scope={int(n):ps for n,ps in candidate['scope'].items()}
        ds=pin_delays(path,scope,cache.g)
        result=assess({key:value-root_d[key] for key,value in ds.items()},scope,pins,intervals)
        result.update(candidate=str(path),sha256=candidate['sha256'])
        results.append(result)
    write(out/'completion.json',dict(passed=True,rows=results,seconds=time.monotonic()-started,
          constraints=v['constraints_sha256'],setup_floor_s=v['metrics']['least_slack_s'],hold_floor_s=0))
if __name__=='__main__':run(*(Path(s).resolve() for s in sys.argv[1:]))
