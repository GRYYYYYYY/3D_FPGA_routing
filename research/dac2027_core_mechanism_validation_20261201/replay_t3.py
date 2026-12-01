"""Recover original-pool forward choice and validate the bound historical observation."""
import resource
from time import monotonic
from study import *
from worker import observed

def replay(tag):
    start=monotonic()
    before=resource.getrusage(resource.RUSAGE_SELF)
    folder=ROOT/'local/T3'/tag
    folder.mkdir(parents=True,exist_ok=False)
    ctx,file,_=inputs(tag)
    p=rt.problem(ctx)
    rt.load_original(p,file)
    assert ids(p)==INDEX[tag]['original_pool']
    params=pool_constraints(ctx,p)
    sel=monotonic()
    pick=choose(ctx,p,{},ctx['order'],params)
    phases=dict(load_validate_archived_pool_s=sel-start,selection_s=monotonic()-sel)
    _,case,_=historical(tag)
    arm=read(case/'completion.json')['rows']['forward']
    assert len(arm['attempts'])==1 and arm['attempts'][0]['choice']==pick
    obs=[];status=pick['status']
    if 'ids' in pick:
        archive=arm['attempts'][0]['outcome']
        t=monotonic()
        route=folder/'selected.route'
        p.emit(ctx,pick,route)
        phases['materialize_s']=monotonic()-t
        def unexpected(*args):raise RuntimeError('Historical observation signature differs')
        ev=rt.evaluate(ctx,route,pick['ids'],folder/'lookup',unexpected,archive)
        assert ev['evaluation_mode']=='reused'
        obj=observed(ctx,pick['ids'],ev,Path(archive['observation']))
        obs=[obj];status=ev['status']
    assert status==arm['status']
    after=resource.getrusage(resource.RUSAGE_SELF)
    write(folder/'measured.json',dict(status=status,choice=dict(pick=pick,count=sum(map(len,p.pool.values())),options=ids(p),active=ctx['order']),
        observations=obs,phases=phases,wall_s=monotonic()-start,user_s=after.ru_utime-before.ru_utime,system_s=after.ru_stime-before.ru_stime,
        first_feasible_s=None,FULL_log_interval_s={}))
if __name__=='__main__':
    for tag in E2:replay(tag)
