"""Verify the published denominators, frozen identities, gates and measured costs."""
import csv
import datetime
from pathlib import Path
from common import *

def finish():
    start=datetime.datetime.now(datetime.timezone.utc)
    spec=read(HERE/'confirmation_registration.json')
    assert all(sha(HERE/k)==v for k,v in spec['source'].items())
    roots={r['case']:read(HERE/'receipts/roots'/(r['case']+'.json')) for r in spec['cases']}
    assert len(roots)==10
    replay=[read(p) for p in sorted((HERE/'receipts/replay').glob('*.json'))]
    assert len(replay)==15 and sum(r.get('observer_calls',0) for r in replay)<=8
    all_runs=[];launch_evidence={}
    for phase in ('development','calibration_0.5','calibration_2','confirmation'):
        for p in sorted((HERE/'receipts'/phase).glob('*/*.json')):
            r=read(p);all_runs.append(r)
            folder=WORK/phase/r['case']/r['method']
            r['native_materialization_audits']=len(list(folder.glob('native_*/audit/analysis.json')))
            r['candidate_evaluation_ids']=[relative(q.parents[2]) for q in sorted(folder.rglob('observation/runs/state/manifest.json')) if read(q).get('process_group_id')]
            assert len(set(r['candidate_evaluation_ids']))==r['candidate_FULL']
            run_info=read(folder/'run.json')
            events=[json.loads(line) for line in (folder/'events.jsonl').read_text().splitlines()]
            attempts=[]
            for i,e in enumerate(events):
                if e['kind']!='native':continue
                end=next((item for item in events[i+1:] if item['kind']=='outcome'),None)
                attempts.append(dict(weight=e['weight'],start_s=e['at']-run_info['start'],
                    end_s=end['at']-run_info['start'] if end else None,status=end['status'] if end else 'interrupted'))
            launch_evidence[str(p.relative_to(HERE))]=dict(candidate_evaluation_ids=r['candidate_evaluation_ids'],
                native_materialization_audits=r['native_materialization_audits'],native_attempt_timeline=attempts,
                relative_events=[{k:v for k,v in e.items() if k!='at'}|{'elapsed_s':e['at']-run_info['start']} for e in events])
            if r['returned']:
                ret=r['returned'];assert ret['physical'] and ret['timing'] and not ret['rejected']
                assert sha(ret['route'])==ret['route_sha256']
                ctx=read(WORK/phase/r['case']/r['method']/'run.json')['ctx']
                assert all(ret['axes'][k]<=v for k,v in ctx['limits'].items()) and ret['endpoint']['hold_violation_regressions']==0
                assert ret['first_feasible_elapsed_wall_s']<=600 and ret['evaluation_mode']=='fresh'
                assert read(Path(ret['route']).parents[2]/'endpoint_vector.json')['cpd_s']<=ctx['CPD_s']
            assert r['total_elapsed_wall_s']<=605
            assert r['candidate_FULL']==r['candidate_STA']
    def counts(phase,method):
        rows=[r for r in all_runs if r['phase']==phase and r['method']==method]
        times=[r['first_feasible_elapsed_wall_s'] for r in rows if r['incumbent_available']]
        return dict(attempted=len(rows),accepted=len(times),full=sum(r['candidate_FULL'] for r in rows),
            first_feasible_range_s=[min(times),max(times)] if times else None,total_s=sum(r['total_elapsed_wall_s'] for r in rows))
    methods={m:counts('confirmation',m) for m in ('N0','N1','R')}
    damaged=sum(r['status']=='damaged' for r in roots.values())
    assert all(r['attempted']==damaged for r in methods.values())
    dev=counts('development','R');assert dev['attempted']==9 and counts('development','B')['attempted']==2
    historical=read(HERE/'results_reconciled.json')
    returned_matches=[]
    for row in all_runs:
        if row['phase']!='development' or row['method']!='R' or not row['returned']:continue
        old=historical[row['case']]
        expected=old['native']['route_sha256'] if old['native']['status']=='accepted' else old['restricted_forward']['returned']['sha256']
        assert row['returned']['route_sha256']==expected
        returned_matches.append(row['case'])
    for tag,r in roots.items():
        if r['status']=='damaged':
            for method in methods:
                inputs=read(WORK/'confirmation'/tag/method/'run.json')
                assert inputs['ctx']==r['ctx']
    cases=read(HERE/'case_manifest.json')
    for row in spec['cases']:
        tag=row['case'];root=roots[tag];ctx=root.get('ctx',{})
        c=dict(cohort='confirmation',case=tag,circuit=row['circuit'],seed=row['seed'],placement='p0',
            root_verified=root['status'] in ('damaged','intact'),root_status=root['status'],registration=row,
            source=f'receipts/roots/{tag}.json',methods={})
        if ctx:
            c.update(root=ctx['root'],root_inputs=identities(ctx['original']),reduced_graph=ctx['reduced']['files']['graph'],
                constraints_sha256=read(Path(ctx['source'])/'endpoint_vector.json')['constraints_sha256'],
                analysis=ctx['reduced']['analysis_arguments'],scope=ctx['scope'],order=ctx['order'],limits=ctx['limits'],
                CPD_s=ctx['CPD_s'],fixed_background=digest([ctx['root'],ctx['scope']]),observer=spec['observer'])
        for method in row['methods']:
            p=HERE/'receipts/confirmation'/tag/(method+'.json')
            if p.exists():
                c['methods'][method]=str(p.relative_to(HERE))
        pool=WORK/'confirmation'/tag/'R/pool_identity.json'
        if pool.exists():c['R_pool']=read(pool)
        cases[tag]=c
    write(HERE/'case_manifest.json',cases)
    cost=dict(fixed_pool_replay_s=sum(r['elapsed_s'] for r in replay),tpu25_diagnosis_s=read(HERE/'receipts/tpu25_footprints.json')['elapsed_s'],
        compile_s=read(HERE/'receipts/cb_build.json')['compile_seconds'],methods_s=sum(r['total_elapsed_wall_s'] for r in all_runs),
        roots_and_common_preparation_s=sum(r['total_elapsed_wall_s'] for r in roots.values()))
    assert sum(cost.values())<86400
    seconds_since_worktree=(start-datetime.datetime.fromisoformat(spec['protocol']['workspace_created_utc'])).total_seconds()
    # A deliberately loose ceiling also covers read-only checks during other runs.
    session_upper_bound=seconds_since_worktree+sum(cost.values())
    statuses={k:sum(r['status']==k for r in roots.values()) for k in sorted({r['status'] for r in roots.values()})}
    write(HERE/'receipts/launch_evidence.json',launch_evidence)
    write(HERE/'receipts/final_audit.json',dict(verified_utc=start.isoformat(),passed=True,base=spec['protocol']['base'],
        roots=statuses,registered=len(roots),damaged=damaged,methods=methods,development_R=dev,development_route_hash_matches=returned_matches,development_B=counts('development','B'),
        cost=cost,session_span_s=seconds_since_worktree,conservative_session_plus_experiments_s=session_upper_bound,measured_experiment_wall_s=sum(cost.values()),full_candidates=sum(r['candidate_FULL'] for r in all_runs),
        physical_audits=sum(r['physical_audits'] for r in all_runs),CPU_user_s=sum(r['cpu_user_s'] for r in all_runs),
        CPU_system_s=sum(r['cpu_system_s'] for r in all_runs),method_rows=len(all_runs)))
if __name__=='__main__':finish()
