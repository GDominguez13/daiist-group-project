"""Operational health metrics for existing ParcelPilot logs, no new dependencies.
Separate real Gemini calls, provider fallback, local demo and rejected inputs.
No new alert thresholds, no invented accuracy or usage statistics.
"""
from __future__ import annotations
import pandas as pd

ATTEMPT_MODES={'gemini_agent','api_error_fallback'}

def _get_component(record, key):
    outputs=record.get('outputs')
    if not isinstance(outputs,dict):return {}
    value=outputs.get(key)
    return value if isinstance(value,dict) else {}

def classify(logs):
    rows=[]
    for r in logs.to_dict(orient='records'):
        a,b=_get_component(r,'component_a'),_get_component(r,'component_b')
        mode=b.get('mode','unknown')
        if a.get('label')=='out_of_scope' or mode=='not_called':mode='rejected'
        if mode not in ATTEMPT_MODES|{'offline_demo','rejected'}:mode='unknown'
        rows.append({'timestamp':r.get('timestamp'),'mode':mode,'flagged':bool(b.get('quality_flags',[])),'latency_s':r.get('latency_s')})
    return pd.DataFrame(rows,columns=['timestamp','mode','flagged','latency_s'])

def _pct(n,d):return f'{n/d:.1%} ({n}/{d})' if d else 'not available (0 eligible)'

def extend_summary(logs,base):
    f=classify(logs); live=f['mode']=='gemini_agent';fallback=f['mode']=='api_error_fallback';attempt=f['mode'].isin(ATTEMPT_MODES)
    rated=int(pd.to_numeric(logs.get('feedback',pd.Series(dtype=float)),errors='coerce').isin([-1,1]).sum())
    latency=pd.to_numeric(f.loc[attempt,'latency_s'],errors='coerce').dropna()
    extra={'Gemini live replies':int(live.sum()),'Gemini error fallbacks':int(fallback.sum()),
        'local demo replies':int((f['mode']=='offline_demo').sum()),'schema rejections':int((f['mode']=='rejected').sum()),
        'unknown / legacy response modes':int((f['mode']=='unknown').sum()),
        'fallback share (Gemini attempts only)':_pct(int(fallback.sum()),int(attempt.sum())),
        'automated warning share (live replies only)':_pct(int((live & f['flagged'].astype(bool)).sum()),int(live.sum())),
        'feedback coverage (all logged requests)':_pct(rated,len(logs)),
        'p95 latency (Gemini attempts, seconds)':f'{latency.quantile(.95):.2f}' if len(latency) else 'not available'}
    table=pd.DataFrame({'metric':list(extra),'value':[str(v) for v in extra.values()]})
    return pd.concat([base,table],ignore_index=True)

def extend_quality(logs,base,freq='h'):
    if logs.empty:return base
    f=classify(logs);f['timestamp']=pd.to_datetime(f['timestamp'],utc=True,errors='coerce',format='mixed');f=f.dropna(subset=['timestamp']).set_index('timestamp').sort_index()
    attempted=f[f['mode'].isin(ATTEMPT_MODES)];live=f[f['mode']=='gemini_agent'];series=[]
    if not attempted.empty:series.append((attempted['mode']=='api_error_fallback').astype(float).resample(freq).mean().rename('Gemini fallback share (attempted only)'))
    if not live.empty:series.append(live['flagged'].astype(float).resample(freq).mean().rename('automated warning share (live only)'))
    if not series:return base
    extra=pd.concat(series,axis=1).reset_index().melt('timestamp',var_name='signal',value_name='value').rename(columns={'timestamp':'time'}).dropna(subset=['value'])
    return extra.reset_index(drop=True) if base.empty else pd.concat([base,extra],ignore_index=True)
