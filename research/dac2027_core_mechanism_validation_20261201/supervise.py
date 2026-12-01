"""A separate Linux child subreaper for each timed worker, including nested setsid."""
import ctypes
import resource
import subprocess
import threading
import time
from study import *
from deadline import collect_orphans

def monitor(folder,done,intervals):
    # Observe line-buffered VPR messages. Interval spans both marker arrival times.
    logs=['observation','native_0/observation']
    offsets={k:0 for k in logs}
    before={}; starts={}
    while not done.is_set():
        for name in logs:
            file=folder/name/'runs/state/stdout.log'
            if not file.is_file():continue
            with file.open('rb') as f:
                f.seek(offsets[name]); chunk=f.read()
                cut=chunk.rfind(b'\n')+1
                offsets[name]+=cut
            now=time.monotonic()
            for line in chunk[:cut].splitlines():
                if b'Checking to ensure routing is legal...' in line:
                    starts[name]=(before.get(name,now),now)
                if b'Completed routing consistency check successfully' in line and name in starts:
                    l,h=starts[name]
                    intervals[name]=[max(0,before.get(name,now)-h),now-l]
            before[name]=now
        done.wait(.02)

def main(specfile):
    spec=read(specfile)
    folder=specfile.parent
    assert ctypes.CDLL(None).prctl(36,1,0,0,0)==0
    start=time.monotonic()
    write(folder/'spec.json',dict(spec,start=start))
    env=dict(os.environ,OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',
             PYTHONDONTWRITEBYTECODE='1',LD_PRELOAD='/usr/libexec/coreutils/libstdbuf.so',_STDBUF_O='L')
    done=threading.Event();intervals={}
    thread=threading.Thread(target=monitor,args=(folder,done,intervals));thread.start()
    with (folder/'worker.log').open('x') as log:
        proc=subprocess.Popen([sys.executable,'-B',ROOT/'worker.py',folder],env=env,stdout=log,stderr=subprocess.STDOUT)
        try:code=proc.wait(timeout=max(.001,600-(time.monotonic()-start)))
        except subprocess.TimeoutExpired:proc.kill();proc.wait();code=None
    collect_orphans();done.set();thread.join()
    cpu=resource.getrusage(resource.RUSAGE_CHILDREN)
    result=read(folder/'outcome.json') if code==0 else dict(status='timeout' if code is None else 'execution_error')
    result.update(wall_s=time.monotonic()-start,user_s=cpu.ru_utime,system_s=cpu.ru_stime,FULL_log_interval_s=intervals)
    write(folder/'measured.json',result)
    if code not in (0,None):raise RuntimeError(folder/'worker.log')
if __name__=='__main__':main(Path(sys.argv[1]))
