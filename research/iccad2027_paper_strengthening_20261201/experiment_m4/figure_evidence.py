"""Extract actual directed RR hops for the schematic from one documented witness."""
from common_m4 import *

tag=E1[0]
ctx,p,keys=load_pool(tag)
arm=read(PROJECT/'local/B'/tag/'M1/measured.json')
net,change=next(iter(arm['changed'].items()))
net=int(net)
def hops(tree):
    records=[]
    for v,(u,s,_) in tree['edges'].items():
        a,b=p.metadata(u),p.metadata(v)
        records.append(dict(src=u,dst=v,switch=s,source=a['kind'],sink=b['kind'],a=a['low'],b=b['low']))
    return records
old=hops(p.original[net])
native_edges=hops(p.pool[net][keys[net]]['tree'])
new=hops(p.pool[net][change['new']]['tree'])
def vertical(e):return e['a'][2]!=e['b'][2]
def sb(e):return vertical(e) and e['source']=='CHANX'
def cb(e):return vertical(e) and e['source']=='OPIN'
def edge(e):return e['src'],e['dst'],e['switch']
for lost in filter(sb,old):
    try:p.g.require_edges([edge(lost)])
    except (AssertionError,KeyError,ValueError):break
else:raise ValueError('no lost SB on this net')
write(PROJECT/'paper/FIGURES/rr_witness.json',dict(case=tag,net=net,root=ctx['root'],
    deleted=lost,native=next(e for e in native_edges if cb(e) and e['src'] not in {r['src'] for r in new if cb(r)}),
    alternate=next(e for e in new if sb(e) and edge(e) not in set(map(edge,native_edges))),
    planar=next(e for e in new if not vertical(e) and e['source'].startswith('CHAN') and e['sink'].startswith('CHAN')),
    native_tree=keys[net],alternate_tree=change['new']))
