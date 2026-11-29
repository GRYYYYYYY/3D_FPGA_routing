"""Compare equal native FULL, fresh STA and fresh physical checks across two requests."""
from pathlib import Path
import os
import resource
import sys
import time
from pool import read, write, sha, run_dir
from native_analysis_pool_v2 import NativeAnalysisPool
from pool_state_evaluator import PoolStateEvaluator
here=Path(__file__).resolve().parent
def compare(root,targets,cache,out):
    resource.setrlimit(resource.RLIMIT_AS,(64*1024**3,)*2)
    out.mkdir()
    source=run_dir(root)
    command=list(read(source/'manifest.json')['command'])
    binary=here.parent/'analysis_queue_stage_01/bin/vpr'
    guard=here.parent.parents[1]/'results/architecture_flow_20261027/serial_strict_reexecution_20261103/execution_scripts/seccomp_thread_guard'
    command[0]=str(binary)
    if '--route' in command:command.remove('--route')
    for flag,file in [('--net_file','packed.net'),('--place_file','placed.place'),('--route_file','routed.route')]:
        command[command.index(flag)+1]=str(source/file)
    if '--verify_route_file_switch_id' not in command:command+=['--verify_route_file_switch_id','on']
    static=[Path(command[1]),Path(command[2]),Path(command[command.index('--read_rr_graph')+1]),source/'packed.net',source/'placed.place']
    if '--sdc_file' in command:static.append(Path(command[command.index('--sdc_file')+1]))
    bindings={str(p):sha(p) for p in [here/'compare_epochs.py',here.parent/'native_analysis_pool_v2.py',here.parent/'pool_state_evaluator.py',binary,cache/'completion.json',source/'routed.route',*[run_dir(t)/'routed.route' for t in targets]]}
    assert len({sha(run_dir(t)/'routed.route') for t in targets})==len(targets)
    write(out/'registration.json',dict(root=str(root),targets=list(map(str,targets)),sources=bindings,order=['fresh_epoch','shared_epoch'],scope='Same command, graph, netlist, packing, placement, route sequence, limits, source program, child FULL+STA and independent physical check. Vary only parent and physical-cache lifetime. Disable prior observation reuse. Each mode measured at its outer boundary. This replay excludes candidate generation and is not whole-router latency.'))
    rows={}
    for mode in ['fresh_epoch','shared_epoch']:
        started=time.monotonic();f=out/mode;f.mkdir()
        batches=[[t] for t in targets] if mode=='fresh_epoch' else [targets]
        observations=[]
        for i,batch in enumerate(batches):
            parent=f/('context_'+str(i));parent.mkdir()
            pool=NativeAnalysisPool(parent/'native',command,static,guard)
            ev=PoolStateEvaluator(pool,root,cache,parent/'physical')
            for t in batch:
                before=run_dir(t)
                path=parent/('route_'+str(len(observations)))
                result=ev.evaluate(before/'routed.route',path,reuse=False)
                assert result['passed'] and not result['physical_audit_reused'] and not result['native_reused']
                a,b=read(t/'endpoint_vector.json'),read(path/'endpoint_vector.json')
                assert all(a[k]==b[k] for k in ['cpd_s','setup','hold','endpoint_ids','constraints_sha256'])
                assert read(run_dir(path)/'independent_audit.json')['physical_metrics']==read(before/'independent_audit.json')['physical_metrics']
                observations.append(dict(state=str(path),route_sha256=sha(before/'routed.route'),native_child_s=result['timing']['native_child_seconds'],CPD_ns=b['cpd_s']*1e9))
            ev.close()
            assert read(parent/'native/completion.json')['passed'] and read(parent/'physical/input_seal.json')['passed']
        rows[mode]=dict(full_mode_s=time.monotonic()-started,fresh_children=len(observations),epochs=len(batches),states=observations)
        write(out/'rows.json',rows)
    assert all(sha(p)==digest for p,digest in bindings.items())
    write(out/'completion.json',dict(passed=True,rows=rows,scope='Component replay on a shared host in one fixed order. No whole-routing speed estimate.'))
if __name__=='__main__':
    args=[Path(a).resolve() for a in sys.argv[1:]]
    compare(args[0],args[3:],args[1],args[2])
