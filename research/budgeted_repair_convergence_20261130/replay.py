"""The missing B arm, one sealed forward choice per native rejection."""
import time
from common import *
from routing import *

def replay(tag,folder):
    ctx=dev_context(tag);_,case,aug=historical(tag)
    native=read(PANEL/'direct_native'/tag/'completion.json')
    p=problem(ctx); load_original(p,case/'pool.json')
    route=run_dir(Path(native['observation']))/'routed.route'
    assert require_publication_proof(Path(native['observation'])) and sha(route)==native['route_sha256']
    keys=augment(p,route)
    manifest=read(HERE/'case_manifest.json')[tag]
    assert {str(n):sorted(rows) for n,rows in p.pool.items()}==manifest['augmented_pool']
    pick,active=selection(p,ctx,keys,'all')
    result=dict(selection=pick,active=active,scope='all damaged',status=pick['status'],observer_calls=0)
    if 'ids' not in pick:return result
    hits={}
    for receipt in [case/'completion.json',aug/'completion.json']:
        for arm in read(receipt)['rows'].values():
            for attempt in arm['attempts']:
                outcome=attempt.get('outcome')
                if outcome:hits[tuple(attempt.get('choice',attempt.get('pick'))['ids'])]=outcome
    path=folder/'candidate.route';p.emit(ctx,pick,path)
    def invoke(cmd,log):
        result['observer_calls']+=1
        with log.open('x') as f:subprocess.run(cmd,stdout=f,stderr=subprocess.STDOUT,check=True)
    ev=evaluate(ctx,path,pick['ids'],folder/'observation',invoke,hits.get(tuple(pick['ids'])))
    assert ev['axes']==pick['axes']
    return dict(result,status=ev['status'],outcome=ev)

def main():
    for tag,row in read(HERE/'case_manifest.json').items():
        file=HERE/'receipts/replay'/f'{tag}.json'
        if file.exists() or row.get('cohort')=='confirmation':continue
        start=time.monotonic(); folder=WORK/'replay'/tag
        if not row['root_verified']:result=dict(status='no_legal_root')
        elif read(PANEL/'direct_native'/tag/'completion.json')['status']=='accepted':result=dict(status='native_pass_selector_not_run')
        else:
            folder.mkdir(parents=True,exist_ok=False)
            result=replay(tag,folder)
        write(file,dict(result,case=tag,elapsed_s=time.monotonic()-start))
        print(tag,result['status'],flush=True)
if __name__=='__main__':main()
