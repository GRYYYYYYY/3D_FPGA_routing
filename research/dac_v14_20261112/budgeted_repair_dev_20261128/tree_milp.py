"""Select complete net trees under shared RR capacity and global resource envelopes."""
from collections import defaultdict
from time import monotonic
import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp
from scipy.sparse import csr_matrix
class TreeMILP:
    def __init__(self,order,pool,available,fixed,caps):
        self.order=order
        self.options=[(n,r) for n in order for r in sorted(pool[n].values(),key=lambda r:r['id'])]
        self.columns=defaultdict(list)
        self.key={}
        for i,(n,r) in enumerate(self.options):
            self.columns[n].append(i);self.key[n,r['id']]=i
        self.matrix=[];self.lower=[];self.upper=[]
        self.stats=defaultdict(int)
        def constrain(columns,bottom,top):
            self.matrix.append(columns);self.lower.append(bottom);self.upper.append(top)
        for n in order:constrain({i:1 for i in self.columns[n]},1,1)
        uses=defaultdict(list)
        for i,(n,r) in enumerate(self.options):
            for v in r['rr']:uses[v].append(i)
        self.stats['shared_nodes_examined']=len(uses)
        for node,cols in uses.items():
            if len({self.options[i][0] for i in cols})>available[node]:
                constrain({i:1 for i in cols},0,available[node]);self.stats['capacity_constraints']+=1
        self.objectives={}
        for k in caps:
            c=np.array([r['axes'][k] for _,r in self.options],dtype=float)
            self.objectives[k]=c
            constrain({i:int(v) for i,v in enumerate(c) if v},-np.inf,caps[k]-fixed[k])
        self.excluded=[]
        self.stats['variables']=len(self.options)
    def exclude(self,ids):
        self.excluded.append([self.key[n,key] for n,key in zip(self.order,ids,strict=True)])
    def choose(self,seconds=120):
        t=monotonic()
        if any(not self.columns[n] for n in self.order):return dict(status='empty_tree_pool',solver_s=0)
        count=len(self.options);nrows=len(self.matrix)
        entries=[(j,i,value) for j,row in enumerate(self.matrix) for i,value in row.items()]
        for cols in self.excluded:
            entries.extend((nrows,i,1) for i in cols);nrows+=1
        ii,jj,vv=zip(*entries)
        system=csr_matrix((vv,(ii,jj)),shape=(nrows,count))
        restrictions=[LinearConstraint(system,self.lower+[-np.inf]*len(self.excluded),self.upper+[len(self.order)-1]*len(self.excluded))]
        sequence=[self.objectives[k] for k in ('total_crossings','SB_pairs','wirelength')]
        for n in self.order:
            cols=self.columns[n]
            if len(cols)>1:
                vector=np.zeros(count)
                for rank,col in enumerate(cols):vector[col]=rank
                sequence.append(vector)
        calls=0
        for objective in sequence:
            remaining=seconds-(monotonic()-t)
            if remaining<=0:return dict(status='solver_timeout',solver_s=monotonic()-t,calls=calls)
            result=milp(objective,integrality=np.ones(count),bounds=Bounds(0,1),constraints=restrictions,
                        options=dict(time_limit=remaining,mip_rel_gap=0,presolve=True))
            calls+=1
            if result.status!=0:
                status={1:'solver_timeout',2:'infeasible_in_finite_pool'}.get(result.status,'solver_error')
                return dict(status=status,message=result.message,solver_s=monotonic()-t,calls=calls)
            selected=result.x.round()
            assert np.max(np.abs(selected-result.x))<1e-6
            cost=int(np.dot(objective,selected))
            restrictions.append(LinearConstraint(csr_matrix(objective.reshape(1,-1)),cost,cost))
        ids=[r['id'] for i,(_,r) in enumerate(self.options) if selected[i]==1]
        assert len(ids)==len(self.order)
        return dict(status='selected',ids=ids,solver_s=monotonic()-t,calls=calls)
