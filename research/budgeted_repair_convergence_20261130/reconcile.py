"""Build the evidence index before new routing runs."""
from common import *

def summarize(role,path,scope):
    status=role['status']
    attempts=role['attempts']
    outcomes=[r['outcome'] for r in attempts if 'outcome' in r]
    valid=[o for o in outcomes if o['status']=='accepted']
    rejected=[o for o in outcomes if o['status']!='accepted']
    def record(o):
        if not o:return None
        return {k:o.get(k) for k in ('status','sha256','axes','CPD_ns','endpoint')} | {'observation':relative(o['observation'])}
    return dict(recovery_status='recovered' if valid else 'unrecovered',termination_reason=status,
        execution='timeout' if status=='case_timeout' else 'error' if status=='error' else 'completed',
        best_feasible_evaluation_id=relative(valid[0]['observation']) if valid else None,improvement_status='not_attempted',
        incumbent_available=bool(valid),first_feasible_evaluation_id=relative(valid[0]['observation']) if valid else None,
        returned=record(valid[0]) if valid else None,last_rejection=record(rejected[-1]) if rejected else None,
        physical='verified' if outcomes else None,resource=True if outcomes else False if status=='resource_rejected' else None,
        timing=bool(valid) if outcomes else None,attempts=len(attempts),timing_rejections=len(rejected),
        infeasibility_scope=scope if status=='infeasible_in_finite_pool' else None,source=relative(path),
        improvement_attempted=False,first_feasible_elapsed_wall_s=None,total_elapsed_wall_s=None,optimality_proved=False)

def main():
    verify_runtime()
    reg=read(PANEL/'registration.json')
    manifests={}; results={}; table=[]
    for tag,entry in read(PANEL/'supply/rows.json').items():
        run=Path(entry['input_run']); m=read(run/'manifest.json')
        assert sha(run/'manifest.json')==reg['root_manifests'][str(run/'manifest.json')]
        row=manifests[tag]=dict(tags=m['tags'],source=relative(run/'manifest.json'),root_execution=m['status'],
            root_verified=entry['status']=='completed',damage=None,root_timeout_s=m['timeout_seconds'],
            shared_inputs={relative(k):v['sha256'] for k,v in m['shared_inputs'].items()},private_inputs=m['private_input_sha256'])
        r=results[tag]=dict(root_status=m['status'])
        if not row['root_verified']:
            r.update(execution='not_run',reason=entry['status']);table.append([tag,m['status'],*['—']*5]);continue
        _,case,aug=historical(tag)
        nr=PANEL/'direct_native'/tag; native=read(nr/'completion.json')
        cfg=read(PANEL/'supply'/tag/'inputs.json'); obs=read(nr/'input.json')
        spec=read(case/'registration.json'); opts={n:sorted(items) for n,items in read(case/'pool.json').items()}
        keys=native_ids(tag)
        raw=read(case/'completion.json')
        row.update(damage=spec['scope'],order=spec['order'],root_inputs=identities(cfg),reduced_inputs=identities(obs),
            analysis=obs['analysis_arguments'],constraints_sha256=read(Path(entry['root'])/'endpoint_vector.json')['constraints_sha256'],
            budgets=spec['limits'],CPD_s=spec['CPD_s'],hold='zero newly/worsened violating hold endpoints under frozen comparison',
            original_pool=opts,original_pool_sha256=sha(case/'pool.json'),native_trees=keys,
            augmented_pool={n:sorted(set(ids+[keys[n]])) for n,ids in opts.items()},fixed_background=digest([spec['root'],spec['scope']]),
            background_definition='unchanged root traces outside damaged net IDs; retained branches inside damaged nets',
            observer_package=sha(OBSERVER.parent/'artifact_manifest.json'),source=relative(case/'registration.json'),
            root_manifest=relative(run/'manifest.json'),root_observation=relative(entry['root']),native=relative(nr/'completion.json'))
        r['native']={k:v for k,v in native.items() if k!='observation'}
        for arm,role in raw['rows'].items():r[arm]=summarize(role,case/'completion.json','original all nets')
        if native['status']!='accepted':
            a=read(aug/'completion.json');scope=read(aug/'scope.json')
            row.update(augmented_pool_digest=digest(row['augmented_pool']),active=scope['active_nets'],augmented_evidence=relative(aug/'completion.json'))
            assert scope['augmented_pool_count']==sum(map(len,row['augmented_pool'].values()))
            for arm,role in a['rows'].items():r[arm]=summarize(role,aug/'completion.json',arm)
        if tag=='clstm_like.small_s25':
            r['original_execution_error']=read(PANEL/'deficit/rows.json')[tag]
            r['original_receipt']=relative(PANEL/'deficit/completion.json')
            r['original_error_detail']=relative(PANEL/'deficit'/tag/'error.txt')
            row['superseding_receipt']=relative(RETRY/'completion.json')
        r['expansion']=read(PANEL/'expansion/rows.json')[tag]
        table.append([tag,m['status'],native['status'],*[r[k]['termination_reason'] if k in r else 'native pass' for k in ('forward','exact','restricted_forward','augmented_exact')]])
    write(HERE/'case_manifest.json',manifests);write(HERE/'results_reconciled.json',results)
    lines=['# P0 historical reconciliation','','Quarter of SB sites disabled, CB supply unchanged. Nine damaged legal roots out of fifteen registered. Native accepted one. The other eight exceeded CB. Historical original forward accepted six and original exact seven. Native followed by restricted augmented forward or restricted exact recovered eight. Full augmented exact ran on eight and accepted five. Shared observations and unequal deadlines preclude independent timing.','','| Case | Root | Native | Original forward | Original exact | Restricted forward | Full augmented exact |','|---|---|---|---|---|---|---|']
    lines+=['| '+' | '.join(map(str,r))+' |' for r in table]
    lines+=['','CLSTM25 retained its original missing-template error. The bound retry accepted the restricted route at 6.557101084325723 ns and recorded seventeen full-scope timing rejections followed by timeout. Robot21 original exact accepted evaluation 20. TPU25 exhausted the resource model in both pools and in the tested owner expansion.','', 'Historical first-solution wall times are unknown. Endpoint differences and last rejected candidates are indexed in results_reconciled.json.']
    (HERE/'RESULTS_RECONCILED.md').write_text('\n'.join(lines)+'\n')

if __name__=='__main__':main()
