"""Expose actual evaluator and search work for each current-state decision."""
from collections import Counter
import json
from pathlib import Path

def details(flow, resource, timing):
    def read(path):return json.loads(path.read_text())
    rows=[]
    cum=Counter()
    for phase,entries in [('resource',resource),('timing',timing)]:
        for e in entries:
            roles=[]
            if phase=='resource':
                tx=Path(e['transaction'])
                recs=e['roles']
                selected=e.get('accepted_role')
            else:
                selected='current_group' if e['accepted'] else None
                rd=flow/'timing'/f"round_{e['round']:03d}"
                index=len([r for r in rows if r['phase']=='timing' and r['round']==e['round']])+1
                tx=rd/f'proposal_{index:02d}'/'transaction'
                if not tx.exists() and 'evaluation' in e:tx=Path(e['evaluation']).parent
                recs={'current_group':e}
            for name,rec in recs.items():
                if phase=='timing':
                    reason=rec['reason']
                else:
                    reason=rec.get('policies',{}).get('resources_under_timing',{}).get('reason',rec.get('reason',rec.get('status')))
                m=dict(role=name,status=rec.get('status',reason),reason=reason,accepted=name==selected)
                used_cache=bool(rec.get('native_reused') or rec.get('reused_native') or (tx/(name+'_native_reuse.json')).exists())
                audit=tx/(name+'_audit/analysis.json')
                observed=Path(rec['evaluation']).parent/(name+'_audit/analysis.json') if 'evaluation' in rec else None
                if not audit.exists() and observed and observed.exists():audit=observed
                if audit.exists():
                    a=read(audit)
                    q=a['queries'];ps=a.get('attempts',[])
                    stats=Counter(queries=len(q),pressure_attempts=len(ps),pressure_retries=max(0,len(ps)-len(q)),heap_pushes=sum(v.get('pushes',0) for v in q),heap_pops=sum(v.get('pops',0) for v in q))
                    log=tx/name/'runs/state/joint_native.log'
                    if log.exists():
                        with log.open() as inp:stats['net_releases']=sum(l.startswith(('DOMAIN_RELEASE ','COST_RELEASE ')) for l in inp)
                    m.update(audit=str(audit),native_cache_hit=used_cache,work=dict(stats),native_core_s=a.get('native_transaction_seconds'),audit_and_serialization_s=a.get('audit_and_serialization_seconds'))
                    if not used_cache:cum.update(stats)
                    if phase=='resource' and name=='reuse_off' and 'reuse_on' in recs:cum['group_fallbacks']+=1
                roles.append(m)
            rows.append(dict(phase=phase,round=e['round'],rank=e.get('candidate_rank'),proposal=e.get('proposal'),accepted_role=selected,state=e.get('current_state',e.get('before_state')),roles=roles,work_to_decision=dict(cum),accepted_elapsed_postroot_s=e.get('elapsed_postroot_s')))
    return rows
