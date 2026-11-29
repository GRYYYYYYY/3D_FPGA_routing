"""Run the frozen root selector across the existing n60 P0 seed-21/23 cohort."""
from pathlib import Path
from collections import Counter
import os
import subprocess
import sys
import time
from pool import read, write, sha, run_dir
here=Path(__file__).resolve().parent
root=here.parents[2]
def invoke(log,cmd):
    with log.open('x') as stream:
        subprocess.run([sys.executable,'-B',*cmd],stdout=stream,stderr=subprocess.STDOUT,check=True,timeout=3600)
def main(out):
    out.mkdir()
    base=root/'results/architecture_flow_20261027/runs'
    family='heldout_*_s{seed}_hybrid_o_n60_w100_p0_a0'
    seeds=[21,23]
    labels=sorted({p.name.removeprefix('heldout_').split('_s'+str(seed)+'_hybrid_o_')[0] for seed in seeds for p in base.glob(family.format(seed=seed))})
    program=here/'current_branch_repair.py'
    observer=here.parent/'structural_p1_sta_01/observer/observe.py'
    frozen={f:sha(here/f) for f in ['current_branch_repair.py','pool.py','expand.py','boundary_bfs.cpp','boundary_bfs.so','budget_selection.py']}
    write(out/'registration.json',dict(seeds=seeds,family=family,labels=labels,source_sha256=frozen,
        design_split='TPU and CLSTM development families, conv_layer and robot_rl transfer for this selector. All listed P0 roots retained including illegal/missing. WS and OS are related TPU dataflows. One frozen grouping/selection policy for every root; no per-circuit parameters. Two-step fixed-current comparison following accepted joint budget choices.',
        input_boundary='Fixed pre-existing packing/placement/root route. A legal root without an equivalent observer receipt gets fresh FULL/STA load before repair. Record unavailable or illegal original roots separately from repair failure.'))
    config=read(here.parent/'structural_p1_sta_01/tpu_like.small.os.json')
    rows={};known={}
    for name in ('clstm_like.small','tpu_like.small.os'):
        state=here.parent/'structural_p1_sta_01'/name
        spec=read(state.parent/(name+'.json'))
        known[tuple(spec['files'][k]['sha256'] for k in ('architecture','circuit','graph','packed','placement','route'))+(tuple(spec['analysis_arguments']),)]=state
    for label in labels:
        for seed in seeds:
            tag=label+'_s'+str(seed)
            f=out/tag
            f.mkdir()
            r=base/f'heldout_{label}_s{seed}_hybrid_o_n60_w100_p0_a0'
            rows[tag]=dict(status='running',input_run=str(r))
            write(out/'rows.json',rows)
            start=time.monotonic()
            try:
                if not (r/'manifest.json').is_file():rows[tag]['status']='missing_root';continue
                m=read(r/'manifest.json')
                rows[tag]['root_status']=m['status']
                if m['status']!='completed' or not m['metrics'].get('native_full_check_passed') or not m['metrics'].get('routing_success_reported'):
                    rows[tag]['status']='no_verified_legal_root'
                    continue
                command=m['command']
                opt=lambda k:command[command.index(k)+1]
                assert '--sdc_file' not in command and opt('--merge_constant_generators')=='off'
                cfg=read(here.parent/'structural_p1_sta_01/tpu_like.small.os.json')
                for k,path in {'architecture':Path(command[1]),'circuit':Path(command[2]),'graph':Path(opt('--read_rr_graph')),'packed':r/'packed.net','placement':r/'placed.place','route':r/'routed.route'}.items():
                    digest=sha(path)
                    if k in ('packed','placement','route'):assert m['outputs'][path.name]['sha256']==digest
                    cfg['files'][k]=dict(path=str(path),sha256=digest)
                for k in ('--device','--route_chan_width','--seed'):cfg['analysis_arguments'][cfg['analysis_arguments'].index(k)+1]=opt(k)
                assert cfg['files']['graph']['sha256']==config['files']['graph']['sha256']
                cfg.pop('structural_screen_sha256',None)
                inputs=f/'inputs.json'
                write(inputs,cfg)
                key=tuple(cfg['files'][k]['sha256'] for k in ('architecture','circuit','graph','packed','placement','route'))+(tuple(cfg['analysis_arguments']),)
                state=known.get(key)
                if state is None:
                    state=f/'root'
                    invoke(f/'load.log',[observer,'--inputs',inputs,'--output',state])
                rows[tag]['root_observation']=str(state)
                assert all(sha(here/source)==h for source,h in frozen.items())
                invoke(f/'repair.log',[program,state,inputs,f/'repair'])
                result=read(f/'repair/completion.json')
                assert result['passed']
                rows[tag].update(status='completed',joint_commits=result['joint_commits'],final=result['final'])
            except (Exception,MemoryError) as err:
                rows[tag].update(status='error',error=repr(err))
            finally:
                rows[tag]['complete_s']=time.monotonic()-start
                write(out/'rows.json',rows)
    write(out/'completion.json',dict(passed=not any(r['status']=='error' for r in rows.values()),rows=rows,counts=dict(Counter(r['status'] for r in rows.values()))))
if __name__=='__main__':main(Path(sys.argv[1]).resolve())
