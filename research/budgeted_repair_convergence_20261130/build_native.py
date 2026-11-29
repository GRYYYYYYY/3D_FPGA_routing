"""Private CB-only search guide on the registered physical mask."""
import time
from common import *
start=time.monotonic()
source=DEV/'supply_native_mask'
base=DEV/'build'
out=WORK/'cb_native'
(out/'build/bin').mkdir(parents=True)
(out/'src').mkdir()
h=source/'src/h3d_joint_native_repair.h'
code=h.read_text()
assert sha(h)==read(source/'build/binding.json')['source_sha256'][str(h)]
anchor='    std::vector<int> original_occ;'
assert code.count(anchor)==1 and code.count('|| vertical_cost_weight || release_failed_domain')==1
code=code.replace('|| vertical_cost_weight || release_failed_domain','|| release_failed_domain')
code=code.replace(anchor,'''    // The graph encodes CB crossings at OPIN sources. Give every allowed
    // non-OPIN crossing the unmodified congestion charge.
    if (vertical_cost_weight > 0.f) {
        for (RRNodeId source : supply_sources) {
            if (graph.node_type(source) != e_rr_type::OPIN)
                vertical_cost_guide.preferred.push_back(source);
        }
        std::sort(vertical_cost_guide.preferred.begin(), vertical_cost_guide.preferred.end());
    }
'''+anchor)
newh=out/'src'/h.name;newh.write_text(code)
api=out/'build/vpr_api.cpp'
assert (source/'build/vpr_api.cpp').read_text().count(str(h))==1
api.write_text((source/'build/vpr_api.cpp').read_text().replace(str(h),str(newh)))
runner=source/'src/run_serial_seed_resource_state_analysis_stream_v1.py'
text=runner.read_text()
assert text.count('type=int,choices=[0,2]')==1
(out/'src'/runner.name).write_text(text.replace('type=int,choices=[0,2]','type=float,choices=[0,.5,2]'))
commands=read(base/'binding.json')
def cmd(k):return [x.replace(str(base)+'/',str(out/'build')+'/') for x in commands[k]]
with (out/'build.log').open('x') as log:
    for c in (cmd('compile_command'),['cp','--reflink=auto',source/'build/libvpr.a',out/'build/libvpr.a'],
              ['ar','r',out/'build/libvpr.a',out/'build/vpr_api.cpp.o'],cmd('link_command')):
        subprocess.run(c,stdout=log,stderr=subprocess.STDOUT,check=True)
binding=dict(binary_sha256=sha(out/'build/bin/vpr'),header=sha(newh),runner=sha(out/'src'/runner.name),
    based_on=sha(source/'build/binding.json'),build_source=sha(__file__),compile_seconds=time.monotonic()-start)
write(out/'build/binding.json',binding);write(HERE/'receipts/cb_build.json',binding)
