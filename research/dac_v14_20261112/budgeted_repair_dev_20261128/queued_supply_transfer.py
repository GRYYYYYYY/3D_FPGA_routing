"""Serialize frozen P0 transfer after the BNN measurement and its same-state diagnostic."""
from pathlib import Path
import os
import shutil
import subprocess
import sys
import time
from pool import read,write,sha
here=Path(__file__).resolve().parent
def alive(file):
    ident=read(file)
    try:return Path('/proc',str(ident['pid']),'stat').read_text().split(') ')[1].split()[19]==ident['start_ticks']
    except FileNotFoundError:return False
def run(out):
    out.mkdir()
    root=here/'density_tpu_01/k4'
    cases=read(here/'density_transfer_01/registration.json')['families']
    runs=here.parents[2]/'results/architecture_flow_20261027/runs'
    seeds=[21,23,25]
    manifests={}
    for n in cases:
        for s in seeds:
            f=runs/f'heldout_{n}_s{s}_hybrid_o_n60_w100_p0_a0/manifest.json'
            manifests[str(f)]=sha(f) if f.exists() else None
    cohort=out/'supply'
    direct=out/'direct_native'
    augmented=out/'deficit'
    steps=[('same_pool',[here/'transfer_supply_p0.py',root,cohort,*map(str,seeds)],cohort),
           ('direct_native',[here/'direct_supply_control.py',cohort,root,direct],direct),
           ('native_deficit',[here/'native_deficit_repair.py',cohort,direct,root,augmented],augmented),
           ('conflict_expansion',[here/'expand_native_deficit.py',cohort,direct,root,augmented,out/'expansion'],out/'expansion')]
    scripts=[Path(__file__).resolve(),here/'density_repair.py',here/'tree_milp.py',here/'conflict_repair.py',here/'forward_select.py',
             here/'expand.py',here/'pool.py',here/'boundary_bfs.so',here/'supply_native_mask/build/binding.json',
             here/'supply_native_mask/build/bin/vpr',here/'supply_native_mask/src/run_serial_seed_resource_state_analysis_stream_v1.py',
             here/'native_supply_control.py',here/'src/audit_native_feedback_objective_cached.py',
             here.parent/'structural_p1_sta_01/observer/observe.py']+[s[1][0] for s in steps]
    frozen={str(p):sha(p) for p in scripts}
    write(out/'registration.json',dict(cases=cases,seeds=seeds,placements='P0',source_sha256=frozen,root_manifests=manifests,
        supply=sha(root/'completion.json'),steps=[n for n,cmd,d in steps],awaiting=str(here/'bnn_terminal_analysis_01/completion.json'),
        policy='Run after measured A and its diagnostic to avoid competing for host resources. Fixed quarter-supply, original per-axis budgets, independently verified native and finite-pool arms; re-open branches outside direct deficit contributors only on proven restricted-model conflict. Existing circuits, new placement/supply cases. No manual per-case selection.'))
    owner=out/'owner.json'
    write(owner,dict(pid=os.getpid(),start_ticks=Path('/proc/self/stat').read_text().split(') ')[1].split()[19]))
    write(out/'progress.json',dict(status='queued_behind_bnn_analysis'))
    while not (here/'bnn_terminal_analysis_01/completion.json').exists():
        if not alive(here/'bnn_postroot_01/owner.json') and not (here/'bnn_postroot_01/completion.json').exists():
            write(out/'progress.json',dict(status='waiting_for_bnn_reconciliation'))
        time.sleep(60)
    results={}
    for name,cmd,dest in steps:
        assert all(sha(f)==h for f,h in frozen.items())
        assert all((Path(f).exists() and sha(f)==h) if h is not None else not Path(f).exists() for f,h in manifests.items())
        assert shutil.disk_usage(out).free>80*1024**3
        write(out/'progress.json',dict(status='running',stage=name,finished=results))
        t=time.monotonic()
        with (out/(name+'.log')).open('x') as log:
            code=subprocess.run([sys.executable,'-B',*cmd],stdout=log,stderr=subprocess.STDOUT).returncode
        receipt=dest/'completion.json'
        results[name]=dict(code=code,passed=receipt.exists() and read(receipt).get('passed',False),
                           terminal=str(receipt) if receipt.exists() else None,full_s=time.monotonic()-t)
        if not receipt.exists():break
    write(out/'completion.json',dict(passed=len(results)==len(steps) and all(r['passed'] for r in results.values()),stages=results))
    write(out/'progress.json',dict(status='terminal',stages=results))
if __name__=='__main__':run(Path(sys.argv[1]).resolve())
