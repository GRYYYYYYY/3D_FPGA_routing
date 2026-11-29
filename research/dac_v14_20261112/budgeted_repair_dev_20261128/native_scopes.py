"""Prepare an unrestricted VPR control for every distinct expanded scope."""
import json
import sys
import time
import subprocess
from pathlib import Path
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parent))
from retained_prefix_workflow import read, write, sha
from current_resource_bundle_v2 import serialize_request
from measure_process_tree_v1 import measure

def main(native, expansion, out):
    start=time.monotonic()
    out.mkdir()
    reg=read(native/'registration.json')
    source=reg['roles']['joint_native']
    candidates=read(expansion/'completion.json')['candidates']
    scopes=list(dict.fromkeys(json.dumps(c['scope'],sort_keys=True) for c in candidates))
    wanted={(int(n),p) for scope in scopes for n,pins in json.loads(scope).items() for p in pins}
    critical={}
    trace=Path(source['source'])/'native_sta_frontier.jsonl'
    for line in trace.open():
        r=json.loads(line)
        if r['type']=='pin' and (r['net'],r['pin']) in wanted:
            assert r['route_tree_present'] and not r['ignored']
            critical[r['net'],r['pin']]=r['setup_criticality_raw']
    assert wanted==critical.keys()
    reg['roles']={}
    binds=dict(source['source_sha256'])
    binds.update({str(f):sha(f) for f in [trace,expansion/'completion.json',Path(__file__).resolve()]})
    for i,scope in enumerate(scopes):
        removed=json.loads(scope)
        cuts=[dict(net=int(n),pins=pins,ordered_queries=[dict(net=int(n),pin=p,raw_criticality=critical[int(n),p]) for p in pins])
              for n,pins in removed.items()]
        req,_,queries=serialize_request(cuts)
        path=out/f'request_{i}.txt'
        path.write_text(req)
        binds[str(path)]=sha(path)
        reg['roles'][f'scope_{i}']=dict(source,scope='same_expanded_connections',request=str(path),queries=queries,
                                       removed_pins=removed,source_sha256=binds)
    reg['source_sha256']=binds
    write(out/'registration.json',reg)
    write(out/'plan.json',dict(scopes=[json.loads(s) for s in scopes],startup_seconds=time.monotonic()-start,source=sha(native/'registration.json')))
    result=measure([sys.executable,'-B',str(here.parent/'run_joint_crossing_source_transactions_v2.py'),'--batch',str(out)],out/'measurement')
    assert result['passed'] and read(out/'completion.json')['passed']
if __name__=='__main__':
    main(*(Path(s).resolve() for s in sys.argv[1:]))
