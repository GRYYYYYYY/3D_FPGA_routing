"""Synchronize Markdown exhibits and typeset an anonymous two-column review PDF."""
import csv
import json
import os
from pathlib import Path
import re
import shutil
import subprocess

P=Path(__file__).resolve().parent
build=P.parent/'local/typesetting'
build.mkdir(parents=True,exist_ok=True)
# Stable timestamps for reproducible PDF metadata and trailer identifiers.
os.environ.setdefault("SOURCE_DATE_EPOCH","1796083200")
os.environ["FORCE_SOURCE_DATE"]="1"
manuscript=P/'FINAL_MANUSCRIPT.md'
md=manuscript.read_text()
fabric=json.loads((P/'TABLES/fabric.json').read_text())
captions={
    'I':'Prior mechanisms, resource units and decisions.',
    'II':f"Hybrid-O panel. One common mask retains {fabric['remaining_locations']:,} of {fabric['total_locations']:,} SB locations. Tree counts include native options.",
    'III':'Archived recovery by cohort. The experimental unit is a damaged root.',
    'IV':'Accepted first choices in mode A and complete recoveries in mode B. The cohorts overlap.',
    'V':'M4 results on four roots in mode B. A dash means no accepted first solution.'}
def clean(value):
    return value.replace('&',r'\&').replace('%',r'\%').replace('_',r'\_').replace('—','---')
def raw(s):return '\n```{=latex}\n'+s+'\n```\n'
tex_tables={}
for label,cap in captions.items():
    with (P/'TABLES'/f'{label}.csv').open() as stream:
        head,*rows=csv.reader(stream)
    block='\n'.join('| '+' | '.join(row)+' |' for row in [head,['---']*len(head),*rows])
    start='<!-- TABLE '+label+' -->'
    end='<!-- END TABLE '+label+' -->'
    pattern=re.escape(start)+'(?:.*?'+re.escape(end)+')?'
    md=re.sub(pattern,lambda _:start+'\n\n**Table '+label+'. '+cap+'**\n\n'+block+'\n\n'+end,md,flags=re.S)
    wide=label in ('I','V')
    env='table*' if wide else 'table'
    align='@{}p{.135\\linewidth}XXX@{}' if label=='I' else '@{}l'+'r'*(len(head)-1)+'@{}'
    tab='tabularx' if label=='I' else 'tabular'
    spec=r'{\linewidth}' if tab=='tabularx' else ''
    table='\n'.join(' & '.join(map(clean,row))+r' \\' for row in [head,*rows])

    tex_tables[label]=(r'\begin{'+env+'}[tbp]\n'+r'\centering\caption{'+cap+'}\n'
        +r'\scriptsize\setlength{\tabcolsep}{2.5pt}'+'\n'+r'\begin{'+tab+'}'+spec+'{'+align+'}'+
        '\n'+r'\toprule'+'\n'+table+'\n'+r'\bottomrule\end{'+tab+'}\n'+r'\end{'+env+'}')
keys=['vtr','air','bump','sat','connection','rwroute','multidie','spiffy','pathfinder']
bib=(P/'REFERENCES.bib').read_text()
refs=[]
for line in bib.splitlines():
    key=line.split('{',1)[1].split(',')[0]
    parts=dict(re.findall(r'(\w+)=\{(.*?)\}(?=, \w+=|\}$)',line))
    title=parts['title'].replace('{','').replace('}','')
    authors=parts['author'].strip('{}').split(' and ')
    people=', '.join(a.split(',')[0] for a in authors)
    venue=parts.get('journal',parts.get('booktitle',parts.get('howpublished',''))).replace(r'\_','_')
    url=parts.get('url') or 'https://doi.org/'+parts['doi']
    refs.append(f"{keys.index(key)+1}. {people}. [{title}]({url}). {venue}"+(', '+parts['year'] if 'year' in parts else '')+'.')
md=md.split('\n## References')[0].rstrip()+'\n\n## References\n\n'+'\n'.join(refs)+'\n'
manuscript.write_text(md)
title,body=md.split('\n',1)
body=body.split('\n## References')[0]
for label,t in tex_tables.items():
    body=re.sub('<!-- TABLE '+label+' -->.*?<!-- END TABLE '+label+' -->',lambda _:raw(t),body,flags=re.S)
def figure(m):
    caption,name=m.groups()
    caption=re.sub(r'^Figure \d+\. ','',caption)
    return raw(r'\begin{figure*}[tbp]\centering\includegraphics[width=.90\textwidth]{'+name.replace('.png','.pdf')+'}'+r'\caption{'+clean(caption)+r'}\end{figure*}')
body=re.sub(r'!\[(.*?)\]\((FIGURES/.*?\.png)\)',figure,body)
body=re.sub(r'\[(\d+)\]',lambda m:'[@'+keys[int(m[1])-1]+']',body)
body=re.sub(r'^## [IVX]+\. ', '# ',body,flags=re.M)
pandoc=os.getenv('PANDOC') or shutil.which('pandoc')
env=dict(os.environ)
if not pandoc:
    toolroot=P.parent/'local/typeset/usr'
    pandoc=str(toolroot/'bin/pandoc')
    env.update(pandoc_datadir=str(toolroot/'share/pandoc'),LD_LIBRARY_PATH=str(toolroot/'lib/x86_64-linux-gnu'))
bodytex=subprocess.check_output([pandoc,'-f','markdown','-t','latex','--natbib','--top-level-division=section'],input=body,text=True,env=env)
template=r'''\documentclass[10pt,twocolumn,letterpaper]{article}
\usepackage[margin=.72in,columnsep=.24in]{geometry}
\usepackage[T1]{fontenc}
\usepackage{mathptmx,courier,graphicx,booktabs,tabularx,amsmath,amssymb}
\usepackage[numbers,sort&compress]{natbib}
\usepackage[unicode,hidelinks,pdfauthor={},pdftitle={TITLE}]{hyperref}
\usepackage{microtype}
\renewcommand{\thesection}{\Roman{section}}
\renewcommand{\thetable}{\Roman{table}}
\makeatletter
\renewcommand\section{\@startsection{section}{1}{\z@}{-2.5ex plus -.5ex}{1ex}{\normalfont\large\bfseries}}
\makeatother
\setcounter{secnumdepth}{2}
\setcounter{dbltopnumber}{3}
\renewcommand{\dbltopfraction}{.88}
\newcommand{\tightlist}{\setlength{\itemsep}{0pt}\setlength{\parskip}{0pt}}
\title{TITLE}\author{}\date{}
\begin{document}\maketitle
BODY
\clearpage
\bibliographystyle{unsrtnat}\bibliography{REFERENCES}
\end{document}'''
# Numeric Markdown labels use the bibliography's declared order.
bodytex=r'\nocite{'+','.join(keys)+'}\n'+bodytex
(build/'review.tex').write_text(template.replace('TITLE',title[2:]).replace('BODY',bodytex))
shutil.copy(P/'REFERENCES.bib',build/'REFERENCES.bib')
if not (build/'FIGURES').exists():(build/'FIGURES').symlink_to(P/'FIGURES',target_is_directory=True)
for cmd in [['pdflatex','-interaction=nonstopmode','-halt-on-error','review.tex'],['bibtex','review'],*([['pdflatex','-interaction=nonstopmode','-halt-on-error','review.tex']]*2)]:
    with (build/'build.log').open('a') as log:subprocess.run(cmd,cwd=build,stdout=log,stderr=subprocess.STDOUT,check=True)
shutil.copy(build/'review.pdf',P/'ADVISOR_REVIEW.pdf')
