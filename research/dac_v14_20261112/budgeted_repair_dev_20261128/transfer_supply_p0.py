"""Apply the registered quarter-site thinning and fixed tree policies to the P1 root cohort."""
from collections import defaultdict
from pathlib import Path
import json
import os
import subprocess
import sys
import time
from pool import read,write,sha,run_dir,from_trace,stream_trace,FullRouteGraphCache,require_publication_proof
from coordinated_repair_tree import downstream_pins
from report import changes
here=Path(__file__).resolve().parent
def invoke(folder,label,args):
    with (folder/(label+'.log')).open('x') as log:
        subprocess.run([sys.executable,'-B',*args],stdout=log,stderr=subprocess.STDOUT,check=True,timeout=1800)
def main(source,out,*seed_args):
    out.mkdir()
    runs=here.parents[2]/'results/architecture_flow_20261027/runs'
    seeds = [int(value) for value in seed_args]
    assert seeds and len(seeds) == len(set(seeds))
    development = read(here/'density_transfer_01/registration.json')
    # These P0 roots have not been used for the periodic supply recovery experiments.
    labels = development['families']
    base=read(source/'completion.json')
    sites={tuple(site) for site in base['all_omitted_sites']}
    cache=FullRouteGraphCache(base['graph'],source/'index/full_cache')
    cfg0=read(here.parent/'structural_p1_sta_01/tpu_like.small.os.json')
    assert read(source.parent/'registration.json')['graph_sha256']==cfg0['files']['graph']['sha256'] and cache.g.receipt['graph_sha256']==base['sha256']
    program=here/'density_repair.py'
    frozen={str(f):sha(f) for f in [Path(__file__).resolve(),here/'conflict_repair.py',here/'run_conflict_repair.py',program,here/'tree_milp.py',here/'forward_select.py',here/'pool.py',here/'boundary_bfs.so',here/'expand.py']}
    write(out/'registration.json',dict(supply=sha(source/'completion.json'),source_graph=cfg0['files']['graph']['sha256'],levels=[base['level']],algorithm=frozen,scope='Frozen P0 placements of the same five design configurations. Keep all specified seeds, failed and missing roots. P0 roots previously appeared in full-supply timing studies; quarter-supply results were not used for policy selection. Same quarter-site periodic omission chosen from development results, same generator/order/window/limits in every arm. Reuse reference development case by full input matching. Retain illegal and missing original roots, no-damage instances and solver timeouts separately.',families=labels,seeds=seeds))
    known={}
    def key(d):return tuple(d['files'][k]['sha256'] for k in ('architecture','circuit','graph','packed','placement','route'))+(tuple(d['analysis_arguments']),)
    for name in ('clstm_like.small','tpu_like.small.os'):
        state=here.parent/'structural_p1_sta_01'/name
        known[key(read(state.parent/(name+'.json')))]=state
    rows={n+'_s'+str(s):dict(status='queued') for n in labels for s in seeds}
    write(out/'rows.json',rows)
    for name in labels:
        for seed in seeds:
            tag=name+'_s'+str(seed)
            f=out/tag;f.mkdir();r=runs/f'heldout_{name}_s{seed}_hybrid_o_n60_w100_p0_a0'
            t=time.monotonic()
            row=dict(status='running',input_run=str(r));rows[tag]=row;write(out/'rows.json',rows)
            try:
                if not (r/'manifest.json').exists():row['status']='missing_root';continue
                m=read(r/'manifest.json')
                row['root_status']=m['status'];row['root_execution_status']=m.get('execution_status');row['root_returncode']=m.get('returncode')
                if m['status']!='completed' or not m['metrics'].get('native_full_check_passed') or not m['metrics'].get('routing_success_reported'):
                    row['status']='no_verified_legal_root';continue
                cfg=read(here.parent/'structural_p1_sta_01/tpu_like.small.os.json')
                cmd=m['command'];opt=lambda k:cmd[cmd.index(k)+1]
                assert opt('--merge_constant_generators')=='off' and '--sdc_file' not in cmd
                for k,path in {'architecture':Path(cmd[1]),'circuit':Path(cmd[2]),'graph':Path(opt('--read_rr_graph')),'packed':r/'packed.net','placement':r/'placed.place','route':r/'routed.route'}.items():
                    digest=sha(path)
                    if k in ('packed','placement','route'):assert m['outputs'][path.name]['sha256']==digest
                    cfg['files'][k]=dict(path=str(path),sha256=digest)
                assert cfg['files']['graph']==cfg0['files']['graph']
                for flag in ('--seed','--device','--route_chan_width'):cfg['analysis_arguments'][cfg['analysis_arguments'].index(flag)+1]=opt(flag)
                cfg.pop('structural_screen_sha256',None)
                inputs=f/'inputs.json';write(inputs,cfg)
                root=known.get(key(cfg))
                if root is None:
                    root=f/'root';invoke(f,'load_root',[here.parent/'structural_p1_sta_01/observer/observe.py','--inputs',inputs,'--output',root])
                row['root']=str(root)
                if key(cfg)==key(cfg0):
                    obs=here/'density_recovery_01/k4'
                    assert read(obs/'registration.json')['graph_sha256']==base['sha256'] and read(obs/'registration.json')['root']==cfg['files']['route']['sha256']
                    row.update(status='completed',reuse=True,result=str(obs));continue
                damage=defaultdict(set)
                for rec in stream_trace(run_dir(root)/'routed.route'):
                    tree=None
                    for a,b in zip(rec['trace'],rec['trace'][1:]):
                        if a.switch<0 or a.kind=='OPIN' or a.low[2]==b.low[2] or tuple(a.low[:2]) not in sites:continue
                        if tree is None:tree=from_trace(rec['trace'],cache.g.switches)
                        damage[rec['net']].update(downstream_pins(tree,b.inode))
                supply=f/'supply';supply.mkdir();(supply/'index').symlink_to(source/'index',target_is_directory=True)
                write(supply/'completion.json',dict(base,damaged_connections={n:sorted(ps) for n,ps in damage.items()},root_route_sha256=cfg['files']['route']['sha256'],shared_graph_sha256=sha(source/'completion.json')))
                if not damage:
                    folder=f/'intact'
                    cfg['files']['graph']=dict(path=base['graph'],sha256=base['sha256'])
                    cfg['full_graph_cache']=dict(path=str(source/'index/full_cache'),completion_sha256=sha(source/'index/full_cache/completion.json'))
                    inp=f/'intact_inputs.json';write(inp,cfg)
                    invoke(f,'intact',[here.parent/'structural_p1_sta_01/observer/observe.py','--inputs',inp,'--output',folder])
                    assert require_publication_proof(root)['resource_axes']==require_publication_proof(folder)['resource_axes']
                    x,y=[read(v/'endpoint_vector.json') for v in [root,folder]]
                    assert all(x[k]==y[k] for k in ['cpd_s','setup','hold','endpoint_ids','constraints_sha256'])
                    row.update(status='root_remains_legal',result=str(folder));continue
                assert all(sha(p)==h for p,h in frozen.items())
                dest=f/'recovery';invoke(f,'recover',[program,supply,root,inputs,dest])
                receipt=read(dest/'completion.json');assert receipt['passed']
                row.update(status='completed',result=str(dest),nets=len(damage),pins=sum(map(len,damage.values())))
            except subprocess.TimeoutExpired as e:row.update(status='case_timeout',step=str(e.cmd[2]))
            except Exception as e:row.update(status='error',reason=repr(e))
            finally:
                row['wall_s']=time.monotonic()-t;write(out/'rows.json',rows)
    write(out/'completion.json',dict(passed=not any(r['status']=='error' for r in rows.values()),rows=rows))
if __name__=='__main__':main(Path(sys.argv[1]).resolve(),Path(sys.argv[2]).resolve(),*sys.argv[3:])
