"""Seal both experimental protocols before starting structural screening."""
import datetime
from study import *

def main():
    audit=read(ROOT/'input_audit.json')
    for num,tags in [(1,E1),(2,E2)]:
        d=ROOT/f'experiment{num}'
        assert not (d/'registration.json').exists()
        rows=[]
        for tag in tags:
            a=audit['cases'][tag];ctx=a['context']
            rows.append(dict(case=tag,root=ctx['root'],pool=a['original_sha'],augmented=a['augmented_sha'],
                source_native_sha256=audit['files'][a['native_route']],order=ctx['order'],SB=ctx['limits']['SB_pairs'],
                CB=ctx['limits']['CB_sources'],wire=ctx['limits']['wirelength'],CPD_s=ctx['CPD_s'],hold=INDEX[tag]['hold'],
                inputs='../input_audit.json',reason=('two known B vs C divergences' if num==1 else
                ('archived success with active multi-sink net' if tag==E2[0] else 'original resource-infeasible pool'))))
        csv_write(d/'case_manifest.csv',rows)
        if num==1:
            methods=dict(D1='frozen actual-overage rule',D2critical='top K max raw setup criticality among damaged sinks',
                D2fanout='top K by total root sink count',tie='ascending integer net id',
                D3='Python random.Random(seed).sample(registered net order,K); restore net order',
                seeds=list(range(20261201,20261221)),D4='all damaged nets',
                mode_A='sealed pool, one forward per draw, fresh FULL/STA on every distinct structural tuple per root. Identical tuples reference receipt; no STA for stuck.',
                mode_B='fresh 600 s online native prefix, actual tree generation, one forward, first-feasible stop as frozen. Independent D1/D2critical/D2fanout/D4. Run first random seed per distinct drawn set online, duplicates replay that member (no speed attribution).',
                significance='also enumerate all equal-size singleton sets structurally, exact uniform chance per case and product for independent draws; descriptive conditional inference on two selected cases.')
            hypotheses='相同 K 时缺口选网比临界度、扇出和随机选网更常得到通过 FULL/STA 的首选，与全开放对照检验过度换树。K 来自 D1；随机种子和重复抽样全部报告。'
        else:
            methods=dict(T1='frozen restricted complete tree forward',T2='same native and original sources, same D1 scope before mixing. Decompose every source into all root-to-sink paths, round-trip each source. On active nets form all single-sink path substitutions between source trees. Keep original full-path combinations via lossless reconstruction. Merge compatible parents and check topology, retained branches, physical edges and fixed background. Deduplicate, same forward objective.',
                T3='sealed original pool only, all damaged nets forward (historical A). Report scope difference, replay observations where signature and bytes match.',
                sources='fresh common native prefix and same original generator in T1/T2; require equality to sealed IDs/route before comparison',
                metrics='native shared-edge retention (edge used by >=2 sinks in both native and selected, same parent/switch), unique connection paths, capacity rejections per forward trace, complete trees, FULL/STA, time to first solution including all work')
            hypotheses='完整树可能减少物化和检查成本；同等信息的片段可能产生新的预算可行组合或相同首解。方向双侧，逐例判定。'
        write(d/'method_manifest.json',methods)
        (d/'hypotheses.md').write_text('# 预注册假设\n\n'+hypotheses+'\n\n主要终点为相同物理和完整时序门槛下的恢复。前瞻锁死、验收拒绝、超时和执行错误分别记录。两例均为已知开发根。\n')
        write(d/'registration.json',dict(base='4adfe8712ba8cd894fb970fa26961c348b34f4ac',version=1,
            utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),cases=tags,wall_limit_s=600,outer_clock='independent method worker startup through final verified observation',
            shared='same root, packing, placement, k4 mask/graph, immutable index, sink order/net order and checker; full hashes in input audit',
            outcome='legal sinks, edge/switch and node capacities, wire SB CB <= root budgets; fresh VPR FULL/STA, CPD <= root; comparable setup/hold and no worsening negative hold; route SHA',
            hashes={f.name:sha(f) for f in (ROOT/'input_audit.json',d/'case_manifest.csv',d/'hypotheses.md',d/'method_manifest.json')},
            failed='stuck is not infeasible; timeout at 600 seconds. No replacement case or post-result rule edits.'))
if __name__=='__main__':main()
