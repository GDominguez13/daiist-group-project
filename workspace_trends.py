"""Observed operational trends. No new alert rule or inferred accuracy."""
from collections import defaultdict
import pandas as pd

SIGNALS = ('Specialist review', 'Live generation')

def trend_data(rows):
    """Use at most 14 UTC days or 24 observed hours on a single day.
    Missing denominators produce no point, not zero. Every point has counts.
    Rows are classified by support_workspace.records before entering here.
    """
    groups = defaultdict(list)
    observed=[]
    for r in rows:
        t=pd.to_datetime(r.get('timestamp'),utc=True,errors='coerce')
        if not pd.isna(t): observed.append((t,r))
    daily=len({t.date() for t,r in observed})>1
    for t,r in observed: groups[t.floor('D' if daily else 'h')].append(r)
    buckets=sorted(groups)[-(14 if daily else 24):]
    result=[]
    for t in buckets:
        rs=groups[t]
        support=[r for r in rs if r['supported']]
        attempted=[r for r in rs if r['mode'] in ('gemini_agent','api_error_fallback')]
        for name,n,d in [(SIGNALS[0],sum(r['review'] for r in support),len(support)),
                         (SIGNALS[1],sum(r['mode']=='gemini_agent' for r in attempted),len(attempted))]:
            if d: result.append({'time':t.strftime('%Y-%m-%d' if daily else '%Y-%m-%d %H:00'),'signal':name,'percent':100*n/d,'numerator':n,'eligible':d})
    frame=pd.DataFrame(result,columns=['time','signal','percent','numerator','eligible'])
    # Native line graph requires at least two observed points in a series.
    enough=not frame.empty and frame.groupby('signal')['time'].nunique().max()>=2
    granularity='daily' if daily else 'hourly'
    note=f'{granularity.capitalize()} observations (UTC), up to {14 if daily else 24} observed buckets. Review = supported cases requiring specialist review; live generation = successful Gemini attempts. Hover for counts. Tests included. Only observed buckets are shown at equal spacing; missing buckets are omitted; these are not accuracy measures.'
    if not enough:
        if frame.empty: note='No eligible observations yet. Generate and assess cases to populate the chart.'
        else: note='Only one eligible time bucket per series so far. A trend needs at least two observed buckets. Current values are shown above; no points are invented.'
    return frame,bool(enough),note
