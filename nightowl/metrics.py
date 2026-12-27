"""Look up exactly one summary per filter combination, including distinct buyers."""
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parent
D = ROOT/'results'
METRICS = ['Orders','GMV','AOV','CM / order','Repeat %','On time %','Total CM','Net GMV','Refund %','Buyers']
DIMS = ('city','band','wk','arm')
NAMES = {'city':'City','band':'Hour band','wk':'Week starting','arm':'Experiment group',
         'store':'Store','dt':'Date'}
DEFAULT = {key:'All' for key in DIMS}

def load():
    d = pd.read_parquet(D/'views.parquet')
    n = d.orders.replace(0, float('nan'))
    d['Orders'] = d.orders
    d['Buyers'] = d.buyers
    d['GMV'] = d.gmv
    d['AOV'] = d.gmv/n
    d['CM / order'] = d.cm/n
    d['Repeat %'] = 100*d.repeats/d.buyers.replace(0,float('nan'))
    d['On time %'] = 100*d.ontime/n
    d['Total CM'] = d.cm
    d['Net GMV'] = d.gmv-d.refund
    d['Refund %'] = 100*d.refund/d.gmv.replace(0,float('nan'))
    return d

def lookup(data, filters, group_by=(), store=None):
    """A grouped dimension preserves any specific value chosen in the filters."""
    mask = pd.Series(True, index=data.index)
    for field in DIMS:
        choice = filters[field]
        detail = field=='city' and ('store' in group_by or store is not None)
        detail |= field=='wk' and 'dt' in group_by
        if choice!='All':
            mask &= data[field].eq(choice)
        elif field in group_by or detail:
            mask &= data[field].ne('All')
        else:
            mask &= data[field].eq('All')
    mask &= data.dt.ne('All') if 'dt' in group_by else data.dt.eq('All')
    mask &= data.store.ne('All') if 'store' in group_by else data.store.eq(store or 'All')
    return data.loc[mask].reset_index(drop=True)

def money(x):
    if pd.isna(x):
        return '—'
    return ('−' if x<0 else '')+'₹'+f'{abs(x):,.2f}'

def display(k, x):
    if pd.isna(x):
        return '—'
    if k in ('Orders','Buyers'):
        return f'{x:,.0f}'
    if '%' in k:
        return f'{x:.2f}%'
    return money(x)
