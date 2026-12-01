"""Read-only retrospective analysis of the actual team-labelled v2/v3 runs.
No API calls, no re-labelling. The two versions were rated by different people;
paired changes are descriptive, not a causal or independent experiment.
"""
from __future__ import annotations
import argparse, csv, json, statistics, math
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]

def read(path):
    with path.open(newline='', encoding='utf-8-sig') as f:
        rows = list(csv.DictReader(f))
    if not rows or len({r['id'] for r in rows}) != len(rows):
        raise ValueError(f'Empty or duplicate ID in {path.name}')
    return {r['id']: r for r in rows}

def load(folder):
    cases, results, labels = (read(folder / name) for name in ('cases.csv', 'results.csv', 'human_labels.csv'))
    if set(cases) != set(results) or not set(labels) <= set(cases):
        raise ValueError('Mismatched case IDs')
    out = {}
    for cid, c in cases.items():
        r = results[cid]; supported = c['expected'] != 'out_of_scope'
        if r['expected'] != c['expected']: raise ValueError('Expected route mismatch')
        live = r['component_b_mode'] == 'gemini_agent'
        label = labels.get(cid, {}).get('label', '')
        if supported and (not live or label not in ('PASS', 'FAIL')):
            raise ValueError('Historical complete-case assumption does not hold')
        out[cid] = dict(id=cid, input=c['input'] if supported else '', expected=c['expected'], kind=c['kind'],
            issue=c['input'].split(';')[0].split('=',1)[1] if supported else 'rejected',
            predicted=r['predicted'], live=live, label=label, review=r['review'].lower()=='true',
            latency=float(r['latency_s']), cost=float(r['cost_eur']))
    return out

def rate(n,d):return n/d if d else None

def wilson(n,d):
    if not d:return None
    z=1.959963984540054;p=n/d;den=1+z*z/d;center=(p+z*z/(2*d))/den
    half=z*math.sqrt(p*(1-p)/d+z*z/(4*d*d))/den
    return [max(0,center-half),min(1,center+half)]

def joint(r):return r['predicted']==r['expected'] and (r['expected']=='out_of_scope' or (r['live'] and r['label']=='PASS'))

def metrics(rows):
    live=[r for r in rows if r['live']];lat=sorted(r['latency'] for r in live);passed=sum(r['label']=='PASS' for r in live)
    return dict(cases=len(rows),live=len(live),human_pass=passed,human_pass_wilson_95=wilson(passed,len(live)),
        route_correct=sum(r['predicted']==r['expected'] for r in rows),joint_correct=sum(joint(r) for r in rows),
        mean_cost_eur=statistics.mean(r['cost'] for r in live) if live else None,
        mean_latency_s=statistics.mean(lat) if lat else None,median_latency_s=statistics.median(lat) if lat else None,
        over_seconds={str(t):sum(v>t for v in lat) for t in (5,10,20,30,60)},total_live_seconds=sum(lat),
        top_five_live_seconds=sum(lat[-5:]),top_five_time_share=rate(sum(lat[-5:]),sum(lat)))

def paired(a,b,metric):
    ids=list(a); f={'route':lambda r:r['predicted']==r['expected'],'human':lambda r:r['label']=='PASS','joint':joint}[metric]
    if metric=='human':ids=[i for i in ids if a[i]['live'] and b[i]['live']]
    gain=[i for i in ids if not f(a[i]) and f(b[i])];loss=[i for i in ids if f(a[i]) and not f(b[i])]
    return dict(pairs=len(ids),improved=gain,regressed=loss,net_change=rate(len(gain)-len(loss),len(ids)))

def economics(v3):
    # Compare against rules + templates, not the existing all-manual workflow.
    # Both workflows require an approval; escalation and extra error costs are assumptions.
    n=6000;wage=18.;review_minutes=4.;supported=[r for r in v3.values() if r['expected']!='out_of_scope'];ai_review=sum(r['review'] for r in supported)/len(supported);template_review=sum(r['expected']=='review' for r in supported)/len(supported)  # comparator matches all expected routes on this set
    api=statistics.mean(r['cost'] for r in v3.values() if r['live']);rows=[]
    for template_check in (.5,1,2,3):
        for ai_check in (.25,.5,1,2,3):
            t=n*((1-template_review)*template_check+template_review*review_minutes)/60*wage
            a=n*((1-ai_review)*ai_check+ai_review*review_minutes)/60*wage+n*api
            rows.append(dict(template_check_minutes=template_check,ai_check_minutes=ai_check,template_cost_eur=round(t,2),ai_cost_eur=round(a,2),ai_saving_vs_template_eur=round(t-a,2)))
    break_even=((1-template_review)*.5+(template_review-ai_review)*review_minutes-api*60/wage)/(1-ai_review)
    return dict(assumptions=dict(supported_cases_per_month=n,wage_eur_per_hour=wage,escalated_minutes=review_minutes,ai_review_share=ai_review,template_review_share=template_review,mean_ai_api_eur=api),same_half_minute_check_extra_ai_cost_eur=round(-next(r['ai_saving_vs_template_eur'] for r in rows if r['template_check_minutes']==r['ai_check_minutes']==.5),2),break_even_ai_check_seconds_if_template_30_seconds=break_even*60,scenarios=rows)

def audit(a,b):
    if set(a)!=set(b) or any((a[i]['input'],a[i]['expected'])!=(b[i]['input'],b[i]['expected']) for i in a):raise ValueError('Historical runs are not matched')
    out={'scope':'saved team-authored development cases; different raters; descriptive only'}
    for name,r in [('v2',a),('v3',b)]:
        rows=list(r.values());out[name]={'overall':metrics(rows),'strata':{k:{v:metrics([x for x in rows if x[k]==v]) for v in sorted({x[k] for x in rows if x['live']})} for k in ('kind','issue','predicted')}}
    out['paired']={m:paired(a,b,m) for m in ('route','human','joint')};out['business_incremental']=economics(b)
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--out',type=Path,default=ROOT/'eval/audit/historical_tradeoffs.json');a=p.parse_args()
    r=audit(load(ROOT/'eval/runs/v2'),load(ROOT/'eval/runs/v3'));a.out.parent.mkdir(parents=True,exist_ok=True);a.out.write_text(json.dumps(r,indent=2)+'\n');print(json.dumps({k:r[k]['overall'] for k in ('v2','v3')},indent=2));print(json.dumps(r['business_incremental']['assumptions'],indent=2));print('AI extra monthly cost vs templates at equal 30s verification:',r['business_incremental']['same_half_minute_check_extra_ai_cost_eur']);print('AI break-even routine verification seconds:',round(r['business_incremental']['break_even_ai_check_seconds_if_template_30_seconds'],2))
if __name__=='__main__':main()
