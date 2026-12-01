"""Check the published evidence without launching routing or changing any receipts."""
import csv
import json
from pathlib import Path
from study import *

def main():
    audit=read(ROOT/'input_audit.json')
    files={}
    def check(path,h):
        path=Path(path)
        if path not in files:files[path]=sha(path)
        assert files[path]==h,path
    for p,h in audit['files'].items():check(p,h)
    for p,h in read(PANEL/'registration.json')['source_sha256'].items():check(p,h)
    for p,h in read(ROOT/'runtime_v2/binding.json')['sha256'].items():check(p,h)
    for info in audit['cases'].values():
        for name in ('original','reduced'):
            cache=info['context'][name]['full_graph_cache']
            directory=Path(cache['path'])
            check(directory/'completion.json',cache['completion_sha256'])
            full=read(directory/'completion.json')
            parent=Path(full['parent_cache'])
            check(parent/'completion.json',full['parent_completion_sha256'])
            for loc in (parent,directory):
                for p,h in read(loc/'completion.json')['payload_sha256'].items():check(loc/p,h)
    for num in (1,2):
        d=ROOT/f'experiment{num}'
        reg=read(d/'registration.json')
        for name,h in reg['hashes'].items():check(ROOT/name if name=='input_audit.json' else d/name,h)
        v=read(d/'registration_v2.json')
        check(d/'registration.json',v['parent'])
        check(ROOT/'runtime_v2/binding.json',v['binding'])
        for x in v['failed_v1']:check(x['log'],x['sha256'])
        for raw in (d/'sta_receipts').glob('*/*.json'):
            a=read(raw)
            check(a['source'],a['sha256'])
            r=read(a['source'])
            assert all(a[k]==x for k,x in r.items())
            assert a['status'] in ('accepted','envelope_rejected','stuck','timeout')
            for obs in a['observations']:
                for p,h in obs['paths'].items():check(p,h)
                check(obs['route'],obs['route_sha256'])
                regfile=next(Path(p) for p in obs['paths'] if p.endswith('/registration.json'))
                for path,entry in read(regfile.parent/'input_seal.json')['inputs'].items():
                    assert entry['passed']
                    check(path,entry['sha256'])
                obsreg=read(regfile)
                cfg=read(obsreg['input_config'])
                check(obsreg['input_config'],obsreg['input_sha256'])
                for item in cfg['files'].values():check(item['path'],item['sha256'])
                tag=raw.parent.name
                ctx=audit['cases'][tag]['context']
                assert all(cfg['files'][k]['sha256']==v['sha256'] for k,v in ctx['reduced']['files'].items() if k!='route')
                assert cfg['analysis_arguments']==ctx['reduced']['analysis_arguments']
                proof=rt.require_publication_proof(regfile.parent)
                assert proof['resource_axes']==obs['axes']
                ep=read(regfile.parent/'endpoint_vector.json')
                diff=rt.changes(read(Path(ctx['source'])/'endpoint_vector.json'),ep)
                assert ep['cpd_s']*1e9==obs['CPD_ns'] and diff==obs['endpoint']
                rejected=[k for k,lim in ctx['limits'].items() if obs['axes'][k]>lim]
                if ep['cpd_s']>ctx['CPD_s']:rejected.append('CPD')
                if diff['hold_violation_regressions']:rejected.append('hold')
                assert rejected==obs['rejected'] and obs['physical'] and obs['status']==('envelope_rejected' if rejected else 'accepted')
            pick=r['choice']['pick']
            if 'ids' in pick:
                order=audit['cases'][raw.parent.name]['context']['order']
                assert all(k in a['choice']['options'][str(n)] for n,k in zip(order,pick['ids'],strict=True))
                assert a['observations'][-1]['ids']==pick['ids']
            if a['status']=='accepted':assert a['observations'][-1]['status']=='accepted'
    for tag,spec in read(ROOT/'experiment2/topology_comparison.json').items():
        check(spec['reconstructed_file'],spec['sha256'])
        p=rt.problem(rt.dev_context(tag))
        import gzip
        with gzip.open(spec['reconstructed_file'],'rt') as archive:
            for line in archive:
                n,k,t=json.loads(line)
                t['edges']={int(v):tuple(e) for v,e in t['edges'].items()}
                t['sinks']={int(i):v for i,v in t['sinks'].items()}
                assert p.add(int(n),t,'verify')==k
        actual=read(ROOT/'experiment2/sta_receipts'/tag/'T2.json')
        assert ids(p)==actual['choice']['options']
    with (ROOT/'all_results.csv').open() as f: rows=list(csv.DictReader(f))
    assert len(rows)==102
    for mode in ('A','B'):
        for tag in E1:
            draws=[r for r in rows if r['case']==tag and r['mode']==mode and r['method']=='D3']
            assert {int(r['seed']) for r in draws}==set(range(20261201,20261221))
    print(f'{len(rows)} scientific rows; {len(files)} distinct file digests verified')
if __name__=='__main__':main()
