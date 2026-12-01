"""Generate the five figures and tables from verified run exports and primary sources."""
import ast
import csv
import json
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import FancyBboxPatch
from matplotlib.colors import ListedColormap

P = Path(__file__).resolve().parent
ROOT = P.parent
F = P/'FIGURES'
T = P/'TABLES'
def rows(p):
    with p.open() as stream:return list(csv.DictReader(stream))
def obj(p):return json.loads(p.read_text())
def table(name,head,records):
    with (T/(name+'.csv')).open('w',newline='') as f:
        writer=csv.writer(f);writer.writerow(head);writer.writerows(records)
def save(fig,name):
    fig.savefig(F/(name+'.pdf'),bbox_inches='tight',metadata={'CreationDate':None,'ModDate':None})
    fig.savefig(F/(name+'.png'),bbox_inches='tight',dpi=220)
    plt.close(fig)
plt.rcParams.update({'font.size':9,'font.family':'DejaVu Sans','pdf.fonttype':42,'axes.spines.top':False,'axes.spines.right':False})
data=[r for r in rows(ROOT/'experiment_m4/results.csv') if r['mode']=='B']
cases=list(dict.fromkeys(r['case'] for r in data))
short=['CLSTM25','robot21','TPU190027','TPU190029']
methods=['M1','M2','M3','M4']
by={(r['case'],r['method']):r for r in data}
held=next(ROOT.parent.glob('dac2027_heldout*'))
frozen=next(ROOT.parent.glob('budgeted_repair_convergence*'))
historical=obj(frozen/'receipts/final_audit.json')
dev=rows(frozen/'attribution_matrix.csv')
status={'accepted':'Pass','stuck':'Stall','envelope_rejected':'CPD'}
proof=obj(P/'FIGURES/rr_witness.json')
core=next(ROOT.parent.glob('dac2027_core*'))
old=obj(core/'input_audit.json')
mask=obj(next(Path(k) for k in old['files'] if k.endswith('/mask_proof.json')))
supply=obj(Path(mask['reduced']['cache_completion']).parents[2]/'completion.json')
(T/'fabric.json').write_text(json.dumps(dict(architecture='Hybrid-O', total_locations=supply['total_locations'],
    remaining_locations=supply['remaining_locations'], removed_arcs=mask['removed'],
    original_graph=mask['original']['graph_sha256'], reduced_graph=mask['reduced']['graph_sha256'],
    source_mask=mask['sources_sha256']),indent=2)+'\n')

# I is a qualitative extraction from the reviewed primary sources.
matrix=(P/'PRIOR_ART_DIFFERENCE_MATRIX.md').read_text().splitlines()
cells=[[c.strip() for c in line.strip('|').split('|')] for line in matrix if line.startswith('|')]
table('I',cells[0],cells[2:])
table('II',['Root','N','Trees','SB cap','CB cap','W cap','CPD cap (ns)'],[
    [label,r['damaged'],sum(len(v) for v in ranked['all_tree_keys'].values()),r['budget_SB_pairs'],r['budget_CB_sources'],r['budget_wirelength'],f"{float(r['CPD_limit_ns']):.4f}"]
    for tag,label in zip(cases,short) for r in [by[tag,'M1']] for ranked in [obj(ROOT/'experiment_m4/candidate_rankings.json')[tag+'_M4_B']]])
cohorts=[]
for arm in 'ABC':
    eligible=[r for r in dev if r['arm']==arm and r['status'] not in ('failed','timeout')]
    cohorts.append(['Development',arm,sum(r['status'] in ('accepted','native_pass') for r in eligible),len(eligible)])
for group,method,entry in [('Development','R',historical['development_R'])]+[('Frozen',m,v) for m,v in historical['methods'].items()]:
    cohorts.append([group,method,entry['accepted'],entry['attempted']])
table('III',['Cohort','Arm','Restored','Damaged roots'],cohorts)
h=rows(held/'results.csv')
table('IV',['Group','M1','M2','M3','M4'],[
    ['Frozen comparable']+[str(sum(r['status']=='accepted' for r in h if r['method']==m))+'/'+str(sum(r['status']!='not_evaluable' for r in h if r['method']==m)) for m in methods[:3]]+['unmeasured'],
    *[[mode+' four-root panel']+[str(sum(r['status']=='accepted' for r in rows(ROOT/'experiment_m4/results.csv') if r['method']==m and r['mode']==mode))+'/'+str(len(cases)) for m in methods] for mode in ('A','B')]])
table('V',['Root','M4','M1/M4 changed','Checks M1/M3/M4','M1/M4 first (s)','M4 SB/CB','M4 W','M4 CPD (ns)'],[
    [label,status[b['status']],a['changed']+'/'+b['changed'],'/'.join(by[tag,m]['checks'] for m in ('M1','M3','M4')),
     '/'.join(f"{float(r['first_s']):.1f}" if r['first_s'] else '—' for r in (a,b)),
     b['SB_pairs']+'/'+b['CB_sources'],b['wirelength'],f"{float(b['CPD_ns']):.4f}"]
    for label,tag in zip(short,cases) for a,b in [(by[tag,'M1'],by[tag,'M4'])]])

# RR-level schematic. Align nodes by physical layer; horizontal spacing is schematic.
fig,ax=plt.subplots(figsize=(7.2,2.25));ax.axis('off');ax.set_xlim(-.6,3.55);ax.set_ylim(-.6,1.68)
for y in (0,1):
    ax.axhline(y,color='#c8d2d9',lw=.8,zorder=0);ax.text(-.55,y+.14,f'Layer {y}',fontsize=8)
for x,(k,title) in enumerate([('deleted','Removed SB'),('native','Native CB'),('alternate','Retained SB'),('planar','Planar hop')]):
    e=proof[k]; leg=e['a'][2];end=e['b'][2]; dx=.36 if leg==end else 0
    color='#a8452b' if k=='deleted' else '#215675'
    ax.annotate('',(x+dx,end),(x,leg),arrowprops=dict(arrowstyle='->',color=color,lw=2,linestyle='--' if k=='deleted' else '-'))
    if leg!=end:
        for y,kind in ((leg,e['source']),(end,e['sink'])):
            ax.text(x,y,kind,ha='center',va='center',fontsize=8,bbox=dict(facecolor='white',edgecolor=color,pad=2))
    else:
        ax.text(x+.15,.71,e['source']+' → '+e['sink'],ha='center',fontsize=8)
    ax.text(x,1.47,title,ha='center',weight='bold',fontsize=9)
    ax.text(x,-.32,f"({e['a'][0]}, {e['a'][1]})",ha='center',fontsize=8)
    if k=='deleted':ax.text(x,.51,'×',va='center',ha='center',fontsize=18,color=color)
r=by[cases[0],'M1']
delta=next(iter(ast.literal_eval(r['changed_trees']).values()))['delta']
fig.text(.5,-.03,f"CLSTM25, net {proof['net']}  •  native CB {r['native_CB_sources']} / cap {r['budget_CB_sources']}  •  alternate Δ(SB, CB) = ({delta['SB_pairs']:+d}, {delta['CB_sources']:+d})",ha='center')
save(fig,'1_fabric')

fig,ax=plt.subplots(figsize=(7.2,1.1));ax.axis('off');ax.set_xlim(0,5);ax.set_ylim(0,1)
for i,(title,detail) in enumerate([('Reconnect','Keep legal branches'),('Measure','Compare with caps'),('Select nets','Inspect tree deltas'),('Choose trees','Check RR capacity'),('Verify','FULL + fresh STA')]):
    ax.add_patch(FancyBboxPatch((i+.04,.23),.87,.51,boxstyle='round,pad=.03',facecolor='#e6f0f2',edgecolor='#3a6676'))
    ax.text(i+.48,.57,title,ha='center',weight='bold');ax.text(i+.48,.37,detail,ha='center',fontsize=7.2)
    if i<4:ax.annotate('',(i+1.05,.49),(i+.91,.49),arrowprops=dict(arrowstyle='->'))
save(fig,'2_algorithm')

fig,axes=plt.subplots(1,2,figsize=(7.2,2.55),sharey=True,layout='constrained')
for ax,axis in zip(axes,('SB_pairs','CB_sources')):
    for y,(label,tag) in enumerate(zip(short,cases)):
        r=by[tag,'M1'];budget=int(r['budget_'+axis]);a=int(r['native_'+axis]);b=int(r[axis])
        ax.plot([a-budget,b-budget],[y,y],color='#8a9ca0',lw=2)
        ax.scatter(a-budget,y,facecolors='white',edgecolors='#466b80',s=35,zorder=2)
        ax.scatter(b-budget,y,color='#16695c',marker='D',s=28,zorder=2)
        ax.text(max(a,b)-budget+.20,y,f'{a} → {b} / {budget}',va='center',fontsize=8)
    ax.axvline(0,color='#9c5237',ls=':',lw=1)
    ax.set_title(axis.replace('_',' '));ax.set_yticks(range(4),[f"{short[i]}\n{', '.join(map(str,ast.literal_eval(by[t,'M1']['active'])))}" for i,t in enumerate(cases)]);ax.set_xlabel('Use minus budget')
axes[0].set_xlim(-10,6);axes[1].set_xlim(-.65,7.9);axes[0].invert_yaxis()
save(fig,'3_exchange')

fig,ax=plt.subplots(figsize=(6.6,2.45),layout='constrained')
codes={'accepted':2,'stuck':0,'envelope_rejected':1}
ax.imshow([[codes[by[tag,m]['status']] for m in methods] for tag in cases],cmap=ListedColormap(['#eadfd7','#f2d2a6','#c8e5dc']),vmin=0,vmax=2,aspect='auto')
for i,tag in enumerate(cases):
    for j,m in enumerate(methods):
        r=by[tag,m];ax.text(j,i,status[r['status']]+f" (K={r['K']})",ha='center',va='center',fontsize=9)
ax.set_xticks(range(4),['M1 deficit','M2 criticality','M3 all','M4 all + rank']);ax.xaxis.tick_top();ax.set_yticks(range(4),short)
save(fig,'4_scope')

fig,axes=plt.subplots(2,3,figsize=(7.5,3.8),layout='constrained')
for ax,key,title in zip(axes.flat,['SB_pairs','CB_sources','wirelength','CPD_ns','K','first_s'],['SB − budget','CB − budget','Wirelength − cap','CPD − cap (ns)','Open nets','First accepted (s)']):
    for j,(m,marker,color) in enumerate(zip(methods,['o','x','^','D'],['#12695b','#6d5b91','#bc642f','#315b80'])):
        vals=[]
        for tag in cases:
            r=by[tag,m];v=float(r[key]) if r[key] else np.nan
            if key in ('SB_pairs','CB_sources','wirelength'):v-=float(r['budget_'+key])
            if key=='CPD_ns':v-=float(r['CPD_limit_ns'])
            vals.append(v)
        ax.scatter(np.arange(4)+(j-1.5)*.13,vals,marker=marker,s=22,color=color,label=m)
    ax.set_title(title,fontsize=9);ax.set_xticks(range(4),['C25','R21','T27','T29']);ax.tick_params(labelsize=8)
    ax.grid(axis='y',lw=.5,alpha=.4)
fig.legend(*axes[0,0].get_legend_handles_labels(),ncol=4,loc='upper center',bbox_to_anchor=(.5,1.1),frameon=False)
save(fig,'5_outcomes')
