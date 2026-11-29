"""Decide a Tatum chain budget from certified bounds before loading topology."""
from collections import defaultdict
from math import isfinite
from time import monotonic
from path_budget import path_charge
from current_timing_topology import load_current
class CurrentPathBudget:
    def __init__(self,state,config,folder):
        self.state=state
        self.config=config
        self.folder=folder
        self.graph=None
    def decide(self,pins):
        start=monotonic();loads=defaultdict(lambda:defaultdict(float))
        for p in pins:
            if not p['atoms'] or not p['domains']:return dict(admit=False,reason='untagged_connection')
            ids={a['tnode'] for a in p['atoms']}
            if any(not isinstance(v,int) or v<0 for v in ids):return dict(admit=False,reason='unmapped_timing_node')
            for d in p['domains']:
                cost=d['fraction']
                if not isinstance(cost,(float,int)) or not isfinite(cost):return dict(admit=False,reason='adverse_change_with_no_margin')
                for v in ids:loads[p['kind'],tuple(d['pair'])][v]+=cost
        lower=max((max(w.values()) for w in loads.values()),default=0.)
        upper=max((sum(w.values()) for w in loads.values()),default=0.)
        if lower>1:return dict(admit=False,reason='single_timing_node_exceeds_budget',lower=lower,upper=upper)
        if upper<=1:return dict(admit=True,reason='sum_of_all_timing_nodes_fits',lower=lower,upper=upper)
        if self.graph is None:self.graph=load_current(self.state,self.config,self.folder)
        result=path_charge(pins,self.graph)
        result.update(lower=lower,upper=upper,elapsed_including_graph_s=monotonic()-start)
        return result
