"""One serial queue owner, with fresh per-arm measurement receipts."""
from pathlib import Path
import fcntl
import os
import sys
import time
here = Path(__file__).resolve().parent
sys.path.insert(0,str(here.parent))
from retained_prefix_workflow import read, write, sha
from measure_process_tree_v1 import measure

def main():
    serial=(here.parent/'critical_scope_runner.lock').open()
    fcntl.flock(serial,fcntl.LOCK_EX|fcntl.LOCK_NB)
    root=here.parent/'BNN_interleaved_timing_03/native_0/flow/resource_flow'
    initial=root/'initial'
    folder=here/'bnn_postroot_01'
    folder.mkdir()
    order=['lambda2','native','domain']
    files=[here/'run_postroot.py',here/'build/binding.json',*sorted((here/'src').glob('*.*')),
           initial/'completion.json', initial/'endpoint_vector.json',root/'joint_graph_indexes/completion.json']
    files+=list(map(Path,read(initial/'completion.json')['source_sha256']))
    old=read(root/'repair/registration.json')['source_sha256']
    assert all(sha(f)==h for f,h in old.items())
    files += [here.parent/'run_serial_census_state_analysis_stream_v1.py',here.parent/'run_registered_independent_stream_transactions_v1.py']
    reg=dict(order=order,root=str(initial),indexes=str(root/'joint_graph_indexes'),environment=dict(
        OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',PYTHONDONTWRITEBYTECODE='1'),
        development=True,per_net_failure='Release domain or lambda after the same failed pressure ladder. Remains unrestricted for this net. Native already unrestricted.',
        group_fallback='Native after rejected primary, exact native primary already serves that opportunity in Native.',
        controller='Own-current K8/rank3, retained-tree seed order delay_rr_id. Fixed root CPD, wire ceil(root*1.001); own resource-final SB/CB for terminal timing. Fraction .9.',
        search_cost='Resource primary only; existing configurable crossing congestion guide, lambda=2. No delay or timing-portfolio weight.',
        common_target=dict(CPD_ns=13.228145689936355,SB_pairs=43,CB_sources=5060,wirelength_limit='registered root envelope'),
        timing='Each complete command measured from process entry through final checks and output. Common legal route and graph indexes supplied. Other host activity and page cache uncontrolled.',
        historical_upstream_stages=read(root/'stages.json')[:2],source_sha256=old | {str(f):sha(f) for f in files})
    write(here/'registration.json',reg)
    pid=os.getpid()
    results={a:{'status':'queued'} for a in order}
    write(folder/'owner.json',dict(pid=pid,start_ticks=Path('/proc/self/stat').read_text().split(') ')[1].split()[19]))
    for arm in order:
        case=folder/arm
        case.mkdir()
        results[arm]=dict(status='running',started=time.time())
        write(folder/'results.json',results)
        receipt=measure([sys.executable,'-B',str(here/'run_postroot.py'),arm,str(case/'flow')],case/'measurement')
        results[arm].update(status='completed' if receipt['passed'] else 'error',seconds=receipt['complete_command_wall_seconds'])
        if receipt['passed']:
            results[arm].update(read(case/'flow/completion.json'))
        write(folder/'results.json',results)
    write(folder/'completion.json',dict(passed=all(v['status']=='completed' for v in results.values()),rows=results))
if __name__=='__main__':
    main()
