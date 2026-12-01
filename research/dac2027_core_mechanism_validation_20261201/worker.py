"""One method in a private directory. supervise.py owns the outer 600 s clock."""
import json
import os
import re
import subprocess
from time import monotonic
from study import *
from experiment1.participant_methods import features,participants
from online import native as native_prefix
from density_repair import generate

def observed(ctx,ids,result,obs):
    terminal=read(obs/'completion.json')
    assert terminal['passed'] and all(terminal['checks'].values())
    vector=obs/'endpoint_vector.json'
    phy=obs/'physical_audit.json'
    log=rt.run_dir(obs)/'stdout.log'
    raw=log.read_text()
    sta=re.search(r'Flow timing analysis took ([\d.]+) seconds',raw)
    assert sta and 'Completed routing consistency check successfully' in raw
    return dict(result,ids=ids,checks=terminal['checks'],endpoints=terminal['endpoints'],
        observation_s=terminal['complete_evaluation_seconds'],STA_s=float(sta[1]),
        paths={str(path):sha(path) for path in [obs/'registration.json',obs/'input_seal.json',vector,phy,obs/'completion.json',log]},
        route_sha256=sha(Path(result['route'])))

def run(folder):
    spec=read(folder/'spec.json')
    mode,tag,method,seed=[spec[k] for k in ('mode','case','method','seed')]
    clock=spec['start']
    ctx=rt.dev_context(tag)
    phases={}
    def invoke(cmd,log):
        env=dict(os.environ,PYTHONPATH=str(DEV.parent))
        if 'run_serial_seed_resource_state_analysis_stream_v1.py' in str(cmd[2]):
            cmd=list(cmd)
            original=Path(cmd[2])
            adapter=ROOT/'local/native_adapter/src'/original.name
            version=read(ROOT/'experiment1/registration_v2.json')
            binding=ROOT/'runtime_v2/binding.json'
            assert sha(original)==version['original_runner'] and sha(adapter)==version['adapter'] and sha(binding)==version['binding']
            env.update(CORE_RUNTIME_BINDING=str(binding),PYTHONPATH=os.pathsep.join((str(original.parent),str(DEV.parent))))
            cmd[2]=adapter
        with log.open('x') as out:
            subprocess.run(cmd,cwd=folder,env=env,
                stdout=out,stderr=subprocess.STDOUT,check=True)
    observations=[]
    start=monotonic()
    if mode=='A':
        ctx,p,keys=load_pool(tag)
        phases['load_validate_archived_pool_s']=monotonic()-start
        pick=spec['pick']
    else:
        prefix=native_prefix(ctx,0,folder/'native_0',invoke,folder)
        assert prefix['physical'] and prefix['status']=='envelope_rejected'
        obsdir=folder/'native_0/observation'
        observations.append(observed(ctx,prefix['ids'],prefix,obsdir))
        expected=read(DATA/INDEX[tag]['native'])
        assert prefix['route_sha256']==expected['route_sha256']
        phases['native_prefix_s']=monotonic()-start
        start=monotonic()
        p=rt.problem(ctx)
        work,queries=generate(p,ctx['limits'])
        assert ids(p)==INDEX[tag]['original_pool']
        phases['generation_s']=monotonic()-start
        start=monotonic()
        keys=rt.augment(p,Path(prefix['route']))
        verify_pool(tag,p,keys)
        phases['native_tree_check_dedup_s']=monotonic()-start
        start=monotonic()
        params=pool_constraints(ctx,p)
        deficit=direct(ctx,p,keys,params)
        assert deficit==INDEX[tag]['active']
        if mode=='B':
            active=participants(method,seed,ctx['order'],len(deficit),features(ctx,p),deficit)
            assert active==spec['active']
        else:
            active=deficit
        phases['scope_s']=monotonic()-start
        topo={}
        if mode=='tree':
            from experiment2.tree_decomposition import rebuild, select_counted, retention
            start=monotonic()
            if method=='T2':
                topo=rebuild(p,keys,active)
                params=pool_constraints(ctx,p)
            phases['decompose_merge_check_s']=monotonic()-start
            start=monotonic()
            pick,conflicts=select_counted(ctx,p,keys,active,params)
            phases['selection_s']=monotonic()-start
            topo.update(conflicts)
            if 'ids' in pick:topo['retention']=retention(ctx,p,keys,pick)
            write(folder/'topology.json',topo)
        else:
            start=monotonic()
            pick=choose(ctx,p,keys,active,params)
            phases['selection_s']=monotonic()-start
            assert pick==spec['pick']
    status=pick['status']
    choice=dict(pick=pick,count=sum(map(len,p.pool.values())),options=ids(p))
    if mode!='A':
        choice.update(active=active,generation_attempts=len(work),generation_queries=len(queries))
    if 'ids' in pick:
        start=monotonic()
        path=folder/'selected.route'
        p.emit(ctx,pick,path)
        phases['materialize_s']=monotonic()-start
        result=rt.evaluate(ctx,path,pick['ids'],folder/'observation',invoke)
        assert result['axes']==pick['axes'] and sha(path)==result['route_sha256']
        observations.append(observed(ctx,pick['ids'],result,folder/'observation'))
        status=result['status']
    write(folder/'outcome.json',dict(status=status,choice=choice,observations=observations,phases=phases,
        first_feasible_s=monotonic()-clock if status=='accepted' else None))
if __name__=='__main__':run(Path(sys.argv[1]))
