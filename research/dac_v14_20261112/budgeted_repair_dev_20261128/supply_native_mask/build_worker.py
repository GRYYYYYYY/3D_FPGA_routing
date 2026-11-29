"""Add a physical source mask to the existing VPR connection search on a private build."""
from pathlib import Path
import subprocess
import sys
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parent.parent))
from retained_prefix_workflow import read,write,sha
base=here.parent/'build'
out=here/'build'
(out/'bin').mkdir(parents=True)
frozen=read(base/'binding.json')
assert all(sha(f)==h for f,h in frozen['source_sha256'].items())
old_header=here.parent/'src/h3d_joint_native_repair.h'
header=here/'src'/old_header.name
code=old_header.read_text()
anchor='    std::vector<int> original_occ;'
addition='''    // The allow-list encodes exactly the vertical edges present in a reduced supply.
    std::unordered_set<RRNodeId> supply_sources;
    const char* supply_file = std::getenv("VPR_PHYSICAL_VERTICAL_SUPPLY");
    if (supply_file && *supply_file) {
        std::ifstream supply_stream(supply_file);
        size_t node_count = 0;
        if (!(supply_stream >> node_count) || !node_count || !vertical_domain_nets.empty()
            || vertical_cost_weight || release_failed_domain)
            VPR_FATAL_ERROR(VPR_ERROR_ROUTE, "Invalid physical supply mask");
        for (size_t i = 0; i < node_count; ++i) {
            size_t number;
            if (!(supply_stream >> number) || number >= graph.num_nodes()
                || !supply_sources.emplace(RRNodeId(number)).second)
                VPR_FATAL_ERROR(VPR_ERROR_ROUTE, "Invalid vertical supply source");
        }
        std::string extra;
        if (supply_stream >> extra) VPR_FATAL_ERROR(VPR_ERROR_ROUTE, "Trailing physical supply input");
    }
'''
assert code.count(anchor)==1
code=code.replace(anchor,addition+anchor)
anchor='        std::vector<uint8_t> forbidden;'
assert code.count(anchor)==1
code=code.replace(anchor,'        if (!supply_sources.empty()) params.repair_allowed_crossing_sources_ = &supply_sources;\n'+anchor)
old_condition='!allowed_crossing_sources.count(node.parent()->inode)'
assert code.count(old_condition)==1
code=code.replace(old_condition,'!params.repair_allowed_crossing_sources_->count(node.parent()->inode)')
header.write_text(code)
api=out/'vpr_api.cpp'
s=(base/'vpr_api.cpp').read_text()
assert s.count(str(old_header))==1
api.write_text(s.replace(str(old_header),str(header)))
runner0=here.parent/'src/run_serial_seed_resource_state_analysis_stream_v1.py'
s=runner0.read_text()
s=s.replace("parser.add_argument('--seed-order'", "parser.add_argument('--supply-mask',type=Path,required=True)\n    parser.add_argument('--seed-order'")
s=s.replace('    if args.native_cases:\n        files.append','    files.append(args.supply_mask.resolve())\n    if args.native_cases:\n        files.append',1)
s=s.replace("    if args.native_cases:\n        env['VPR_JOINT_NATIVE_OBJECTIVE']", "    env['VPR_PHYSICAL_VERTICAL_SUPPLY'] = str(args.supply_mask.resolve())\n    if args.native_cases:\n        env['VPR_JOINT_NATIVE_OBJECTIVE']")
(here/'src'/runner0.name).write_text(s)
def cmd(key):return [s.replace(str(base)+'/',str(out)+'/') for s in frozen[key]]
with (out/'build.log').open('x') as log:
    for c in (cmd('compile_command'),['cp','--reflink=auto',base/'libvpr.a',out/'libvpr.a'],
              ['ar','r',out/'libvpr.a',out/'vpr_api.cpp.o'],cmd('link_command')):
        subprocess.run(c,cwd=out,stdout=log,stderr=subprocess.STDOUT,timeout=1800,check=True)
write(out/'binding.json',dict(binary_sha256=sha(out/'bin/vpr'),source_sha256={str(f):sha(f) for f in
     [base/'binding.json',old_header,header,api,Path(__file__),runner0,here/'src'/runner0.name]}))
