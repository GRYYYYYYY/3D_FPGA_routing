"""Reopen conflicting prefix assignments while keeping compatible selected trees fixed."""
from collections import Counter
from pathlib import Path
from time import monotonic
from tree_milp import TreeMILP

def repair(order,pool,available,fixed,limits,prefix,seconds=120):
    start=monotonic();budget_end=start+seconds;solves=[]
    def residual(locked):
        if monotonic()>=budget_end:return dict(status='solver_timeout')
        remaining=[n for n in order if n not in locked]
        axes=fixed.copy();capacity=available.copy()
        for n,k in locked.items():
            tree=pool[n][k]
            for v in tree['rr']:capacity[v]-=1
            for ax in axes:axes[ax]+=tree['axes'][ax]
        assert min(capacity.values(),default=0)>=0
        if any(axes[k]>limits[k] for k in limits):return dict(status='infeasible_in_finite_pool')
        if remaining:
            model=TreeMILP(remaining,pool,capacity,axes,limits)
            answer=model.choose(seconds=max(0,budget_end-monotonic()))
            solves.append(dict(fixed=len(locked),free=len(remaining),variables=model.stats['variables'],status=answer['status']))
            if answer['status']!='selected':return answer
            ids=locked|dict(zip(remaining,answer['ids'],strict=True))
        else:ids=locked.copy()
        return dict(status='selected',ids=[ids[n] for n in order],free_nets=remaining,locked_nets=list(locked))
    def infeasible(r):return r['status'] in ('infeasible_in_finite_pool','empty_tree_pool')
    def ranking(row):
        a=Counter()
        for n,key in zip(order,row['ids'],strict=True):a.update(pool[n][key]['axes'])
        return a['total_crossings'],a['SB_pairs'],a['wirelength'],row['ids']
    locked=dict(zip(order,prefix))
    original=locked.copy();cores=[]
    def done(r):
        if r['status']=='selected':
            r.update(changed_prefix=[n for n,k in zip(order,r['ids'],strict=True) if n in original and k!=original[n]])
        return dict(r,cores=cores,residual_solves=solves,complete_selection_s=monotonic()-start)
    first=residual(locked)
    if not infeasible(first):return done(first)
    while locked:
        core=locked.copy()
        for n in list(core):
            unlocked={m:k for m,k in core.items() if m!=n}
            r=residual(unlocked)
            if infeasible(r):core=unlocked
            elif r['status']!='selected':return done(r)
        if not core:return done(dict(status='infeasible_in_finite_pool'))
        cores.append(list(core))
        unique=[]
        for n in core:
            r=residual({m:k for m,k in locked.items() if m!=n})
            if r['status']=='selected':unique.append(r)
            elif not infeasible(r):return done(r)
        if unique:return done(min(unique,key=ranking))
        for n in core:del locked[n]
        r=residual(locked)
        if not infeasible(r):return done(r)
    return done(first)
