"""Check the graph and every fixed terminal against the existing cut certificate."""
from itertools import zip_longest
import json
from pathlib import Path
from pool import read, write, sha, run_dir, stream_trace
here=Path(__file__).resolve().parent
cert=here.parent/'BNN_vertical_cut_bound_01'
proof=read(cert/'completion.json')
reg=read(here/'registration.json')
root=Path(reg['root'])
index=Path(reg['indexes'])/'completion.json'
cached=here.parent/'full_route_graph_cache_bnn_01/completion.json'
witness=cert/'fixed_terminals_and_crossings.jsonl'
for file in [cached,witness]:
    assert sha(file)==proof['source_sha256'][str(file)]
assert proof['passed'] and proof['all_nodes_single_layer'] and proof['all_crossings_are_unit_capacity_CB_or_unique_SB_pairs']
assert read(cached)['graph_sha256']==read(index)['graph_sha256']
route=run_dir(root)/'routed.route'
assert sha(route)==reg['source_sha256'][str(route)]
count=mandatory=0
with witness.open() as f:
    for row,ref in zip_longest((r for r in stream_trace(route) if r['trace']), map(json.loads,f)):
        assert row and ref and row['net']==ref['net']
        trace=row['trace']
        assert trace[0].kind=='SOURCE' and trace[0].inode==ref['source']
        assert sorted({(v.pin,v.inode) for v in trace if v.kind=='SINK'})==list(map(tuple,ref['sinks']))
        mandatory+=ref['required_crossings']
        count+=1
assert mandatory==proof['nets_requiring_layer_crossing'] and count==proof['fixed_terminal_nets']
write(here/'bound_scope.json',dict(passed=True,route_sha256=sha(route),graph_sha256=read(index)['graph_sha256'],certificate_sha256=sha(cert/'completion.json'),same_routed_nets_sources_pins_sinks=count,mandatory_crossing_nets=mandatory,total_lower_bound=mandatory,SB_lower_bound_at_CB_cap_5060=mandatory-5060))
