"""Linux subreaper keeps nested VPR sessions inside one measured method."""
import ctypes
import resource
import signal
import time
from common import *

def child_pids():
    p=os.getpid()
    return [int(v) for v in Path(f'/proc/{p}/task/{p}/children').read_text().split()]

def collect_orphans():
    # A worker killed during a nested setsid() leaves its subprocesses here.
    while child_pids():
        for pid in child_pids():
            try:os.kill(pid,signal.SIGKILL)
            except ProcessLookupError:pass
        try:os.wait()
        except ChildProcessError:break

def run(ctx,tag,method,phase,weight=0):
    import datetime
    folder=WORK/phase/tag/method;folder.mkdir(parents=True)
    receipt=HERE/'receipts'/phase/tag/(method+'.json')
    assert not receipt.exists()
    if ctypes.CDLL(None,use_errno=True).prctl(36,1,0,0,0)!=0:raise OSError('prctl subreaper')
    usage=lambda:resource.getrusage(resource.RUSAGE_CHILDREN)
    before=usage();start=time.monotonic()
    stamp=datetime.datetime.now(datetime.timezone.utc).isoformat()
    deadline=start+600
    write(folder/'run.json',dict(ctx=ctx,method=method,weight=weight,start=start,deadline=deadline))
    env=dict(os.environ,OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',PYTHONDONTWRITEBYTECODE='1')
    with (folder/'worker.log').open('x') as log:
        proc=subprocess.Popen([sys.executable,'-B',HERE/'online.py',folder],stdout=log,stderr=subprocess.STDOUT,env=env)
        try:code=proc.wait(timeout=max(.001,deadline-time.monotonic()))
        except subprocess.TimeoutExpired:
            proc.kill();proc.wait();code=None
    collect_orphans()
    elapsed=time.monotonic()-start;after=usage()
    def optional(file):return read(folder/file) if (folder/file).is_file() else None
    inc=optional('incumbent.json');failure=optional('last_failure.json')
    reason='case_timeout' if code is None else (optional('terminal.json') or {}).get('reason','execution_error')
    events=[json.loads(v) for v in (folder/'events.jsonl').read_text().splitlines()] if (folder/'events.jsonl').exists() else []
    # Count actual native launches by private runner manifest (PID assigned).
    observations=list(folder.rglob('observation/runs/state/manifest.json'))
    launched=lambda p:bool(read(p).get('process_group_id'))
    full=sum(map(launched,observations))
    native_runs=sum(map(launched,folder.glob('native_*/native/runs/state/manifest.json')))
    physical=sum(1 for p in folder.rglob('observation/physical_audit.json'))
    result=dict(case=tag,method=method,phase=phase,weight=weight,start_utc=stamp,termination_reason=reason,
        recovery_status='recovered' if inc else 'unrecovered',incumbent_available=bool(inc),
        first_feasible_evaluation_id=inc and inc['evaluation_id'],first_feasible_elapsed_wall_s=inc and inc['first_feasible_elapsed_wall_s'],
        best_feasible_evaluation_id=inc and inc['evaluation_id'],improvement_attempted=False,improvement_status='not_requested',
        total_elapsed_wall_s=elapsed,cpu_user_s=after.ru_utime-before.ru_utime,cpu_system_s=after.ru_stime-before.ru_stime,
        native_search_analysis=native_runs,candidate_FULL=full,candidate_STA=full,physical_audits=physical,
        native_queries=sum(e['queries'] for e in events if e['kind']=='native_result'),
        native_connection_attempts=sum(e['attempts'] for e in events if e['kind']=='native_result'),
        generated_trees=sum(e['generated'] for e in events if e['kind']=='pool_ready'),
        generation_queries=sum(e['calls'] for e in events if e['kind']=='pool_ready'),
        forward_calls=sum(e['kind']=='forward' for e in events),solver_calls=0,threads=1,
        rejected_attempts=sum(e['kind']=='outcome' and e['status']!='accepted' for e in events),
        returned=inc,last_failure=failure,optimality_proved=False,infeasibility_scope=None)
    write(receipt,result);print(tag,method,reason,round(elapsed,2),flush=True)
    if reason=='execution_error':raise RuntimeError(f'Inspect {folder}/worker.log')
    return result
