"""Paths, content identities and immutable P0 receipts."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
BASE = HERE.parents[1]
if os.environ.get('ROUTING_DATA'):
    DATA=Path(os.environ['ROUTING_DATA']).resolve()
else:
    git_dir=subprocess.check_output(['git','-C',str(BASE),'rev-parse','--path-format=absolute','--git-common-dir'],text=True)
    DATA=Path(git_dir.strip()).parent.resolve()
REL = Path('research/dac_v14_20261112/budgeted_repair_dev_20261128')
DEV = DATA / REL
PANEL = DEV / 'p0_supply_confirmation_01'
RETRY = DEV / 'p0_observer_recovery_01'
RED = DEV / 'density_tpu_01/k4'
OBSERVER = DEV.parent / 'structural_p1_sta_01/observer/observe.py'
WORK = Path(os.environ.get('CONVERGENCE_RUNS',HERE/'runs')).resolve()
sys.path.insert(0,str(DEV))

def read(path):
    return json.loads(Path(path).read_text())

def write(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True,exist_ok=True)
    temporary = path.with_suffix(path.suffix+'.tmp')
    temporary.write_text(json.dumps(data,indent=2,ensure_ascii=False)+'\n')
    temporary.replace(path)

def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for block in iter(lambda:f.read(1<<20),b''):
            h.update(block)
    return h.hexdigest()

def digest(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':')).encode()).hexdigest()

def relative(path):
    return os.path.relpath(path,DATA)

def historical(tag):
    entry = read(PANEL/'supply/rows.json')[tag]
    original = Path(entry['result'])
    augmented = RETRY/'deficit' if tag=='clstm_like.small_s25' else PANEL/'deficit'/tag
    return entry, original, augmented

def native_ids(tag):
    from collections import defaultdict
    edges = defaultdict(list)
    run = Path(read(PANEL/'direct_native'/tag/'native/completion.json')['run'])
    for line in (run/'joint_native.log').open():
        cells=line.split()
        if cells[0]=='NODE':
            n,v,u,s=map(int,cells[1:5])
            if u>=0: edges[n].append((v,u,s))
    return {str(n):hashlib.sha256(json.dumps(sorted(rows)).encode()).hexdigest() for n,rows in edges.items()}

def identities(config):
    return {k:v['sha256'] for k,v in config['files'].items()}

def verify_runtime():
    registered=read(PANEL/'registration.json')['source_sha256']
    for path, expected in registered.items():
        if sha(path)!=expected:
            raise ValueError(f'P0 runtime identity changed: {path}')
