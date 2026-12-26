"""Streamlit entry point. The application reads aggregate results only."""
from pathlib import Path
import sys
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

sys.path.insert(0,str(Path(__file__).resolve().parent))
from metrics import ROOT, D, DIMS, METRICS, NAMES, display, money, load, lookup
from questions import answer

st.set_page_config(page_title='Night Owl | Zippto', layout='wide', page_icon='🌙')
GREEN,BLUE,LOSS='#00766A','#1F4564','#BB4426'

@st.cache_data
def read_views(stamp):
    return load()

def week_name(x):
    return pd.Timestamp(x).strftime('%d %b') if x!='All' else x

def options(field):
    return ['All']+sorted(set(data[field].dropna())-{'All'})

def clear():
    for key in [*DIMS,'store','last_question','metric']:
        st.session_state.pop(key,None)

def table(frame):
    formats={k:st.column_config.NumberColumn(k,format='%.2f') for k in frame
             if k in METRICS and k not in ('Orders','Buyers')}
    st.dataframe(frame.rename(columns=NAMES),hide_index=True,width='stretch',column_config=formats)

def style(fig,height=270):
    fig.update_layout(height=height,margin=dict(l=4,r=22,t=15,b=6),
                      legend=dict(orientation='h',y=-.17),
                      font=dict(color=BLUE),plot_bgcolor='rgba(0,0,0,0)')
    fig.update_yaxes(gridcolor='#E3EBEE',zerolinecolor='#7B909C')
    return fig

def line(fig,x,y,label,color):
    fig.add_scatter(x=x,y=y,name=label,mode='lines+markers',
        line=dict(color=color,width=3),marker=dict(size=8),
        hovertemplate='%{x} · %{y:,.2f}')

def summary(d):
    for col,key in zip(st.columns(6),METRICS[:6]):
        val=display(key,d[key])
        if key=='GMV' and d[key]>=100000:
            val=f"₹{d[key]/100000:.2f}L"
        col.metric(key.replace(' %',''),val,border=True)

def performance():
    left,right=st.columns([1.15,1],gap='large')
    with left:
        metric=st.selectbox('Weekly trend', ['CM / order']+[k for k in METRICS if k!='CM / order'], key='metric')
        weekly=lookup(data,filters,['wk','band'])
        fig=go.Figure()
        for band,color in [('Day',BLUE),('Night',GREEN)]:
            part=weekly.loc[weekly.band==band].sort_values('wk')
            if not part.empty:
                line(fig,part.wk.map(week_name),part[metric],band,color)
        fig.update_layout(hovermode='x unified')
        st.plotly_chart(style(fig),width='stretch')
    with right:
        st.markdown('#### Contribution per order by city')
        cities=lookup(data,filters,['city']).sort_values('CM / order')
        v=cities['CM / order']
        fig=go.Figure(go.Bar(x=v,y=cities.city,orientation='h',text=[money(x) for x in v],
                           textposition='outside',cliponaxis=False,
                           marker_color=[GREEN if x>=0 else LOSS for x in v],
                           hovertemplate='%{y} · ₹%{x:.2f}<extra></extra>'))
        axis_min=min(v.min(),0)
        axis_max=max(v.max(),0)
        span=max(1,axis_max-axis_min)
        fig.update_xaxes(range=[axis_min-(.4*span if axis_min<0 else 0),
                                axis_max+(.4*span if axis_max>0 else 0)])
        st.plotly_chart(style(fig,290),width='stretch')
    st.markdown('#### How the margin adds up')
    n=m.orders
    for col,(label,key) in zip(st.columns(5),[('Revenue','revenue'),('Rider','rider'),('Packaging','pack'),
                                              ('Store','fixed'),('Contribution','cm')]):
        col.metric(label,money(m[key]/n if key in ('revenue','cm') else -m[key]/n))
    st.caption('Per delivery · 22% of the basket after discounts + paid fee − rider − packaging − allocated store cost. Totals use unrounded inputs. Refunds reduce net GMV separately.')
    table(lookup(data,filters,['band'])[['band']+METRICS])
    st.markdown('#### Explore a store')
    stores=lookup(data,filters,['store']).sort_values('CM / order')
    table(stores[['city','store']+METRICS])
    store=st.selectbox('Store for daily detail',sorted(stores.store.unique()),key='store')
    daily=lookup(data,filters,['dt'],store).sort_values('dt')[['dt']+METRICS]
    table(daily)
    st.download_button('Download daily detail',daily.to_csv(index=False),file_name=f'{store}.csv')

def experiment():
    st.subheader('Would it pay to waive the ₹25 fee?')
    st.caption('Full eight-week trial · The four order filters above do not apply. Dropping customers who never ordered would bias this comparison.')
    eff=pd.read_csv(D/'effects.csv').set_index('metric')
    lift=eff.loc['Order lift (%)']
    variable=eff.loc['Variable CM / user']
    a,b,c=st.columns(3)
    a.metric('Orders per assigned user',f"+{lift['diff']:.2f}%",border=True)
    b.metric('Variable CM per assigned user',money(variable['diff']),border=True)
    c.metric('Conversion change',f"{eff.loc['Conversion (pp)','diff']:+.2f} pp",border=True)
    st.write(f"The lift interval spans **{lift.low:.2f}% to {lift.high:.2f}%**. Conversion and average basket changes are inconclusive. Lost fees outweighed the variable contribution from additional orders.")
    w=pd.read_csv(D/'weekly.csv')
    fig=go.Figure()
    for k,color in [('free',GREEN),('control',BLUE)]:
        line(fig,w.metric,w[k]*1000,'Free delivery' if k=='free' else 'Control',color)
    st.markdown('#### Weekly night orders per 1,000 assigned users')
    st.plotly_chart(style(fig),width='stretch')
    st.write('The gap narrowed from **18.03** extra orders per 1,000 users per week in the first four weeks to **6.11** in the last four. The randomized test covers the fee waiver. Both groups had access to night service.')
    st.markdown('#### Effect estimates')
    eff=eff.drop(columns='se').reset_index()
    eff['p']=eff.p.map(lambda x:'<0.001' if x<.001 else f'{x:.3f}')
    st.dataframe(eff.rename(columns={'low':'95% low','high':'95% high'}).round(4),hide_index=True,width='stretch')
    st.caption('Change = free minus control. The lift row reports relative change. Other changes are absolute. pp = percentage points. The early/late comparison keeps each user’s orders together. Secondary tests are exploratory.')
    with st.expander('Assignment and baseline checks'):
        r=pd.read_csv(D/'randomisation.csv').iloc[0]
        st.write(f"Free {int(r.free):,} · Control {int(r.control):,} · 50:50 split test p = {r.srm_p:.3f} · City mix p = {r.city_p:.3f}. No fee mismatches. A small account-age imbalance motivated a regression check.")
        st.dataframe(pd.read_csv(D/'balance.csv').round(4),hide_index=True,width='stretch')
        st.write('Adjusting for tenure, city and pre-launch orders and GMV yields a similar +0.0968 orders per user. Store shifts are shared across arms, so the variable CM comparison isolates the fee decision at unchanged capacity.')

def bonus():
    st.subheader('Do night buyers also buy more by day?')
    st.caption('All cities and groups · Eight weeks before launch versus eight weeks after launch.')
    frame=pd.read_csv(D/'daytime.csv')
    frame['converted']=frame.converted.map({0:'No night purchase',1:'Night buyer'})
    st.dataframe(frame.rename(columns={'converted':'Cohort'}).round(4),hide_index=True,width='stretch')
    st.write('Both groups averaged about 3.44 daytime orders after launch. Night buyers chose to order at night, so this comparison is descriptive.')
    st.subheader('Night orders over the next four weeks')
    forecast=pd.read_csv(D/'forecast.csv')
    st.metric('Forecast from the 22 November cutoff',f"{forecast.night_orders.sum():,.0f} orders")
    table(forecast.rename(columns={'week':'Week starting','night_orders':'Forecast','mean4_scenario':'Four-week mean scenario'}))
    st.write('On four rolling one-week checks, repeating the last observation missed by 55 orders on average, compared with 89.1 for the moving average. This baseline assumes unchanged fees and store coverage. Eight observations give limited evidence for longer horizons.')

def answers():
    st.subheader('12 answers and the SQL behind them')
    st.caption('These answers always use the full scope in the brief. Run sql/clean.sql before sql/answers.sql in the same DuckDB connection.')
    q=pd.read_csv(D/'answers.csv')
    for _,row in q.iterrows():
        with st.expander(f"{int(row.Q):02}   {row.question}"):
            if row.Q==12:
                st.write('Order of results: free, control, lift in percent.')
            st.write(row.answer)
            st.code(row.SQL,language='sql')
    l,r=st.columns(2)
    l.download_button('Download SQL and answers',(D/'answers.csv').read_bytes(),'answers.csv','text/csv')
    r.download_button('Download report with CFO memo',(ROOT/'Zippto-Night-Owl.pdf').read_bytes(),'Zippto-Night-Owl.pdf','application/pdf')
    st.markdown('#### Cleaning checks')
    st.dataframe(pd.read_csv(D/'audit.csv'),hide_index=True,width='stretch')
    st.caption('AI-assisted analysis. Independent pandas checks cover the SQL answers. An early chart used a date accessor on Python date objects and failed in testing. Explicit date conversion fixed it.')

data=read_views((D/'views.parquet').stat().st_mtime_ns)
st.caption('ZIPPTO    /    NIGHT OWL      •      28 SEP – 22 NOV 2026      •      IST')
st.title('Does late-night delivery pay?')
st.write('Across all four cities, each night delivery lost **₹21.52** after store costs. Day orders earned **₹97.17** each. Bengaluru came closest to breaking even at night.')
cols=st.columns([1.2,1,1.1,1.3,.7],vertical_alignment='bottom')
filters={}
for col,key in zip(cols,DIMS):
    fmt=week_name if key=='wk' else lambda x:x.replace('_',' ').title()
    filters[key]=col.selectbox(NAMES[key],options(key),key=key,format_func=fmt)
cols[-1].button('Reset',on_click=clear,width='stretch')
m=lookup(data,filters).iloc[0]
summary(m)
st.caption(f"Selected · {m.buyers:,} distinct buyers · GMV {money(m.gmv)} · Total contribution {money(m.cm)} · Night 00:00–03:59 IST · Repeat means 2+ orders in the selection. L = lakh.")
overview,experiment_tab,bonus_tab,ask,queries=st.tabs(['Performance','Experiment','Demand','Ask the data','SQL & report'])
with overview:
    performance()
with experiment_tab:
    experiment()
with bonus_tab:
    bonus()
with ask:
    st.subheader('Ask about the orders')
    st.caption('Rule-based lookup. The question uses the filters above unless you specify a different selection. Ask for one metric at a time.')
    for i,s in enumerate(['Lowest night margin by city','Night repeat by week','AOV by group']):
        if st.button(s,key='suggest'+str(i)):
            st.session_state.last_question=s
    question=st.chat_input('Try “Night orders in Mumbai in week 2”',key='ask')
    if question:
        st.session_state.last_question=question
    if 'last_question' in st.session_state:
        q=st.session_state.last_question
        st.chat_message('user').text(q)
        with st.chat_message('assistant'):
            message,result=answer(q,data,filters)
            st.write(message)
            if result is not None:
                table(result)
with queries:
    answers()
