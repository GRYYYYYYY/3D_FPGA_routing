"""Export the branch's own Minimax budgets on loaded root routes."""
import os
import resource
import subprocess
import sys
from pathlib import Path
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parent))
from retained_prefix_workflow import read,write,sha
def build():
    parent=here.parent/'vertical_cost_baseline_dev_01/build'
    old=read(parent/'registration.json')
    bind=read(parent/'binding.json')
    assert sha(parent/'libvpr.a')==bind['private_archive_sha256']
    out=here/'minimax_load_build'
    (out/'bin').mkdir(parents=True)
    header=here/'minimax_export.h'
    t=(parent/'vpr_api.cpp').read_text()
    marker='        load_net_delay_from_routing(router_net_list,\n                                    net_delay);\n        timing_info->update();'
    assert t.count(marker)==1
    (out/'vpr_api.cpp').write_text(t.replace(marker,marker+'\n        export_minimax(router_net_list,net_delay,timing_info,vpr_setup.RouterOpts,is_flat);').replace('#include "net_delay.h"', '#include "net_delay.h"\n#include "'+str(header)+'"'))
    local=lambda cmd:[s.replace(str(parent)+'/',str(out)+'/') for s in cmd]
    with (out/'build.log').open('w') as log:
        for cmd in [local(old['compile_command']),['cp','--reflink=auto',parent/'libvpr.a',out/'libvpr.a'],
                    ['ar','r',out/'libvpr.a',out/'vpr_api.cpp.o'],local(old['link_command'])]:
            subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=1800)
    write(out/'binding.json',dict(binary_sha256=sha(out/'bin/vpr'), header_sha256=sha(header),parent_binding=sha(parent/'binding.json')))
def observe(template,out):
    assert not out.exists()
    data=read(template)
    binary=here/'minimax_load_build/bin/vpr'
    assert sha(binary)==read(binary.parents[1]/'binding.json')['binary_sha256']
    data['files']['binary']=dict(path=str(binary),sha256=sha(binary))
    out.mkdir()
    write(out/'inputs.json',data)
    with (out/'observer.log').open('w') as log:
        subprocess.run([sys.executable,'-B',here.parent/'structural_p1_sta_01/observer/observe.py','--inputs',out/'inputs.json','--output',out/'root'],
                       env=os.environ|{'REPAIR_MINIMAX_EXPORT':str(out/'budgets.csv')},stdout=log,stderr=subprocess.STDOUT,check=True)
    assert read(out/'root/completion.json')['passed']
    write(out/'completion.json',dict(passed=True,native_minimax=True,graph= data['files']['graph'],route=data['files']['route'],budget_sha256=sha(out/'budgets.csv'),observation=sha(out/'root/completion.json')))
if __name__=='__main__':
    resource.setrlimit(resource.RLIMIT_AS,(64*1024**3,)*2)
    if sys.argv[1]=='build':
        build()
    else:
        observe(Path(sys.argv[1]).resolve(),Path(sys.argv[2]).resolve())
