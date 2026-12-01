"""Launch all distinct registered tasks, with isolated worker/observer directories."""
from concurrent.futures import ThreadPoolExecutor
import subprocess
from study import *

def jobs(mode):
    if mode=='tree':
        return [dict(mode=mode,case=tag,method=m,seed=None) for tag in E2 for m in ('T1','T2')]
    tasks=[]
    for tag,case in read(ROOT/'experiment1/selection_details.json').items():
        seen=set()
        for d in case['draws']:
            if mode=='A':
                if 'ids' not in d['pick']:continue
                key=tuple(d['pick']['ids'])
            else:
                key=(d['method'],tuple(d['active']))
            if key not in seen:
                seen.add(key)
                tasks.append(dict(mode=mode,case=tag,**{k:d[k] for k in ('method','seed','pick','active')}))
    return tasks

def directory(t):
    suffix='_'+str(t['seed']) if t['seed'] else ''
    return ROOT/'local'/t['mode']/t['case']/(t['method']+suffix)

def execute(t):
    folder=directory(t)
    if (folder/'measured.json').exists():
        assert read(folder/'measured.json')['status']!='execution_error'
        return
    folder.mkdir(parents=True,exist_ok=False)
    write(folder/'task.json',t)
    subprocess.run([sys.executable,'-B',ROOT/'supervise.py',folder/'task.json'],check=True)
    print(folder.relative_to(ROOT),read(folder/'measured.json')['status'],flush=True)
if __name__=='__main__':
    mode=sys.argv[1]
    with ThreadPoolExecutor(max_workers=6) as workers:
        list(workers.map(execute,jobs(mode)))
