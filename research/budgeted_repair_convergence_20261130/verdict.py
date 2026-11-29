"""Render the research decision from the verified, closed cohort."""
from common import *

def root_inventory(cohort):
    inventory={};tree_sources={}
    cases=read(HERE/'case_manifest.json')
    for row in cohort:
        tag=row['case'];folder=WORK/'roots'/tag;receipt=read(HERE/'receipts/roots'/f'{tag}.json')
        stages={}
        for stage in receipt['stages']:
            path=folder/stage['stage'];log=path/'stdout.log'
            with log.open() as stream:lines=stream.read().splitlines()
            stages[stage['stage']]=dict(code=stage['code'],elapsed_s=stage['elapsed_s'],stdout_sha256=sha(log),
                last_line=lines[-1] if lines else None,native_FULL=any('Completed routing consistency check successfully.' in line for line in lines),
                routing_success=any('Circuit successfully routed' in line for line in lines),
                files={n:sha(path/n) for n in ('packed.net','placed.place','routed.route') if (path/n).is_file()})
        inventory[tag]=dict(status=receipt['status'],stages=stages)
        cases[tag]['generated_placement_sha256']=stages.get('place',{}).get('files',{}).get('placed.place')
        cases[tag]['root_generation_inventory']='receipts/root_input_index.json'
        run=WORK/'confirmation'/tag/'R';pool=run/'pool_identity.json';choice=run/'choice.json'
        if pool.exists() and choice.exists():
            pools=read(pool);pick=read(choice)
            ids=pick['pick'].get('ids',[])
            chosen=dict(zip(pools['order'],ids))
            added=[n for n,k in chosen.items() if k not in pools['original'][str(n)]]
            assert all(pools['native'][str(n)]==chosen[n] for n in added)
            tree_sources[tag]=dict(active=pick['active'],order=pools['order'],selected=chosen,added_native_nets=added,
                termination=read(HERE/'receipts/confirmation'/tag/'R.json')['termination_reason'])
            cases[tag]['R_selection']=tree_sources[tag]
    write(HERE/'receipts/confirmation_tree_sources.json',tree_sources)
    write(HERE/'case_manifest.json',cases)
    write(HERE/'receipts/root_input_index.json',inventory)

def main():
    report=read(HERE/'receipts/final_audit.json')
    assert report['passed']
    cohort=read(HERE/'confirmation_registration.json')['cases']
    root_inventory(cohort)
    calibration=read(HERE/'receipts/calibration.json')
    lines=['# 收缩为候选复用与范围选择贡献','',
        '论文主线建议聚焦一个固定布局问题：SB 供给受损后，怎样利用一次原生重接产生的完整网树，在原有线长、SB、CB、CPD 和 hold 门槛内找到并保存首个可行解。',
        '', '## 冻结确认','', '| 配置和种子 | 原根 | N0 | N1 | R |','|---|---|---|---|---|']
    successes=[];baseline_wins=[]
    for row in cohort:
        tag=row['case'];root=read(HERE/'receipts/roots'/f'{tag}.json')
        outcomes={}
        for m in ('N0','N1','R'):
            file=HERE/'receipts/confirmation'/tag/(m+'.json')
            outcomes[m]=read(file) if file.exists() else None
        if root['status']=='damaged':
            if outcomes['R']['incumbent_available'] and not outcomes['N1']['incumbent_available']:successes.append(tag)
            if outcomes['N1']['incumbent_available'] and not outcomes['R']['incumbent_available']:baseline_wins.append(tag)
        fields=[tag,root['status']]
        for r in outcomes.values():
            if r is None:fields.append('无需运行')
            elif r['incumbent_available']:fields.append(f"通过，首解 {r['first_feasible_elapsed_wall_s']:.2f} s")
            else:
                failure=r['last_failure'] or {}
                reason=', '.join(failure.get('rejected',[])) if r['termination_reason']=='envelope_rejected' else r['termination_reason']
                fields.append(str(reason))
        lines.append('| '+' | '.join(fields)+' |')
    m=report['methods'];n=report['damaged'];s=report['roots']
    lines+=['',f"登记 {len(cohort)}，合格原根 {n+s.get('intact',0)}，受损 {n}。N0、N1、R 分别恢复 {m['N0']['accepted']}/{n}、{m['N1']['accepted']}/{n}、{m['R']['accepted']}/{n}。共同原生前缀和所有失败尝试计入各自期限。R 相对 N1 独有的恢复为 {', '.join(successes) or '无'}；N1 独有恢复为 {', '.join(baseline_wins) or '无'}。",
        '', '## 最强证据与边界','',
        '- CLSTM P0 seed 25 的原始完整资源模型不可行。增强池 C 在相同根、减供给图和预算下返回 234486 wire、28 SB、1218 CB、6.557101084325723 ns。原生树确实扩展了这个有限池的预算内可行集合。',
        '- 同网序同选择器的 A/B 完整恢复均为 6/9。补树缩短四例已接受路线。B/C 的两例独立 600 秒对照中，CLSTM25 和 robot21 的全范围首选均被 CPD 拒绝；限定范围首选均通过。B/C 各自执行两次候选 FULL/STA。较少的可动网改变了返回解，配对数据没有给出稳定加速倍数。',
        '- 开发 R 独立执行 8/9，八条返回路线的 SHA-256 都与历史共同前缀加限定前瞻的结果一致。新确认比较整个冻结 R 与 N0/N1；新种子上各个组成步骤的独立效应仍待区分。',
        '- 全增强池 exact 的五例成功与 B 的返回路线 SHA-256 逐一相同，两个历史超时仍为超时。原池 robot21 是联合选择存在性见证。冻结对照不足以把 ILP、路径预算或冲突重开提升为普遍贡献。',
        '- TPU P0 seed 25 的完整资源瓶颈为超出一个 CB。新 CLSTM seed 190029 的原生尝试没有完整候选，原始池单次前瞻锁死；该新池的可行性仍未知。原根失败、无损伤与修复失败各自有独立分母。','',
        f"预算原生校准在三个开发根上运行两组 CB 权重，共六个完整方法尝试。每个尝试包括独立的零权重前缀和至多一次引导重试；两组恢复均为零。冻结 CB 权重 {calibration['selected']}、SB 权重零。该对照测试了登记范围内的预算感知原生搜索。其他代价、掩码、架构及新电路均未纳入确认。",'',
        '冻结论文主张止于本次原根与有限池。保留首解、准确标注观察复用及统一期限属于执行正确性。继续封存 BNN、硬件路线和投稿稿件；停止追加求解器层、权重、树列及种子。','',
        f"主要新实验累计 {report['measured_experiment_wall_s']:.2f} 秒。核算含编译、封存池回放、TPU25 诊断、校准、开发、原根准备和确认。方法子树 user/system CPU 合计 {report['CPU_user_s']:.2f}/{report['CPU_system_s']:.2f} 秒。详见 [终核回执](receipts/final_audit.json)、[方法明细](independent_runs.csv) 和 [观察启动记录](receipts/launch_evidence.json)。"]
    (HERE/'NEXT_RESEARCH_DECISION.md').write_text('\n'.join(lines)+'\n')

if __name__=='__main__':main()
