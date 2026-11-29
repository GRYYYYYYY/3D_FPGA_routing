"""Target the four registered regression cases and one cache/retention transition."""
import tempfile
import time
from common import *
from online import remember
from routing import cached,signature,dev_context

def main():
    r=read(HERE/'results_reconciled.json')
    cl=r['clstm_like.small_s25']
    assert cl['original_execution_error']['status']=='error' and cl['restricted_forward']['returned']
    assert cl['augmented_exact']['timing_rejections']==17 and cl['augmented_exact']['termination_reason']=='case_timeout'
    robot=r['robot_rl_s21'];assert robot['exact']['timing_rejections']==19 and robot['exact']['attempts']==20
    assert r['tpu_like.small.os_s21']['restricted_forward']['incumbent_available']
    assert read(HERE/'receipts/tpu25_footprints.json')['fully_resource_feasible']==0
    ctx=dev_context('robot_rl_s21')
    replay=read(HERE/'receipts/replay/robot_rl_s21.json')
    ev=replay['outcome'];ids=replay['selection']['ids'];cfg=ctx['reduced']
    cfg['files']['route']=dict(path=ev['route'],sha256=ev['route_sha256'])
    sig=signature(ctx,cfg,ids);assert sig==ev['evaluation_signature']
    hit=cached(ev,sig,'check')
    assert hit is not ev and hit['reused_from_evaluation_id']==ev['evaluation_id'] and hit['evaluation_mode']=='reused'
    ctx['CPD_s']*=.99
    assert cached(ev,signature(ctx,cfg,ids),'miss') is None
    with tempfile.TemporaryDirectory() as tmp:
        folder=Path(tmp);accepted=dict(robot['exact']['returned'],physical=True,timing=True,rejected=[])
        remember(folder,accepted,time.monotonic())
        incumbent=read(folder/'incumbent.json')
        remember(folder,ev,time.monotonic())
        write(folder/'terminal.json',dict(reason='case_timeout'))
        assert read(folder/'incumbent.json')==incumbent and read(folder/'last_failure.json')==ev
    write(HERE/'receipts/regressions.json',dict(passed=True,CLSTM25='retry restricted accepted, full scope 17 rejections and timeout',
        robot21='accepted evaluation 20 retained after subsequent real rejection and simulated timeout',
        TPU21='ordinary historical accepted control',TPU25='exhaustive finite negative',
        cache='matching identity returns a copy with current evaluation ID; changed CPD gate misses'))
if __name__=='__main__':main()
