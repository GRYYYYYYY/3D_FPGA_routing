"""Freeze legal per-net trees, then compare greedy and exact finite-pool selection."""
import argparse
from collections import Counter, defaultdict
from functools import cached_property
import hashlib
import itertools
import json
from pathlib import Path
import resource
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from retained_prefix_workflow import read, write, sha
from coordinated_repair_tree import from_trace, nodes, prefixes, prune_sinks, serialize
from full_route_graph_cache import FullRouteGraphCache
from immutable_rr_audit_cache import KINDS
from resource_opportunity_census import stream_trace, wire_units
from run_native_scope_policy_v4 import run_dir
from state_resource_assurance import require_publication_proof


def branch(tree, pin):
    node = tree['sinks'][pin]
    edges = {}
    while node != tree['root']:
        edge = tree['edges'][node]
        edges[node] = edge
        node = edge[0]
    return edges


def merge(kept, original, fragments):
    edges = dict(kept['edges'])
    for part in fragments:
        for v, edge in part.items():
            if v in edges and edges[v] != edge:
                return None
            edges[v] = edge
    tree = dict(root=kept['root'], sinks=original['sinks'], edges=edges)
    prefixes(tree)
    return tree


class Problem:
    def __init__(self, construction, native, extra_nets=()):
        self.spec = read(construction/'completion.json')
        self.state = Path(self.spec['state'])
        self.role = read(native/'registration.json')['roles']['joint_native']
        assert Path(self.role['state']) == self.state
        self.pins = {int(n):set(p) for n,p in self.role['removed_pins'].items()}
        assert {(n,p) for n,ps in self.pins.items() for p in ps} == set(map(tuple,self.spec['allowed_changed_connections']))
        self.background = Counter()
        self.original = {}
        self.root_file = run_dir(self.state)/'routed.route'
        cache = read(construction/'cache_identity.json')
        path = Path(cache['cache_completion'])
        assert sha(path)==cache['cache_completion_sha256']
        graph = read(run_dir(self.state)/'manifest.json')['command']
        self.cache = FullRouteGraphCache(graph[graph.index('--read_rr_graph')+1],path.parent)
        self.g = self.cache.g
        self.meta = {}
        self.root_axes = require_publication_proof(self.state)['resource_axes']
        assert self.root_axes == self.spec['original_resources']
        for r in stream_trace(self.root_file):
            if not r['trace']:
                continue
            n = r['net']
            if n in self.pins or n in extra_nets:
                self.original[n] = from_trace(r['trace'],self.g.switches)
                if n in extra_nets:
                    self.pins[n]=set(extra_nets[n])
            else:
                self.background.update({t.inode for t in r['trace']})
        assert self.original.keys()==self.pins.keys()
        self.pool = {n:{} for n in self.original}
        self.kept = {n:prune_sinks(tree,self.pins[n]) for n,tree in self.original.items()}
        self.observed = defaultdict(list)
        self.observed_files = {}
        self.observe('root',self.root_file)
        native_state=native/'joint_native_evaluation'
        assert read(native_state/'completion.json')['passed'] and read(native/'completion.json')['passed']
        self.observe('native',run_dir(native_state)/'routed.route')
        path=Path(self.spec['candidate_route'])
        assert sha(path)==self.spec['candidate_sha256']
        self.observe('reserved',path)

    def metadata(self,u):
        if u not in self.meta:
            a=self.g.nodes[u]
            self.meta[u]=dict(kind=KINDS[int(a[1])],low=tuple(map(int,a[2:5])),high=tuple(map(int,a[5:8])),
                              ptc=int(a[8]),direction=self.cache.meta['directions'][int(self.cache.extra[u,0])])
        return self.meta[u]

    def resources(self,tree):
        sb,cb=set(),set()
        for v,(u,_,_) in tree['edges'].items():
            a,b = self.metadata(u),self.metadata(v)
            if a['low'][2] != b['low'][2]:
                if a['kind']=='OPIN':
                    cb.add(u)
                else:
                    assert a['kind']==b['kind']=='CHANX' and a['direction']==b['direction']=='NONE'
                    sb.add(tuple(sorted((u,v))))
        return dict(wirelength=sum(wire_units(self.metadata(v)) for v in nodes(tree)), SB_pairs=len(sb),CB_sources=len(cb))

    def add(self,n,tree,origin):
        original,kept=self.original[n],self.kept[n]
        assert (tree['root'],tree['sinks'])==(original['root'],original['sinks'])
        assert all(tree['edges'].get(v)==e for v,e in kept['edges'].items())
        prefixes(tree)
        assert all(self.background[v]<self.g.nodes[v,0] for v in nodes(tree))
        self.g.require_edges([(u,v,s) for v,(u,s,_) in tree['edges'].items()])
        key=hashlib.sha256(json.dumps(sorted((v,u,s) for v,(u,s,_) in tree['edges'].items())).encode()).hexdigest()
        row=self.pool[n].setdefault(key,dict(id=key,tree=tree,axes=self.resources(tree),origins=[]))
        row['origins'].append(origin)
        return key

    def observe(self,label,path):
        self.observed_files[label]=dict(path=str(path),sha256=sha(path))
        for row in stream_trace(path):
            n=row['net']
            if n not in self.pins:
                continue
            tree=from_trace(row['trace'],self.g.switches)
            self.add(n,tree,label)
            self.observed[n].append((label,tree))

    def mix(self):
        for n,variants in self.observed.items():
            choices=[]
            for p in sorted(self.pins[n]):
                unique={}
                for label,tree in variants:
                    edges=branch(tree,p)
                    unique.setdefault(tuple(sorted(edges.items())),(label,edges))
                choices.append(unique.values())
            for combo in itertools.product(*choices):
                tree=merge(self.kept[n],self.original[n],[edges for _,edges in combo])
                if tree:
                    self.add(n,tree,'branches '+','.join(label for label,_ in combo))

    def solve(self):
        order=list(dict.fromkeys(q['net'] for q in self.role['queries']))
        order += sorted(set(self.pins)-set(order))
        baseline = {n:self.resources(t) for n,t in self.original.items()}
        def scores(row):
            a=row['axes']
            return a['SB_pairs']+a['CB_sources'],a['SB_pairs'],a['wirelength'],row['id']
        choices={n:sorted(self.pool[n].values(),key=scores) for n in order}
        def conflict(part):
            used=Counter()
            for row in part:
                used.update(nodes(row['tree']))
            return sorted(v for v,k in used.items() if k+self.background[v]>self.g.nodes[v,0])
        def evaluate(part):
            bad=conflict(part)
            axes={k:v+sum(row['axes'][k]-baseline[n][k] for n,row in zip(order,part)) for k,v in self.root_axes.items()}
            caps=self.role['fixed_resource_limits']
            fits=all(axes[k]<=v for k,v in caps.items())
            improves=all(axes[k]<=self.root_axes[k] for k in ('SB_pairs','CB_sources')) and any(axes[k]<self.root_axes[k] for k in ('SB_pairs','CB_sources'))
            return dict(ids=[r['id'] for r in part],conflicts=bad,axes=axes,capacity_ok=not bad,resource_gate=not bad and fits and improves)
        sequential=[]
        start=time.monotonic()
        for n in order:
            row=next((row for row in choices[n] if not conflict([*sequential,row])),None)
            if row is None:
                break
            sequential.append(row)
        greedy=evaluate(sequential) if len(sequential)==len(order) else dict(status='stuck',chosen=[r['id'] for r in sequential])
        greedy_s=time.monotonic()-start
        start=time.monotonic()
        rows=[evaluate(combo) for combo in itertools.product(*(choices[n] for n in order))]
        return dict(order=order,greedy=greedy,greedy_s=greedy_s,rows=rows,exact_s=time.monotonic()-start,
                    num_resource_candidates=sum(r['resource_gate'] for r in rows),num_capacity_legal=sum(r['capacity_ok'] for r in rows))

    def emit(self,solution,row,path):
        import re
        replacements={}
        for n,key in zip(solution['order'],row['ids'],strict=True):
            tree=self.pool[n][key]['tree']
            replacements[n]=serialize(tree,{u:self.metadata(u) for u in nodes(tree)})
        header=re.compile(r'^Net\s+(\d+)\s+\(')
        with self.root_file.open(newline='') as source,path.open('x',newline='') as out:
            skip=False
            for line in source:
                m=header.match(line)
                if m:
                    n=int(m[1])
                    skip=n in replacements
                    if skip:
                        out.write(line+'\n'+replacements[n]+'\n')
                if not skip:
                    out.write(line)

def experiment(construction,native,out):
    resource.setrlimit(resource.RLIMIT_AS,(64*1024**3,)*2)
    out.mkdir()
    start=time.monotonic()
    write(out/'registration.json',dict(source_sha256=sha(__file__),construction=str(construction),native=str(native),
          order='Existing native request net order',ranking='Both use (SB+CB, SB, planar wire, stable tree digest). Greedy takes first compatible tree; exact enumerates every tuple under identical capacity and final budgets.',
          pool='Original, matched native and reserved witness, plus all compatible same-net sink path unions. Structural prefilter; FULL/STA required for acceptance.'))
    p=Problem(construction,native)
    p.mix()
    write(out/'pool.json',dict(sources=p.observed_files,options=p.pool))
    generated=time.monotonic()-start
    result=p.solve()
    result.update(pool_sha256=sha(out/'pool.json'),generation_s=generated,root=p.root_axes,limits=p.role['fixed_resource_limits'],passed=True)
    for i,row in enumerate(result['rows']):
        if row['resource_gate']:
            path=out/f'choice_{i}.route'
            p.emit(result,row,path)
            row.update(candidate=str(path),sha256=sha(path))
    result['complete_structural_s']=time.monotonic()-start
    write(out/'completion.json',result)

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    for key in ('construction','native','output'):
        parser.add_argument('--'+key,type=Path,required=True)
    a=parser.parse_args()
    experiment(a.construction.resolve(),a.native.resolve(),a.output.resolve())
