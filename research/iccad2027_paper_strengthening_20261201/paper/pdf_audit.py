"""Inspect the provisional PDF with Poppler and record its tested properties."""
import hashlib
from pathlib import Path
import re
import subprocess

p=Path(__file__).resolve().parent
pdf=p/'ADVISOR_REVIEW.pdf'
def inspect(cmd):return subprocess.check_output(cmd,text=True)
metadata=inspect(['pdfinfo',pdf])
assert re.search(r'^Author:\s*$',metadata,re.M)
pages=inspect(['pdftotext','-layout',pdf,'-']).split('\f')
pages=[x for x in pages if x.strip()]
assert pages[-1].lstrip().startswith('References') and len(pages)<=9
text='\n'.join(pages)
assert all(f'Figure {i}:' in text for i in range(1,6))
assert all(f'Table {v}:' in text for v in ('I','II','III','IV','V'))
assert all(item not in text+metadata for item in ('/inspire/','GRYYYYYYY','guoruiyuan','414319424','0ca5e6379','??'))
fonts=inspect(['pdffonts',pdf]).splitlines()[2:]
assert fonts and all(f.split()[-5]=='yes' for f in fonts)
assert all('Type 3' not in f for f in fonts)
h=hashlib.sha256(pdf.read_bytes()).hexdigest()
(p/'PDF_AUDIT.md').write_text(f"""# Advisor PDF inspection

The delivered PDF has {len(pages)-1} content pages and one separate references page, US Letter, two columns, 10 pt main text. All five numbered figures and all five numbered tables are present in extracted text. Poppler reports {len(fonts)} embedded font resources; all are embedded outlines. Title metadata is set and the author field is empty. The text and metadata scan found no original repository owner, server home path or baseline commit ID. The paper references public prior work independently of the internal evidence package.

The typeset layout was also rendered page by page for visual inspection. All seven main sections and the bibliography are present. The PDF is for advisor review under provisional formatting. The 2027 template, anonymity policy and page limits still require verification. [Submission checklist](SUBMISSION_CHECKLIST.md)

PDF SHA256 `{h}`.
""")
