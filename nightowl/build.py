"""Rebuild the analysis from the v1.1 extract with python build.py."""
from pathlib import Path
import os, re, sys, zipfile
import duckdb
import pandas as pd
import numpy as np
from scipy import stats

ROOT = Path(__file__).resolve().parent
archive=Path(sys.argv[1]).resolve() if len(sys.argv)>1 else None
os.chdir(ROOT)
OUT = Path('results')
OUT.mkdir(exist_ok=True)
if archive is not None:
    with zipfile.ZipFile(archive) as z:
        for name in ['orders.csv','customers.csv','stores.csv','riders.csv',
                     'experiment_assignment.csv','cost_rider_by_hour.csv','cost_sheet.json']:
            z.extract(name,'data')
db=duckdb.connect(config={'threads':4})
def query(sql):
    return db.execute(sql).df()
def save(name, frame):
    frame.to_csv(OUT/(name+'.csv'),index=False,float_format='%.10g')
source = 'data' if (Path('data')/'orders.csv').exists() else '../data/raw'
db.execute(Path('sql/clean.sql').read_text(encoding='utf-8').replace("'data/", "'"+source+"/"))
audit = {
'raw': 'select count(*) from raw',
'raw_exact_excess': 'select count(*)-(select count(*) from (select distinct * from raw)) from raw',
'raw_test': 'select count(*) from raw where is_test',
'city_fixes': 'select count(*) from raw r join stores s using(store_id) where r.city<>s.city',
'utc_bad_tag': "select count(*) from raw where ends_with(created_at,'Z')<>(source_system='legacy_pos')",
'utc_wrong_band_if_ignored': """select count(*) from raw where ends_with(created_at,'Z') and
 (hour(strptime(created_at,'%Y-%m-%dT%H:%M:%SZ'))<4)<>(hour(strptime(created_at,'%Y-%m-%dT%H:%M:%SZ')+interval '330 minutes')<4)""",
'normalized': 'select count(*) from normalized',
'events': 'select count(*) from events',
'conflicts': 'select count(*)-count(distinct order_id) from events',
'test': 'select count(*) from events where is_test',
'live': 'select count(*) from live',
'cancelled': "select count(*) from live where status='CANCELLED'",
'refund_rows': "select count(*) from live where status='REFUNDED'",
'refund_errors': """select count(*) from live r left join deliveries d
 on r.order_id=d.order_id||'-R' where r.status='REFUNDED' and
 (d.order_id is null or r.gmv>=0 or -r.gmv>d.gmv or r.customer_id<>d.customer_id)""",
'missing_values': """select count(*) from deliveries where arm is null or city is null or rider is null
 or delivered_minutes is null or ist is null or gmv is null or on_time is null""",
'delivered': 'select count(*) from deliveries',
'post': 'select count(*) from orders',
'store_nights': 'select count(*) from calendar',
'empty': 'select count(*) from calendar where n=0',
'fixed': 'select sum(fixed_cost) from calendar',
'night_buyers': "select count(distinct customer_id) from orders where band='Night'",
'repeat_buyers': "select count(*) from (select customer_id from orders where band='Night' group by customer_id having count(*)>=2)",
'arm_errors': """select count(*) from orders where band='Night' and
 delivery_fee<>case when arm='control' then 25 else 0 end""",
'bad_store': "select count(*) from deliveries where band='Night' and (not night_enabled or dt<'2026-09-28')"
}
a={k:db.execute(v).fetchone()[0] for k,v in audit.items()}
print(a,flush=True)
assert a['normalized']==a['raw'] and a['delivered']==a['live']-a['cancelled']-a['refund_rows']
assert not any(a[k] for k in ['conflicts','utc_bad_tag','missing_values','refund_errors','arm_errors','bad_store'])
assert a['store_nights']==16*56 and abs(db.execute('select sum(store_charge) from ledger').fetchone()[0]-a['fixed'])<.001
assert db.execute('select count(distinct order_id) from orders').fetchone()[0]==a['post']
assert db.execute("select count(*) from arms").fetchone()[0]==42000
assert db.execute("""select count(distinct customer_id) from arms join people using(customer_id)
 where assigned_at='2026-09-28' and experiment_group in ('control','free_delivery')""").fetchone()[0]==42000
save('audit',pd.DataFrame(a.items(),columns=['check','value']))
save('cities',query("""select r.city as raw_city,s.city as canonical,count(*) as n from raw r
 join stores s using(store_id) group by all order by 2,3 desc"""))
answers=[]
for i,title,sql in re.findall(r'-- Q(\d+) ([^\n]+)\n([^;]+;)',Path('sql/answers.sql').read_text(encoding='utf-8')):
    t=query(sql)
    answers.append([i,title,' | '.join(', '.join(str(x) for x in row) for row in t.values.tolist()),sql])
assert len(answers)==12
save('answers',pd.DataFrame(answers,columns=['Q','question','answer','SQL']))
save('economics',query("""select band,coalesce(city,'Total') as market,count(order_id) as orders,
 sum(gmv) as gross,sum(refund) as refunded,sum(cm) as contribution,
 sum(gmv)/count(order_id) as aov,sum(discount)/count(order_id) as discount,
 sum(delivery_fee)/count(order_id) as fee,sum(revenue)/count(order_id) as revenue,
 sum(rider)/count(order_id) as rider,sum(pack)/count(order_id) as pack,
 sum(store_charge)/count(order_id) as store,sum(cm)/count(order_id) as cm,
 avg(on_time)*100 as on_time
 from ledger group by grouping sets ((band,city),(band)) order by band desc,market"""))

from make_views import export
export(db, OUT)

# One record per randomized customer, including customers with zero orders.
u=query("""with totals as (
select customer_id,
 count(*) filter(dt<'2026-09-28') as prior,
 coalesce(sum(gmv) filter(dt<'2026-09-28'),0) as prior_gmv,
 count(*) filter(dt>='2026-09-28' and band='Day') as daytime
 from deliveries group by 1),
nights as (select customer_id,count(*) as n,sum(gmv) as sales,sum(cm) as profit,
 sum(variable_cm) as variable from orders where band='Night' group by 1)
select a.customer_id,a.experiment_group as arm,p.city, date '2026-09-28'-p.signup_date as tenure,
 t.prior,t.prior_gmv,t.daytime,nights.n,nights.sales,nights.profit,nights.variable
 from arms a join people p using(customer_id) left join totals t using(customer_id)
 left join nights using(customer_id) order by a.customer_id""").fillna(0)
assert len(u)==42000 and u.customer_id.is_unique
u['converted']=(u.n>0).astype(int)
free=(u.arm=='free_delivery').to_numpy()
nf,nc=free.sum(),(~free).sum()
print('SRM',stats.binomtest(int(nf),len(u),.5).pvalue,'city',stats.chi2_contingency(pd.crosstab(u.city,u.arm)).pvalue,flush=True)
save('randomisation',pd.DataFrame([dict(free=nf,control=nc,srm_p=stats.binomtest(int(nf),len(u),.5).pvalue,
 city_p=stats.chi2_contingency(pd.crosstab(u.city,u.arm)).pvalue)]))
balance=[]
for col in ['tenure','prior','prior_gmv']+sorted(u.city.unique()):
    x=u[col] if col in u else (u.city==col).astype(int)
    f,c=x[free],x[~free]
    balance.append([col,f.mean(),c.mean(),(f.mean()-c.mean())/np.sqrt((f.var()+c.var())/2),stats.ttest_ind(f,c,equal_var=False).pvalue])
save('balance',pd.DataFrame(balance,columns=['variable','free','control','smd','p']))

# User-level delta method for ratios, e.g. total GMV / total orders.
# Numerator and denominator stay paired within each customer.
def estimate(num,den=None,label='',scale=1):
    x=np.asarray(num,float)*scale
    y=np.ones(len(x)) if den is None else np.asarray(den,float)
    def group(mask):
        m=x[mask].sum()/y[mask].sum()
        influence=(x[mask]-m*y[mask])/y[mask].mean()
        return m,influence.var(ddof=1)/mask.sum()
    f,vf=group(free)
    c,vc=group(~free)
    diff=f-c
    se=np.sqrt(vf+vc)
    return dict(metric=label,free=f,control=c,diff=diff,low=diff-1.96*se,high=diff+1.96*se,
                p=2*stats.norm.sf(abs(diff/se)),se=se)
measures=[estimate(u.converted,label='Conversion (pp)',scale=100),
 estimate(u.n,label='Orders / assigned user'),
 estimate(u.n,u.converted,'Orders / buyer'),estimate(u.sales,u.n,'AOV'),
 estimate(u.profit,u.n,'CM / order'),estimate(u.profit,label='Allocated CM / user'),
 estimate(u.variable,label='Variable CM / user'),estimate(u.daytime,label='Day orders / user')]
# Relative frequency lift, with a log-ratio interval and two-sided log-ratio test.
f,c=u.n[free],u.n[~free]
lr=np.log(f.mean()/c.mean())
se=np.sqrt(f.var()/nf/f.mean()**2+c.var()/nc/c.mean()**2)
measures.append(dict(metric='Order lift (%)',free=f.mean(),control=c.mean(),diff=100*np.expm1(lr),
 low=100*np.expm1(lr-1.96*se),high=100*np.expm1(lr+1.96*se),p=2*stats.norm.sf(abs(lr/se)),se=se))
weekly=query("""select customer_id,wk,count(*) as n from orders where band='Night'
 group by 1,2""").pivot(index='customer_id',columns='wk',values='n').reindex(u.customer_id).fillna(0)
assert np.array_equal(weekly.sum(axis=1).values,u.n.to_numpy(dtype=float))
weeks=[]
for wk,x in weekly.items():
    row=estimate(x,label=wk.strftime('%d %b'))
    row.update(n=int(x.sum()),lift=100*row['diff']/row['control'])
    weeks.append(row)
save('weekly',pd.DataFrame(weeks))
early=weekly.iloc[:,:4].mean(axis=1)
late=weekly.iloc[:,4:].mean(axis=1)
measures.extend([estimate(early,label='Weeks 1-4 / week'),estimate(late,label='Weeks 5-8 / week'),
                 estimate(late-early,label='Late minus early')])
print(pd.DataFrame(measures).round(6).to_string(index=False))
save('effects',pd.DataFrame(measures))
# Association only. Also show a baseline-adjusted descriptive contrast.
day=u.groupby('converted').agg(users=('n','size'),before=('prior','mean'),after=('daytime','mean')).reset_index()
day['change']=day.after-day.before
save('daytime',day)
print(day)
# Benchmark two simple weekly models on common rolling origins. Use lower MAE.
hist=np.array([r['n'] for r in weeks])
pred=np.array([hist[i-4:i].mean() for i in range(4,8)])
save('backtest',pd.DataFrame(dict(actual=hist[4:],mean4=pred,naive=hist[3:7])))
save('forecast',pd.DataFrame(dict(week=pd.date_range('2026-11-23',periods=4,freq='7D'),
 night_orders=hist[-1] if abs(hist[4:]-hist[3:7]).mean() < abs(hist[4:]-pred).mean() else hist[-4:].mean(),mean4_scenario=hist[-4:].mean())))
print('4-week MAE',abs(hist[4:]-pred).mean(),'naive MAE',abs(hist[4:]-hist[3:7]).mean())

# Precision check for the small signup-tenure imbalance. OLS with HC1 SE.
X=np.column_stack([np.ones(len(u)),free,u.tenure,u.prior,u.prior_gmv,
                   pd.get_dummies(u.city,drop_first=True)]).astype(float)
bread=np.linalg.inv(X.T@X)
coef=bread@X.T@u.n.to_numpy(dtype=float)
weighted=X*(u.n.to_numpy(dtype=float)-X@coef)[:,None]
cov=bread@(weighted.T@weighted)@bread*len(u)/(len(u)-X.shape[1])
err=np.sqrt(cov[1,1])
save('adjusted',pd.DataFrame([dict(diff=coef[1],low=coef[1]-1.96*err,high=coef[1]+1.96*err)]))
