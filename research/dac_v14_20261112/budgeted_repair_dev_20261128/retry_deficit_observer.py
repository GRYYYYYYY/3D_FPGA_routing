"""Run a missing observer evaluation using the same verified reduced-graph inputs."""
from pathlib import Path
import sys
from pool import read,write,sha,run_dir
from native_deficit_repair import solve
from expand_native_deficit import run as expand

def recover(panel, tag, reduced, out):
    out.mkdir()
    entry=read(panel/'supply/rows.json')[tag]
    native=read(panel/'direct_native/rows.json')[tag]
    case=Path(entry['result'])
    source=Path(entry['root'])
    assert read(panel/'deficit/rows.json')[tag]['status']=='error'
    assert not (case/'input_0.json').exists()
    actual=panel/'direct_native'/tag/'input.json'
    cfg=read(actual)
    origin=read(panel/'supply'/tag/'inputs.json')
    for key,ref in origin['files'].items():
        if key not in ('graph','route'):assert cfg['files'][key]==ref
    assert origin['analysis_arguments']==cfg['analysis_arguments']
    assert cfg['files']['graph']['sha256']==read(case/'registration.json')['graph_sha256']
    assert cfg['files']['route']['sha256']==sha(run_dir(Path(native['observation']))/'routed.route')
    view=out/'inputs';view.mkdir()
    for filename in ('registration.json','pool.json','completion.json'):
        (view/filename).symlink_to(case/filename)
    (view/'input_0.json').symlink_to(actual)
    write(out/'registration.json',dict(case=tag,original=str(case),template=str(actual),
          hashes={str(f):sha(f) for f in [*view.iterdir(),Path(__file__),Path(solve.__code__.co_filename),Path(expand.__code__.co_filename)]},
          reason='The original finite pool emitted no observer input. Use the verified direct candidate manifest on the identical reduced graph and replace only its route for each candidate.'))
    d=out/'deficit';r=solve(view,source,native,reduced,d)
    statuses={k:v['status'] for k,v in r['rows'].items()}
    additional=None
    if statuses['restricted_exact']=='infeasible_in_finite_pool':
        additional=expand(view,source,reduced,d,native,out/'expansion')['status']
    write(out/'completion.json',dict(case=tag,original_error=str(panel/'deficit'/tag/'error.txt'),
        arms=statuses,expansion=additional,passed=True,deficit=str(d/'completion.json')))
if __name__=='__main__':recover(Path(sys.argv[1]).resolve(),sys.argv[2],Path(sys.argv[3]).resolve(),Path(sys.argv[4]).resolve())
