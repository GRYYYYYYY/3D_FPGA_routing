"""Summarize completed local transactions, including negative and pending cases."""
from collections import Counter
from datetime import datetime,timezone
import json
from pathlib import Path
import sys
import time
from report import put, dump, changes, tryread
from retained_prefix_workflow import read
here=Path(__file__).resolve().parent

def summarize():
    table={}
    toc=[]
    forward=read(here/'forward_01/rows.json')
    for name in ['pool_tpu_01','pool_clstm1_01','pool_clstm7_01']:
        row=read(here/name/'completion.json')
        table[name]=dict(root=row['root'],greedy=row['greedy']['resource_gate'],exact_resource_candidates=row['num_resource_candidates'],forward=forward[name]['status'],generation_s=row['generation_s'],exact_selection_s=row['exact_s'],end_to_end_structure_s=row['complete_structural_s'])
    matrix=here/'pressure_matrix_02'
    cases=tryread(matrix/'rows.json',{})
    active=not (matrix/'completion.json').exists()
    endps=tryread(here/'paired_endpoint_deltas.json',{})
    native_roots=here.parent/'structural_p1_sta_01'
    def delta(root,obs):
        key=str(root)+'|'+str(obs)
        if key not in endps:endps[key]=changes(read(root/'endpoint_vector.json'),read(Path(obs)/'endpoint_vector.json'))
        return endps[key]
    for k,r in cases.items():
        if 'arms' not in r:continue
        for name,a in r['arms'].items():
            obs=(a.get('outcome') or a).get('observation')
            if obs:a['endpoints_vs_original_root']=delta(native_roots/'tpu_like.small.os',obs)
    table['shared_damage']=dict(rows=cases,status='running' if active else 'terminal',counts={a:dict(Counter(r['arms'][a]['status'] for r in cases.values() if r['status']=='completed')) for a in ('greedy','forward','exact')})
    table['capacity_family_single_net']=read(here/'pressure_recovery_01/completion.json')
    table['freeze']=tryread(here/'freeze_tpu_01/completion.json',{})
    table['fixed_scope_native']={k:dict(axes=r['resources'],CPD_ns=r['cpd_s']*1e9,decision=r['policies']['resources_under_timing']['reason']) for k,r in read(here/'tpu_scope_controls_01/completion.json')['roles'].items()}
    table['joint_budget']=[dict(scope=r['scope'],rules=r['rules'],pool_size=r['num_combinations']) for r in read(here/'joint_tpu_01/completion.json')['rows']]
    e=here/'epoch_tpu_01'
    table['persistent_validation']=tryread(e/'completion.json',tryread(e/'rows.json',{}))
    transfer=here/'transfer_current_01'
    jobs=tryread(transfer/'rows.json',{})
    header=read(transfer/'registration.json')
    for n in header['labels']:
        for seed in header['seeds']:jobs.setdefault(n+'_s'+str(seed),dict(status='queued'))
    roots={'TPU':here/'current_root_01/TPU','CLSTM':here/'current_root_01/CLSTM'}
    for tag,v in jobs.items():
        if v.get('status')=='completed':roots[tag]=transfer/tag/'repair'
    for tag,f in roots.items():
        row=jobs.setdefault(tag,dict(status='completed',kind='development'))
        row['steps']=[]
        for file in sorted(f.glob('step_*/completion.json')):
            result=read(file)
            guards=read(file.parent/'structural.json')
            arms={}
            for arm,a in result['arms'].items():
                last=a['attempts'][-1] if a['attempts'] else {}
                entry=dict(status=a['status'],candidates=a['candidates'],native_attempts=len(a['attempts']),**{k:last[k] for k in ['axes','CPD_ns','roles','sha256','reason'] if k in last})
                if last:entry['endpoint_delta']=delta(Path(result['root']),last['observation'])
                arms[arm]=entry
            row['steps'].append(dict(arms=arms,group_generation_and_structural_select_s=guards['seconds'],searches=guards['queries'],timeouts=guards['timeouts'],whole_paired_step_s=result['complete_s']))
    table['from_current_root']=jobs
    dump(here/'paired_endpoint_deltas.json',endps)

    toc=['# 局部实验配对表','',f"最后读取于 {datetime.now(timezone.utc).isoformat(timespec='seconds')}。各行共用当前状态和物理供给。",'','## 单点减供给中所有多网受损位置','','| 位置 | 固定网序 | 剩余预算前瞻 | 精确选择 |','|---|---|---|---|']
    def cell(res):
        outcome=res.get('outcome') or res
        if res['status']=='accepted':
            a=outcome['axes']
            return f"{a['wirelength']} / {a['SB_pairs']} / {a['CB_sources']}"
        return res['status']
    for idx in range(6):
        row=cases.get(str(idx),{'status':'queued'})
        if row['status']=='completed':toc.append('| '+str(tuple(row['site']))+' | '+' | '.join(cell(row['arms'][a]) for a in ['greedy','forward','exact'])+' |')
        else:toc.append('| '+row['status']+' | — | — | — |')
    toc+=['','各接受格依次为线长、SB、CB。无组合指该策略在该池的本次选择。每条接受路由均有对应图上的 FULL、物理检查与 fresh STA。','',
    '## 从当前合法根发现分支并刷新预算','','| 电路／种子 | 状态 | 已测步数 | 单网选择 | 边界 owner | 预算选 owner | 联合预算 |','|---|---|---:|---|---|---|---|']
    for tag,row in sorted(jobs.items()):
        steps=row.get('steps',[])
        values=[cell(steps[-1]['arms'][arm]) if steps else '—' for arm in ['single','boundary','owner_budget','joint_budget']]
        toc.append('| '+tag+' | '+row['status']+' | '+str(len(steps))+' | '+' | '.join(values)+' |')
    toc+=['','每步各臂在同一状态比较，下一步跟随联合预算臂的实际提交。已纳入原始根缺失、未通过 FULL、搜索无候选、时序拒绝、运行错误及排队状态。逐步查询、实际验收、端点变化与耗时见[机器可读配对](paired_local.json)。','',
          '[机制、方法和成本边界](STAGE_RESULTS.md) · [BNN 三臂](CURRENT_STATUS.md)']
    from extended_pairs import extend
    extra_live=extend(here,table,toc)
    dump(here/'paired_local.json',table)
    put(here/'LOCAL_PAIRS.md','\n'.join(toc)+'\n')
    return extra_live or active or not (transfer/'completion.json').exists() or not (e/'completion.json').exists()
if __name__=='__main__':
    while summarize() and '--watch' in sys.argv:time.sleep(45)
