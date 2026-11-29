"""Retain legal non-dominated recovered routes with their actual endpoint vectors and cost boundaries."""
from pathlib import Path
from pool import read,write,sha,run_dir,require_publication_proof
from report import changes
here=Path(__file__).resolve().parent
def collect(panel,direct,augmented,expansion):
    rows={}
    for tag,entry in read(panel/'completion.json')['rows'].items():
        if entry['status']!='completed':
            rows[tag]=dict(status=entry['status'],root_status=entry.get('root_status'));continue
        case=Path(entry['result']);reg=read(case/'registration.json')
        root=Path(entry['root']);root_vec=read(root/'endpoint_vector.json')
        offers={}
        def add(label,r):
            if r.get('status')!='accepted':return
            obs=Path(r['observation']);route=sha(run_dir(obs)/'routed.route')
            if route not in offers:
                axes=require_publication_proof(obs)['resource_axes']
                assert all(axes[k]<=v for k,v in reg['limits'].items())
                v=read(obs/'endpoint_vector.json')
                delta=changes(root_vec,v)
                assert not delta['hold_violation_regressions'] and v['cpd_s']<=reg['CPD_s']
                manifest=read(run_dir(obs)/'manifest.json')
                graph=Path(manifest['command'][manifest['command'].index('--read_rr_graph')+1])
                assert manifest['shared_inputs'][str(graph)]['sha256']==reg['graph_sha256']
                offers[route]=dict(axes=axes,CPD_ns=v['cpd_s']*1e9,endpoint=delta,observation=str(obs),roles=[])
            offers[route]['roles'].append(label)
        for arm,x in read(case/'completion.json')['rows'].items():
            for trial in x['attempts']:add('bounded/'+arm,trial.get('outcome',{}))
        cf=here/'conflict_transfer_01'/tag/'completion.json'
        if cf.exists():add('reopen_prefix',read(cf)['outcome'])
        add('free_native',read(direct/'rows.json')[tag])
        af=augmented/tag/'completion.json'
        if af.exists():
            for arm,x in read(af)['rows'].items():
                for trial in x['attempts']:add(arm,trial.get('outcome',{}))
        ef=expansion/tag/'completion.json'
        if ef.exists():add('reopen_passive',read(ef))
        def axes(r):return (r['CPD_ns'],*(r['axes'][v] for v in ('wirelength','SB_pairs','CB_sources')))
        front=[]
        for key,r in offers.items():
            val=axes(r)
            if not any(axes(b)!=val and all(x<=y for x,y in zip(axes(b),val)) for b in offers.values()):front.append(key)
        rows[tag]=dict(status='completed',supply=reg['graph_sha256'],root=reg['root'],limits=reg['limits'],CPD_s=reg['CPD_s'],offers=offers,front=front)
    return rows
if __name__=='__main__':
    write(here/'supply_frontier.json',dict(dimensions=['CPD','wirelength','SB_pairs','CB_sources'],scope='Observed legal, budget-admitted points from the same damaged root on the identical reduced graph. Equal physical/CPD coordinates may have different setup/hold vectors. Complete costs remain attached only to matched execution boundaries.',rows=collect(here/'density_transfer_01',here/'direct_native_transfer_01',here/'native_deficit_01',here/'native_deficit_expand_01')))
