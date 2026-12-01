"""Verify the sealed inputs and private observations, then publish small evidence."""
import argparse
import json
from register import audit
from shared import (CORE, FROZEN, HOME_DIR, context_for, csv_write, digest,
                    historical_arm, read, rt, sha, write)
from pathlib import Path


def verify_inputs():
    registration = read(HOME_DIR / 'registration.json')
    for name, expected in registration['files'].items():
        assert sha(HOME_DIR / name) == expected, name
    checks, pools, rows = audit()
    assert pools == read(HOME_DIR / 'candidate_pool_manifest.json')
    sealed = read(HOME_DIR / 'input_audit.json')
    # New worktrees relocate only the frozen source files and the binding.
    for path, expected in checks.items():
        file = Path(path)
        if file.is_relative_to(FROZEN) or file.is_relative_to(CORE):
            suffix = '/' + str(file.relative_to(HOME_DIR.parent.parent))
            matches = [value for key, value in sealed.items() if key.endswith(suffix)]
            assert matches == [expected], path
        else:
            assert sealed[path] == expected, path
    assert len(checks) == len(sealed)
    return pools


def collect(output):
    pools = verify_inputs()
    rows, details, observations = [], {}, set()
    identities = {}
    for tag, manifest in pools.items():
        ctx = context_for(tag)
        details[tag] = {}
        for method in ('M1', 'M2', 'M3'):
            row = dict(case=tag, design=tag.rsplit('_s', 1)[0], method=method,
                       damaged=len(ctx['order']), **{k+'_budget': v for k,v in ctx['limits'].items()},
                       CPD_limit_ns=ctx['CPD_s'] * 1e9)
            rows.append(row)
            if manifest['active'] is None:
                row.update(status='not_evaluable', reason='no complete common native tree')
                continue
            folder = HOME_DIR / 'local' / tag / method
            measured = folder / 'measured.json'
            data = read(measured)
            row.update(status=data['status'], wall_s=data['wall_s'], user_s=data['user_s'],
                       system_s=data['system_s'])
            if row['status'] in ('timeout', 'execution_error'):
                row['reason'] = row['status']
                details[tag][method] = dict(measured=str(measured), sha256=sha(measured))
                continue
            assert row['wall_s'] <= 600
            assert data['pool_digest'] == digest(manifest['pool']['augmented'])
            active, direct = data['active'], manifest['active']
            assert len(set(active)) == len(active)
            assert len(active) == (len(ctx['order']) if method == 'M3' else len(direct))
            assert method != 'M1' or active == direct
            native, *selected = data['observations']
            assert native['route_sha256'] == manifest['native_sha']
            assert len(selected) == int('ids' in data['pick'])
            for obs in data['observations']:
                route = Path(obs['route'])
                assert route.is_relative_to(folder) and sha(route) == obs['route_sha256']
                assert obs['evaluation_id'] not in observations
                observations.add(obs['evaluation_id'])
                obsdir = route.parents[2]
                reg = read(obsdir / 'registration.json')
                cfg = read(reg['input_config'])
                recomputed = rt.assess(ctx, cfg, obs['ids'], obsdir, 'fresh')
                assert all(obs[k] == v for k,v in recomputed.items())
                assert all(obs['checks'].values())
                for path, signature in obs['paths'].items():
                    assert sha(path) == signature, path
            row.update(K=len(active), direct_in_scope=len(set(active) & set(direct)),
                       fixed_damaged=row['damaged']-len(active), first_s=data['first_s'],
                       capacity_reject_calls=data['stats']['capacity_rejected_calls'],
                       augmented_trees=sum(map(len,manifest['pool']['augmented'].values())),
                       observation_count=len(data['observations']), **data['phases'])
            row.update({'native_'+k:v for k,v in native['axes'].items()})
            timing = read(folder/'native_0/native/completion.json')['timing']
            row['native_process_s'] = timing['native_process_seconds']
            for label, obs in zip(('native','selected'),data['observations']):
                row.update({label+'_observation_s':obs['observation_s'], label+'_STA_s':obs['STA_s'],
                            label+'_FULL_lower_s':obs['FULL_bounds_s'][0],
                            label+'_FULL_upper_s':obs['FULL_bounds_s'][1]})
            if selected:
                final, = selected
                assert sha(folder/'selected.route') == final['route_sha256']
                ids = data['pick']['ids']
                assert final['ids'] == ids
                keys = manifest['pool']['native']
                expected_changes = {}
                for net, key in zip(ctx['order'],ids,strict=True):
                    assert key in manifest['pool']['augmented'][str(net)]
                    if key != keys[str(net)]:
                        assert net in active
                        expected_changes[str(net)] = key
                assert expected_changes == {k:v['new'] for k,v in data['changed'].items()}
                assert row['status'] == final['status']
                row.update(changed=len(expected_changes), RR_max=data['RR_max'],
                           FULL_pass=final['checks']['native_FULL'], timing_pass=final['timing'],
                           route_sha256=final['route_sha256'], CPD_ns=final['CPD_ns'],
                           reason=','.join(final['rejected']), **final['axes'], **final['endpoint'])
                for axis, used in final['axes'].items():
                    delta = used-native['axes'][axis]
                    assert sum(v['delta'][axis] for v in data['changed'].values()) == delta
                    row['delta_'+axis] = delta
                if method == 'M1':
                    identities[tag] = row['route_sha256'] == read(historical_arm(tag)/'incumbent.json')['route_sha256']
            else:
                row['reason'] = 'forward selector stopped at net ' + str(data['pick']['blocked_net'])
            details[tag][method] = {k:data[k] for k in ('active','direct','pick','stats','changed','pool_digest')}
            details[tag][method].update(measured=str(measured),sha256=sha(measured))
            write(output/'sta_receipts'/f'{tag}_{method}.json', data['observations'])
    csv_write(output/'results.csv', rows)
    write(output/'selection_details.json', details)
    write(output/'final_audit.json', dict(registered_roots=len(pools), records=len(rows),
          distinct_fresh_observations=len(observations), M1_matches_archived_route=identities,
          status_counts={k:sum(r['status']==k for r in rows) for k in sorted({r['status'] for r in rows})}))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--inputs-only', action='store_true')
    parser.add_argument('--output', type=Path, default=HOME_DIR)
    args = parser.parse_args()
    if args.inputs_only:
        verify_inputs()
    else:
        args.output.mkdir(parents=True, exist_ok=True)
        collect(args.output)
