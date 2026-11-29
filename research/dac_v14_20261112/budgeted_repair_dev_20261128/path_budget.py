"""Accumulate adverse normalized delay changes only along compatible timing paths."""
from collections import defaultdict
from pathlib import Path
import math
import sys
import subprocess
import time
import numpy as np
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import breadth_first_order
from pool import read,write,run_dir,sha

def timing_topology(path):
    """Read native Tatum topology including every enabled arc; keep no route history."""
    src=[];dst=[];vertices=0
    with path.open() as stream:
        assert next(stream).strip()=='timing_graph:'
        for raw in stream:
            if raw.startswith('timing_constraints:'):break
            line=raw.strip().rstrip('\\').strip()
            if line.startswith('node: '):
                assert int(line[6:])==vertices;vertices+=1
            elif line.startswith('src_node: '):u=int(line[10:])
            elif line.startswith('sink_node: '):v=int(line[11:])
            elif line.startswith('disabled: '):
                flag=line.split()[-1]
                assert flag in ('true','false')
                if flag=='false':src.append(u);dst.append(v)
        else:raise ValueError('Native timing topology has no constraint section')
    assert src and dst and min(src+dst)>=0 and max(src+dst)<vertices
    return csr_matrix((np.ones(len(src),np.uint8),(src,dst)),shape=(vertices,vertices))
def path_charge(pins,graph):
    start=time.monotonic()
    domains=defaultdict(dict)
    charged=set()
    for p in pins:
        if not p['domains'] or not p['atoms']:
            return dict(admit=False,reason='untagged_connection',seconds=time.monotonic()-start)
        nodes={v['tnode'] for v in p['atoms']}
        if any(not isinstance(v,int) or not 0<=v<graph.shape[0] for v in nodes):
            return dict(admit=False,reason='unmapped_timing_node',seconds=time.monotonic()-start)
        charged.update(nodes)
        for d in p['domains']:
            frac=d['fraction']
            if not isinstance(frac,(int,float)) or not math.isfinite(frac):
                return dict(admit=False,reason='adverse_change_with_no_margin',seconds=time.monotonic()-start)
            weights=domains[p['kind'],tuple(d['pair'])]
            for v in nodes:weights[v]=weights.get(v,0)+frac
    reaches={}
    marker=np.zeros(graph.shape[0],dtype=bool)
    for v in charged:
        # Reachability permits extra paths from other domains; this can only tighten the bound.
        found=breadth_first_order(graph,v,directed=True,return_predecessors=False)
        marker[found]=True
        reaches[v]={u for u in charged if u!=v and marker[u]}
        marker[found]=False
    maximum=0.;cases=[]
    for domain,weight in domains.items():
        vertices=set(weight)
        after={v:reaches[v]&vertices for v in vertices}
        indegree={v:0 for v in vertices}
        for ends in after.values():
            for v in ends:indegree[v]+=1
        queue=[v for v,deg in indegree.items() if not deg]
        worst=weight.copy();visited=0
        while queue:
            u=queue.pop();visited+=1
            for v in after[u]:
                worst[v]=max(worst[v],worst[u]+weight[v])
                indegree[v]-=1
                if not indegree[v]:queue.append(v)
        if visited!=len(vertices):
            return dict(admit=False,reason='unresolved_cycle',seconds=time.monotonic()-start)
        cost=max(worst.values(),default=0)
        cases.append(dict(kind=domain[0],pair=domain[1],timing_nodes=len(vertices),comparable_pairs=sum(map(len,after.values())),peak=cost))
        maximum=max(maximum,cost)
    return dict(admit=maximum<=1,reason='path_budget_fit' if maximum<=1 else 'path_budget_exceeded',peak=maximum,domains=cases,seconds=time.monotonic()-start)

def study(panel,excluded,out):
    out.mkdir()
    data=read(excluded/'completion.json')
    assert data['passed']
    write(out/'registration.json',dict(code=sha(__file__),cases=sha(excluded/'completion.json'),domain='All previously observed non-selected proposals in the frozen cross-seed owner vs joint comparison. Keep per-connection native slack, domain, constrained tags and adverse direction. Replace whole-domain summation by maximum weighted chain over enabled native timing graph arcs. All original FULL/STA outcomes retained; this retrospective diagnostic does not reclassify feasibility.',inputs=sha(panel/'registration.json')))
    rows=[]
    for i,r in enumerate(data['rows']):
        f=out/f'case_{i}'
        f.mkdir()
        root=Path(r['root'])
        cfg=read(panel/r['case']/'inputs.json')
        route=run_dir(root)/'routed.route'
        cfg['files']['route']=dict(path=str(route),sha256=sha(route))
        inputs=f/'inputs.json';write(inputs,cfg)
        obs=f/'root'
        with (f/'observe.log').open('x') as log:
            code=subprocess.run([sys.executable,'-B',Path(__file__).resolve().parents[1]/'structural_p1_sta_01/observer/observe.py','--inputs',inputs,'--output',obs,'--timing-echo'],stdout=log,stderr=subprocess.STDOUT,timeout=1800).returncode
        record=dict(case=r['case'],stage=r['stage'],candidate=r['sha256'],previous_full_STA=r['decision'],code=code)
        if not code:
            a,b=[read(s/'endpoint_vector.json') for s in [root,obs]]
            assert all(a[k]==b[k] for k in ['endpoint_ids','constraints_sha256','cpd_s','setup','hold'])
            t=time.monotonic();graph=timing_topology(run_dir(obs)/'timing_graph.full_precision.echo')
            record['topology_build_s']=time.monotonic()-t
            record['path_budget']=path_charge(r['pins'],graph)
        rows.append(record);write(out/'rows.json',rows)
    write(out/'completion.json',dict(passed=all(r['code']==0 for r in rows),rows=rows))
if __name__=='__main__':study(*(Path(s).resolve() for s in sys.argv[1:]))
