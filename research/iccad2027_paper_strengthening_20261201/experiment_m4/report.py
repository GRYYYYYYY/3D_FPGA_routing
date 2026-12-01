"""Reassess physical and timing witnesses and export one row per independent arm."""
import csv
import re
from common_m4 import *


def read_csv(path):
    with path.open() as stream:
        return list(csv.DictReader(stream))


def aggregate(output):
    rows, rankings, receipts, runs = [], {}, {}, {}
    log_ids = set()
    registered = read(HERE/'registration.json')
    assert sha(DEV/'forward_select.py') == registered['forward_source']
    for name,h in registered['files'].items():
        assert sha(HERE/name) == h
    dev = read_csv(CORE/'experiment1/results.csv')
    held = read_csv(HELD/'results.csv')
    for tag in CASES:
        ctx, expected, _, route = case(tag)
        for method in ('M1','M2','M3','M4'):
            for mode in ('A','B'):
                arm = PROJECT/'local'/mode/tag/method
                label = '_'.join((tag,method,mode))
                path = arm/'measured.json'
                data = read(path)
                runs[label] = dict(path=str(path),sha256=sha(path))
                row = dict(case=tag,mode=mode,method=method,status=data['status'],
                           wall_s=data['wall_s'],user_s=data['user_s'],system_s=data['system_s'])
                rows.append(row)
                if data['status'] in ('execution_error','timeout'):
                    continue
                assert data['wall_s'] <= 600 and data['pool_digest'] == digest(expected['augmented'])
                obs = data['observations']
                row.update(K=len(data['active']),damaged=len(ctx['order']),active=data['active'],
                           changed=len(data['changed']) if 'ids' in data['pick'] else None,
                           changed_trees=data['changed'],checks=data['pick']['work']['capacity_checks'],
                           first_s=data['first_s'] if mode=='B' else None, fresh_observations=len(obs),
                           CPD_limit_ns=ctx['CPD_s']*1e9,**data['phases'])
                row.update({'budget_'+k:v for k,v in ctx['limits'].items()})
                row.update({'native_'+k:v for k,v in data['native_use'].items()})
                if mode=='B':
                    assert obs[0]['route_sha256']==sha(route)
                assert len(obs)==int(mode=='B')+int('ids' in data['pick'])
                for i,rec in enumerate(obs):
                    assert rec['evaluation_id'] not in log_ids and all(rec['checks'].values())
                    log_ids.add(rec['evaluation_id'])
                    routed=Path(rec['route'])
                    assert routed.is_relative_to(arm) and sha(routed)==rec['route_sha256']
                    obsdir=routed.parents[2]
                    cfg=read(read(obsdir/'registration.json')['input_config'])
                    current=rt.assess(ctx,cfg,rec['ids'],obsdir,'fresh')
                    assert all(rec[k]==v for k,v in current.items())
                    assert all(sha(p)==v for p,v in rec['paths'].items())
                    log=(routed.parent/'stdout.log').read_text()
                    lower=float(re.search(r'non-configurable edges are legal took ([.0-9]+)',log)[1])
                    upper=float(re.search(r'The entire flow of VPR took ([.0-9]+)',log)[1])
                    rec['FULL_s_bounds']=[max(0,lower-.005),upper+.005]
                    role='prefix' if mode=='B' and i==0 else 'selected'
                    rec['role']=role
                    row.update({role+'_observation_s':rec['observation_s'],role+'_STA_s':rec['STA_s'],
                                role+'_FULL_bounds_s':rec['FULL_s_bounds']})
                if 'ids' in data['pick']:
                    final=obs[-1]
                    assert final['ids']==data['pick']['ids'] and final['route_sha256']==sha(arm/'selected.route')
                    row.update(route_sha256=final['route_sha256'],CPD_ns=final['CPD_ns'],reason=','.join(final['rejected']),
                               **final['axes'],**final['endpoint'])
                else:
                    row['reason']='stuck at '+str(data['pick']['blocked_net'])
                if method != 'M4':
                    if tag in E1:
                        alias={'M1':'D1','M2':'D2critical','M3':'D4'}[method]
                        prior=next(r for r in dev if r['case']==tag and r['mode']=='B' and r['method']==alias)
                    else:
                        prior=next(r for r in held if r['case']==tag and r['method']==method)
                    assert prior['status']==data['status'] and prior['route_sha256']==row.get('route_sha256',''),label
                if method=='M4':
                    assert all(set(keys)==set(expected['augmented'][n]) for n,keys in data['ranks'].items())
                    assert set(data['ranks'])==set(expected['augmented'])
                    rankings[label]=dict(deficits=data['deficits'],all_tree_keys=data['ranks'],selected=data['pick'])
                receipts[label]=obs
            a,b=rows[-2:]
            assert (a['status'],a.get('route_sha256'))==(b['status'],b.get('route_sha256'))
    for label,rec in receipts.items():
        write(output/'sta_receipts'/(label+'.json'), rec)
    csv_write(output/'results.csv',rows)
    write(output/'candidate_rankings.json',rankings)
    write(output/'verification.json',dict(inputs=registered['files'],runs=runs,distinct_observations=len(log_ids),
          matched_archived_controls=sum(r['method']!='M4' and r['status'] not in ('execution_error','timeout') for r in rows)))
if __name__=='__main__':
    dest=Path(sys.argv[1]) if len(sys.argv)>1 else HERE
    dest.mkdir(parents=True,exist_ok=True)
    aggregate(dest)
