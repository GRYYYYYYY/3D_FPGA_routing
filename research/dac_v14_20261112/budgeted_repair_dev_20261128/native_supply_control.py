"""Free VPR reconnection from the same damaged trees on a reduced supply."""
from collections import defaultdict
from itertools import zip_longest
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import time

from pool import FullRouteGraphCache, from_trace, nodes, prune_sinks, read, require_publication_proof, run_dir, sha, stream_trace, write
from current_resource_bundle_v2 import serialize_request
from report import changes

HERE = Path(__file__).resolve().parent
SRC = HERE / 'src'
OBSERVER = HERE.parent / 'structural_p1_sta_01/observer/observe.py'

def execute(command, log):
    env = dict(os.environ, PYTHONPATH=str(HERE.parent))
    with log.open('x') as output:
        subprocess.run([sys.executable, '-B', *command], env=env, stdout=output,
                       stderr=subprocess.STDOUT, timeout=1800, check=True)

def compare_trees(root, carrier, scope, switches):
    kept = {}
    untouched = 0
    for a, b in zip_longest(stream_trace(root), stream_trace(carrier)):
        assert a and b and a['net'] == b['net']
        net = a['net']
        if net not in scope:
            assert a['trace'] == b['trace']
            untouched += 1
            continue
        x, y = (from_trace(row['trace'], switches) for row in (a, b))
        assert x['root'] == y['root'] and x['sinks'] == y['sinks']
        x, y = (prune_sinks(tree, scope[net]) for tree in (x, y))
        assert x == y
        kept[net] = nodes(x)
    assert set(kept) == set(scope)
    return kept, untouched

def prior_queries(root, scope):
    raw = {}
    trace = run_dir(root) / 'native_sta_frontier.jsonl'
    for line in trace.open():
        r = json.loads(line)
        net, pin = r.get('net'), r.get('pin')
        if r['type'] == 'pin' and net in scope and pin in scope[net]:
            c = r['setup_criticality_raw']
            assert math.isfinite(c) and r['route_tree_present'] and not r['ignored'] and not r['driver']
            raw[net, pin] = dict(net=net, pin=pin, raw_criticality=c)
    cuts = [dict(net=n, pins=pins, ordered_queries=[raw[n, p] for p in pins]) for n, pins in scope.items()]
    return serialize_request(cuts)

def run(control, entry, supply, out):
    t = time.monotonic()
    out.mkdir()
    case = Path(entry['result'])
    reg = read(case / 'registration.json')
    exact = read(case / 'completion.json')['rows']['exact']['attempts'][-1]['outcome']
    assert exact['status'] == 'accepted'
    carrier, root = Path(exact['observation']), Path(entry['root'])
    source, original = run_dir(carrier), run_dir(root) / 'routed.route'
    scope = {int(n): ps for n, ps in reg['scope'].items()}
    graph = read(supply / 'completion.json')
    full = supply / 'index/full_cache'
    cache = FullRouteGraphCache(graph['graph'], full)
    assert sha(original) == reg['root'] and sha(graph['graph']) == reg['graph_sha256']
    assert all(sha(run_dir(root)/name) == sha(source/name) for name in ('packed.net','placed.place'))
    rv = read(root / 'endpoint_vector.json')
    assert rv['constraints_sha256'] == read(carrier/'endpoint_vector.json')['constraints_sha256']
    kept, untouched = compare_trees(original, source/'routed.route', scope, cache.g.switches)
    request, _, queries = prior_queries(root, scope)
    req = out / 'request.txt'
    req.write_text(request)
    role = dict(source=str(source), removed_pins=scope, fixed_target_paths=False, queries=queries,
                source_sha256={str(f):sha(f) for f in (req, original, source/'routed.route', case/'registration.json', control)})
    write(out/'registration.json', dict(roles=dict(native=role), limits=reg['limits'], CPD_s=reg['CPD_s'],
          graph=graph['sha256'], unchanged_net_records=untouched, shared_retained_node_counts={n:len(v) for n,v in kept.items()}))
    execute([SRC/'run_serial_seed_resource_state_analysis_stream_v1.py', '--source', source, '--batch',out/'native',
             '--native-cases',req,'--objective','weighted_soft','--seed-order','delay_rr_id','--vertical-cost-weight','0','--trace-off'], out/'native.log')
    terminal = read(out/'native/completion.json')
    assert terminal['passed']
    native_kept = defaultdict(set)
    for line in (Path(terminal['run'])/'joint_native.log').open():
        v=line.split()
        if v[0]=='KEEP':native_kept[int(v[1])].add(int(v[2]))
    assert native_kept == kept
    execute([SRC/'audit_native_feedback_objective_cached.py','--batch',out,'--role','native','--cache',supply/'index/audit_cache','--output',out/'audit'],out/'audit.log')
    actual = read(out/'audit/analysis.json')
    assert actual['passed']
    result = dict(status=actual['status'], queries=len(actual['queries']), attempts=len(actual['attempts']), scope=len(scope),
                  kept_verified=True, pins=len(queries))
    if actual['candidate_route']:
        obs = out/'observation'
        cfg = read(case/'input_0.json')
        assert cfg['files']['graph']['sha256']==graph['sha256']
        cfg['files']['route'] = dict(path=actual['candidate_route'],sha256=actual['candidate_sha256'])
        write(out/'input.json',cfg)
        execute([OBSERVER,'--inputs',out/'input.json','--output',obs],out/'observe.log')
        axes = require_publication_proof(obs)['resource_axes']
        v=read(obs/'endpoint_vector.json')
        delta=changes(rv,v)
        rejected=[k for k,b in reg['limits'].items() if axes[k]>b]
        if v['cpd_s']>reg['CPD_s']:rejected.append('CPD')
        if delta['hold_violation_regressions']:rejected.append('hold')
        result.update(status='envelope_rejected' if rejected else 'accepted', rejected=rejected, axes=axes,
                      CPD_ns=v['cpd_s']*1e9, endpoint=delta, observation=str(obs))
    result.update(complete_s=time.monotonic()-t)
    write(out/'completion.json',result)
    return result

def main(panel, out):
    out.mkdir()
    entries=read(panel/'completion.json')['rows']
    control=out/'registration.json'
    write(control,dict(cases=list(entries),policy='For each legal root, use a verified legal reduced-graph carrier to load VPR. Before the first search remove every damaged connection from every affected carrier tree. Check identical surviving source, edges, switches, terminals and unchanged off-scope traces against the pruned original. Match actual native KEEP nodes; use only original-root raw criticalities, zero preset paths and native unconstrained weighted search. Reuse the previous timing and wire/SB/CB criteria. Conditional control given the legal carrier; carrier acquisition is outside this measured time.',sources={str(f):sha(f) for f in (Path(__file__),SRC/'h3d_joint_native_repair.h',SRC/'run_serial_seed_resource_state_analysis_stream_v1.py',SRC/'audit_native_feedback_objective_cached.py',OBSERVER,panel/'completion.json')}))
    rows={}
    for tag,entry in sorted(entries.items(),key=lambda pair:not pair[1].get('reuse')):
        if entry['status']!='completed':
            rows[tag]=dict(status=entry['status'],root_status=entry['root_status'])
        else:
            supply=HERE/'density_tpu_01/k4' if entry.get('reuse') else panel/tag/'supply'
            try:rows[tag]=run(control,entry,supply,out/tag)
            except Exception as e:
                import traceback
                rows[tag]=dict(status='error',reason=repr(e))
                (out/tag/'error.txt').write_text(traceback.format_exc())
        write(out/'rows.json',rows)
    write(out/'completion.json',dict(passed=all(r['status']!='error' for r in rows.values()),rows=rows))
if __name__=='__main__':main(*(Path(x).resolve() for x in sys.argv[1:]))
