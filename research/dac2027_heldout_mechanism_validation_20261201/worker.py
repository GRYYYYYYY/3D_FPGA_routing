"""A private, timed online repair arm."""
from collections import Counter
import os,re,subprocess,time
from shared import *

def main(folder):
    spec=read(folder/'spec.json')
    tag,method=spec['case'],spec['method']
    ctx=context_for(tag)
    manifest=read(HOME_DIR/'candidate_pool_manifest.json')[tag]
    clock=time.monotonic
    phases={}
    def invoke(cmd,log):
        env=dict(os.environ,PYTHONPATH=str(DEV.parent))
        if Path(cmd[2]).name==native_adapter().name:
            env.update(CORE_RUNTIME_BINDING=str(CORE/'runtime_v2/binding.json'),PYTHONPATH=os.pathsep.join([str(Path(cmd[2]).parent),str(DEV.parent)]))
            cmd=list(cmd);cmd[2]=native_adapter()
        with log.open('x') as out:subprocess.run(cmd,cwd=folder,env=env,stdout=out,stderr=subprocess.STDOUT,check=True)
    t=clock()
    prefix=native(ctx,0,folder/'native_0',invoke,folder)
    assert prefix['physical'] and prefix['route_sha256']==manifest['native_sha']
    obs=[observed(ctx,prefix['ids'],prefix,folder/'native_0/observation')]
    phases['native_s']=clock()-t;t=clock()
    p=rt.problem(ctx);generate(p,ctx['limits'])
    assert ids(p)==manifest['pool']['original']
    keys=rt.augment(p,Path(prefix['route']))
    assert ids(p)==manifest['pool']['augmented'] and {str(n):k for n,k in keys.items()}==manifest['pool']['native']
    phases['pool_s']=clock()-t;t=clock()
    params=pool_constraints(ctx,p)
    K=len(manifest['active'])
    if method=='M1':
        active=direct(ctx,p,keys,params)
        assert active==manifest['active']
    elif method=='M2':active=participants('D2critical',None,ctx['order'],K,features(ctx,p),[])
    else:active=ctx['order']
    phases['scope_s']=clock()-t;t=clock()
    pick,stats=select_counted(ctx,p,keys,active,params)
    phases['forward_s']=clock()-t
    status=pick['status'];changed={};maximum=None
    if 'ids' in pick:
        t=clock();path=folder/'selected.route';p.emit(ctx,pick,path);phases['emit_s']=clock()-t
        result=rt.evaluate(ctx,path,pick['ids'],folder/'observation',invoke)
        assert result['axes']==pick['axes'] and result['route_sha256']==sha(path)
        obs.append(observed(ctx,pick['ids'],result,folder/'observation'));status=result['status']
        occ=Counter(p.background)
        for n,key in zip(ctx['order'],pick['ids']):
            row=p.pool[n][key];occ.update(row['rr'])
            if key!=keys[n]:
                old=p.pool[n][keys[n]]
                changed[n]=dict(old=keys[n],new=key,delta={k:row['axes'][k]-old['axes'][k] for k in ctx['limits']})
        maximum=max(occ.values())
        for n,item in changed.items():
            old=p.pool[n][keys[n]]['rr'];new=p.pool[n][item['new']]['rr']
            item['restore_over_capacity']=sorted(v for v in old-new if occ[v]>=int(p.g.nodes[v,0]))
    for o in obs:
        log=Path(o['route']).parent/'stdout.log';raw=log.read_text()
        sub=float(re.search(r'non-configurable edges are legal took ([.0-9]+)',raw)[1])
        total=float(re.search(r'The entire flow of VPR took ([.0-9]+)',raw)[1])
        o['FULL_bounds_s']=[max(0,sub-.005),total+.005]
    write(folder/'outcome.json',dict(status=status,active=active,direct=manifest['active'],changed=changed,RR_max=maximum,pick=pick,stats=stats,observations=obs,phases=phases,pool_digest=digest(ids(p)),first_s=clock()-spec['start'] if status=='accepted' else None))
if __name__=='__main__':main(Path(sys.argv[1]))
