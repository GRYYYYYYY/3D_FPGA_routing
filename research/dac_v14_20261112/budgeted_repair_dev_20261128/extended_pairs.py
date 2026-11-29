"""Concise paired views over the measured periodic supply and timing budget studies."""
from pathlib import Path
from report import tryread
from retained_prefix_workflow import read

def extend(here,table,toc):
    def compact(f):
        d=read(f/'completion.json')
        rows={}
        for role,r in d['rows'].items():
            last=r['attempts'][-1].get('outcome') or {}
            rows[role]=dict(status=r['status'],axes=last.get('axes',r.get('axes')),CPD_ns=last.get('CPD_ns'),endpoint=last.get('endpoint'),attempts=len(r['attempts']),observation=last.get('observation'))
        return dict(roles=rows,nets=d['scope_nets'],pins=d['scope_pins'],full_pair_s=d['complete_paired_s'],model=d['model'])
    def short(r):
        if r['status']=='accepted':
            a=r['axes'];return f"{a['wirelength']} / {a['SB_pairs']} / {a['CB_sources']}"
        return r['status']
    table['periodic_supply']={}
    toc.extend(['','## 周期性减供给','','| 剩余位置 | 受损网／sink | 固定网序 | 预算前瞻 | 联合 ILP | 完整配对 (s) |','|---:|---:|---|---|---|---:|'])
    for k in [1,2,4]:
        outcome=compact(here/'density_recovery_01'/f'k{k}')
        descriptor=read(here/'density_tpu_01'/f'k{k}'/'completion.json')
        outcome.update(remaining=descriptor['remaining_locations'],total=descriptor['total_locations'])
        table['periodic_supply'][str(k)]=outcome
        toc.append(f"| {outcome['remaining']} / {outcome['total']} | {outcome['nets']} / {outcome['pins']} | "+' | '.join(short(outcome['roles'][k]) for k in ('greedy','forward','exact'))+f" | {outcome['full_pair_s']:.2f} |")
    table['periodic_transfer']={}
    panel=here/'density_transfer_01'
    toc.extend(['','### 同一 2523 位置供给的 P1 种子配对','','| 电路／种子 | 原根或执行状态 | 受损网／sink | 固定网序 | 预算前瞻 | 联合 ILP |','|---|---|---:|---|---|---|'])
    for tag,entry in tryread(panel/'rows.json',{}).items():
        row=dict(entry)
        if row['status']=='completed':
            row.update(compact(Path(row['result'])))
            cells=' | '.join(short(row['roles'][a]) for a in ('greedy','forward','exact'))
            toc.append(f"| {tag} | "+('复用开发回执' if row.get('reuse') else '完成')+f" | {row['nets']} / {row['pins']} | {cells} |")
        else:toc.append(f"| {tag} | {row.get('root_status','')} {row['status']} | — | — | — | — |")
        table['periodic_transfer'][tag]=row
    table['prefix']=dict(core=read(here/'density_prefix_01/core.json'),alternatives=tryread(here/'density_prefix_01/completion.json',{}))
    table['matched_minimax']={k:read(here/('matched_full_'+k+'_01')/'completion.json') for k in ('tpu','clstm')}
    table['robot_minimax']=tryread(here/'robot_minimax_01/completion.json',{})
    table['isolated_cost']=read(here/'robot_budget_cost_01/completion.json')
    table['path_budget_probe']=tryread(here/'path_budget_transfer_01/rows.json',[])
    table['path_budget_controller']=tryread(here/'path_aware_01/rows.json',{})
    toc.extend(['','## 相同机器人控制网表的延迟预算开销','','| 种子 | 预算选 owner，完整耗时 (s) | 同组加联合额度，完整耗时 (s) | 完整检查次数 | 终态路由相同 |','|---|---:|---:|---:|---|'])
    for tag,roles in table['isolated_cost']['rows'].items():
        a,b=[roles[k] for k in ('owner_budget','joint_budget')]
        toc.append(f"| {tag} | {a['complete_command_s']:.2f} | {b['complete_command_s']:.2f} | {a['attempts']} / {b['attempts']} | "+('是' if a['route_sha256']==b['route_sha256'] else '否')+' |')
    toc.extend(['','前两步按各自接受状态执行。以上实测开发运行共用宿主机。逐路由 setup／hold 变化、拒绝原因、已接受状态和完整耗时见[机器可读总表](paired_local.json)。'])
    from supply_pair_tables import append
    pending=append(here,table,toc)
    return pending or any(not (here/f/'completion.json').exists() for f in ['density_transfer_01','path_budget_transfer_01','path_aware_01'])
