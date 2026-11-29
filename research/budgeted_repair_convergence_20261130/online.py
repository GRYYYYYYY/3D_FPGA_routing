"""One independent online method. Run under deadline.py."""
from common import *
import time
from routing import *
from native_supply_control import prior_queries

def event(folder,kind,**fields):
    with (folder/'events.jsonl').open('a') as f:
        f.write(json.dumps(dict(kind=kind,at=time.monotonic(),**fields))+'\n')

def native(ctx,weight,folder,invoke,owner):
    folder.mkdir()
    source=Path(ctx['source']); rd=run_dir(source)
    assert sha(rd/'routed.route')==ctx['root']
    for k,name in [('packed','packed.net'),('placement','placed.place')]:
        assert sha(rd/name)==ctx['original']['files'][k]['sha256']
    scope={int(n):ps for n,ps in ctx['scope'].items()}
    req=folder/'request.txt';request,_,queries=prior_queries(source,scope);req.write_text(request)
    mask=PANEL/'direct_native/supply_sources.txt';proof=read(PANEL/'direct_native/mask_proof.json')
    assert sha(mask)==proof['sources_sha256']
    assert proof['original']['graph_sha256']==ctx['original']['files']['graph']['sha256']
    assert proof['reduced']['graph_sha256']==ctx['reduced']['files']['graph']['sha256']
    pkg=WORK/'cb_native' if weight else DEV/'supply_native_mask'
    runner=pkg/'src/run_serial_seed_resource_state_analysis_stream_v1.py'
    role=dict(source=str(rd),removed_pins=scope,fixed_target_paths=False,queries=queries,
        source_sha256={str(p):sha(p) for p in (req,mask,runner,rd/'routed.route')})
    write(folder/'registration.json',dict(roles=dict(native=role),limits=ctx['limits'],CPD_s=ctx['CPD_s'],cb_weight=weight))
    event(owner,'native',weight=weight,queries_planned=len(queries))
    invoke([sys.executable,'-B',runner,'--source',rd,'--batch',folder/'native','--native-cases',req,
        '--objective','weighted_soft','--seed-order','delay_rr_id','--vertical-cost-weight',str(weight),
        '--supply-mask',mask,'--trace-off'],folder/'native.log')
    assert read(folder/'native/completion.json')['passed']
    cache=Path(proof['original']['cache_completion']).parent
    try:
        invoke([sys.executable,'-B',DEV/'src/audit_native_feedback_objective_cached.py','--batch',folder,'--role','native',
            '--cache',cache,'--output',folder/'audit'],folder/'audit.log')
    except subprocess.CalledProcessError:
        diagnostic=(folder/'audit.log').read_text().splitlines()
        if diagnostic and diagnostic[-1]=='AssertionError: RR capacity exceeded':
            return dict(status='physical_capacity_rejected',physical=False)
        raise
    audit=read(folder/'audit/analysis.json');assert audit['passed']
    event(owner,'native_result',queries=len(audit['queries']),attempts=len(audit['attempts']))
    if not audit['candidate_route']:return dict(status=audit['status'],physical=False)
    route=Path(audit['candidate_route']);assert sha(route)==audit['candidate_sha256']
    from collections import defaultdict
    edges=defaultdict(list)
    with (folder/'native/runs/state/joint_native.log').open() as f:
        for line in f:
            v=line.split()
            if v[0]=='NODE' and int(v[3])>=0:edges[int(v[1])].append(tuple(map(int,v[2:5])))
    ids=[hashlib.sha256(json.dumps(sorted(edges[n])).encode()).hexdigest() for n in ctx['order']]
    try:
        result=evaluate(ctx,route,ids,folder/'observation',invoke)
    except subprocess.CalledProcessError:
        terminal=folder/'observation/completion.json'
        if terminal.is_file():
            checks=read(terminal)['checks']
            if (checks.get('completed') and checks.get('inputs_unchanged') and checks.get('route_loaded')
                    and (checks.get('native_FULL') is False or checks.get('physical_audit') is False)):
                return dict(status='native_physical_rejected',physical=False)
        raise
    return dict(result,ids=ids)

def remember(folder,result,start):
    event(folder,'outcome',status=result['status'],evaluation=result.get('evaluation_id'))
    if result['status']=='accepted':
        target=folder/'incumbent.json'
        if not target.exists():
            assert result['physical'] and result['timing'] and not result['rejected']
            write(target,dict(result,first_feasible_elapsed_wall_s=time.monotonic()-start))
    else:write(folder/'last_failure.json',result)

def worker(ctx,folder,method,weight,start,deadline):
    def invoke(cmd,log):
        with log.open('x') as f:
            subprocess.run(cmd,cwd=folder,env=dict(os.environ,PYTHONPATH=str(DEV.parent)),stdout=f,stderr=subprocess.STDOUT,
                check=True,timeout=max(.001,deadline-time.monotonic()))
    for w in ([0,weight] if method=='N1' else [0]):
        step=folder/f'native_{w}'
        result=native(ctx,w,step,invoke,folder);remember(folder,result,start)
        if result['status']=='accepted':return 'first_feasible'
    if method in ('N0','N1'):return result['status']
    p=problem(ctx);event(folder,'pool_generation')
    work,queries=generate(p,ctx['limits'])
    event(folder,'pool_ready',generated=sum(map(len,p.pool.values())),calls=len(queries),attempts=len(work))
    capture_pool=folder.parents[1].name=='confirmation'
    original_ids={str(n):sorted(rows) for n,rows in p.pool.items()} if capture_pool else None
    keys=augment(p,Path(result['route'])) if result.get('physical') else {}
    if capture_pool:
        write(folder/'pool_identity.json',dict(original=original_ids,augmented={str(n):sorted(rows) for n,rows in p.pool.items()},
            native=keys,order=ctx['order'],background=digest([ctx['root'],ctx['scope']])))
    if keys:assert [keys[n] for n in ctx['order']]==result['ids']
    if any(not rows for rows in p.pool.values()):return 'empty_pool'
    rule='all' if method=='B' else 'restricted'
    pick,active=selection(p,ctx,keys,rule);write(folder/'choice.json',dict(pick=pick,active=active,keys=keys))
    event(folder,'forward',status=pick['status'])
    if 'ids' not in pick:return pick['status']
    path=folder/'selected.route';p.emit(ctx,pick,path)
    result=evaluate(ctx,path,pick['ids'],folder/'observation',invoke)
    assert result['axes']==pick['axes'];remember(folder,result,start)
    return 'first_feasible' if result['status']=='accepted' else result['status']

if __name__=='__main__':
    folder=Path(sys.argv[1]);spec=read(folder/'run.json')
    try:
        reason=worker(spec['ctx'],folder,spec['method'],spec['weight'],spec['start'],spec['deadline'])
    except subprocess.TimeoutExpired:reason='case_timeout'
    write(folder/'terminal.json',dict(reason=reason))
