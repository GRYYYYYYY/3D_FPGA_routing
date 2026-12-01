"""Verify raw paths and selection/observation provenance before registering."""
from collections import Counter
import csv
from study import *

def audit():
    hashes={}
    def check(path,expected=None):
        path=Path(path)
        if str(path) not in hashes:
            hashes[str(path)]=sha(path)
        if expected:
            assert hashes[str(path)]==expected, path
    for file in ('algorithm_spec.md','NEXT_RESEARCH_DECISION.md','attribution_matrix.csv','independent_runs.csv',
                 'confirmation_results.csv','confirmation_registration.json','receipts/final_audit.json','case_manifest.json'):
        check(FROZEN/file)
    assert read(FROZEN/'receipts/final_audit.json')['passed']
    for file in (FROZEN/'receipts/confirmation').glob('*/*.json'):
        check(file)
        r=read(file)
        for e in ('returned','last_failure'):
            if r.get(e) and r[e].get('route'):
                check(r[e]['route'],r[e]['route_sha256'])
    mask=PANEL/'direct_native/mask_proof.json'
    check(mask)
    proof=read(mask)
    check(PANEL/'direct_native/supply_sources.txt',proof['sources_sha256'])
    for side in ('original','reduced'):
        a=proof[side]
        check(a['cache_completion'],a['cache_completion_sha256'])
    rows={}
    attr=list(csv.DictReader((FROZEN/'attribution_matrix.csv').open()))
    independent=list(csv.DictReader((FROZEN/'independent_runs.csv').open()))
    for tag in dict.fromkeys(E1+E2):
        ctx,p,keys=load_pool(tag)
        _,poolfile,nroute=inputs(tag)
        m=INDEX[tag]
        for cfg in ('original','reduced'):
            for v in ctx[cfg]['files'].values():check(v['path'],v['sha256'])
        check(poolfile,m['original_pool_sha256'])
        check(nroute)
        check(p.root_file,ctx['root'])
        check(Path(ctx['source'])/'endpoint_vector.json',ctx['root_vector'])
        check(rt.run_dir(Path(ctx['source']))/'native_sta_frontier.jsonl')
        for name in ('source','augmented_evidence','native'):
            check(DATA/m[name])
        terminals={}
        for method in (('R','B') if tag in E1 else ('R',)):
            hist=ARCHIVE/'runs/development'/tag/method
            choice=read(hist/'choice.json')
            e=read(hist/('incumbent.json' if method=='R' else 'last_failure.json'))
            same=[a for a in attr if a['case']==tag and a['arm']==('C' if method=='R' else 'B')][0]
            assert set(choice['active'])==set(rt.json.loads(same['active_nets']))
            assert [keys[n] for n in ctx['order']]==[choice['keys'][str(n)] for n in ctx['order']]
            assert all(k in p.pool[n] for n,k in zip(ctx['order'],choice['pick']['ids']))
            assert rt.read(hist/'observation/completion.json')['passed']
            assert rt.require_publication_proof(hist/'observation')
            check(e['route'],e['route_sha256'])
            check(hist/'selected.route',e['route_sha256'])
            check(hist/'choice.json')
            assert any(row['case']==tag and row['method']==method and row['phase']=='development' for row in independent)
            terminals[method]=dict(route_sha256=e['route_sha256'],axes=e['axes'],CPD_ns=e['CPD_ns'],
                                   choice=choice['pick']['ids'],active=choice['active'],status=e['status'])
        tree_stats={}
        for n,k in keys.items():
            t=p.pool[n][k]['tree']
            refs=Counter(v for pin in t['sinks'] for v in branch(t,pin))
            tree_stats[n]=dict(sinks=len(t['sinks']),shared_edges=sum(q>1 for q in refs.values()),
                               axes=p.resources(t),native_id=k)
        rows[tag]=dict(pool=str(poolfile),native_route=str(nroute),original_sha=m['original_pool_sha256'],
                       augmented_sha=m['augmented_pool_digest'],original_ids=m['original_pool'],augmented_ids=m['augmented_pool'],
                       context=ctx,native_topology=tree_stats,archive=terminals)
    return dict(files=hashes,cases=rows)
if __name__=='__main__':
    result=audit()
    out=ROOT/'input_audit.json'
    if out.exists():
        fresh=rt.json.loads(rt.json.dumps(result))
        def normalized(record):
            # Baseline tracked files also exist in a new worktree. Raw data paths
            # elsewhere remain absolute because the original seals bind them.
            part='/research/'+FROZEN.name+'/'
            record['files']={(k.split(part)[-1] if part in k and '/runs/' not in k.split(part)[-1] else k):v
                             for k,v in record['files'].items()}
            return record
        assert normalized(fresh)==normalized(read(out))
    else:write(out,result)
