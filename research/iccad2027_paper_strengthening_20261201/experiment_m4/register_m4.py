from datetime import datetime,timezone
from common_m4 import *
from common import verify_runtime
import subprocess

if __name__=='__main__':
    verify_runtime()
    rows=[]
    for tag in CASES:
        ctx,pool,file,route=case(tag)
        rows.append(dict(case=tag,root=ctx['root'],native=sha(route),native_path=str(route),
                         order=ctx['order'],scope=ctx['scope'],budget=ctx['limits'],CPD_s=ctx['CPD_s'],
                         augmented=digest(pool['augmented']),original=digest(pool['original']),
                         graph=ctx['reduced']['files']['graph']['sha256'],
                         placement=ctx['original']['files']['placement']['sha256'],
                         packing=ctx['original']['files']['packed']['sha256']))
    if (HERE/'registration.json').exists():raise SystemExit('registration exists')
    csv_write(HERE/'case_manifest.csv', rows)
    names=['case_manifest.csv','method_spec.md','ranked_forward.py','worker.py','launch.py','common_m4.py',
           '../../'+HELD.name+'/paper/MANUSCRIPT.md','../../'+HELD.name+'/input_audit.json',
           '../../'+HELD.name+'/candidate_pool_manifest.json','../../'+CORE.name+'/input_audit.json']
    write(HERE/'registration.json',dict(utc=datetime.now(timezone.utc).isoformat(),
        base='0ca5e6379cbac30b2e2a14850e305d5cf77a5fbc',frozen='4adfe8712ba8cd894fb970fa26961c348b34f4ac',
        cases=CASES,modes=['A','B'],methods=['M1','M2','M3','M4'],deadline_s=600,files={n:sha(HERE/n) for n in names},
        forward_source=sha(DEV/'forward_select.py'),mask=sha(PANEL/'direct_native/supply_sources.txt')))
