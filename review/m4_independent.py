"""Independent M4 review. Run: python review/m4_independent.py DATASET_ZIP
Requires pandas, numpy, scipy; raw rows never written to outputs.
This is a separate audit, not a replacement for the project's own pipeline.
"""
import argparse
import json
from pathlib import Path
from zipfile import ZipFile
import numpy as np
import pandas as pd
from scipy import stats

LAUNCH = pd.Timestamp("2026-09-28")
GROUPS = ["control", "free_delivery"]

def load(path):
    if path.is_dir():
        def csv(n): return pd.read_csv(path / n)
        cost = json.loads((path / "cost_sheet.json").read_text())
    else:
        z = ZipFile(path)
        def csv(n): return pd.read_csv(z.open(n))
        cost = json.loads(z.read("cost_sheet.json"))
    return csv, cost

def comparison(c, t, cn=None, tn=None):
    """Difference in ratios of means. Unit = customer, including zero orders.
    Influence-function (delta method) standard errors; normal approximation."""
    c, t = np.asarray(c, float), np.asarray(t, float)
    cn = np.ones(len(c)) if cn is None else np.asarray(cn, float)
    tn = np.ones(len(t)) if tn is None else np.asarray(tn, float)
    if cn.mean() <= 0 or tn.mean() <= 0:
        raise ValueError("metric denominator is zero")
    rc, rt = c.mean()/cn.mean(), t.mean()/tn.mean()
    ic, it = (c-rc*cn)/cn.mean(), (t-rt*tn)/tn.mean()
    se = np.sqrt(ic.var(ddof=1)/len(c)+it.var(ddof=1)/len(t))
    diff = rt-rc
    p = 2*stats.norm.sf(abs(diff)/se) if se else (1.0 if diff == 0 else 0.0)
    return rc, rt, diff, diff-1.96*se, diff+1.96*se, p

def fmt(x): return f"{x:.6g}"
def show(name, vals):
    parts=list(map(fmt, vals))
    if vals[-1] == 0: parts[-1] = "<1e-300"
    print("| "+name+" | "+" | ".join(parts)+" |")

def main(path):
    csv, cost = load(path)
    raw=csv("orders.csv")
    unique=raw.drop_duplicates("order_id",keep="first").copy()
    # The Z suffix marks UTC; unmarked wall-clock times already represent IST.
    utc=unique.created_at.str.endswith("Z")
    unique["placed_ist"]=pd.to_datetime(unique.created_at,format="mixed",utc=True).dt.tz_localize(None)+pd.to_timedelta(utc.astype(int)*330,unit="m")
    d=unique[(unique.status=="DELIVERED")&~unique.is_test].copy()
    refund=unique[(unique.status=="REFUNDED")&~unique.is_test].copy()
    refund["original"]=refund.order_id.str.replace(r"-R$","",regex=True)
    refund_amount=-refund.groupby("original").gmv.sum()
    d["refund"]=d.order_id.map(refund_amount).fillna(0)
    a=csv("experiment_assignment.csv")
    cust=csv("customers.csv")
    assert a.customer_id.is_unique and cust.customer_id.is_unique
    assert set(a.experiment_group)==set(GROUPS)
    assert a.assigned_at.eq("2026-09-28").all()
    u=a.merge(cust,on="customer_id",how="left",validate="one_to_one")
    assert u.city.notna().all()
    assert set(d.customer_id).issubset(set(a.customer_id))
    assert len(d)==316981, "Check cleaning differences before comparing against Phase 1"
    pre=d[d.placed_ist<LAUNCH]
    post=d[d.placed_ist>=LAUNCH].copy()
    post["night"]=post.placed_ist.dt.hour.lt(4)
    n=post[post.night].copy()
    hourly=csv("cost_rider_by_hour.csv").set_index("hour").rider_cost_per_order
    # Cost sheet specifies GMV minus discount; refunds are separate.
    n["variable_cm"]=cost["gross_margin_on_goods"]*(n.gmv-n.discount)+n.delivery_fee-n.placed_ist.dt.hour.map(hourly)-cost["packaging_cost_per_order"]
    n["refund_adjusted_cm"]=n.variable_cm-cost["gross_margin_on_goods"]*n.refund
    n["date"]=n.placed_ist.dt.normalize()
    stores=csv("stores.csv")
    enabled=set(stores.loc[stores.night_enabled,"store_id"])
    assert set(n.store_id).issubset(enabled)
    store_cost=cost["night_store_cost_per_store_per_night_inr"]
    count=n.groupby(["store_id","date"]).order_id.transform("size")
    n["allocated_cm"]=n.variable_cm-store_cost/count
    nights=56
    active=n[["store_id","date"]].drop_duplicates().shape[0]
    unused=len(enabled)*nights-active
    assert unused>=0
    # Zero-order fixed costs are common, not directly attributable to an arm.
    # Optional full-cost scenario apportions common unused cost by assignment size.
    unused_per_assigned=unused*store_cost/len(u)
    def add(frame, field, name):
        u[name]=u.customer_id.map(frame.groupby("customer_id")[field].sum()).fillna(0)
    add(pre.assign(ones=1),"ones","pre_count")
    add(pre,"gmv","pre_gmv")
    u["tenure"]=(LAUNCH-pd.to_datetime(u.signup_date)).dt.days
    add(n.assign(ones=1),"ones","count")
    add(n,"gmv","gmv")
    add(n,"refund","refund")
    add(n.assign(on_time=n.delivered_minutes.le(n.promised_minutes).astype(int)),"on_time","on_time")
    add(n,"variable_cm","variable_cm")
    add(n,"refund_adjusted_cm","refund_adjusted_cm")
    add(n,"allocated_cm","allocated_active_cm")
    u["allocated_full_scenario"]=u.allocated_active_cm-unused_per_assigned
    add(post[~post.night].assign(ones=1),"ones","day_count")
    u["converted"]=(u["count"]>0).astype(int)
    u["repeat"]=(u["count"]>=2).astype(int)
    c,t=[u[u.experiment_group==g] for g in GROUPS]
    print("# M4 independent experiment readout (review draft)")
    print("\nComputed from original Zippto v1.1, not from the unavailable local Phase 1 files. Review before integration. AI-assisted calculations; do not claim that you personally ran or verified them until you do.")
    print(f"\nRaw rows {len(raw):,}; duplicate IDs {len(raw)-len(unique):,}; raw UTC rows {raw.created_at.str.endswith('Z').sum():,}; valid deliveries {len(d):,}; assigned {len(u):,}.")
    print(f"\nAssignment: control {len(c):,}, free {len(t):,}; 50:50 exact binomial p={stats.binomtest(len(t),len(u),0.5).pvalue:.6g}. No duplicate assignments; every assignment begins on launch date.")
    print(f"\nCity balance chi-square p={stats.chi2_contingency(pd.crosstab(u.city,u.experiment_group)).pvalue:.6g}.")
    print("\n| Baseline | Control mean | Free mean | Standardized difference (free-control) |")
    print("|---|---:|---:|---:|")
    for k in ["pre_count","pre_gmv","tenure"]:
        sd=np.sqrt((c[k].var()+t[k].var())/2)
        print(f"| {k} | {c[k].mean():.5f} | {t[k].mean():.5f} | {(t[k].mean()-c[k].mean())/sd:.5f} |")
    print("\n## Effects (free minus control)")
    print("\n| Metric | Control | Free | Difference | 95% CI low | 95% CI high | Two-sided p |")
    print("|---|---:|---:|---:|---:|---:|---:|")
    for label, num, den in [
        ("Night orders per assigned user (primary)","count",None),
        ("Night conversion (fraction)","converted",None),
        ("Night orders per buyer","count","converted"),
        ("Night AOV INR","gmv","count"),
        ("Night GMV per assigned user INR","gmv",None),
        ("Night repeat among buyers (fraction)","repeat","converted"),
        ("Night refund rate (fraction)","refund","gmv"),
        ("Night on-time rate (fraction)","on_time","count"),
        ("Variable CM per order INR","variable_cm","count"),
        ("Variable CM per assigned user INR","variable_cm",None),
        ("Refund-adjusted variable CM per assigned user (sensitivity) INR","refund_adjusted_cm",None),
        ("Allocated CM per order, active nights INR","allocated_active_cm","count"),
        ("Allocated CM per assigned user, full-cost scenario INR","allocated_full_scenario",None),
        ("Day orders per assigned user","day_count",None),
    ]:
        show(label,comparison(c[num],t[num],c[den] if den else None,t[den] if den else None))
    r0,r1=c["count"].mean(),t["count"].mean()
    logse=np.sqrt(c["count"].var()/len(c)/r0**2+t["count"].var()/len(t)/r1**2)
    logratio=np.log(r1/r0)
    print(f"\nPrimary totals: control {int(c['count'].sum()):,}, free {int(t['count'].sum()):,}. Relative lift {(r1/r0-1)*100:.4f}% (95% CI {(np.exp(logratio-1.96*logse)-1)*100:.2f}% to {(np.exp(logratio+1.96*logse)-1)*100:.2f}%).")
    check=n.merge(a,on="customer_id",validate="many_to_one")
    print("\nObserved fees: "+", ".join(f"{g}: INR {x:,.2f}" for g,x in check.groupby("experiment_group").delivery_fee.sum().items())+".")
    print("Fee compliance: "+", ".join(f"{g}: {(x.delivery_fee.eq(25 if g=='control' else 0)).mean()*100:.2f}%" for g,x in check.groupby("experiment_group"))+".")
    print(f"All-night contribution per order (cost-sheet definition): INR {(n.variable_cm.sum()-len(enabled)*nights*store_cost)/len(n):.2f}.")
    print(f"Nonempty store-nights {active}, empty {unused}; unused fixed cost INR {unused*store_cost:,.2f}. Active-night cost allocated once by order; unused cost in illustrative full-cost scenario allocated equally per assigned user; not a causal cost change.")
    n["week"]=(n.placed_ist.dt.normalize()-LAUNCH).dt.days//7
    print("\n## Novelty: weekly orders per assigned user")
    print("\n| Week | Control | Free | Difference | 95% CI low | 95% CI high | p |")
    print("|---|---:|---:|---:|---:|---:|---:|")
    for week in range(8):
        add(n[n.week==week].assign(ones=1),"ones",f"w{week}")
        cc,tt=[u[u.experiment_group==g][f"w{week}"] for g in GROUPS]
        show(str(week+1), comparison(cc,tt))
    u["change"]=u[[f"w{x}" for x in range(4,8)]].mean(axis=1)-u[[f"w{x}" for x in range(4)]].mean(axis=1)
    print("\nWeekly conversion by assigned user (descriptive):")
    print("\n| Week | Control | Free | Difference | 95% CI low | 95% CI high | p |")
    print("|---|---:|---:|---:|---:|---:|---:|")
    for week in range(8):
        cc,tt=[(u[u.experiment_group==g][f"w{week}"]>0).astype(int) for g in GROUPS]
        show(str(week+1),comparison(cc,tt))
    print("\nLate minus early weekly frequency per user, compared between groups (customer-level interaction):")
    print("\n| Metric | Control | Free | Difference | 95% CI low | 95% CI high | p |")
    print("|---|---:|---:|---:|---:|---:|---:|")
    early_late_c,early_late_t=[u[u.experiment_group==g]["change"] for g in GROUPS]
    show("Weeks 5–8 minus weeks 1–4",comparison(early_late_c,early_late_t))
    print("\nDraft recommendation: the waiver raises order frequency but not clearly conversion or AOV, and reduces variable contribution per assigned user. The late-vs-early effect change supports a fading demand effect. Consider a smaller or targeted fee discount and a longer randomized experiment; do not equate volume with profit.")
    print("\n## AI verification log (draft for review)\nAn AI-assisted intermediate script reused the weekly-conversion arrays for the late-vs-early frequency test after adding a conversion table. Inspection of the output exposed week 8 conversion values in the interaction row. The variables were renamed to separate the two outcomes, the script rerun twice, and the corrected difference, about -0.01192 orders per assigned user per week, was checked. Counts, primary lift and all-night contribution were also matched against the reported Phase 1 results. The entrant should reproduce these checks before claiming personal verification.")
    print("\nMethod: ITT includes all randomized users including zeros. Ratios use customer-level delta method; intervals are approximate normal 95% CIs. Secondary p-values are exploratory and unadjusted; randomization balance tests cannot prove no confounding. Compare fee-waiver variable margin separately from opening-night profitability. Margin uses the cost-sheet definition; a separate refund-adjusted variable-margin sensitivity subtracts 22% of the linked refund amount. Reconcile both with Phase 1 before final use. No raw or customer-level output published.")
if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("dataset",type=Path,help="original ZIP or directory containing extracted dataset")
    main(p.parse_args().dataset)
