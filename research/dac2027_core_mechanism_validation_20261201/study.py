"""Shared interfaces to the immutable, archived P0 experiment."""
import csv
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
FROZEN = ROOT.parent / 'budgeted_repair_convergence_20261130'
sys.path.insert(0, str(FROZEN))
import routing as rt
from common import DATA, DEV, PANEL, RED, digest, read, sha, write, historical
from pool import nodes, branch, merge
from native_supply_control import prior_queries
from density_repair import prepare_pool, totals
from forward_select import select

E1 = ['clstm_like.small_s25', 'robot_rl_s21']
E2 = ['clstm_like.small_s23', 'clstm_like.small_s25']
ARCHIVE = Path(os.environ.get('P0_ARCHIVE', str(DATA) + '_convergence_20261130')) / 'research' / FROZEN.name
INDEX = read(FROZEN/'case_manifest.json')

def csv_write(path, rows):
    with path.open('w', newline='') as f:
        writer = csv.DictWriter(f, list(dict.fromkeys(k for r in rows for k in r)))
        writer.writeheader()
        writer.writerows(rows)

def ids(p):
    return {str(n): sorted(rows) for n, rows in p.pool.items()}

def inputs(tag):
    ctx = rt.dev_context(tag)
    _, case, _ = historical(tag)
    manifest = INDEX[tag]
    assert sha(case/'pool.json') == manifest['original_pool_sha256']
    native = read(DATA/manifest['native'])
    obs = Path(native['observation'])
    route = rt.run_dir(obs)/'routed.route'
    assert sha(route) == native['route_sha256'] and rt.require_publication_proof(obs)
    return ctx, case/'pool.json', route

def load_pool(tag):
    ctx, file, route = inputs(tag)
    p = rt.problem(ctx)
    rt.load_original(p, file)
    assert ids(p) == INDEX[tag]['original_pool']
    native = rt.augment(p, route)
    verify_pool(tag, p, native)
    return ctx, p, native

def verify_pool(tag, p, native):
    assert {str(n): k for n,k in native.items()} == INDEX[tag]['native_trees']
    assert ids(p) == INDEX[tag]['augmented_pool']
    assert digest(ids(p)) == INDEX[tag]['augmented_pool_digest']

def pool_constraints(ctx,p):
    return prepare_pool(p,rt.require_publication_proof(Path(ctx['source']))['resource_axes'],ctx['limits'])

def direct(ctx,p,native,params):
    capacity,fixed,caps=params
    order=ctx['order']
    axes,_=totals(p,order,[native[n] for n in order],fixed,capacity,caps)
    over=[k for k in axes if axes[k]>caps[k]]
    if not over:
        return order
    return [n for n in order if any(r['axes'][k]<p.pool[n][native[n]]['axes'][k]
                                    for r in p.pool[n].values() for k in over)]

def choose(ctx,p,keys,active,params):
    avail,fixed,caps=params
    options={n:rows if n in active else {keys[n]:rows[keys[n]]} for n,rows in p.pool.items()}
    pick=select(ctx['order'], options, avail, fixed, caps)
    if 'ids' in pick:
        a,fit=totals(p,ctx['order'],pick['ids'],fixed,avail,caps)
        assert fit and a==pick['axes']
    return pick
