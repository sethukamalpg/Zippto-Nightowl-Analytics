"""Interpret a small set of natural-language requests without running user code."""
import re
from metrics import DEFAULT, NAMES, lookup, display

def answer(prompt,data,active):
    q = prompt.lower().replace('-',' ')
    # The chat starts from the current filter set. Explicit mentions override it.
    filters = DEFAULT.copy() if 'all data' in q else dict(active)
    def match(pattern):
        return re.search(pattern,q)
    for city in data.city.unique():
        if city!='All' and city.lower() in q:
            filters['city']=city
    if 'all cities' in q:
        filters['city']='All'
    if match(r'\bnight\b') and match(r'\bday\b'):
        filters['band']='All'
    elif match(r'\bnight\b'):
        filters['band']='Night'
    elif match(r'\bday\b'):
        filters['band']='Day'
    if 'control' in q and 'free' in q:
        filters['arm']='All'
    elif 'control' in q:
        filters['arm']='control'
    elif 'free' in q:
        filters['arm']='free_delivery'
    number=match(r'week\s+(\d+)')
    if number:
        ix=int(number.group(1))
        if not 1<=ix<=8:
            return 'Choose a launch week between 1 and 8.', None
        filters['wk']=sorted(set(data.wk)-{'All'})[ix-1]
    metrics=[('refund','Refund %'),('repeat','Repeat %'),('on ?time','On time %'),
             ('total (cm|margin|contribution)|loss','Total CM'),
             (r'margin|contribution|\bcm\b','CM / order'),('aov|average order','AOV'),
             ('net gmv','Net GMV'),('gmv','GMV'),('buyers|customers','Buyers'),('order','Orders')]
    key=next((name for pattern,name in metrics if match(pattern)),None)
    dims=[(r'\bstore(s)?\b','store'),(r'cit(y|ies)','city'),('by week|weekly|each week|per week','wk'),
          ('band|day.*night|night.*day','band'),('group|control.*free|free.*control','arm')]
    dim=next((name for pattern,name in dims if match(pattern)),None)
    if not key or match('why|cause|predict|forecast|significan|conversion|lift|per (assigned )?user|refund amount|total refund|profit'):
        return 'I can look up orders, buyers, GMV, net GMV, AOV, CM per order, total CM, repeat, refund rate and on-time rate. For causal questions see Experiment.',None
    scope=' · '.join(f'{NAMES[k]} = {v}' for k,v in filters.items() if v!='All') or 'All launch orders'
    rows=lookup(data,filters,[dim] if dim else [])
    if rows.empty:
        return 'No matching deliveries.',None
    if dim:
        if dim!='wk':
            rows=rows.sort_values(key,ascending=bool(match('lowest|worst|least|smallest|negative')))
        return f'{scope}  /  {key} by {NAMES[dim].lower()}', rows[[dim,key]].rename(columns={dim:NAMES[dim]})
    return f'{scope}  /  {key} = {display(key,rows.iloc[0][key])}',None
