"""Restrict a single participant or target branch inside an unchanged expanded pool."""
from collections import Counter
from pathlib import Path
import sys
import time
from pool import Problem, branch, read, write, sha, run_dir
here=Path(__file__).resolve().parent

def main(c,native,scopes,expanded,observations,out):
    started=time.monotonic()
    out.mkdir()
    spec=read(c/'completion.json')
    target,owner=spec['selected_target'],spec['selected_owner']
    base=read(native/'registration.json')['roles']['joint_native']
    known={r['sha256']:r for r in read(observations/'rows.json')}
    pooled=read(expanded/'completion.json')
    write(out/'registration.json',dict(sources={str(f):sha(f) for f in [Path(__file__).resolve(),expanded/'completion.json',scopes/'registration.json',observations/'rows.json']},
          question='Using all expanded trees, retain the root routes of target, original owner, added owner, or retain selected target sink paths; count capacity conflicts, physical fits and certified choices.'))
    outputs=[]
    for i,(role,record) in enumerate(zip(read(scopes/'registration.json')['roles'].values(),pooled['rows'],strict=True)):
        folder=expanded/f'scope_{i}'
        assert sha(folder/'pool.json')==record['pool_sha256']
        scope={int(n):set(pins) for n,pins in record['scope'].items()}
        extra={n:pins for n,pins in scope.items() if str(n) not in base['removed_pins']}
        assert len(extra)==1
        third=next(iter(extra))
        p=Problem(c,native,extra)
        p.role=role
        p.pool={n:{} for n in scope}
        for n,rows in read(folder/'pool.json').items():
            for key,r in rows.items():
                tree=r['tree']
                tree['edges']={int(v):tuple(edge) for v,edge in tree['edges'].items()}
                tree['sinks']={int(pin):v for pin,v in tree['sinks'].items()}
                assert p.add(int(n),tree,'frozen')==key
        sol=p.solve()
        caps=role['fixed_resource_limits']
        def improve(row):
            a=row['axes'];return all(a[k]<=caps[k] for k in caps) and all(a[k]<=p.root_axes[k] for k in ('SB_pairs','CB_sources')) and any(a[k]<p.root_axes[k] for k in ('SB_pairs','CB_sources'))
        frozen={'all_free':(set(),{}),'target_fixed':({target},{}),'original_owner_fixed':({owner},{}),'third_owner_fixed':({third},{})}
        for pin in scope[target]:
            frozen['target_local_pin_fixed' if pin==spec['target_local_pin'] else 'target_remote_pin_'+str(pin)+'_fixed']=(set(),{target:[pin]})
        evidence={}
        for label,(nets,pins) in frozen.items():
            rows=[]
            conflicts=Counter()
            certified=[]
            for row in sol['rows']:
                choices={n:p.pool[n][key]['tree'] for n,key in zip(sol['order'],row['ids'],strict=True)}
                if any(choices[n]!=p.original[n] for n in nets):continue
                if any(branch(choices[n],pin)!=branch(p.original[n],pin) for n,ps in pins.items() for pin in ps):continue
                rows.append(row)
                if improve(row):conflicts.update(row['conflicts'])
                if not row['resource_gate']:continue
                path=out/(f'scope_{i}_'+str(sol['rows'].index(row))+'.route')
                if not path.exists():p.emit(sol,row,path)
                digest=sha(path)
                assert known[digest]['status']=='accepted' and known[digest]['resources']==row['axes']
                certified.append(digest)
            evidence[label]=dict(tuples=len(rows),capacity_ok=sum(r['capacity_ok'] for r in rows),improving_ignoring_capacity=sum(improve(r) for r in rows),accepted=len(certified),routes=certified,conflict_resources=conflicts)
        outputs.append(dict(scope=record['scope'],target=target,original_owner=owner,third_owner=third,pool_sha256=record['pool_sha256'],rows=evidence))
        write(out/'rows.json',outputs)
    write(out/'completion.json',dict(passed=True,rows=outputs,seconds=time.monotonic()-started))
if __name__=='__main__':main(*(Path(x).resolve() for x in sys.argv[1:]))
