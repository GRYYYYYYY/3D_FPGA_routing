"""Give timing-budget-compatible tree selections first opportunity in the physical ILP."""
import json
from time import monotonic
from budget_selection import margins
from lazy_path_budget import CurrentPathBudget
from pool import prefixes, read, run_dir, write
from tree_milp import TreeMILP

class BudgetTreeSelection:
    def __init__(self, problem, order, capacity, fixed, limits, source, config, out):
        self.order=order
        self.problem=problem
        self.out=out
        self.budget=CurrentPathBudget(source,config,out)
        self.forward=TreeMILP(order,problem.pool,capacity,fixed,limits)
        self.original=TreeMILP(order,problem.pool,capacity,fixed,limits)
        self.guided=True
        self.debits={}
        self.tags={}
        self.logs=[]
        self.before={n:prefixes(problem.original[n]) for n in order}
        vector=read(source/'endpoint_vector.json')
        assert vector['metrics']['hold_TNS_s']==0
        for ln in (run_dir(source)/'native_sta_frontier.jsonl').open():
            r=json.loads(ln)
            if r['type']!='pin' or r['net'] not in problem.pins or r['pin'] not in problem.pins[r['net']]:continue
            assert r['route_tree_present'] and not r['driver'] and not r['ignored']
            self.tags[r['net'],r['pin']]=dict(delay=r['native_net_delay_s'],atoms=[dict(tnode=a['tnode_external']) for a in r['atoms']],
                    setup=margins(r,'setup',vector['metrics']['least_slack_s']),hold=margins(r,'hold',0))
    def charges(self,net,key):
        if (net,key) not in self.debits:
            p=self.problem
            t=p.pool[net][key]['tree']
            after=prefixes(t)
            before=self.before[net]
            debits=[]
            for pin,sink in t['sinks'].items():
                delta=after[sink]-before[sink]
                if not delta:continue
                assert pin in p.pins[net]
                tag=self.tags.get((net,pin))
                if tag:assert abs(before[sink]-tag['delay'])<1.e-14
                axis='setup' if delta>0 else 'hold'
                domains=(tag or {}).get(axis,{})
                debits.append(dict(net=net,pin=pin,kind=axis,atoms=(tag or {}).get('atoms',[]),
                        domains=[dict(pair=d,fraction=abs(delta)/room if room>0 else 'zero_margin') for d,room in domains.items()]))
            self.debits[net,key]=debits
        return self.debits[net,key]
    def screen(self,choices):
        return self.budget.decide([p for n,k in choices for p in self.charges(n,k)])
    def exclude(self,ids):
        self.original.exclude(ids)
        self.forward.exclude(ids)
    def choose(self,seconds=120):
        deadline=monotonic()+seconds
        while self.guided:
            left=deadline-monotonic()
            if left<=0:return dict(status='solver_timeout',phase='budget_selection')
            r=self.forward.choose(seconds=left)
            if r['status'] in ('infeasible_in_finite_pool','empty_tree_pool'):
                self.guided=False
                self.logs.append(dict(phase='budget_first_exhausted',result=r))
                write(self.out/'budget_choices.json',self.logs)
                break
            if 'ids' not in r:return r
            choices=list(zip(self.order,r['ids'],strict=True))
            decision=self.screen(choices)
            if decision['admit']:
                r['phase']='path_budget_admitted'
                self.logs.append(dict(phase=r['phase'],decision=decision,ids=r['ids']))
                write(self.out/'budget_choices.json',self.logs)
                return r
            # Removing nonnegative charges cannot increase this path budget.
            core=[(n,k) for n,k in choices if self.charges(n,k)]
            for c in tuple(core):
                candidate=[x for x in core if x!=c]
                if not self.screen(candidate)['admit']:core=candidate
            assert core and not self.screen(core)['admit']
            self.forward.matrix.append({self.forward.key[c]:1 for c in core})
            self.forward.lower.append(0)
            self.forward.upper.append(len(core)-1)
            self.logs.append(dict(phase='budget_conflict',decision=decision,choices=core))
            write(self.out/'budget_choices.json',self.logs)
        answer=self.original.choose(seconds=max(0.,deadline-monotonic()))
        answer['phase']='unfiltered_fallback'
        return answer
