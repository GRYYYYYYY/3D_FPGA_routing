"""Free VPR recovery from the common full-supply root with a verified reduced edge mask."""
from collections import defaultdict
from pathlib import Path
import sys
import time
import traceback
import numpy as np
from native_supply_control import HERE, SRC, OBSERVER, execute, prior_queries
from pool import FullRouteGraphCache, from_trace, nodes, prune_sinks, read, require_publication_proof, run_dir, sha, stream_trace, write
from report import changes

def prove_mask(config, reduced, out):
    a=FullRouteGraphCache(config['files']['graph']['path'],config['full_graph_cache']['path'])
    spec=read(reduced/'completion.json')
    b=FullRouteGraphCache(spec['graph'],reduced/'index/full_cache')
    assert a.g.n==b.g.n and a.g.stride==b.g.stride and a.g.switches==b.g.switches
    assert np.array_equal(a.extra,b.extra) and np.array_equal(a.g.nodes,b.g.nodes)
    assert a.meta['switch_timing']==b.meta['switch_timing']
    def split(keys):
        pairs=keys//a.g.stride
        u,v=pairs//a.g.n,pairs%a.g.n
        return u,a.g.nodes[u,4]!=a.g.nodes[v,4]
    keep=np.zeros(a.g.n,dtype=bool)
    for j in range(0,len(b.g.edges),500000):
        u,vertical=split(b.g.edges[j:j+500000])
        keep[u[vertical]]=True
    offset=0
    for j in range(0,len(a.g.edges),500000):
        full=a.g.edges[j:j+500000]
        u,vertical=split(full)
        selected=full[(~vertical)|keep[u]]
        assert np.array_equal(selected,b.g.edges[offset:offset+len(selected)])
        offset+=len(selected)
    assert offset==len(b.g.edges)
    mask=out/'supply_sources.txt'
    ss=np.flatnonzero(keep)
    mask.write_text(str(len(ss))+'\n'+' '.join(map(str,ss))+'\n')
    write(out/'mask_proof.json',dict(original=a.g.receipt,reduced=b.g.receipt,physical_edges=offset,
          removed=len(a.g.edges)-offset,sources=len(ss),sources_sha256=sha(mask),unchanged_nodes=True,switches_equal=True))
    return mask,a
def run(tag,row,dev,red,mask,cache,out):
    t=time.monotonic()
    out.mkdir()
    src=Path(row['root'])
    root=run_dir(src)
    case=Path(row['result'])
    spec=read(case/'registration.json')
    assert spec['root']==sha(root/'routed.route')
    assert spec['graph_sha256']==read(red/'completion.json')['sha256']
    scope={int(n):ps for n,ps in spec['scope'].items()}
    req=out/'request.txt'
    request,_,queries=prior_queries(src,scope)
    req.write_text(request)
    kept={r['net']:nodes(prune_sinks(from_trace(r['trace'],cache.g.switches),scope[r['net']]))
          for r in stream_trace(root/'routed.route') if r['net'] in scope}
    assert set(kept)==set(scope)
    prog=HERE/'supply_native_mask/src/run_serial_seed_resource_state_analysis_stream_v1.py'
    role=dict(source=str(root),removed_pins=scope,fixed_target_paths=False,queries=queries,
              source_sha256={str(f):sha(f) for f in (req,mask,prog,root/'routed.route',case/'registration.json')})
    write(out/'registration.json',dict(roles=dict(native=role),caps=spec['limits'],CPD_s=spec['CPD_s']))
    execute([prog,'--source',root,'--batch',out/'native','--native-cases',req,'--objective','weighted_soft',
             '--seed-order','delay_rr_id','--vertical-cost-weight','0','--supply-mask',mask,'--trace-off'],out/'native.log')
    term=read(out/'native/completion.json')
    assert term['passed']
    actual=defaultdict(set)
    for line in (Path(term['run'])/'joint_native.log').open():
        cells=line.split()
        if cells[0]=='KEEP':actual[int(cells[1])].add(int(cells[2]))
    assert actual==kept
    execute([SRC/'audit_native_feedback_objective_cached.py','--batch',out,'--role','native','--cache',cache.g.directory,
             '--output',out/'audit'],out/'audit.log')
    audit=read(out/'audit/analysis.json')
    assert audit['passed']
    result=dict(status=audit['status'],queries=len(audit['queries']),attempts=len(audit['attempts']),scope=len(scope),pins=len(queries))
    if audit['candidate_route']:
        inp=read(dev/tag/'inputs.json')
        reduced=read(red/'completion.json')
        full=red/'index/full_cache'
        inp['files']['graph']=dict(path=reduced['graph'],sha256=reduced['sha256'])
        inp['files']['route']=dict(path=audit['candidate_route'],sha256=audit['candidate_sha256'])
        inp['full_graph_cache']=dict(path=str(full),completion_sha256=sha(full/'completion.json'))
        manifest=out/'input.json'
        write(manifest,inp)
        obs=out/'observation'
        execute([OBSERVER,'--inputs',manifest,'--output',obs],out/'observation.log')
        axes=require_publication_proof(obs)['resource_axes']
        v=read(obs/'endpoint_vector.json')
        delta=changes(read(src/'endpoint_vector.json'),v)
        rejected=[k for k in axes if axes[k]>spec['limits'][k]]
        if v['cpd_s']>spec['CPD_s']:rejected.append('CPD')
        if delta['hold_violation_regressions']:rejected.append('hold')
        result.update(status='envelope_rejected' if rejected else 'accepted',rejected=rejected,axes=axes,CPD_ns=v['cpd_s']*1e9,
                      endpoint=delta,observation=str(obs),route_sha256=audit['candidate_sha256'])
    result['complete_s']=time.monotonic()-t
    write(out/'completion.json',result)
    return result
def main(panel,red,out):
    out.mkdir()
    build=HERE/'supply_native_mask/build'
    for _ in range(360):
        if (build/'binding.json').exists():break
        time.sleep(5)
    binding=read(build/'binding.json')
    assert sha(build/'bin/vpr')==binding['binary_sha256']
    write(out/'registration.json',dict(source=sha(__file__),binding=sha(build/'binding.json'),cohort=sha(panel/'registration.json'),
          scope='Free native weighted connection searches using original timings, identical damaged nets/pins and retained edges. Prove that the effective search arc set equals the reduced RR graph including switches. Actual FULL and STA on the reduced graph. Initialization on original RR costs; separate reduced-graph carrier controls. Include unsuccessful transactions, fresh validation, and actual per-case full cost.'))
    cfg=read(HERE.parent/'structural_p1_sta_01/tpu_like.small.os.json')
    mask,cache=prove_mask(cfg,red,out)
    rows={}
    while True:
        current=read(panel/'rows.json')
        for tag,row in current.items():
            if tag in rows or row['status'] in ('running','queued'):continue
            if row['status']=='completed':
                try:rows[tag]=run(tag,row,panel,red,mask,cache,out/tag)
                except Exception as e:
                    rows[tag]=dict(status='error',reason=repr(e))
                    (out/tag/'error.txt').write_text(traceback.format_exc())
            else:rows[tag]=dict(status=row['status'],root_status=row.get('root_status'))
            write(out/'rows.json',rows)
        if (panel/'completion.json').exists() and len(rows)==len(current):break
        time.sleep(10)
    write(out/'completion.json',dict(passed=all(r['status']!='error' for r in rows.values()),rows=rows))
if __name__=='__main__':main(*(Path(v).resolve() for v in sys.argv[1:]))
