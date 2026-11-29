"""Finite-tree construction, observation identity and complete acceptance."""
from collections import Counter
from copy import deepcopy
from functools import lru_cache
import time
from common import *
from pool import Problem,FullRouteGraphCache,from_trace,prune_sinks,stream_trace,run_dir,require_publication_proof
from density_repair import generate,prepare_pool,totals
from forward_select import select
from report import changes

def problem(ctx):
    cfg=ctx['reduced']
    graph=FullRouteGraphCache(cfg['files']['graph']['path'],cfg['full_graph_cache']['path'])
    p=Problem.__new__(Problem)
    p.cache,p.g,p.meta=graph,graph.g,{}
    p.pins={int(n):ps for n,ps in ctx['scope'].items()}
    p.root_file=run_dir(Path(ctx['source']))/'routed.route'
    assert sha(p.root_file)==ctx['root']
    p.original,p.background={},Counter()
    for r in stream_trace(p.root_file):
        if not r['trace']:continue
        if r['net'] in p.pins:p.original[r['net']]=from_trace(r['trace'],p.g.switches)
        else:p.background.update({i.inode for i in r['trace']})
    assert p.original.keys()==p.pins.keys()
    p.kept={n:prune_sinks(t,p.pins[n]) for n,t in p.original.items()}
    p.pool={n:{} for n in p.original}
    return p

def augment(p,native_route):
    keys={}
    for rec in stream_trace(native_route):
        n=rec['net']
        if n in p.pins:keys[n]=p.add(n,from_trace(rec['trace'],p.g.switches),'physical native')
    assert keys.keys()==p.pins.keys()
    return keys

def load_original(p,file):
    for ns,rows in read(file).items():
        for key,row in rows.items():
            tree=row['tree']
            tree['edges']={int(v):tuple(e) for v,e in tree['edges'].items()}
            tree['sinks']={int(pin):v for pin,v in tree['sinks'].items()}
            assert p.add(int(ns),tree,'sealed')==key

def dev_context(tag):
    e,c,_=historical(tag)
    reg=read(c/'registration.json')
    cfg=read(PANEL/'supply'/tag/'inputs.json')
    return context(Path(e['root']),cfg,reg['scope'],reg['limits'],reg['CPD_s'],reg['order'])

def context(root,cfg,scope,caps,cpd,order):
    red=deepcopy(cfg)
    supply=read(RED/'completion.json'); index=RED/'index/full_cache'
    red['files']['graph']=dict(path=supply['graph'],sha256=supply['sha256'])
    red['full_graph_cache']=dict(path=str(index),completion_sha256=sha(index/'completion.json'))
    return dict(source=str(root),root=cfg['files']['route']['sha256'],original=cfg,reduced=red,scope=scope,
        limits=caps,CPD_s=cpd,order=order,root_vector=sha(root/'endpoint_vector.json'))

def selection(p,ctx,keys,scope_rule):
    avail,fixed,caps=prepare_pool(p,require_publication_proof(Path(ctx['source']))['resource_axes'],ctx['limits'])
    order=ctx['order']
    active=order; options=p.pool
    if keys and scope_rule=='restricted':
        axes,_=totals(p,order,[keys[n] for n in order],fixed,avail,caps)
        over=[k for k,v in axes.items() if v>caps[k]]
        if over:
            active=[n for n in order if any(row['axes'][k]<p.pool[n][keys[n]]['axes'][k] for row in p.pool[n].values() for k in over)]
            options={n:rows if n in active else {keys[n]:rows[keys[n]]} for n,rows in p.pool.items()}
    pick=select(order,options,avail,fixed,caps)
    if 'ids' in pick:
        axes,fit=totals(p,order,pick['ids'],fixed,avail,caps)
        assert fit and axes==pick['axes']
    return pick,active

def signature(ctx,cfg,ids):
    return digest(dict(files=identities(cfg),cache=cfg['full_graph_cache']['completion_sha256'],
        args=cfg['analysis_arguments'],observer=sha(OBSERVER.parent/'artifact_manifest.json'),
        root=ctx['root'],root_vector=ctx['root_vector'],scope=ctx['scope'],order=ctx['order'],
        caps=ctx['limits'],cpd=ctx['CPD_s'],tuple=ids))

def assess(ctx,cfg,ids,obs,mode,source=None):
    reg=read(obs/'registration.json'); assert sha(reg['input_config'])==reg['input_sha256']
    old=read(reg['input_config'])
    assert signature(ctx,old,ids)==signature(ctx,cfg,ids)
    package=OBSERVER.parent/'artifact_manifest.json'
    for path in [package,*[Path(row['path']) for row in old['files'].values()]]:
        assert reg['source_sha256'][str(path)]==(sha(package) if path==package else next(row['sha256'] for row in old['files'].values() if Path(row['path'])==path))
    proof=require_publication_proof(obs)
    route=run_dir(obs)/'routed.route'
    assert sha(route)==cfg['files']['route']['sha256']
    axes=proof['resource_axes']; v=read(obs/'endpoint_vector.json')
    delta=changes(read(Path(ctx['source'])/'endpoint_vector.json'),v)
    rejected=[k for k,b in ctx['limits'].items() if axes[k]>b]
    if v['cpd_s']>ctx['CPD_s']:rejected.append('CPD')
    if delta['hold_violation_regressions']:rejected.append('hold')
    return dict(status='accepted' if not rejected else 'envelope_rejected',rejected=rejected,physical=True,axes=axes,
        timing=not any(k in rejected for k in ('CPD','hold')),CPD_ns=v['cpd_s']*1e9,endpoint=delta,
        evaluation_id=relative(obs),evaluation_signature=signature(ctx,cfg,ids),tree_tuple_sha256=digest(ids),
        route_sha256=sha(route),route=str(route),evaluation_mode=mode,reused_from_evaluation_id=source)

def cached(outcome,expected_signature,call_id):
    if outcome["evaluation_signature"]!=expected_signature:return None
    result=deepcopy(outcome)
    result.update(evaluation_mode='reused',evaluation_id=call_id,reused_from_evaluation_id=outcome['evaluation_id'])
    return result

def evaluate(ctx,route,ids,folder,invoke,old=None):
    cfg=deepcopy(ctx['reduced'])
    cfg['files']['route']=dict(path=str(route),sha256=sha(route))
    if old:
        obs=Path(old['observation'])
        if old.get('sha256')==cfg['files']['route']['sha256']:
            registration=read(obs/'registration.json')
            old_config=read(registration['input_config'])
            # The caller indexed this attempt under its original root and tuple.
            historical_signature=signature(ctx,old_config,ids)
            if (historical_signature==signature(ctx,cfg,ids)
                    and registration['source_sha256'][str(OBSERVER.parent/'artifact_manifest.json')]==sha(OBSERVER.parent/'artifact_manifest.json')):
                evidence=assess(ctx,old_config,ids,obs,'historical')
                return cached(evidence,signature(ctx,cfg,ids),relative(folder))
    manifest=folder.with_suffix('.json');write(manifest,cfg)
    invoke([sys.executable,'-B',OBSERVER,'--inputs',manifest,'--output',folder],folder.with_suffix('.log'))
    return assess(ctx,cfg,ids,folder,'fresh')
