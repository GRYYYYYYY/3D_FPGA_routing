"""Run an independent, per-connection control on the same sealed pressure cases."""
from pathlib import Path
import subprocess
import sys
import time
from pool import read,write,sha
here=Path(__file__).resolve().parent
def main(panel,out):
    out.mkdir()
    jobs=read(panel/'completion.json')['rows']
    program=here/'single_density_repair.py'
    write(out/'registration.json',dict(paths=sha(panel/'completion.json'),roles=['individual_connection_headroom'],
         files={str(f):sha(f) for f in (Path(__file__),program,here/'single_supply_budget.py',here/'supply_timing_budget.py')},
         scope='Every legal seed-25 root. Screen changed pins independently on finite setup/hold headroom. No shared timing graph or combined charges in this ablation, final physical/native acceptance on actual supply and identical fallback. Same physical candidate generator, independent whole command.'))
    rows={}
    for tag,r in jobs.items():
        if r['status']!='completed':rows[tag]=dict(status=r['status'],root_status=r.get('root_status'))
        else:
            t=time.monotonic();dest=out/tag
            with (out/(tag+'.log')).open('x') as log:
                code=subprocess.run([sys.executable,'-B',program,'budget',panel/tag/'supply',r['root'],panel/tag/'inputs.json',dest],
                                    stdout=log,stderr=subprocess.STDOUT,timeout=1800).returncode
            record=dict(code=code,status='error',complete_command_s=time.monotonic()-t)
            if not code:
                receipt=read(dest/'completion.json')
                assert receipt['pool']==sha(Path(r['result'])/'pool.json')
                last=receipt['decisions'][-1]
                record.update(status=receipt['status'],axes=last.get('axes'),endpoint=last.get('endpoint'),CPD_ns=last.get('CPD_ns'),
                              route=last.get('sha256'),FULL=sum('observation' in c for c in receipt['decisions']),phase=last['choice'].get('phase'))
            rows[tag]=record
        write(out/'rows.json',rows)
    write(out/'completion.json',dict(passed=all(r['status']!='error' for r in rows.values()),rows=rows))
if __name__=='__main__':main(*(Path(x).resolve() for x in sys.argv[1:]))
