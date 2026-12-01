import subprocess
from concurrent.futures import ThreadPoolExecutor
from common_m4 import *
import supervise

def run(task):
    mode, tag, method = task
    folder = PROJECT/'local'/mode/tag/method
    folder.mkdir(parents=True,exist_ok=False)
    write(folder/'task.json',dict(mode=mode,case=tag,method=method))
    subprocess.run([sys.executable,'-B',__file__,folder/'task.json'],check=True)

if __name__ == '__main__':
    if len(sys.argv)>1:
        supervise.ROOT=HERE
        supervise.main(Path(sys.argv[1]))
    else:
        reg=read(HERE/'registration.json')
        for name,value in reg['files'].items():
            assert sha(HERE/name)==value,name
        tasks=[(mode,tag,method) for mode in ('B','A') for tag in CASES for method in ('M1','M2','M3','M4')]
        with ThreadPoolExecutor(max_workers=8) as pool:
            list(pool.map(run,tasks))
