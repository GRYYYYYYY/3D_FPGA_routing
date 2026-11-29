"""Run the three predeclared nested supplies as their immutable graph indexes finish."""
from pathlib import Path
import subprocess
import sys
import time
from pool import read,write,sha
here=Path(__file__).resolve().parent
def main(supplies,source,inputs,out):
    out.mkdir()
    levels=read(supplies/'registration.json')['levels']
    write(out/'registration.json',dict(levels=levels,reference_root=str(source),thinning=sha(supplies/'registration.json'),algorithm=sha(here/'density_repair.py'),model=sha(here/'tree_milp.py'),scope='All levels in declared geometric nesting. Each reduced graph receives the same damaged partial route in all three arms.'))
    rows={str(k):dict(status='queued') for k in levels}
    for k in levels:
        tag='k'+str(k)
        supply=supplies/tag
        while not (supply/'index/completion.json').exists():
            if (supplies/'completion.json').exists() and not read(supplies/'completion.json')['passed']:break
            time.sleep(10)
        if not (supply/'index/completion.json').exists():
            rows[str(k)]=dict(status='graph_index_error');write(out/'rows.json',rows);continue
        t=time.monotonic()
        rows[str(k)]=dict(status='running');write(out/'rows.json',rows)
        try:
            with (out/(tag+'.log')).open('x') as log:
                code=subprocess.run([sys.executable,'-B',here/'density_repair.py',supply,source,inputs,out/tag],stdout=log,stderr=subprocess.STDOUT,timeout=1800).returncode
            if code:rows[str(k)]=dict(status='error',code=code)
            else:
                receipt=read(out/tag/'completion.json')
                rows[str(k)]=dict(status='completed' if receipt['passed'] else 'error',arms={a:r['status'] for a,r in receipt['rows'].items()},nets=receipt['scope_nets'],pins=receipt['scope_pins'])
        except subprocess.TimeoutExpired:rows[str(k)]=dict(status='case_timeout')
        rows[str(k)]['complete_s']=time.monotonic()-t;write(out/'rows.json',rows)
    write(out/'completion.json',dict(passed=all(v['status']=='completed' for v in rows.values()),rows=rows))
if __name__=='__main__':main(*(Path(s).resolve() for s in sys.argv[1:]))
