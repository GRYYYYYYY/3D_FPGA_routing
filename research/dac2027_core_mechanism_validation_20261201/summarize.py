"""Compile logical draws and independent physical executions without double counting."""
from collections import Counter
from pathlib import Path
from study import *
from launch import directory, jobs

def receipt(d,folder,tag,method):
    result=read(folder/'measured.json')
    observations=result.get('observations',[])
    for obs in observations:
        assert sha(obs['route'])==obs['route_sha256']
        assert all(sha(path)==v for path,v in obs['paths'].items())
        assert all(obs['checks'].values())
    target=d/'sta_receipts'/tag/(method+'.json')
    write(target,dict(source=str(folder/'measured.json'),sha256=sha(folder/'measured.json'),**result))
    return result,str(target.relative_to(ROOT))

def row(tag,method,seed,mode,active,pick,r,link,repeat=False):
    observations=r.get('observations',[])
    final=observations[-1] if observations and 'ids' in pick else {}
    prefix=observations[0] if mode in ('B','tree') and observations else {}
    status=r['status'];is_online=mode in ('B','tree') and not repeat
    phases=r.get('phases',{})
    native=INDEX[tag]['native_trees']; order=INDEX[tag]['order']
    changed=[n for n,k in zip(order,pick.get('ids',[])) if k!=native[str(n)]]
    # VPR times only a subcheck within FULL. Its rounded timer supplies a lower bound.
    # Buffered stdout arrival is not a measurement of code execution time.
    import re
    bounds=[]
    for ob in observations:
        log=next(Path(k) for k in ob['paths'] if k.endswith('/stdout.log'))
        txt=log.read_text()
        sub=float(re.search(r'non-configurable edges are legal took ([.0-9]+)',txt)[1])
        flow=float(re.search(r'The entire flow of VPR took ([.0-9]+)',txt)[1])
        bounds.append([max(0,sub-.005),flow+.005])
    evmode='shared identical observation/set' if repeat else {'B':'independent online','A':'sealed pool','tree':'independent online','T3':'sealed original replay'}[mode]
    return dict(case=tag,mode=mode,method=method,seed=seed,execution=evmode,active=active,
            K=len(active),status=status,recovered=int(status=='accepted'),resource_feasible=int(bool(final)),
            rejected=final.get('rejected') or (status if status!='accepted' else ''),changed_from_native=changed if final else None,
            pool_trees=r.get('choice',{}).get('count'),selected_ids=pick.get('ids'),route_sha256=final.get('route_sha256'),
            **final.get('axes',{}),CPD_ns=final.get('CPD_ns'),**final.get('endpoint',{}),
            prefix_CPD_ns=prefix.get('CPD_ns'),logical_FULL_STA=len(observations),fresh_FULL_STA=0 if repeat or mode=='T3' else len(observations),
            structural_work=pick.get('work'),wall_s=None if repeat else r.get('wall_s'),
            user_s=None if repeat else r.get('user_s'),system_s=None if repeat else r.get('system_s'),
            **({} if repeat else phases),first_feasible_online_s=r.get('first_feasible_s') if is_online else None,
            observation_s=None if repeat else sum(o['observation_s'] for o in observations),
            STA_flow_s=None if repeat else sum(o['STA_s'] for o in observations),
            FULL_execution_bounds_s=None if repeat else bounds,
            FULL_marker_arrival_intervals_s=None if repeat else r.get('FULL_log_interval_s'),receipt=link)

def results1():
    out=[];d=ROOT/'experiment1'
    screened=read(d/'selection_details.json')
    for mode in ('A','B'):
        actual={}
        for t in jobs(mode):
            path=directory(t)
            actual[t['case'],path.name]=receipt(d,path,t['case'],mode+'_'+path.name)
        used=set()
        for tag,case in screened.items():
            for draw in case['draws']:
                method,seed,pick=draw['method'],draw['seed'],draw['pick']
                link=None;rep=False
                if mode=='A' and 'ids' not in pick:
                    result=dict(status='stuck',observations=[],choice=dict(count=sum(map(len,INDEX[tag]['augmented_pool'].values()))))
                else:
                    member=next(t for t in jobs(mode) if t['case']==tag and
                        ((t['pick'].get('ids')==pick.get('ids')) if mode=='A' else
                         t['method']==method and t['active']==draw['active']))
                    key=(tag,directory(member).name)
                    result,link=actual[key]
                    rep=key in used
                    used.add(key)
                line=row(tag,method,seed,mode,draw['active'],pick,result,link,rep)
                if mode=='A':
                    line.update(selection_s=draw['selection_s'],screen_user_s=draw['cpu_user'],screen_system_s=draw['cpu_system'])
                    if 'ids' not in pick:
                        line.update(wall_s=draw['selection_s'],user_s=draw['cpu_user'],system_s=draw['cpu_system'])
                out.append(line)
    csv_write(d/'results.csv',out)
    return out

def results2():
    from experiment2.tree_decomposition import rebuild
    d=ROOT/'experiment2';out=[];top={}
    for tag in E2:
        ctx,p,keys=load_pool(tag)
        params=pool_constraints(ctx,p)
        active=direct(ctx,p,keys,params)
        from experiment2.tree_decomposition import retention,select_counted
        import copy
        original=copy.copy(p)
        original.pool={n:{k:r for k,r in rows.items() if k in INDEX[tag]['original_pool'][str(n)]}
                       for n,rows in p.pool.items()}
        orig_pick,orig_conflicts=select_counted(ctx,original,keys,ctx['order'],pool_constraints(ctx,original))
        inventory=rebuild(p,keys,active)
        local=ROOT/'local/tree'/tag/'reconstructed_pool.jsonl.gz'
        import gzip,json
        with gzip.open(local,'wt',compresslevel=1) as archive:
            for n,trees in p.pool.items():
                for k,r in trees.items():
                    archive.write(json.dumps([n,k,r['tree']],separators=(',',':'))+'\n')
        stats=top[tag]=dict(reconstructed_file=str(local),sha256=sha(local),methods={})
        for m in ('T1','T2','T3'):
            mode='T3' if m=='T3' else 'tree'
            folder=ROOT/'local/T3'/tag if m=='T3' else ROOT/'local/tree'/tag/m
            r,link=receipt(d,folder,tag,m)
            choice=r['choice'];pick=choice['pick']
            line=row(tag,m,None,mode,choice['active'],pick,r,link)
            if m!='T3':
                topo=read(folder/'topology.json')
                if m=='T2':
                    assert ids(p)==choice['options'] and topo['decomposition']=={str(k):v for k,v in inventory['decomposition'].items()}
                ret=topo.get('retention',{})
                line.update(shared_retained=sum(v['still_shared'] for v in ret.values()),shared_native=sum(v['native_shared'] for v in ret.values()),
                    connection_paths=sum(x['distinct_paths'] for x in inventory['decomposition'].values()) if m=='T2' else 0,
                    RR_conflict_calls=topo['capacity_rejected_calls'],RR_conflict_nodes=len(topo['overloaded_nodes']))
                line['available_distinct_paths']=sum(x['distinct_paths'] for x in inventory['decomposition'].values())
                stats['methods'][m]=topo
            else:
                assert pick==orig_pick
                topo=dict(orig_conflicts)
                if 'ids' in pick:
                    ret=retention(ctx,p,keys,pick)
                    topo['retention']=ret
                    line.update(shared_retained=sum(v['still_shared'] for v in ret.values()),
                                shared_native=sum(v['native_shared'] for v in ret.values()))
                line.update(RR_conflict_calls=topo['capacity_rejected_calls'],RR_conflict_nodes=len(topo['overloaded_nodes']))
                stats['methods'][m]=topo
            out.append(line)
    write(d/'topology_comparison.json',top)
    csv_write(d/'results.csv',out)
    return out
if __name__=='__main__':
    if len(sys.argv)>1 and sys.argv[1]=='1':results1()
    else:csv_write(ROOT/'all_results.csv',results1()+results2())
