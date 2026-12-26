"""Re-run the independent M4 code and compare the trial results, not just Q12."""
from pathlib import Path
import math
import re
import subprocess
import sys
import pandas as pd

ROOT = Path(__file__).resolve().parent
review = ROOT.parent/'review'/'m4_independent.py'
if not review.exists():
    raise SystemExit('The independent M4 script is missing. Check that the review branch is included.')
source = Path(sys.argv[1]) if len(sys.argv)>1 else ROOT.parent/'data'/'raw'
if len(sys.argv)==1 and not (source/'orders.csv').exists():
    source=ROOT/'data'
out = subprocess.run([sys.executable,'-X','utf8',str(review),str(source)],
                     capture_output=True,text=True,encoding='utf-8')
if out.returncode:
    raise SystemExit(out.stderr)
lines = out.stdout.splitlines()
effects = pd.read_csv(ROOT/'results'/'effects.csv').set_index('metric')
weekly = pd.read_csv(ROOT/'results'/'weekly.csv')
def compare(label, row, factor=1):
    line=next(line for line in lines if line.startswith('| '+label+' |'))
    cells=line.strip().strip('|').split('|')[1:]
    cols=['control','free','diff','low','high','p']
    for v,k in zip(cells,cols,strict=True):
        actual=float(v.strip().lstrip('<'))
        expected=row[k] / (factor if k!='p' else 1)
        # The independent script prints 6 significant digits.
        assert math.isclose(actual,expected,rel_tol=1e-5,abs_tol=1e-10), (label,k,actual,expected)

pairs={'Night orders per assigned user (primary)':'Orders / assigned user',
       'Night orders per buyer':'Orders / buyer','Night AOV INR':'AOV',
       'Variable CM per assigned user INR':'Variable CM / user',
       'Allocated CM per order, active nights INR':'CM / order',
       'Allocated CM per assigned user, full-cost scenario INR':'Allocated CM / user',
       'Day orders per assigned user':'Day orders / user',
       'Weeks 5–8 minus weeks 1–4':'Late minus early'}
for name,id_ in pairs.items():
    compare(name,effects.loc[id_])
compare('Night conversion (fraction)',effects.loc['Conversion (pp)'],100)
for k,row in weekly.iterrows():
    compare(str(k+1),row)
gap=weekly['diff'].iloc[4:].mean()-weekly['diff'].iloc[:4].mean()
assert abs(gap-effects.loc['Late minus early','diff'])<1e-8
lift=effects.loc['Order lift (%)']
assert f"Relative lift {lift['diff']:.4f}% (95% CI {lift.low:.2f}% to {lift.high:.2f}%)." in out.stdout
assert 'Nonempty store-nights 896, empty 0' in out.stdout
print('M4 cross-check passed for 9 metrics, 8 weeks, relative lift and its confidence interval.')
