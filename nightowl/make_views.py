"""Publish only summaries. Repeat rates are recomputed for each slice's buyers."""
from pathlib import Path
from itertools import product
import pandas as pd

def export(db, folder: Path):
    frames=[]
    # Drill from city to store. A store uniquely determines city.
    # Dates are shown only in daily detail. A date uniquely determines week.
    for geography,time,band,arm in product(
            ['all','city','store'],['all','week','day'],[False,True],[False,True]):
        if time=='day' and geography!='store':
            continue
        columns=dict(city='city' if geography!='all' else "'All'",
                     store='store_id' if geography=='store' else "'All'",
                     wk="strftime(wk, '%Y-%m-%d')" if time!='all' else "'All'",
                     dt="strftime(dt, '%Y-%m-%d')" if time=='day' else "'All'",
                     band='band' if band else "'All'",
                     arm='arm' if arm else "'All'")
        keys=', '.join(f'{v} AS {k}' for k,v in columns.items())
        # Unassigned idle-shift costs stay in the full financial ledger.
        where="WHERE arm IS NOT NULL" if arm else ''
        frame=db.execute(f"""
        WITH per_buyer AS (
           SELECT {keys}, customer_id, count(order_id) AS orders,
                  sum(gmv) AS gmv, sum(refund) AS refund, sum(cm) AS cm,
                  sum(on_time) AS ontime, sum(revenue) AS revenue,
                  sum(rider) AS rider, sum(pack) AS pack, sum(store_charge) AS fixed
           FROM ledger {where} GROUP BY ALL
        )
        SELECT city,store,wk,dt,band,arm,
               sum(orders)::INT AS orders, count(customer_id)::INT AS buyers,
               sum((orders>=2)::INT)::INT AS repeats,
               sum(ontime)::INT AS ontime, sum(gmv)::DOUBLE AS gmv,
               sum(refund)::DOUBLE AS refund, sum(cm) AS cm,
               sum(revenue) AS revenue, sum(rider) AS rider,
               sum(pack) AS pack, sum(fixed) AS fixed
        FROM per_buyer GROUP BY ALL
        """).df()
        frames.append(frame)
    public=pd.concat(frames,ignore_index=True).sort_values(list(columns))
    assert not public.duplicated(list(columns)).any()
    public.to_parquet(folder/'views.parquet', compression='zstd', index=False)
