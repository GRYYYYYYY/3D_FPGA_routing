"""Check all observed decisions and paid work against the eager path rule."""
from pathlib import Path
from pool import read, write, sha, run_dir, require_publication_proof

def compare(eager,lazy):
    ea,la=[read(d/'completion.json')['rows'] for d in (eager,lazy)]
    assert ea.keys()==la.keys()
    rows={}
    for case in ea:
        group=[]
        for a in sorted((eager/case).glob('step_*')):
            b=lazy/case/a.name
            x,y=[read(d/'arms.json')['path_budget'] for d in (a,b)]
            assert x['status']==y['status']
            ax,ay=x['attempts'],y['attempts']
            assert len(ax)==len(ay)
            for s,t in zip(ax,ay,strict=True):
                assert all(s[k]==t[k] for k in ('sha256','status','CPD_ns','axes','reason'))
                so,to=map(Path,(s['observation'],t['observation']))
                assert sha(run_dir(so)/'routed.route')==sha(run_dir(to)/'routed.route')==s['sha256']
                assert require_publication_proof(so)['resource_axes']==require_publication_proof(to)['resource_axes']
                v,w=[read(d/'endpoint_vector.json') for d in (so,to)]
                assert all(v[k]==w[k] for k in ('cpd_s','setup','hold','metrics','endpoint_ids','constraints_sha256','trace_sha256'))
            eager_rows={tuple((n,h) for n,h in r['keys']):r['path_budget']['admit'] for r in read(a/'structural.json')['rows']}
            screens=read(b/'path_budget_screens.json') if (b/'path_budget_screens.json').exists() else []
            for sc in screens:assert sc['decision']['admit']==eager_rows[tuple((n,h) for n,h in sc['keys'])]
            bindings=[read(d/'current_graph_binding.json') if (d/'current_graph_binding.json').exists() else None for d in (a,b)]
            group.append(dict(phase=a.name,status=x['status'],FULL=len(ax),eager_screened=len(eager_rows),lazy_screened=len(screens),
                              topology_loads=[int(r is not None) for r in bindings],
                              extra_root_observations=[int(bool(r and r['fresh_root_observation'])) for r in bindings]))
        rows[case]=dict(steps=group,complete_command_s=[ea[case]['complete_command_s'],la[case]['complete_command_s']],
                        route=ea[case]['route_sha256'],axes=ea[case]['axes'],endpoint=ea[case]['endpoint_delta'])
    return rows
if __name__=='__main__':
    d=Path(__file__).resolve().parent
    write(d/'lazy_budget_pair.json',dict(passed=True,source=sha(__file__),order=['eager','lazy'],rows=compare(d/'path_aware_01',d/'path_lazy_01')))
