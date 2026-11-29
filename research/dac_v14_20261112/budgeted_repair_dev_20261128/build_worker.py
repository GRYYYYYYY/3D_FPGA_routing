"""Rebuild the registered weighted resource worker with per-net release."""
from pathlib import Path
import json
import shutil
import subprocess
import sys
import resource
here = Path(__file__).resolve().parent
sys.path.insert(0, str(here.parent))
from retained_prefix_workflow import read, write, sha

parent = here.parent / 'vertical_cost_baseline_dev_01/build'
out = here / 'build'
old = read(parent / 'registration.json')
binding = read(parent / 'binding.json')
assert all(sha(p) == h for p,h in binding['source_sha256'].items())
assert sha(parent/'libvpr.a') == binding['private_archive_sha256']
resource.setrlimit(resource.RLIMIT_AS, (64*1024**3,)*2)
assert shutil.disk_usage(here).free >= 80*1024**3
(out / 'bin').mkdir(parents=True)
header = here / 'src/h3d_joint_native_repair.h'
source = (parent / 'vpr_api.cpp').read_text()
needle = str(parent.parent / header.name)
assert source.count(needle) == 1
(out / 'vpr_api.cpp').write_text(source.replace(needle,str(header)))
def local(command):
    return [s.replace(str(parent) + '/',str(out) + '/') for s in command]
compile_cmd,link_cmd = map(local,(old['compile_command'],old['link_command']))
with (out/'build.log').open('w') as log:
    for cmd in [compile_cmd,['cp','--reflink=auto',parent/'libvpr.a',out/'libvpr.a'],
                ['ar','r',out/'libvpr.a',out/'vpr_api.cpp.o'],link_cmd]:
        subprocess.run(cmd,cwd=out,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=1800)
write(out/'binding.json',dict(binary_sha256=sha(out/'bin/vpr'), source_sha256={str(f):sha(f) for f in [header,parent/'binding.json',out/'vpr_api.cpp',Path(__file__)]},compile_command=compile_cmd,link_command=link_cmd))
