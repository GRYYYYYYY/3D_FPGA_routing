"""Bind a timing graph to the current legal state and its routing-pin map."""
from pathlib import Path
import subprocess
import sys
from pool import read,write,run_dir,sha
from path_budget import timing_topology
def load_current(state,config,out):
    run=run_dir(state);echo=run/'timing_graph.full_precision.echo'
    fresh=False
    if not echo.exists():
        data=dict(config,files=dict(config['files']))
        route=run/'routed.route'
        data['files']['route']=dict(path=str(route),sha256=sha(route))
        inputs=out/'current_graph_inputs.json';write(inputs,data)
        obs=out/'current_graph'
        with (out/'current_graph.log').open('x') as log:
            subprocess.run([sys.executable,'-B',Path(__file__).resolve().parents[1]/'structural_p1_sta_01/observer/observe.py','--inputs',inputs,'--output',obs,'--timing-echo'],stdout=log,stderr=subprocess.STDOUT,check=True,timeout=1800)
        latest,prior=[read(s/'endpoint_vector.json') for s in [obs,state]]
        assert all(latest[k]==prior[k] for k in ['cpd_s','setup','hold','endpoint_ids','constraints_sha256','trace_sha256'])
        echo=run_dir(obs)/'timing_graph.full_precision.echo';fresh=True
    graph=timing_topology(echo)
    write(out/'current_graph_binding.json',dict(echo_sha256=sha(echo),route_sha256=sha(run/'routed.route'),pin_map_and_STA=sha(run/'native_sta_frontier.jsonl'),fresh_root_observation=fresh,vertices=graph.shape[0],arcs=graph.nnz))
    return graph
