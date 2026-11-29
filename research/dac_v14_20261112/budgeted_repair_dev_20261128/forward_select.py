"""One-pass tree selection with bounds on the resources of unassigned nets."""
from collections import Counter
from pathlib import Path
import time
import sys
from pool import FullRouteGraphCache, Problem, from_trace, nodes, read, write, sha, stream_trace, run_dir, require_publication_proof

def select(order, pool, remaining_capacity, fixed, caps):
    """Use independent minima for each remaining net. Never revisit a committed choice."""
    def score(row):
        a=row['axes']
        return a['total_crossings'],a['SB_pairs'],a['wirelength'],row['id']

    options={n:sorted(pool[n].values(),key=score) for n in order}
    visits=Counter()
    chosen=[]
    consumed=Counter()
    axes=dict(fixed)
    def fits(r,usage):
        visits['capacity_checks']+=1
        return all(usage[v]<remaining_capacity[v] for v in r['rr'])

    for i,n in enumerate(order):
        for row in options[n]:
            if not fits(row,consumed):
                continue
            usage=consumed.copy()
            usage.update(row['rr'])
            totals={k:axes[k]+row['axes'][k] for k in caps}
            bound=totals.copy()
            for m in order[i+1:]:
                compatible=[r for r in options[m] if fits(r,usage)]
                if not compatible:
                    visits['dead_net']+=1
                    break
                for k in caps:
                    bound[k]+=min(r['axes'][k] for r in compatible)
            else:
                if any(bound[k]>caps[k] for k in caps):
                    visits['budget_bound']+=1
                    continue
                chosen.append(row['id'])
                consumed,axes=usage,totals
                break
        else:
            return dict(status='stuck',prefix=chosen,blocked_net=n,work=dict(visits))
    return dict(status='structural',ids=chosen,axes={k:v for k,v in axes.items() if k!='total_crossings'},work=dict(visits))

def experiment(source,folder,template,order,caps,strict,out):
    start=time.monotonic()
    poolfile=folder/'pool.json'
    raw=read(poolfile)
    cfg=read(template)
    p=Problem.__new__(Problem)
    p.cache=FullRouteGraphCache(cfg['files']['graph']['path'],cfg['full_graph_cache']['path'])
    p.g=p.cache.g
    p.meta={}
    p.root_file=run_dir(source)/'routed.route'
    axes=require_publication_proof(source)['resource_axes']
    p.pool={int(n):rows for n,rows in raw.get('options',raw).items()}
    assert set(order)==set(p.pool) and len(order)==len(p.pool)
    original={}
    occupancy=Counter()
    for r in stream_trace(p.root_file):
        if not r['trace']:continue
        if r['net'] in p.pool:original[r['net']]=from_trace(r['trace'],p.g.switches)
        else:occupancy.update({t.inode for t in r['trace']})
    assert set(original)==set(p.pool)
    limits=dict(caps)
    limits['total_crossings']=limits['CB_sources']+limits['SB_pairs']
    if strict:
        for k in ('CB_sources','SB_pairs'):limits[k]=min(limits[k],axes[k])
        limits['total_crossings']=axes['CB_sources']+axes['SB_pairs']-1
    fixed=axes.copy()
    available={}
    for n,rows in p.pool.items():
        a=p.resources(original[n])
        for k in fixed:fixed[k]-=a[k]
        for r in rows.values():
            tree=r['tree']
            tree['edges']={int(v):e for v,e in tree['edges'].items()}
            tree['sinks']={int(pin):v for pin,v in tree['sinks'].items()}
            assert p.resources(tree)==r['axes']
            r['axes']['total_crossings']=r['axes']['SB_pairs']+r['axes']['CB_sources']
            r['rr']=nodes(tree)
            for v in r['rr']:available[v]=int(p.g.nodes[v,0])-occupancy[v]
    fixed['total_crossings']=fixed['SB_pairs']+fixed['CB_sources']
    t=time.monotonic()
    pick=select(order,p.pool,available,fixed,limits)
    pick['selection_s']=time.monotonic()-t
    if pick['status']=='structural':
        path=out/(folder.name+'.route')
        p.emit({'order':order},pick,path)
        pick['sha256']=sha(path)
    pick.update(pool_sha256=sha(poolfile),full_replay_s=time.monotonic()-start)
    return pick

if __name__=='__main__':
    here=Path(__file__).resolve().parent
    out=Path(sys.argv[1]).resolve()
    out.mkdir()
    known={}
    cases=[]
    tpu=here.parent/'structural_p1_sta_01/tpu_like.small.os'
    for name,mini in [('pool_clstm7_01','minimax_clstm_01'),('pool_clstm1_01','minimax_clstm_01'),('pool_tpu_01','minimax_tpu_02')]:
        f=here/name
        s=read(f/'completion.json')
        source=Path(read(Path(read(f/'registration.json')['construction'])/'completion.json')['state'])
        cases.append((source,f,here/mini/'inputs.json',s['order'],s['limits'],True))
    f=here/'tpu_full_01'
    for row in read(f/'rows.json'):
        if row['status']=='accepted':known[row['sha256']]=str(f/('observation_'+str(row['idx'])))
    clobs=here.parent/'structural_p1_sta_01/owner_rank_sweep_01/clstm_rank7_load'
    if not (clobs/'completion.json').exists():
        clobs=next((here.parent/'structural_p1_sta_01').rglob('clstm_rank7_load/completion.json')).parent
    known[sha(run_dir(clobs)/'routed.route')]=str(clobs)
    for name in ['pressure_recovery_01','pressure_shared_recovery_01']:
        f=here/name
        s=read(f/'selection.json')
        cfg=f/'input_0.json'
        other=read(f/'completion.json')['rows']
        for row in other:
            for obs in row['attempts']:
                if obs['status']=='accepted':
                    target=Path(obs['observation'])
                    known[sha(run_dir(target)/'routed.route')]=str(target)
        cases.append((tpu,f,cfg,s['solution']['order'],read(f/'registration.json')['limits'],False))
    scopes=here/'tpu_scope_controls_01'
    for label,role in read(scopes/'registration.json')['roles'].items():
        order=list(dict.fromkeys(q['net'] for q in role['queries']))
        f=here/'joint_tpu_01'/label
        cases.append((tpu,f,here/'minimax_tpu_02/inputs.json',order,role['fixed_resource_limits'],True))
    write(out/'registration.json',dict(source_sha256=sha(__file__),method='Original fixed net order, one-pass first compatible tree under optimistic per-axis and total lower bounds over independently compatible unassigned nets, no backtracking.',cases=[dict(pool=str(f),sha256=sha(f/'pool.json'),root=str(s),inputs=str(cfg),order=o,caps=l,strict_decrease=b) for s,f,cfg,o,l,b in cases]))
    results={}
    for case in cases:
        row=experiment(*case,out)
        if row['status']=='structural' and row['sha256'] in known:
            obs=Path(known[row['sha256']])
            assert require_publication_proof(obs)['resource_axes']==row['axes']
            row.update(status='accepted',observation=str(obs))
        results[case[1].name]=row
        write(out/'rows.json',results)
    write(out/'completion.json',dict(passed=True,rows=results))
