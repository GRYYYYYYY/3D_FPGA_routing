"""One private selection and observation under the frozen outer supervisor."""
import os
import subprocess
import time
from common_m4 import *
from ranked_forward import select as ranked_select


def keys_for(method, pool, native_ids, deficits):
    axes = sorted(deficits, key=lambda k: (-deficits[k], k))
    ranks = {}
    for net, trees in pool.items():
        native_axes = trees[native_ids[net]]['axes']
        ranks[net] = {}
        for key, tree in trees.items():
            use = tree['axes']
            default = (use['total_crossings'], use['SB_pairs'], use['wirelength'], key)
            if method == 'M4' and axes:
                gains = [native_axes[k]-use[k] for k in axes]
                rank = (not all(g >= deficits[k] for g,k in zip(gains, axes)),
                        gains[0] <= 0, *(-g for g in gains), *default)
            else:
                rank = default
            ranks[net][key] = rank
    return ranks


def main(folder):
    spec = read(folder/'spec.json')
    tag, mode, method = (spec[k] for k in ('case','mode','method'))
    ctx, expected, poolfile, archive_route = case(tag)
    observed_rows, phases = [], {}
    def invoke(cmd, log):
        env = dict(os.environ, PYTHONPATH=str(DEV.parent))
        if Path(cmd[2]).name == native_adapter().name:
            env.update(CORE_RUNTIME_BINDING=str(CORE/'runtime_v2/binding.json'),
                       PYTHONPATH=os.pathsep.join([str(Path(cmd[2]).parent),str(DEV.parent)]))
            cmd = list(cmd)
            cmd[2] = native_adapter()
        with log.open('x') as out:
            subprocess.run(cmd,cwd=folder,env=env,stdout=out,stderr=subprocess.STDOUT,check=True)

    begin = time.monotonic()
    route = archive_route
    if mode == 'B':
        prefix = native(ctx,0,folder/'native_0',invoke,folder)
        assert prefix['physical'] and prefix['route_sha256'] == sha(archive_route)
        route = Path(prefix['route'])
        observed_rows.append(observed(ctx,prefix['ids'],prefix,folder/'native_0/observation'))
        phases['native_s'] = time.monotonic()-begin
    start = time.monotonic()
    p = rt.problem(ctx)
    if mode == 'A' and poolfile:
        rt.load_original(p,poolfile)
    else:
        generate(p,ctx['limits'])
    assert ids(p) == expected['original']
    native_ids = rt.augment(p,route)
    assert ids(p) == expected['augmented'] and {str(n):k for n,k in native_ids.items()} == expected['native']
    capacity, fixed, caps = pool_constraints(ctx,p)
    order = ctx['order']
    native_use,_ = totals(p,order,[native_ids[n] for n in order],fixed,capacity,caps)
    phases['pool_s'] = time.monotonic()-start
    start = time.monotonic()
    deficits = {k:native_use[k]-caps[k] for k in ('SB_pairs','CB_sources') if native_use[k]>caps[k]}
    direct_nets = direct(ctx,p,native_ids,(capacity,fixed,caps))
    active = order
    if method == 'M1':
        active = direct_nets
    if method == 'M2':
        active = participants('D2critical',None,order,len(direct_nets),features(ctx,p),[])
    options = {n:trees if n in active else {native_ids[n]:trees[native_ids[n]]} for n,trees in p.pool.items()}
    phases['scope_s'] = time.monotonic()-start
    start = time.monotonic()
    ranks = keys_for(method,options,native_ids,deficits)
    phases['rank_s'] = time.monotonic()-start
    start = time.monotonic()
    pick = ranked_select(order,options,capacity,fixed,caps,ranks)
    phases['forward_s'] = time.monotonic()-start
    status = pick['status']
    changed = {}
    if 'ids' in pick:
        axes,fit = totals(p,order,pick['ids'],fixed,capacity,caps)
        assert fit and axes == pick['axes']
        start = time.monotonic()
        path = folder/'selected.route'
        p.emit(ctx,pick,path)
        phases['emit_s'] = time.monotonic()-start
        outcome = rt.evaluate(ctx,path,pick['ids'],folder/'observation',invoke)
        assert outcome['axes'] == axes and outcome['route_sha256'] == sha(path)
        observed_rows.append(observed(ctx,pick['ids'],outcome,folder/'observation'))
        status = outcome['status']
        for n,key in zip(order,pick['ids']):
            old = native_ids[n]
            if key != old:
                changed[n] = dict(old=old,new=key,delta={k:p.pool[n][key]['axes'][k]-p.pool[n][old]['axes'][k] for k in ctx['limits']})
    write(folder/'outcome.json',dict(status=status,active=active,pick=pick,changed=changed,
          native_use=native_use,deficits=deficits,pool_digest=digest(ids(p)),ranks=ranks,
          first_s=time.monotonic()-spec['start'] if status=='accepted' else None,
          observations=observed_rows,phases=phases))

if __name__=='__main__':
    main(Path(sys.argv[1]))
