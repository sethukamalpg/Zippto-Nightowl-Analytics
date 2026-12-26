"""Independent pandas check using ID deduplication and a single fixed-cost bill."""
import json
from pathlib import Path
import pandas as pd
import numpy as np

base=Path(__file__).resolve().parent
raw=base/'data' if (base/'data/orders.csv').exists() else base.parent/'data/raw'
def read(name):
    return pd.read_csv(raw/f'{name}.csv')
r=read('orders')
utc=r.source_system.eq('legacy_pos')
assert utc.sum()==102224 and r.order_id.duplicated().sum()==3702
v=r.drop_duplicates('order_id').copy()
utc=v.source_system.eq('legacy_pos')
v['time']=pd.to_datetime(v.created_at,format='mixed',utc=True).dt.tz_localize(None)
v.loc[utc,'time']+=pd.Timedelta(minutes=330)
f=v[v.status=='REFUNDED'].copy()
f.index=f.order_id.str.split('-').str[0]
d=v[(~v.is_test)&(v.status=='DELIVERED')].copy()
assert len(d)==316981
p=d[d.time>='2026-09-28'].copy()
p['refund']=p.order_id.map(-f.gmv).fillna(0)
p['city']=p.customer_id.map(read('customers').set_index('customer_id').city)
p['night']=p.time.dt.hour.between(0,3)
p['net']=p.gmv-p.refund
np.testing.assert_allclose(p.groupby('city').net.sum().sort_values(ascending=False),
 [32123771.74,29164027.49,17017372.66,16815852.52],rtol=0,atol=.005)
# Compare at half a unit of the published precision, without relative slack.
np.testing.assert_allclose(100*p.night.mean(), 16.8904, rtol=0, atol=0.00005)
cfg=json.loads((raw/'cost_sheet.json').read_text())
bill=read('stores').night_enabled.sum()*56*cfg['night_store_cost_per_store_per_night_inr']
p['var']=cfg['gross_margin_on_goods']*(p.gmv-p.discount)+p.delivery_fee-7-p.time.dt.hour.map(
 read('cost_rider_by_hour').set_index('hour').rider_cost_per_order)
for is_night,expected in [(True,[475.08,80.3122,-21.52,2.7188]),(False,[575.30,66.584,97.17,1.8104])]:
    g=p[p.night==is_night]
    actual=[round(g.gmv.mean(),2),round(100*(g.delivered_minutes<=g.promised_minutes).mean(),4),
            round((g['var'].sum()-bill*is_night)/len(g),2),round(100*g.refund.sum()/g.gmv.sum(),4)]
    np.testing.assert_allclose(actual,expected)
n=p[p.night]
cities=n.groupby('city')['var']
worst=(cities.sum()-bill/4)/cities.size()
assert worst.idxmin()=='Hyderabad'
np.testing.assert_allclose(worst.min(), -52.14, rtol=0, atol=0.005)
freq=n.customer_id.value_counts()
np.testing.assert_allclose(100*(freq>=2).mean(), 85.7159, rtol=0, atol=0.00005)
arms=read('experiment_assignment')
rates=arms.customer_id.map(freq).fillna(0).groupby(arms.experiment_group).mean()
np.testing.assert_allclose([rates.free_delivery, rates.control],
                           [.746706, .650129], rtol=0, atol=0.0000005)
np.testing.assert_allclose(100*(rates.free_delivery/rates.control-1),
                           14.855, rtol=0, atol=0.00005)

# Match every city, time band, week and arm slice to an independent pandas grouping.
from itertools import product
p['band']=np.where(p.night,'Night','Day')
p['wk']=p.time.dt.to_period('W').dt.start_time.dt.strftime('%Y-%m-%d')
p['arm']=p.customer_id.map(arms.set_index('customer_id').experiment_group)
p['ontime']=p.delivered_minutes<=p.promised_minutes
p['store_charge']=np.where(p.night,2300/p.groupby([p.store_id,p.time.dt.date,p.night]).order_id.transform('size'),0)
p['cm']=p['var']-p.store_charge
dash=pd.read_parquet(base/'results/views.parquet')
assert not {'order_id','customer_id','rider_id','placed_ist','buyer'}.intersection(dash.columns)
all_rows=dash[(dash.store=='All')&(dash.dt=='All')]
fields=['city','band','wk','arm']
assert len(all_rows)==405
verified=0
for flags in product((True, False), repeat=4):
    key=[k for k,flag in zip(fields,flags) if flag]
    if not key:
        continue
    curr=all_rows.copy()
    for k,flag in zip(fields,flags):
        curr=curr[(curr[k]!='All')==flag]
    g=p.groupby(key)
    truth=g.agg(orders=('order_id','size'),buyers=('customer_id','nunique'),
        gmv=('gmv','sum'),ontime=('ontime','sum'),cm=('cm','sum'),refund=('refund','sum')).reset_index()
    rep=p.groupby(key+['customer_id']).size().ge(2).groupby(level=list(range(len(key)))).sum()
    truth['repeats']=rep.to_numpy()
    check=truth.merge(curr,on=key,suffixes=('_expected',''),validate='one_to_one')
    assert len(check)==len(truth)==len(curr)
    for col in ['orders','buyers','gmv','ontime','cm','refund','repeats']:
        np.testing.assert_allclose(check[col],check[col+'_expected'],rtol=0,atol=.0001)
    verified+=len(check)
total=all_rows[all_rows[fields].eq('All').all(axis=1)].iloc[0]
assert total.orders==len(p) and abs(total.cm-(p['var'].sum()-bill))<.01
assert total.buyers==p.customer_id.nunique() and total.repeats==p.customer_id.value_counts().ge(2).sum()
assert total.ontime==p.ontime.sum() and abs(total.gmv-p.gmv.sum())<.01 and abs(total.refund-p.refund.sum())<.01
assert verified+1==405
# Daily totals must roll up to the store's week and then each full period.
daily=dash[dash.dt!='All']
by_store=dash[(dash.dt=='All')&(dash.store!='All')&(dash.wk!='All')]
keys=['store','wk','band','arm']
additive=['orders','gmv','cm','ontime','refund','fixed']
np.testing.assert_allclose(daily.groupby(keys)[additive].sum().sort_index(),by_store.set_index(keys)[additive].sort_index(),atol=.001)
print('Verified v1.1 references for 12 questions, 405 filter combinations, and store drill-down totals.')
