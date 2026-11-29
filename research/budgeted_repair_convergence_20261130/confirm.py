"""Preregister the new P0 placements, then run them serially with frozen methods."""
import csv
import datetime
import shutil
import time
from collections import defaultdict
from common import *
from deadline import run
from routing import context
from pool import FullRouteGraphCache,from_trace,stream_trace,run_dir,require_publication_proof
from coordinated_repair_tree import downstream_pins
from current_owner_transaction_v1 import root_envelope

SEEDS=[190027,190029]
RUNS=DATA/'results/architecture_flow_20261027/runs'
METHODS=['N0','N1','R']
def template(name,step):
    return RUNS/f'heldout_{name}_s21_hybrid_o_n60_w100_p0_{step}'

def scan_history():
    # Inspect registered seed fields and experiment names in the historical checkout.
    seeds='(?:'+'|'.join(map(str,SEEDS))+')'
    pattern=r'(?i)(?:[_-]s|seed[_ =:-]*)'+seeds+r'(?:[^0-9]|$)|"seeds?"\s*:\s*(?:\[\s*(?:\d+\s*,\s*)*)?'+seeds+r'\b'
    cmd=['rg','--hidden','--no-ignore','-U','-l','-e',pattern,'-g','*registration*.json','-g','*manifest*.json',
         '-g','*protocol*.json','-g','!.git','research','results','configs','docs']
    proc=subprocess.run(cmd,cwd=DATA,text=True,capture_output=True)
    if proc.returncode!=1:raise ValueError('Historical search failed or seed collision: '+(proc.stdout+proc.stderr)[:2000])
    name_hits=[p.name for p in RUNS.iterdir() if any(f'_s{s}_' in p.name for s in SEEDS)]
    assert not name_hits
    return dict(command=cmd,checked_run_names=len(list(RUNS.iterdir())),matches=[],historical_checkout=relative(DATA))

def freeze():
    target=HERE/'confirmation_registration.json';assert not target.exists()
    scan=read(HERE/'receipts/seed_search.json')
    names=read(PANEL/'registration.json')['cases']
    rows=[]
    for name in names:
        place,route=[template(name,step) for step in ('place','a0')]
        pm,rm=[read(p/'manifest.json') for p in (place,route)]
        shared={relative(k):v['sha256'] for k,v in pm['shared_inputs'].items()}
        packed=sha(place/'packed.net');assert packed in pm['private_input_sha256'].values()
        for seed in SEEDS:
            i=len(rows)%3
            rows.append(dict(case=f'{name}_s{seed}',circuit=name,seed=seed,placement='p0',
                methods=METHODS[i:]+METHODS[:i],shared=shared,packed_sha256=packed,
                templates={step:dict(path=relative(p/'manifest.json'),sha256=sha(p/'manifest.json')) for step,p in [('place',place),('a0',route)]},
                root_wall_s=min(1800,rm['timeout_seconds'])))
    spec=dict(created_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),cases=rows,seeds=SEEDS,history=scan,
        protocol=read(HERE/'registration.json'),weight=read(HERE/'receipts/calibration.json')['selected'],
        source={f.name:sha(f) for f in HERE.glob('*.py')},native_prefix=sha(DEV/'supply_native_mask/build/bin/vpr'),
        cb_build=read(HERE/'receipts/cb_build.json'),observer=sha(OBSERVER.parent/'artifact_manifest.json'),
        verifier=read(DEV.parent/'structural_p1_sta_01/tpu_like.small.os.json')['files']['binary']['sha256'],
        supply_mask='SB source (x+3*y) mod 16 < 4, both layers; CB unchanged',reduced=read(RED/'completion.json')['sha256'],
        budget='ceil(root_wire*1001/1000) integer, SB<=root_SB, CB<=root_CB, CPD<=root_CPD_s, min(new_hold,0)>=min(old_hold,0) each comparable endpoint/domain. No tolerance. Same implicit constraints.',
        qualification='Use original packed P0 input, same place and A0 routing commands with new seed and private paths. Place and route share the 1800s root-generation cap. A0 must exit zero, pass FULL and routing success; standalone observation and independent physical audit qualify root. Damage is the union of downstream pins at omitted SB sites. Intact verified roots excluded from repair denominator. Preserve every failed/timed out root.')
    write(target,spec)

def original(row,folder):
    folder.mkdir(parents=True)
    start=time.monotonic();deadline=start+row['root_wall_s'];stages=[]
    env={k:v for k,v in os.environ.items() if not k.startswith('VPR_')}
    for step in ['place','a0']:
        templ=row['templates'][step];file=DATA/templ['path'];assert sha(file)==templ['sha256']
        m=read(file);cmd=list(m['command']);d=folder/step;d.mkdir()
        for option,filename in [('--net_file','packed.net'),('--place_file','placed.place'),('--route_file','routed.route')]:
            if option in cmd:cmd[cmd.index(option)+1]=str(d/filename)
        cmd[cmd.index('--seed')+1]=str(row['seed'])
        packed=(file.parent if step=='place' else folder/'place')/'packed.net'
        assert sha(packed)==row['packed_sha256']
        shutil.copyfile(packed,d/'packed.net')
        if step=='a0':shutil.copyfile(folder/'place/placed.place',d/'placed.place')
        env.update(m['environment'])
        with (d/'stdout.log').open('x') as log:
            try:code=subprocess.run(cmd,cwd=d,env=env,stdout=log,stderr=subprocess.STDOUT,timeout=max(.001,deadline-time.monotonic())).returncode
            except subprocess.TimeoutExpired:code=None
        stages.append(dict(stage=step,code=code,command=cmd,elapsed_s=time.monotonic()-start))
        write(folder/'stages.json',stages)
        if code!=0:return dict(status='root_timeout' if code is None else 'root_failed',stage=step,stages=stages)
    log=(folder/'a0/stdout.log').read_text()
    if not all(token in log for token in ['Completed routing consistency check successfully.','Circuit successfully routed']):
        return dict(status='root_failed_FULL',stages=stages)
    cfg=read(DEV.parent/'structural_p1_sta_01/tpu_like.small.os.json')
    for k,path in dict(architecture=cmd[1],circuit=cmd[2],packed=d/'packed.net',placement=d/'placed.place',route=d/'routed.route').items():
        cfg['files'][k]=dict(path=str(path),sha256=sha(path))
    cfg['analysis_arguments'][cfg['analysis_arguments'].index('--seed')+1]=str(row['seed'])
    assert '--sdc_file' not in cmd and 'sdc' not in cfg['files']
    cfg.pop('structural_screen_sha256',None)
    write(folder/'inputs.json',cfg);obs=folder/'root'
    with (folder/'root.log').open('x') as log:
        subprocess.run([sys.executable,'-B',OBSERVER,'--inputs',folder/'inputs.json','--output',obs],stdout=log,stderr=subprocess.STDOUT,check=True,timeout=600)
    require_publication_proof(obs)
    anchor,caps=root_envelope(obs); damaged=defaultdict(set)
    model=read(RED/'completion.json'); sites=set(map(tuple,model['all_omitted_sites']))
    cache=FullRouteGraphCache(model['graph'],RED/'index/full_cache')
    for rec in stream_trace(run_dir(obs)/'routed.route'):
        tree=None
        for a,b in zip(rec['trace'],rec['trace'][1:]):
            if a.switch<0 or a.kind=='OPIN' or a.low[2]==b.low[2] or tuple(a.low[:2]) not in sites:continue
            if tree is None:tree=from_trace(rec['trace'],cache.g.switches)
            damaged[rec['net']].update(downstream_pins(tree,b.inode))
    scope={str(n):sorted(ps) for n,ps in damaged.items()}
    ctx=context(obs,cfg,scope,caps,anchor['CPD_s'],sorted(damaged))
    if not damaged:
        inp=folder/'intact.json';write(inp,ctx['reduced'])
        with (folder/'intact.log').open('x') as log:subprocess.run([sys.executable,'-B',OBSERVER,'--inputs',inp,'--output',folder/'intact'],stdout=log,stderr=subprocess.STDOUT,timeout=600,check=True)
        assert require_publication_proof(obs)['resource_axes']==require_publication_proof(folder/'intact')['resource_axes']
        before,after=[read(p/'endpoint_vector.json') for p in (obs,folder/'intact')]
        assert all(before[k]==after[k] for k in ('cpd_s','setup','hold','endpoint_ids','constraints_sha256'))
    return dict(status='damaged' if damaged else 'intact',ctx=ctx,root_generation_s=stages[-1]['elapsed_s'],stages=stages)

def main():
    if sys.argv[1]=='search':
        write(HERE/'receipts/seed_search.json',scan_history());return
    if sys.argv[1]=='freeze':freeze();return
    spec=read(HERE/'confirmation_registration.json')
    assert all(sha(HERE/k)==v for k,v in spec['source'].items())
    verify_runtime()
    for row in spec['cases']:
        tag=row['case'];folder=WORK/'roots'/tag;dest=HERE/'receipts/roots'/f'{tag}.json'
        if not dest.exists():
            start=time.monotonic();stamp=datetime.datetime.now(datetime.timezone.utc).isoformat()
            for k,v in row['shared'].items():assert sha(DATA/k)==v
            result=original(row,folder)
            write(dest,dict(result,case=tag,start_utc=stamp,total_elapsed_wall_s=time.monotonic()-start))
        result=read(dest);print(tag,result['status'],flush=True)
        if result['status']=='damaged':
            for method in row['methods']:
                receipt=HERE/'receipts/confirmation'/tag/(method+'.json')
                if receipt.exists():
                    assert read(receipt)['termination_reason']!='execution_error'
                else:run(result['ctx'],tag,method,'confirmation',spec['weight'] if method=='N1' else 0)

if __name__=='__main__':main()
