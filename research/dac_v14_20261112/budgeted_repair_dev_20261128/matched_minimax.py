"""Run native Minimax against an explicit root-period SDC with matched domain coverage."""
import json
from pathlib import Path
import re
import sys
import time
from pool import read, write, sha, run_dir
from budget_selection import run as select
from run_minimax import observe
here=Path(__file__).resolve().parent
def experiment(root,source,choices,out):
    start=time.monotonic()
    out.mkdir()
    echo=run_dir(root)/'native_sta_frontier.jsonl.constraints.echo'
    lines=echo.read_text().splitlines()
    domains={}
    sources=set()
    pairs=set()
    for line in lines:
        name=re.search(r'type: CLOCK domain: (\d+) name: "([\w.]+)"',line)
        if name:domains[int(name[1])]=name[2]
        clock=re.search(r'type: CLOCK_SOURCE node: \d+ domain: (\d+)',line)
        if clock:sources.add(int(clock[1]))
        constraint=re.search(r'type: SETUP_CONSTRAINT launch_domain: (\d+) capture_domain: (\d+) capture_node: -1 constraint: 0$',line)
        if constraint:pairs.add((int(constraint[1]),int(constraint[2])))
    assert pairs and all(re.fullmatch(r'[\w.]+',s) for s in domains.values())
    vector=read(root/'endpoint_vector.json');period=vector['cpd_s']*1e9
    sdc=[f'create_clock -period {period:.16g} '+(name if n in sources else '-name '+name) for n,name in domains.items()]
    io_domains={int(re.search(r'domain: (\d+)',line)[1]) for line in lines if '_INPUT_CONSTRAINT' in line or '_OUTPUT_CONSTRAINT' in line}
    assert len(io_domains)==1
    io=domains[io_domains.pop()]
    sdc.extend(f'set_{direction}_delay -clock {io} 0 [get_ports *]' for direction in ('input','output'))
    for a in domains:
        for b in domains:
            if (a,b) not in pairs:sdc.append(f'set_false_path -from [get_clocks {domains[a]}] -to [get_clocks {domains[b]}]')
    path=out/'root_period.sdc'
    path.write_text('\n'.join(sdc)+'\n')
    cfg=read(source)
    cfg['files']['sdc']=dict(path=str(path),sha256=sha(path))
    cfg['analysis_arguments']+=['--sdc_file','{sdc}']
    inputs=out/'inputs.json';write(inputs,cfg)
    write(out/'registration.json',dict(source_sha256=sha(__file__),root=str(root),root_period_ns=period,sdc_sha256=sha(path),candidates_sha256=sha(choices),original_constraints_sha256=sha(echo),rule='Preserve the clock domains, active domain pairs, primary IO delays and hold constraints. Set matched setup period on every active pair to the original exact root CPD. Read native Minimax intervals and compare on the frozen pool.'))
    export=out/'export'
    observe(inputs,export)
    actual=run_dir(export/'root')/'native_sta_frontier.jsonl.constraints.echo'
    new=actual.read_text().splitlines()
    def normalized(rows):
        out=set()
        for line in rows:
            fields=line.split()
            if not fields:continue
            if 'SETUP_CONSTRAINT' in fields:
                assert fields[-2]=='constraint:'
                fields[-1]='period'
            out.add(tuple(fields))
        return out
    different=normalized(lines)^normalized(new)
    write(out/'constraint_delta.json',dict(different=[list(v) for v in sorted(different)],actual_sha256=sha(actual)))
    assert not different,'Effective constraint domains, IO definitions or exception masks differ'
    orig=vector
    revised=read(export/'root/endpoint_vector.json')
    assert revised['endpoint_ids']==orig['endpoint_ids'] and revised['hold']==orig['hold'] and revised['setup'].keys()==orig['setup'].keys()
    worst=0
    for k,s in orig['setup'].items():
        v=revised['setup'][k]
        if isinstance(s,(int,float)):
            worst=max(worst,abs(v-s-orig['cpd_s']))
        else:assert v==s
    assert worst<5e-14,'Setup differences exceed native float precision at the supplied period'
    select(choices,export/'root',inputs,export,out/'selection')
    results=read(out/'selection/completion.json')
    write(out/'completion.json',dict(passed=True,root_period_ns=period,constraints_match_except_period=True,max_setup_shift_error_s=worst,hold_vector_exact=True,rows=[{k:r[k] for k in ('sha256','minimax','equal_share','joint_share','changed_root_outside_minimax')} for r in results['rows']],complete_s=time.monotonic()-start))
if __name__=='__main__':experiment(*(Path(s).resolve() for s in sys.argv[1:]))
