"""Write the current paired table and step receipts from completed local evidence."""
from datetime import datetime,timezone
import csv
import json
import os
from pathlib import Path
import sys
import time
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parent))
from retained_prefix_workflow import read, sha
from endpoint_timing_policy_streaming_v2 import compare
from attempt_details import details

queue=here/'bnn_postroot_01'
def put(path,value):
    tmp=path.with_suffix(path.suffix+'.tmp')
    tmp.write_text(value)
    tmp.replace(path)
def dump(path,x):
    put(path,json.dumps(x,indent=2,ensure_ascii=False)+'\n')
def tryread(p,default):
    try:return read(p)
    except (FileNotFoundError,json.JSONDecodeError):return default
def changes(before,after):
    x=compare(before,after)
    assert x['compatible']
    ret={k:x[k] for k in ('setup_improved','setup_regressed','hold_violation_regressions')}
    for kind in ('setup','hold'):
        ret[kind+'_new_violations']=sum(isinstance(a,(int,float)) and isinstance(b,(int,float)) and a>=0>b for k,a in before[kind].items() for b in [after[kind][k]])
        deltas=[r['delta_s']*1e12 for r in x['changes'] if r['kind']==kind]
        ret[kind+'_worst_delta_ps']=min([0,*deltas])
        ret[kind+'_best_delta_ps']=max([0,*deltas])
        ret[kind+'_regressed']=sum(v<0 for v in deltas)
        ret[kind+'_improved']=sum(v>0 for v in deltas)
    return ret
def trace(arm,phase):
    parent=queue/arm/'flow'/phase
    steps=tryread(parent/'steps.json',[])
    dest=queue/arm/(phase+'_accepted.json')
    data=tryread(dest,[])
    if data and 'hold_regressed' not in data[0]:data=[]
    for r in steps[len(data):]:
        if phase=='resource':
            state=Path(r['committed_evaluation'])
            before=Path(r['current_state'])
            res=r['roles'][r['accepted_role']]['resources']
        else:
            state=Path(r['evaluation'])
            before=Path(r['before_state'])
            res=r['after_resources']
        v=read(state/'endpoint_vector.json')
        rev=changes(read(before/'endpoint_vector.json'),v)
        data.append(dict(step=len(data)+1,state=str(state),CPD_ns=v['cpd_s']*1e9,**res,**rev,
                         elapsed_postroot_s=r['elapsed_postroot_s']))
    if data:dump(dest,data)
    return data
def summarize():
    now=datetime.now(timezone.utc).isoformat(timespec='seconds')
    rows=read(queue/'results.json')
    ident=read(queue/'owner.json')
    try:live=Path('/proc',str(ident['pid']),'stat').read_text().split(') ',1)[1].split()[19]==ident['start_ticks']
    except FileNotFoundError:live=False
    book=[]
    for arm,row in rows.items():
        if row['status']=='queued':
            book.append(dict(arm=arm,status='queued' if live else 'not_started_no_live_queue'));continue
        phases={p:trace(arm,p) for p in ['resource','timing']}
        accepted=phases['resource']+phases['timing']
        last=accepted[-1] if accepted else {}
        target=next((r for r in accepted if r['CPD_ns']<=13.228145689936355 and r['SB_pairs']<=43 and r['CB_sources']<=5060),{})
        flow=queue/arm/'flow'
        attempts=tryread(flow/'resource/attempts.json',[])
        nr=nq=press=rel=fb=0
        reasons={}
        for a in attempts:
            tx=Path(a['transaction'])
            for name,rec in a['roles'].items():
                audit=tryread(tx/(name+'_audit/analysis.json'),None)
                if not audit:continue
                nr+=1;nq+=len(audit['queries']);press+=len(audit['attempts'])
                fb+=int(arm!='native' and name=='reuse_off')
                reason=rec.get('policies',{}).get('resources_under_timing',{}).get('reason',rec['status'])
                reasons[reason]=reasons.get(reason,0)+1
                # Count the actual one-time releases from trace rows, cached by completed worker.
                path=tx/name/'runs/state/joint_native.log'
                dest=tx.parent.parent.parent.parent/(arm+'_release_counts.json')
                counts=tryread(dest,{})
                if str(path) not in counts:
                    with path.open() as lines:counts[str(path)]=sum(l.startswith(('COST_RELEASE ','DOMAIN_RELEASE ')) for l in lines)
                    dump(dest,counts)
                rel+=counts[str(path)]
        timing_attempts=tryread(flow/'timing/attempts.json',[])
        detail_file=queue/arm/'decisions.json'
        existing=tryread(detail_file,[])
        if len(existing)!=len(attempts)+len(timing_attempts):
            dump(detail_file,details(flow,attempts,timing_attempts))
        work=dict(resource_groups=len(attempts),resource_transactions=nr,resource_queries=nq,pressure_attempts=press,net_releases=rel,
                  group_native_fallbacks=fb,resource_reasons=reasons,timing_proposals=len(timing_attempts),
                  timing_reasons=[x.get('reason') for x in timing_attempts])
        status=row['status']
        if status=='running' and not live:status='interrupted_no_live_queue'
        book.append(dict(arm=arm,status=status,latest=last,resource_steps=len(phases['resource']),timing_steps=len(phases['timing']),
                         work=work,first_common_target_s=target.get('elapsed_postroot_s'),complete_s=row.get('seconds'),
                         final_state=row.get('final_state')))
    dump(here/'paired_status.json',dict(timestamp=now,owner=ident,queue_live=live,arms=book))
    txt=['# 固定布局下的预算内联合修复','',f'更新于 {now}。本批为开发比较。BNN 三臂串行，根及图索引复用 native_0 的封存输入。','',
         '| BNN 搜索策略 | 状态 | 资源 / 时序接受步 | 最近 CPD (ns) | 线长 / SB / CB | 到该步 (s) | 完整根后 (s) |',
         '|---|---|---:|---:|---:|---:|---:|']
    for a in book:
        v=a.get('latest',{})
        axes=' / '.join(str(v[k]) for k in ('wirelength','SB_pairs','CB_sources')) if v else '—'
        fmt=lambda x:'—' if x is None else f'{x:.2f}'
        txt.append(f"| {a['arm']} | {a['status']} | {a.get('resource_steps',0)} / {a.get('timing_steps',0)} | {v.get('CPD_ns','—')} | {axes} | {fmt(v.get('elapsed_postroot_s'))} | {fmt(a.get('complete_s'))} |")
    txt.extend(['','共同目标为根线长预算内、CPD ≤ 13.228145689936355 ns、SB ≤ 43、CB ≤ 5060。各臂首次达到时间和逐步端点变化见 paired_status.json 及每臂的 accepted 文件。历史上图索引生成 396.115 s，初始路由及物化 438.901 s。独立列示上游时间。共享宿主机上有低优先级开发任务，费用只用于描述本次开发运行。','',
        '本地历史 Native / Domain 冷完整流程分别为 82/5062、43/5060，CPD 同为 13.228145689936355 ns。历史 N/D/D/N 完整均时为 7308.61 / 9129.25 s。见 BNN_interleaved_timing_03/comparison.json。','',
        '[局部实验配对总表](LOCAL_PAIRS.md) · [联合重建与预算的机制结果](STAGE_RESULTS.md) · [完整机器可读配对](paired_status.json) · [实验登记](registration.json)'])
    if all(a['status']=='completed' for a in book):
        by={a['arm']:a for a in book}
        l,d=by['lambda2'],by['domain']
        lv,dv=[read(Path(a['final_state'])/'endpoint_vector.json') for a in (l,d)]
        delta={k:l['latest'][k]-d['latest'][k] for k in ('CPD_ns','wirelength','SB_pairs','CB_sources')}
        diff=changes(dv,lv)
        dump(here/'bnn_final_pair.json',dict(lambda_minus_domain=delta,endpoints=diff,
             complete_postroot_lambda_over_domain=l['complete_s']/d['complete_s'],rows=book))
        txt.extend(['',f"λ=2 减 Domain 的终态差值为 {delta}。达到共同质量目标的实测根后时间分别为 {l['first_common_target_s']} 和 {d['first_common_target_s']} 秒。端点配对见 bnn_final_pair.json。"])
    put(here/'CURRENT_STATUS.md','\n'.join(txt)+'\n')
    return live and any(a['status'] in ('running','queued') for a in book)
if __name__=='__main__':
    while summarize() and '--watch' in sys.argv:
        time.sleep(60)
