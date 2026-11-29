"""Build nested geometric SB thinnings without using a router's output for site selection."""
import ast
from collections import Counter,defaultdict
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time
import numpy as np
from pool import FullRouteGraphCache,read,write,sha,stream_trace,from_trace
from coordinated_repair_tree import downstream_pins
here=Path(__file__).resolve().parent
def build(inputs,out):
    start=time.monotonic();out.mkdir()
    spec=read(inputs)
    graph=Path(spec['files']['graph']['path']);route=Path(spec['files']['route']['path'])
    levels=[1,2,4]
    write(out/'registration.json',dict(mask='Remove SB arcs whose source tile (x + 3*y) mod 16 is less than k. Both layers, preserve CB and all other arcs, RR indices and switch delays. k=0 is original supply.',levels=levels,source_sha256=sha(__file__),root_sha256=spec['files']['route']['sha256'],graph_sha256=spec['files']['graph']['sha256'],parent_inputs=sha(inputs)))
    assert sha(route)==spec['files']['route']['sha256']
    cache=FullRouteGraphCache(graph,spec['full_graph_cache']['path'])
    g=cache.g
    assert g.receipt['graph_sha256']==spec['files']['graph']['sha256'] and shutil.disk_usage(out).free>90*1024**3
    sites=defaultdict(set)
    for j in range(0,len(g.edges),500000):
        uv=g.edges[j:j+500000]//g.stride;u=(uv//g.n).astype(np.int64);v=(uv%g.n).astype(np.int64)
        mask=(g.nodes[u,4]!=g.nodes[v,4])&(g.nodes[u,1]!=3)
        for a,b in zip(u[mask].tolist(),v[mask].tolist()):
            assert g.nodes[a,0]==g.nodes[b,0]==1 and tuple(g.nodes[a,2:4])==tuple(g.nodes[b,2:4])
            sites[int(g.nodes[a,2]),int(g.nodes[a,3])].add((a,b))
    def bucket(site):return (site[0]+3*site[1])%16
    files={}
    blocked={}
    owner_rank={}
    for k in levels:
        folder=out/f'k{k}';folder.mkdir();files[k]=folder/'rr_graph.xml'
        blocked[k]={edge for site,edges in sites.items() if bucket(site)<k for edge in edges}
        for u,v in blocked[k]:owner_rank.setdefault(str(u).encode(),{})[int(v)]=next(l for l in levels if (u,v) in blocked[l])
    hits=Counter()
    pat=re.compile(rb'<edge (sink_node|src_node)="(\d+)" (sink_node|src_node)="(\d+)" switch_id="\d+"')
    from contextlib import ExitStack
    with ExitStack() as stack:
        src=stack.enter_context(graph.open('rb'))
        streams={k:stack.enter_context(f.open('xb')) for k,f in files.items()}
        for line in src:
            mask_level=17
            if b'<edge ' in line:
                match=pat.search(line)
                if match:
                    u,v=(match[4],match[2]) if match[1]==b'sink_node' else (match[2],match[4])
                else:
                    attrs=dict(re.findall(rb'(src_node|sink_node)="(\d+)"',line));u,v=attrs[b'src_node'],attrs[b'sink_node']
                if u in owner_rank:mask_level=owner_rank[u].get(int(v),17)
            for k,stream in streams.items():
                if k<mask_level:stream.write(line)
                else:hits[k]+=1
    damage={k:defaultdict(set) for k in levels}
    for r in stream_trace(route):
        trace=r['trace']
        if not trace:continue
        tree=None
        for a,b in zip(trace,trace[1:]):
            if a.switch<0 or a.low[2]==b.low[2] or a.kind=='OPIN':continue
            edge=a.inode,b.inode
            for k in levels:
                if edge not in blocked[k]:continue
                if tree is None:tree=from_trace(trace,g.switches)
                damage[k][r['net']].update(downstream_pins(tree,b.inode))
    for k in levels:
        assert hits[k]==len(blocked[k])
        folder=out/f'k{k}';graph_file=files[k]
        write(folder/'completion.json',dict(passed=True,graph=str(graph_file),sha256=sha(graph_file),level=k,total_locations=len(sites),remaining_locations=sum(bucket(s)>=k for s in sites),lost_SB_pairs=len({tuple(sorted(e)) for e in blocked[k]}),lost_arcs=hits[k],damaged_connections={n:sorted(ps) for n,ps in damage[k].items()},all_omitted_sites=sorted(s for s in sites if bucket(s)<k)))
    write(out/'geometry.json',dict(passed=True,levels=levels,seconds=time.monotonic()-start))
    rows={}
    for k in levels:
        folder=out/f'k{k}';t=time.monotonic()
        with (folder/'index.log').open('x') as log:
            code=subprocess.run([sys.executable,'-B',here.parent/'build_joint_graph_indexes_v1.py','--graph',files[k],'--output',folder/'index'],stdout=log,stderr=subprocess.STDOUT,timeout=1800).returncode
        rows[k]=dict(code=code,seconds=time.monotonic()-t);write(out/'index_rows.json',rows)
    write(out/'completion.json',dict(passed=all(r['code']==0 for r in rows.values()),rows=rows,complete_s=time.monotonic()-start))
if __name__=='__main__':build(*(Path(s).resolve() for s in sys.argv[1:]))
