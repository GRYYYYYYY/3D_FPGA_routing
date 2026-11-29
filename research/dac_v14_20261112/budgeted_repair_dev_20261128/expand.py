"""Expand a budget-feasible but conflicting tuple at its observed saturated boundary."""
from collections import defaultdict
import argparse
import copy
import ctypes
import itertools
import resource
import time
from pathlib import Path

import numpy as np
from pool import Problem, nodes, prune_sinks, read, run_dir, sha, stream_trace, write
from coordinated_repair_tree import attach, downstream_pins, from_trace

class Search:
    def __init__(self,p):
        self.p = p
        g=p.g
        self.offset=np.searchsorted(g.edges,np.arange(g.n+1,dtype=np.uint64)*np.uint64(g.n*g.stride)).astype(np.int64)
        self.layer=g.nodes[:,4].astype(np.int8)
        self.kind=g.nodes[:,1].astype(np.int8)
        assert np.array_equal(self.layer,g.nodes[:,4]) and np.array_equal(self.kind,g.nodes[:,1])
        self.capacity=g.nodes[:,0].astype(np.int32)
        self.background=np.zeros(g.n,np.int32)
        for v,k in p.background.items():
            self.background[v]=k
        self.rv=np.empty(g.n,np.int32)
        self.sw=np.empty(g.n,np.int32)
        self.native=ctypes.CDLL(str(Path(__file__).with_name('boundary_bfs.so'))).find_suffix
        ptr=ctypes.c_void_p
        integer=ctypes.c_int
        self.native.argtypes=[integer,integer,*([ptr]*6),integer,integer,integer,integer,ptr,ptr,ptr,integer,ptr]
        self.queries=[]

    def reconnect(self,tree,pins,net,others,bg,limits):
        original=self.p.original[net]
        t=prune_sinks(tree,pins)
        occupancy=bg.copy()
        for other in others.values():
            occupancy[list(nodes(other))]+=1
        blocked=(occupancy>=self.capacity).astype(np.uint8)
        if any(blocked[u] for u in nodes(t)):
            return None,[]
        front=[]
        for pin in sorted(pins):
            sink=original['sinks'][pin]
            current=self.p.resources(t)
            seeds=np.array(sorted(nodes(t)),np.int32)
            stats=np.zeros(2,np.int32)
            boundary=np.empty(24,np.int32)
            cb_left=limits['CB_sources']-current['CB_sources']
            sb_left=limits['SB_pairs']-current['SB_pairs']
            if cb_left<0 or sb_left<0:
                return None,front
            # A retained CB OPIN can feed another cross-layer edge for free.
            # Enable that case in the relaxed BFS and check the full union afterwards.
            has_cb=current['CB_sources']>0
            asptr=lambda a:a.ctypes.data
            g=self.p.g
            count=self.native(
                g.n,g.stride,asptr(self.offset),asptr(g.edges),asptr(self.layer),asptr(self.kind),asptr(blocked),
                asptr(seeds),len(seeds),sink,sb_left>0,cb_left>0 or has_cb,asptr(self.rv),asptr(self.sw),
                asptr(boundary),len(boundary),asptr(stats))
            front=list(dict.fromkeys(front+boundary[:stats[1]].tolist()))
            self.queries.append(dict(net=net,pin=pin,visits=int(stats[0]),result=count,frontier=boundary[:stats[1]].tolist(),limits=limits))
            if count<0:
                return None,front
            path=self.rv[:count][::-1].tolist()
            switches=self.sw[:count-1][::-1].tolist()
            t=attach(t,pin,sink,path,switches,[g.switches[k] for k in switches])
            if any(self.p.resources(t)[k]>v for k,v in limits.items()):
                return None,front
        return t,front

def run(c,native,base,out):
    start=time.monotonic()
    out.mkdir()
    frozen=read(base/'completion.json')
    assert sha(base/'pool.json')==frozen['pool_sha256']
    write(out/'registration.json',dict(pool=frozen['pool_sha256'],source=sha(__file__),bfs=sha(Path(__file__).with_name('boundary_bfs.cpp')),
          search='Start only from physically improving tuples with RR conflicts. Repair all affected pins in-scope. Expand a single external owner on the first four occupied channel boundaries observed in residual BFS; try either connection order for the newly released dependency. Retain original ceilings.'))
    p=Problem(c,native)
    p.mix()
    assert all(set(rows)==set(read(base/'pool.json')['options'][str(n)]) for n,rows in p.pool.items())
    engine=Search(p)
    # Actual current holders and their branch dependencies, from the same sealed root.
    holders=defaultdict(list)
    traces={}
    for row in stream_trace(p.root_file):
        if row['trace'] and row['net'] not in p.original:
            traces[row['net']]=row['trace']
            for v in {t.inode for t in row['trace']}:
                holders[v].append(row['net'])
    known=set()
    expansions=[]
    candidates={}
    added_trees={}
    def try_complete(combo,scope,root_axes):
        if any(any(u in nodes(other) and p.g.nodes[u,0]==1 for u in nodes(tree))
               for (n,tree),(m,other) in itertools.combinations(combo.items(),2)):
            return
        occ=defaultdict(int)
        for tree in combo.values():
            for u in nodes(tree):occ[u]+=1
        for u,k in occ.items():
            occupied=p.background[u]-sum(u in nodes(p.original[n]) for n in scope if n not in original_nets)
            if occupied+k>p.g.nodes[u,0]:return
        axes={k:v+sum(p.resources(t)[k]-p.resources(p.original[n])[k] for n,t in combo.items()) for k,v in root_axes.items()}
        if any(axes[k]>v for k,v in p.role['fixed_resource_limits'].items()):return
        if not any(axes[k]<root_axes[k] for k in ('SB_pairs','CB_sources')):return
        # Each candidate keeps all unselected pin paths unchanged.
        order=sorted(combo)
        keys=[]
        for n in order:
            t=combo[n]
            kept=prune_sinks(p.original[n],scope[n])
            assert all(t['edges'][v]==e for v,e in kept['edges'].items())
            assert t['sinks']==p.original[n]['sinks']
            p.g.require_edges([(u,v,sw) for v,(u,sw,_) in t['edges'].items()])
            key=tuple(sorted((v,u,sw) for v,(u,sw,_) in t['edges'].items()))
            keys.append((n,key))
        signature=tuple(keys)
        if signature in candidates:return
        idx=len(candidates)
        import hashlib
        ids=[]
        for n,entries in keys:
            key=hashlib.sha256(repr(entries).encode()).hexdigest()
            p.pool.setdefault(n,{})[key]=dict(tree=combo[n])
            ids.append(key)
        path=out/f'candidate_{idx:03d}.route'
        p.emit(dict(order=order),dict(ids=ids),path)
        candidates[signature]=dict(candidate=str(path),sha256=sha(path),axes=axes,scope={n:sorted(ps) for n,ps in scope.items()})
    original_nets=set(p.original)
    for row in frozen['rows']:
        axes=row['axes']
        if not row['conflicts'] or any(axes[k]>v for k,v in p.role['fixed_resource_limits'].items()) or not any(axes[k]<p.root_axes[k] for k in ('CB_sources','SB_pairs')):continue
        combo={n:p.pool[n][key]['tree'] for n,key in zip(frozen['order'],row['ids'],strict=True)}
        for n,t in combo.items():
            pins=set().union(*(downstream_pins(t,u) for u in row['conflicts'] if u in nodes(t)))
            if not pins or not pins<=p.pins[n]:continue
            others={m:y for m,y in combo.items() if m!=n}
            limits={k:p.resources(t)[k] for k in ('SB_pairs','CB_sources')}
            fixed,front=engine.reconnect(t,pins,n,others,engine.background,limits)
            if fixed is not None:
                try_complete(dict(others)|{n:fixed},p.pins,p.root_axes)
                continue
            external=[v for v in front if holders.get(v) and all(v not in nodes(y) for y in others.values())]
            for gate in external[:4]:
                for owner in holders[gate]:
                    owner_tree=from_trace(traces[owner],p.g.switches)
                    owned=downstream_pins(owner_tree,gate)
                    record=dict(net=n,pins=sorted(pins),gate=gate,owner=owner,owner_pins=owned)
                    if not owned or len(owned)>4:
                        record['status']='outside bounded branch scope';expansions.append(record);continue
                    p.original[owner]=owner_tree
                    kept=prune_sinks(owner_tree,owned)
                    bg=engine.background.copy()
                    bg[list(nodes(owner_tree))]-=1
                    owner_limits={k:p.resources(owner_tree)[k] for k in limits}
                    # First restore the blocked connection with gate released.
                    fixed,_=engine.reconnect(t,pins,n,others|{owner:kept},bg,limits)
                    if fixed is not None:
                        replacement,_=engine.reconnect(owner_tree,owned,owner,others|{n:fixed},bg,owner_limits)
                        if replacement is not None:
                            try_complete(others|{n:fixed,owner:replacement},p.pins|{owner:owned},p.root_axes)
                    # Reverse order reserves the observed gate for the first net.
                    reserve=bg.copy()
                    reserve[gate]=engine.capacity[gate]
                    replacement,_=engine.reconnect(owner_tree,owned,owner,others|{n:prune_sinks(t,pins)},reserve,owner_limits)
                    if replacement is not None:
                        fixed,_=engine.reconnect(t,pins,n,others|{owner:replacement},bg,limits)
                        if fixed is not None:
                            try_complete(others|{n:fixed,owner:replacement},p.pins|{owner:owned},p.root_axes)
                    expansions.append(record)
                    del p.original[owner]
    write(out/'queries.json',engine.queries)
    write(out/'completion.json',dict(passed=True,candidates=list(candidates.values()),expansions=expansions,queries=len(engine.queries),
          search_timeouts=sum(x['result']==-2 for x in engine.queries),seconds=time.monotonic()-start,
          status='structural_candidates_pending_FULL_STA' if candidates else 'no_improvement_in_tested_expansions'))
if __name__=='__main__':
    parser=argparse.ArgumentParser()
    for key in ('construction','native','base','output'):parser.add_argument('--'+key,type=Path,required=True)
    a=parser.parse_args()
    resource.setrlimit(resource.RLIMIT_AS,(64*1024**3,)*2)
    run(*(v.resolve() for v in (a.construction,a.native,a.base,a.output)))
