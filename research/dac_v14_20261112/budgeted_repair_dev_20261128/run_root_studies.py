from pathlib import Path
import subprocess
import sys
from pool import read, write, sha, run_dir
here=Path(__file__).resolve().parent
out=here/sys.argv[1]
out.mkdir()
cases={'TPU':('tpu_like.small.os','minimax_tpu_02'),'CLSTM':('clstm_like.small','minimax_clstm_01')}
write(out/'registration.json',dict(source_sha256=sha(here/'current_branch_repair.py'),cases=cases,scope='Two fixed development roots already used in the common-pool tests; no manual group or owner selection.'))
rows={}
for name,(case,prior) in cases.items():
    root=here.parent/'structural_p1_sta_01'/case
    data=read(here/prior/'inputs.json')
    data['files']['binary']=read(here/'tpu_full_01/input_0.json')['files']['binary']
    manifest=out/(name+'.json')
    write(manifest,data)
    with (out/(name+'.log')).open('x') as log:
        code=subprocess.run([sys.executable,'-B',here/'current_branch_repair.py',root,manifest,out/name],stdout=log,stderr=subprocess.STDOUT,timeout=3600).returncode
    rows[name]=dict(status='completed' if code==0 else 'error',code=code)
    if not code:rows[name].update(read(out/name/'completion.json'))
    write(out/'rows.json',rows)
write(out/'completion.json',dict(passed=all(r['code']==0 for r in rows.values()),rows=rows))
