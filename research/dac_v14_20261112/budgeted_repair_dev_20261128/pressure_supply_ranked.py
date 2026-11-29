"""Declare the family of tile SB outages before inspecting the common root."""
from collections import Counter,defaultdict
import re
import shutil
import sys
import time
from pathlib import Path
import numpy as np
from pool import FullRouteGraphCache, read, write, sha, run_dir, stream_trace, from_trace
from coordinated_repair_tree import downstream_pins

def prepare(config, root, out, minimum_nets=1, ordinal=0):
    start=time.monotonic()
    out.mkdir()
    base=read(config)
    graph=Path(base['files']['graph']['path'])
    cache=FullRouteGraphCache(graph,base['full_graph_cache']['path'])
    g=cache.g
    assert shutil.disk_usage(out).free>80*1024**3
    # A LaZagna custom SB location mask on the supplied stable-ID RR graph.
    # No changed planar or CB edges. Families include every physical SB tile.
    sites=defaultdict(set)
    for i in range(0,len(g.edges),500000):
        encoded=g.edges[i:i+500000]//g.stride
        u=(encoded//g.n).astype(np.int64)
        v=(encoded%g.n).astype(np.int64)
        mask=(g.nodes[u,4]!=g.nodes[v,4]) & (g.nodes[u,1]!=3)
        for a,b in zip(u[mask].tolist(),v[mask].tolist()):
            sites[int(g.nodes[a,2]),int(g.nodes[a,3])].add((a,b))
    write(out/'registration.json',dict(family='Full supply and all single SB location omissions; preserve RR ids and CB connectivity, delay and width.',
          locations=sorted(sites),source_graph_sha256=sha(graph),minimum_damaged_nets=minimum_nets,ordinal=ordinal,scope='Zero-indexed registered ordinal among sites meeting the registered minimum damaged-net count, lexicographic (x,y) across all locations on the common root.',
          root_sha256=sha(run_dir(root)/'routed.route'),envelope='Require FULL, CPD at most the common original root, no additional hold violation, wire ceil(root*1.001), SB and CB at most root. Recovery feasibility needs no strict decrease.',
          selection='Greedy and exact receive identical frozen partial trees and per-net tree pools. Record missing candidates, incompatibilities and cost.'))
    damage=defaultdict(lambda:defaultdict(set))
    for row in stream_trace(run_dir(root)/'routed.route'):
        if not row['trace']:continue
        tree=None
        for a,b in zip(row['trace'],row['trace'][1:]):
            if a.switch<0 or a.low[2]==b.low[2] or a.kind=='OPIN':continue
            site=tuple(a.low[:2])
            assert (a.inode,b.inode) in sites[site]
            if tree is None:tree=from_trace(row['trace'],g.switches)
            damage[site][row['net']].update(downstream_pins(tree,b.inode))
    eligible=sorted(k for k,v in damage.items() if len(v)>=minimum_nets)
    if not eligible:
        write(out/'completion.json',dict(passed=True,status='no matching root damage',minimum_nets=minimum_nets,site_count=len(sites)))
        return
    site=eligible[ordinal]
    bad=sites[site]
    sources={str(a).encode() for a,_ in bad}
    graph_out=out/'rr_graph.xml'
    pat=re.compile(rb'<edge sink_node="(\d+)" src_node="(\d+)" switch_id="(\d+)">')
    removed=Counter()
    with graph.open('rb') as src,graph_out.open('xb') as dst:
        for line in src:
            if b'<edge ' in line:
                match=pat.search(line)
                if match:
                    u,v=match[2],match[1]
                else:
                    attrs=dict(re.findall(rb'(src_node|sink_node)="(\d+)"',line))
                    u,v=attrs[b'src_node'],attrs[b'sink_node']
                if u in sources:
                    edge=int(u),int(v)
                    if edge in bad:
                        removed[edge]+=1
                        continue
            dst.write(line)
    assert set(removed)==bad and all(x==1 for x in removed.values())
    write(out/'completion.json',dict(passed=True,graph=str(graph_out),sha256=sha(graph_out),site=site,
          location_count=len(sites),damaged_instances=len(damage),eligible_sites=len(eligible),unaffected_instances=len(sites)-len(damage),
          lost_vertical_edges=len(bad),lost_SB_pairs=len({tuple(sorted(e)) for e in bad}),
          damaged_connections={n:sorted(pins) for n,pins in damage[site].items()},
          all_damage={str(k):sum(map(len,v.values())) for k,v in sorted(damage.items())},seconds=time.monotonic()-start))
if __name__=='__main__':
    prepare(*(Path(s).resolve() for s in sys.argv[1:4]),minimum_nets=int(sys.argv[4]) if len(sys.argv)>4 else 1, ordinal=int(sys.argv[5]) if len(sys.argv)>5 else 0)
