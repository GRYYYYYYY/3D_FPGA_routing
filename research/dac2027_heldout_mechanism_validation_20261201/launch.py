from concurrent.futures import ThreadPoolExecutor
import subprocess
from shared import *
import supervise
def run(pair):
    tag,method=pair
    d=HOME_DIR/'local'/tag/method
    d.mkdir(parents=True,exist_ok=False)
    write(d/'task.json',dict(case=tag,method=method))
    subprocess.run([sys.executable,'-B',__file__,d/'task.json'],check=True)
if __name__=='__main__':
    if len(sys.argv)>1:
        supervise.ROOT=HOME_DIR
        supervise.main(Path(sys.argv[1]))
    else:
        reg=read(HOME_DIR/'registration.json')
        assert all(sha(HOME_DIR/k)==v for k,v in reg['files'].items())
        tasks=[(t,m) for t,r in read(HOME_DIR/'candidate_pool_manifest.json').items() if r['active'] for m in ('M1','M2','M3')]
        with ThreadPoolExecutor(max_workers=6) as pool:list(pool.map(run,tasks))
