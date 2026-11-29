"""Discover bounded shared-branch and owner moves directly on a supplied current route."""
from collections import Counter,defaultdict
from hashlib import sha256
import itertools
import json
import math
from pathlib import Path
import subprocess
import sys
import time
from pool import Problem, FullRouteGraphCache, from_trace, nodes, prefixes, prune_sinks, read, sha, stream_trace, write, run_dir, require_publication_proof
from coordinated_repair_tree import downstream_pins
from budget_selection import margins
from lazy_path_budget import CurrentPathBudget
from path_budget import path_charge
from current_owner_transaction_v1 import root_envelope
from expand import Search
from multiobjective_acceptance_v2 import decide

axes=('SB_pairs','CB_sources')
def current(root,config):
    p=Problem.__new__(Problem)
    p.cache=FullRouteGraphCache(config['files']['graph']['path'],config['full_graph_cache']['path'])
    p.g=p.cache.g
    p.meta={}
    p.root_file=run_dir(root)/'routed.route'
    vector=read(root/'endpoint_vector.json')
    traces={}
    occupied=Counter()
    holders=defaultdict(list)
    groups={}
    for rec in stream_trace(p.root_file):
        n=rec['net']
        trace=rec['trace']
        if not trace:continue
        traces[n]=trace
        used={u.inode for u in trace}
        occupied.update(used)
        for u in used:holders[u].append(n)
        vertical=defaultdict(set)
        for u,v in zip(trace,trace[1:]):
            if u.switch<0 or u.low[2]==v.low[2]:continue
            tag=('CB_sources',u.inode) if u.kind=='OPIN' else ('SB_pairs',*sorted((u.inode,v.inode)))
            vertical[tag].add(v.inode)
        floor=int(any(u.kind=='SINK' and u.low[2]!=trace[0].low[2] for u in trace))
        if len(vertical)<=floor:continue
        tree=from_trace(trace,p.g.switches)
        for resource,children in vertical.items():
            pins=tuple(sorted(set().union(*(downstream_pins(tree,v) for v in children))))
            if not 1<=len(pins)<=4:continue
            key=(n,pins,resource[0])
            item=dict(net=n,pins=pins,axis=resource[0],excess=len(vertical)-floor,resources=[])
            groups.setdefault(key,item)['resources'].append(resource)
    p.background=occupied
    p.original={}
    p.pool={}
    engine=Search(p)
    pin_info={}
    for line in (run_dir(root)/'native_sta_frontier.jsonl').open():
        row=json.loads(line)
        if row['type']!='pin' or row['driver'] or not row['route_tree_present'] or row['ignored']:continue
        pin_info[row['net'],row['pin']]=dict(delay=row['native_net_delay_s'],atom_nodes=[a['tnode_external'] for a in row['atoms']],setup=margins(row,'setup',vector['metrics']['least_slack_s']),hold=margins(row,'hold',0))
    assert vector['metrics']['hold_TNS_s']==0
    return p,engine,groups,traces,holders,pin_info

def move_key(t):
    return sha256(json.dumps(sorted((v,u,s) for v,(u,s,_) in t['edges'].items())).encode()).hexdigest()

def run(root,anchor,config,out,arm):
    start=time.monotonic()
    out.mkdir()
    p,engine,groups,traces,holders,tags=current(root,config)
    budget=CurrentPathBudget(root,config,out)
    current_axes=require_publication_proof(root)['resource_axes']
    original,limits=root_envelope(anchor)
    p.root_axes=current_axes
    ordered=sorted(groups.values(),key=lambda r:(-r['excess'],-len(r['resources']),len(r['pins']),r['net'],r['axis'],r['pins']))
    write(out/'registration.json',dict(current_route=sha(p.root_file),graph=engine.p.cache.g.receipt['graph_sha256'],limits=limits,current=current_axes,groups=len(ordered),groups_probed=ordered[:12],
        policy='Rank physical crossing excess, physical resources released together, then fewer dependent pins and stable identifiers. First twelve scopes. Up to four pins per source or owner branch. Inspect union of two boundary-order and two budget-ranked eligible gates from actual saturated boundary, forward/reverse reconnection order, no historical route candidates.'))
    def tree(n):
        if n not in p.original:p.original[n]=from_trace(traces[n],p.g.switches)
        return p.original[n]
    def headroom(owner,pins):
        vals=[]
        for pin in pins:
            info=tags.get((owner,pin),{})
            for axis in ('setup','hold'):vals.append(min(info.get(axis,{}).values(),default=0))
        return min(vals,default=0)
    candidates={}
    entries=[]
    def submit(combo,scope,role):
        used=Counter()
        base=engine.background.copy()
        totals=current_axes.copy()
        charges=defaultdict(float)
        untagged=False
        pin_debits=[]
        keys={}
        for n,t in combo.items():
            source=tree(n)
            kept=prune_sinks(source,scope[n])
            assert t['sinks']==source['sinks'] and all(t['edges'][v]==e for v,e in kept['edges'].items())
            p.g.require_edges([(u,v,s) for v,(u,s,_) in t['edges'].items()])
            if source['edges']==t['edges']:continue
            a,b=p.resources(t),p.resources(source)
            for k in totals:totals[k]+=a[k]-b[k]
            used.update(nodes(t))
            base[list(nodes(source))]-=1
            before,after=prefixes(source),prefixes(t)
            for pin,sink in source['sinks'].items():
                delta=after[sink]-before[sink]
                if not delta:continue
                assert pin in scope[n]
                info=tags.get((n,pin),{})
                if info:
                    assert abs(before[sink]-info['delay'])<1e-14
                axis='setup' if delta>0 else 'hold'
                allowed=info.get(axis,{})
                if not allowed:untagged=True
                pin_debits.append(dict(atoms=[dict(tnode=v) for v in info.get('atom_nodes',[])],kind=axis,domains=[dict(pair=dom,fraction=abs(delta)/room if room>0 else 'zero_margin') for dom,room in allowed.items()]))
                for domain,slack in allowed.items():
                    charges[axis,domain]+=abs(delta)/slack if slack>0 else float('inf')
            key=move_key(t)
            p.pool.setdefault(n,{})[key]=dict(tree=t)
            keys[n]=key
        if not keys or any(used[v]+base[v]>engine.capacity[v] for v in used):return
        if not all(totals[k]<=v for k,v in limits.items()) or any(totals[k]>current_axes[k] for k in axes) or not any(totals[k]<current_axes[k] for k in axes):return
        ident=tuple(sorted(keys.items()))
        peak=max(charges.values(),default=0)
        c=candidates.setdefault(ident,dict(pin_debits=pin_debits,axes=totals,scope={n:sorted(ps) for n,ps in scope.items()},roles=[],joint_budget_ok=not untagged and peak<=1,peak=peak if math.isfinite(peak) else 'zero_margin'))
        if role not in c['roles']:c['roles'].append(role)
    for item in ordered[:12]:
        n=item['net']; pins=item['pins']; t=tree(n)
        avail=engine.background.copy()
        avail[list(nodes(t))]-=1
        cap={k:p.resources(t)[k] for k in axes};cap[item['axis']]-=1
        solo,front=engine.reconnect(t,pins,n,{},avail,cap)
        record=dict(target=n,pins=pins,axis=item['axis'],solo_tree=bool(solo),frontier=front,owners=[])
        entries.append(record)
        if solo is not None:
            submit({n:solo},{n:pins},'single_net')
            continue
        seen=set()
        possible=[]
        for v in front:
            for owner in holders[v]:
                if owner==n:continue
                ot=tree(owner)
                ps=tuple(downstream_pins(ot,v))
                if not 1<=len(ps)<=4 or (owner,ps) in seen:continue
                seen.add((owner,ps))
                possible.append((v,owner,ps,headroom(owner,ps)))
        by_order=possible[:2]
        by_budget=sorted(possible,key=lambda a:(-a[3],len(a[2]),a[0],a[1]))[:2]
        for gate,owner,ps,margin in dict.fromkeys(by_order+by_budget):
            ot=tree(owner)
            scope={n:pins,owner:ps}
            base=avail.copy()
            base[list(nodes(ot))]-=1
            owner_cap={k:p.resources(ot)[k] for k in axes}
            os=prune_sinks(ot,ps);ts=prune_sinks(t,pins)
            roles=[]
            if (gate,owner,ps,margin) in by_order:roles.append('boundary_order')
            if (gate,owner,ps,margin) in by_budget:roles.append('budget_order')
            record['owners'].append(dict(gate=gate,owner=owner,pins=ps,headroom_s=margin,roles=roles))
            dst,_=engine.reconnect(t,pins,n,{owner:os},base,cap)
            if dst is not None:
                owner_dst,_=engine.reconnect(ot,ps,owner,{n:dst},base,owner_cap)
                if owner_dst is not None:
                    for role in roles:submit({n:dst,owner:owner_dst},scope,role)
            reserve=base.copy()
            reserve[gate]=engine.capacity[gate]
            owner_dst,_=engine.reconnect(ot,ps,owner,{n:ts},reserve,owner_cap)
            if owner_dst is not None:
                dst,_=engine.reconnect(t,pins,n,{owner:owner_dst},base,cap)
                if dst is not None:
                    for role in roles:submit({n:dst,owner:owner_dst},scope,role)
    write(out/'queries.json',engine.queries)
    write(out/'groups.json',entries)
    rank=lambda pair:(sum(pair[1]['axes'][k] for k in axes),pair[1]['axes']['SB_pairs'],pair[1]['axes']['wirelength'],pair[0])
    ranked=sorted(candidates.items(),key=rank)
    modes={'single':lambda c:'single_net' in c['roles'],'boundary':lambda c:'boundary_order' in c['roles'] or 'single_net' in c['roles'],'owner_budget':lambda c:'budget_order' in c['roles'] or 'single_net' in c['roles'],'joint_budget':lambda c:c['joint_budget_ok'] and ('budget_order' in c['roles'] or 'single_net' in c['roles']),'path_budget':lambda c:('budget_order' in c['roles'] or 'single_net' in c['roles'])}
    write(out/'structural.json',dict(rows=[{'keys':k,**v} for k,v in ranked],queries=len(engine.queries),timeouts=sum(q['result']==-2 for q in engine.queries),seconds=time.monotonic()-start))
    verified={}
    arms={}
    vector=read(root/'endpoint_vector.json')
    for name,eligible in [(arm,modes[arm])]:
        rows=[(k,c) for k,c in ranked if eligible(c)]
        arms[name]=dict(status='no_qualifying_pool_candidate',candidates=len(rows),attempts=[])
        screens=[]
        for key,c in rows:
            check=budget.decide(c['pin_debits'])
            screens.append(dict(keys=key,decision=check))
            write(out/'path_budget_screens.json',screens)
            if not check['admit']:continue
            if key not in verified:
                path=out/('choice_'+str(len(verified))+'.route')
                order,ids=zip(*key)
                p.emit(dict(order=order),dict(ids=ids),path)
                data=dict(config,files=dict(config['files'],route=dict(path=str(path),sha256=sha(path))))
                inp=path.with_suffix('.json');write(inp,data)
                obs=out/('observation_'+str(len(verified)))
                t=time.monotonic()
                with obs.with_suffix('.log').open('x') as log:
                    code=subprocess.run([sys.executable,'-B',Path(__file__).resolve().parents[1]/'structural_p1_sta_01/observer/observe.py','--inputs',inp,'--output',obs],stdout=log,stderr=subprocess.STDOUT,timeout=1800).returncode
                if code:raise RuntimeError(f'Native verification failed for {path} with {code}')
                actual=require_publication_proof(obs)['resource_axes']
                assert actual==c['axes']
                aft=read(obs/'endpoint_vector.json')
                dec=decide('resources_under_timing',vector,aft,current_axes,actual,cpd_limit_s=original['CPD_s'],resource_limits=limits,native_valid=True,transaction_complete=True,resource_objectives=axes)
                verified[key]=dict(status='accepted' if dec['accepted'] else 'timing_rejected',reason=dec['reason'],axes=actual,scope=c['scope'],roles=c['roles'],CPD_ns=aft['cpd_s']*1e9,sha256=sha(path),observation=str(obs),seconds=time.monotonic()-t)
            result=verified[key]
            arms[name]['attempts'].append(result)
            arms[name]['status']=result['status']
            if result['status']=='accepted':break
        write(out/'arms.json',arms)
    write(out/'completion.json',dict(passed=True,arms=arms,root=str(root),anchor=str(anchor),complete_s=time.monotonic()-start))
    return arms

def study(root,template,out,arm):
    out.mkdir()
    config=read(template)
    assert config['files']['route']['sha256']==sha(run_dir(root)/'routed.route')
    write(out/'registration.json',dict(program_sha256=sha(__file__),input_sha256=sha(template),original=str(root),requested_arm=arm,unit='Up to two consecutive commits for budget-refresh verification. Execute the named selector independently and follow its own accepted state.'))
    state=root
    rows=[]
    for i in range(2):
        result=run(state,root,config,out/f'step_{i}',arm)
        rows.append(result)
        winner=result[arm]
        if winner['status']!='accepted':break
        state=Path(winner['attempts'][-1]['observation'])
    write(out/'completion.json',dict(passed=True,steps=len(rows),commits=sum(r[arm]['status']=='accepted' for r in rows),arm=arm,final=str(state)))
if __name__=='__main__':study(*(Path(x).resolve() for x in sys.argv[1:4]),sys.argv[4])
