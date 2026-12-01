"""Validate the sealed cohort and predeclare the paired comparisons."""
import datetime
from shared import *
from common import verify_runtime

def audit():
    checks={}
    def check(path,expected=None):
        path=Path(path)
        if str(path) not in checks:checks[str(path)]=sha(path)
        if expected and checks[str(path)]!=expected:raise ValueError(f'identity mismatch {path}')
    old=read(FROZEN/'confirmation_registration.json')
    verify_runtime()
    for name,h in old['source'].items():check(FROZEN/name,h)
    check(rt.OBSERVER.parent/'artifact_manifest.json',old['observer'])
    check(DEV/'supply_native_mask/build/bin/vpr',old['native_prefix'])
    binding=CORE/'runtime_v2/binding.json'
    v2=read(CORE/'experiment1/registration_v2.json')
    check(binding,v2['binding']);check(native_adapter(),v2['adapter'])
    for path,h in read(binding)['sha256'].items():check(path,h)
    proof=read(PANEL/'direct_native/mask_proof.json')
    check(PANEL/'direct_native/supply_sources.txt',proof['sources_sha256'])
    rows=[];pools={}
    for tag,m in INDEX.items():
        if m.get('cohort')!='confirmation' or m['root_status']!='damaged':continue
        hist=historical_arm(tag);ctx=context_for(tag)
        pool=read(hist/'pool_identity.json')
        assert pool==m['R_pool'] and pool['order']==ctx['order']==m['order']
        assert ctx['root']==m['root'] and ctx['scope']==m['scope'] and digest([ctx['root'],ctx['scope']])==pool['background']
        assert ctx['limits']==m['limits'] and ctx['CPD_s']==m['CPD_s']
        check(rt.run_dir(Path(ctx['source']))/'routed.route',ctx['root'])
        check(Path(ctx['source'])/'endpoint_vector.json',ctx['root_vector'])
        check(rt.run_dir(Path(ctx['source']))/'native_sta_frontier.jsonl')
        for kind in ('original','reduced'):
            for name,entry in ctx[kind]['files'].items():
                check(entry['path'],entry['sha256'])
                if kind=='original':assert entry['sha256']==m['root_inputs'][name]
            cache=ctx[kind]['full_graph_cache'];d=Path(cache['path'])
            check(d/'completion.json',cache['completion_sha256'])
            parent=Path(read(d/'completion.json')['parent_cache'])
            for directory in (parent,d):
                for name,h in read(directory/'completion.json')['payload_sha256'].items():check(directory/name,h)
        assert ctx['reduced']['files']['graph']['sha256']==old['reduced']
        check(hist/'pool_identity.json');check(hist/'run.json')
        n0=read(FROZEN/'receipts/confirmation'/tag/'N0.json')
        prefix=n0['last_failure']
        ok=bool(pool['native'])
        if ok:
            prefix2=read(hist/'last_failure.json')
            assert prefix['physical'] and prefix['route_sha256']==prefix2['route_sha256']
            check(prefix2['route'],prefix2['route_sha256'])
            assert rt.require_publication_proof(hist/'native_0/observation')
            check(hist/'selected.route',read(hist/'incumbent.json')['route_sha256'])
        else:assert n0['termination_reason']=='native_transaction_failed_no_candidate'
        pools[tag]=dict(pool=pool,native_sha=prefix.get('route_sha256'),ctx_sha=sha(hist/'run.json'),active=m['R_selection']['active'] if ok else None)
        rows.append(dict(case=tag,eligible=int(ok),reason='complete native and matched pool' if ok else 'no complete native transaction',K=len(pools[tag]['active']) if ok else None,order=ctx['order'],root=ctx['root'],limits=ctx['limits'],CPD_s=ctx['CPD_s'],placement=m['generated_placement_sha256'],packing=ctx['original']['files']['packed']['sha256'],pool_digest=digest(pool)))
    assert len(rows)==5
    return checks,pools,rows
if __name__=='__main__':
    try:checks,pools,rows=audit()
    except Exception as exc:
        write(HOME_DIR/'audit_error.json',dict(reason=repr(exc)));raise
    if (HOME_DIR/'registration.json').exists():
        assert read(HOME_DIR/'candidate_pool_manifest.json')==pools
        assert read(HOME_DIR/'input_audit.json')==checks
    else:
        write(HOME_DIR/'input_audit.json',checks);write(HOME_DIR/'candidate_pool_manifest.json',pools)
        csv_write(HOME_DIR/'case_manifest.csv',rows)
        write(HOME_DIR/'method_manifest.json',dict(M1='frozen direct: any candidate strictly improves any actually exceeded W/SB/CB axis against native',M2='same K, descending maximum root raw setup criticality among damaged pins then increasing net ID; no candidate features',M3='all damaged nets',selector='same forward_select.select in frozen order; zero-weight native prefix, regenerate and check each topology ID, one selection, private fresh observation, stop at first pass or failure',budget_s=600,randomness='no new seeds or randomized search'))
        write(HOME_DIR/'registration.json',dict(title='Held-out mechanism confirmation on the previously frozen seed cohort',base='41431942410c7c094309c04649f92c88d8e511f2',frozen='4adfe8712ba8cd894fb970fa26961c348b34f4ac',utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),files={f:sha(HOME_DIR/f) for f in ['input_audit.json','case_manifest.csv','candidate_pool_manifest.json','method_manifest.json','hypotheses.md','worker.py','launch.py','shared.py']},acceptance='complete sink and RR edge/switch/capacity audit, VPR FULL, fresh endpoint vectors, W/SB/CB <= registered limits, CPD <= root and no worsening negative hold; record setup/hold changes',denominators='all five damaged roots; paired comparisons only with complete common native tree'))
