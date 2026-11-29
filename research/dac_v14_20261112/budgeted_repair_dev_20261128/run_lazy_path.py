"""Run the refined timing-path rule through the actual two-step transactional controller."""
from pathlib import Path
import subprocess
import sys
import time
from pool import read,write,sha,run_dir,require_publication_proof
from report import changes
here=Path(__file__).resolve().parent
def run(panel,out):
    out.mkdir()
    cases=[r for r in read(panel/'completion.json')['rows'] if r.startswith(('clstm_like.small_','robot_rl_'))]
    write(out/'registration.json',dict(cases=cases,source_sha256={s:sha(here/s) for s in ('lazy_path_arm.py','lazy_path_budget.py','current_timing_topology.py','path_budget.py','isolated_budget_arm.py')},purpose='Mechanism development on same two seeds of the two families that exposed over-conservative exclusions or timing rejection. Freeze policy before execution, follow its own selected states. Actual path deltas computed from candidate trees prior to native validation; rebuild physical occupancy and consumed setup/hold margins after each commit. Use on-demand graph only when the lower and upper bounds straddle one, evaluate physically ranked candidates until actual acceptance. Include real graph and FULL/STA costs.'))
    rows={}
    for tag in cases:
        state=Path(read(panel/'rows.json')[tag]['root_observation'])
        t=time.monotonic()
        f=out/tag
        with (out/(tag+'.log')).open('x') as log:
            code=subprocess.run([sys.executable,'-B',here/'lazy_path_arm.py',state,panel/tag/'inputs.json',f,'path_budget'],stdout=log,stderr=subprocess.STDOUT,timeout=1800).returncode
        record=dict(code=code,complete_command_s=time.monotonic()-t,status='error')
        if not code:
            end=read(f/'completion.json');final=Path(end['final'])
            record.update(status='completed',commits=end['commits'],final=str(final),axes=require_publication_proof(final)['resource_axes'],route_sha256=sha(run_dir(final)/'routed.route'),endpoint_delta=changes(read(state/'endpoint_vector.json'),read(final/'endpoint_vector.json')))
        rows[tag]=record;write(out/'rows.json',rows)
    write(out/'completion.json',dict(passed=all(r['code']==0 for r in rows.values()),rows=rows))
if __name__=='__main__':run(*(Path(s).resolve() for s in sys.argv[1:]))
