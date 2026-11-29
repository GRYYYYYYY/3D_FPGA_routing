"""Export all registered cases. Null timing and censored outcomes stay explicit."""
import csv
from common import *

def csv_file(name,rows):
    fields=list(dict.fromkeys(k for row in rows for k in row))
    with (HERE/name).open('w',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=fields,lineterminator="\n");writer.writeheader()
        for row in rows:writer.writerow({k:(json.dumps(v,separators=(',',':')) if isinstance(v,(list,dict)) else v) for k,v in row.items()})

def attribution():
    cases=read(HERE/'case_manifest.json');old=read(HERE/'results_reconciled.json');matrix=[]
    for tag in old:
        c=cases[tag];r=old[tag];b=read(HERE/'receipts/replay'/f'{tag}.json')
        for arm,pool,scope,selector,role in [('A','original','all','forward','forward'),('B','augmented','all','forward',None),
              ('C','augmented','deficit','forward','restricted_forward'),('D','augmented','all','exact','augmented_exact'),
              ('E','augmented','conflicting owners','conflict repair','expansion')]:
            x=dict(case=tag,arm=arm,pool=pool,scope=scope,selector=selector,execution='not_run',status=None,returned_source=None,
                signature=None,active_nets=None,fixed_native=None,tree_options_digest=None,observation=None,contribution=None)
            if not c['root_verified']:x['status']=r['root_status']
            elif r['native']['status']=='accepted':
                x.update(status='native_pass',returned_source='native prefix')
            elif arm=='E' and tag!='tpu_like.small.os_s25':x.update(status='not_triggered')
            else:
                allnets=c['order'];active=c['active'] if arm=='C' else allnets
                fixed={str(n):c['native_trees'][str(n)] for n in allnets if n not in active}
                options=c[pool+'_pool'];x.update(execution='replay' if arm=='B' else 'historical',
                    active_nets=active,fixed_native=fixed,tree_options_digest=digest({n:[fixed[n]] if n in fixed else rows for n,rows in options.items()}))
                if arm=='B':
                    ev=b.get('outcome',{});x.update(status=b['status'],signature=ev.get('evaluation_signature'),
                        observation=ev.get('reused_from_evaluation_id') or ev.get('evaluation_id'))
                elif arm=='E':
                    x.update(status=r[role]['status'],observation=relative(PANEL/'expansion'/tag/'choice.json'),
                        active_nets=c['active'],fixed_native='successive locked subsets, through full relaxation')
                else:
                    ev=r[role];final=ev['returned'] or ev['last_rejection'] or {}
                    x.update(status=ev['termination_reason'],observation=final.get('observation') or ev['source'])
                if x['status']=='accepted':x['returned_source']=selector
                if arm=='B' and x['status']=='accepted':
                    orig=r['forward']['returned'];ev=b['outcome']
                    x['contribution']=f"accepted wire delta vs A {ev['axes']['wirelength']-orig['axes']['wirelength']}" if orig else 'added recovery'
                elif arm=='B' and tag=='clstm_like.small_s25':x['contribution']='resource-feasible tuple, CPD rejected'
                elif arm=='C' and b['status']=='envelope_rejected' and x['status']=='accepted':x['contribution']='scope changes first choice to timing accept'
                elif arm=='D':x['contribution']='no added full-scope recovery over B'
                elif arm=='E':x['contribution']='full finite resource model infeasible'
            matrix.append(x)
    csv_file('attribution_matrix.csv',matrix)

def results():
    csvrows=[]
    launches=HERE/'receipts/launch_evidence.json'
    extras=read(launches) if launches.exists() else {}
    for directory in sorted((HERE/'receipts').iterdir()):
        if directory.name not in ('development','confirmation') and not directory.name.startswith('calibration_'):continue
        for path in sorted(directory.glob('*/*.json')):
            r=read(path) | extras.get(str(path.relative_to(HERE)),{});ret=r['returned'] or {}
            csvrows.append({k:v for k,v in r.items() if k not in ('returned','last_failure')} |
                dict(wire=(ret.get('axes') or {}).get('wirelength'),SB=(ret.get('axes') or {}).get('SB_pairs'),
                    CB=(ret.get('axes') or {}).get('CB_sources'),CPD_ns=ret.get('CPD_ns'),endpoint=ret.get('endpoint'),
                    returned_route_sha256=ret.get('route_sha256'),last_failed_route_sha256=(r['last_failure'] or {}).get('route_sha256'),
                    receipt=str(path.relative_to(HERE))))
    csv_file('independent_runs.csv',csvrows)
    reg=HERE/'confirmation_registration.json'
    if reg.exists():
        rows=[]
        for case in read(reg)['cases']:
            tag=case['case'];p=HERE/'receipts/roots'/f'{tag}.json';root=read(p) if p.exists() else {}
            row=dict(case=tag,seed=case['seed'],root_status=root.get('status','not_run'),root_wall_s=root.get('total_elapsed_wall_s'),methods=case['methods'])
            for method in ('N0','N1','R'):
                q=HERE/'receipts/confirmation'/tag/(method+'.json');r=read(q) if q.exists() else {}
                row[method]=r.get('recovery_status','not_run');row[method+'_reason']=r.get('termination_reason',root.get('status','pending'))
                row[method+'_seconds']=r.get('total_elapsed_wall_s')
            rows.append(row)
        csv_file('confirmation_results.csv',rows)
if __name__=='__main__':attribution();results()
