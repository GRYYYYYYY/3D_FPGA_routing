"""Frozen forward loop with an externally supplied per-net sort key."""
from collections import Counter

def select(order, pool, remaining_capacity, fixed, caps, ranks):
    """Use independent minima for each remaining net. Never revisit a committed choice."""
    options = {n: sorted(pool[n].values(), key=lambda row: ranks[n][row['id']]) for n in order}
    visits=Counter()
    chosen=[]
    consumed=Counter()
    axes=dict(fixed)
    def fits(r,usage):
        visits['capacity_checks']+=1
        return all(usage[v]<remaining_capacity[v] for v in r['rr'])

    for i,n in enumerate(order):
        for row in options[n]:
            if not fits(row,consumed):
                continue
            usage=consumed.copy()
            usage.update(row['rr'])
            totals={k:axes[k]+row['axes'][k] for k in caps}
            bound=totals.copy()
            for m in order[i+1:]:
                compatible=[r for r in options[m] if fits(r,usage)]
                if not compatible:
                    visits['dead_net']+=1
                    break
                for k in caps:
                    bound[k]+=min(r['axes'][k] for r in compatible)
            else:
                if any(bound[k]>caps[k] for k in caps):
                    visits['budget_bound']+=1
                    continue
                chosen.append(row['id'])
                consumed,axes=usage,totals
                break
        else:
            return dict(status='stuck',prefix=chosen,blocked_net=n,work=dict(visits))
    return dict(status='structural',ids=chosen,axes={k:v for k,v in axes.items() if k!='total_crossings'},work=dict(visits))
