"""Merge role receipts for the matched supply, measured costs, and frozen seed."""
from pathlib import Path
from report import tryread
from retained_prefix_workflow import read
def append(here,table,toc):
    complete=True
    def rows(name):
        nonlocal complete
        panel=here/name
        complete &= (panel/'completion.json').is_file()
        return tryread(panel/'rows.json',{})
    def cell(row):
        status=row.get('status','queued')
        if 'axes' not in row or not row['axes']:return status
        axes=row['axes']
        text=' / '.join(str(axes[k]) for k in ('wirelength','SB_pairs','CB_sources'))
        if status!='accepted':text+=' ('+', '.join(row.get('rejected',[status]))+')'
        return text
    for label,panel,conf,native in [
        ('开发','density_transfer_01','conflict_transfer_01','direct_native_transfer_01'),
        ('种子 25 确认','density_confirmation_01','conflict_confirmation_01','direct_native_confirmation_01')]:
        entries,limited,base=map(rows,(panel,conf,native))
        summary={}
        toc.extend(['',f'### {label}的同供给修复','','| 电路／种子 | 同池前瞻 | 同池完整 ILP | 冲突局部重开 | 直接原生重接 | 配对耗时 (s) |','|---|---|---|---|---|---:|'])
        for tag,row in entries.items():
            status=row['status']
            record=dict(input_status=status,root_status=row.get('root_status'),root_execution_status=row.get('root_execution_status'))
            if status=='completed':
                receipt=read(Path(row['result'])/'completion.json')
                roles={}
                for k,x in receipt['rows'].items():
                    y=x['attempts'][-1].get('outcome') or {}
                    roles[k]=dict(status=x['status'],axes=y.get('axes',x.get('axes')),CPD_ns=y.get('CPD_ns'),endpoint=y.get('endpoint'))
                record.update(roles=roles,conflict=limited.get(tag,{}),direct_native=base.get(tag,{}),complete_paired_s=receipt['complete_paired_s'])
                toc.append(f'| {tag} | '+' | '.join(cell(v) for v in (roles['forward'],roles['exact'],record['conflict'],record['direct_native']))+f" | {receipt['complete_paired_s']:.2f} |")
            else:toc.append(f"| {tag} | {row.get('root_status','')} {status} | — | — | — | — |")
            summary[tag]=record
        table[panel+'_paired']=summary
    table['native_reduced_carrier']=rows('native_supply_01')
    table['supply_role_cost']=rows('supply_cost_01')
    toc.extend(['','配对耗时为共同受损根上原始三种同池选择的外层总时间。直接原生从原始路由剪除全部受损连接，在搜索中使用与减供给 RR 图逐边一致的物理许可集合，提交后在实际减供给图上执行 FULL 和 fresh STA。括号内为超出上限的轴。','',
    '| 固定池逐臂独立重算 | 完整 ILP (s) | 前瞻与冲突重开 (s) |','|---|---:|---:|'])
    for tag,r in table['supply_role_cost'].items():
        def sec(k):return f"{r[k]['complete_command_s']:.2f}" if k in r else '—'
        toc.append(f"| {tag} | {sec('exact')} | {sec('conflict')} |")
    lazy=read(here/'lazy_budget_pair.json')['rows']
    table['lazy_vs_eager']=lazy
    toc.extend(['','### 路径预算逐步配对','','| 电路／种子 | 提前构图 (s) | 按需构图 (s) | 实际读图次数 |','|---|---:|---:|---|'])
    for tag,r in lazy.items():
        a,b=r['complete_command_s']
        counts=[sum(step['topology_loads'][i] for step in r['steps']) for i in (0,1)]
        toc.append(f'| {tag} | {a:.2f} | {b:.2f} | {counts[0]} / {counts[1]} |')
    toc.extend(['','八个配对决策逐一核对提交、拒绝、约束、物理指标及完整 setup／hold 向量。时间为共享宿主上的开发实测。'])
    policy=rows('supply_timing_selection_01')
    table['supply_path_budget_comparison']=policy
    toc.extend(['','### 路径预算参与同池联合选择','','| 种子 25 开发跟进 | 原 ILP 与预算优先的 FULL 次数 | 原 ILP 完整时间 (s) | 预算优先完整时间 (s) | 最终路由相同 |','|---|---:|---:|---:|---|'])
    for tag,row in policy.items():
        if row['status']=='completed':
            a,b=[row['roles'][k] for k in ('exact','budget')]
            same='是' if a.get('route') and a['route']==b.get('route') else '否'
            toc.append(f"| {tag} | {a['fresh_checks']} / {b['fresh_checks']} | {a['complete_command_s']:.2f} | {b['complete_command_s']:.2f} | {same} |")
        else:toc.append(f"| {tag} | {row['status']} | — | — | — |")
    table['supply_simple_connection_budget']=rows('supply_single_budget_01')
    table['matched_supply_minimax']=rows('supply_minimax_01')
    augment=rows('native_deficit_01')
    table['native_deficit_repair']=augment
    if augment:
        toc.extend(['','### 从原生预算缺口选择参与网','','| 输入 | 可减少超限轴的网／受损网 | 限定范围前瞻 | 限定范围 ILP | 全增强池 ILP |','|---|---:|---|---|---|'])
        for tag,row in augment.items():
            if row['status']=='completed':
                toc.append(f"| {tag} | {row['active']} / {row['nets']} | "+' | '.join(cell(row['arms'][k]) for k in ('restricted_forward','restricted_exact','augmented_exact'))+' |')
            else:toc.append(f"| {tag} | {row['status']} | — | — | — |")
    table['passive_owner_expansion']=rows('native_deficit_expand_01')
    table['observed_frontier']='supply_frontier.json'
    toc.extend(['','局部范围无解后增开被固定 owner 的实际回执见[冲突定位](native_deficit_expand_01/completion.json)。全部预算内非支配路由及端点变化见[供给工作点](supply_frontier.json)。'])
    return not complete
