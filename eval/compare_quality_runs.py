"""Compare saved v3 with a separately generated v4 candidate; no new API calls.

Produces objective operational comparisons and a blinded A/B worksheet. Human
labels remain blank. Historic and new generations are not contemporaneous.
"""
from pathlib import Path
import argparse,csv,json,random,re,statistics,sys
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import fact_guard
from fact_guard_audit import fields,read,unique

def write(path,rows):
    if not rows:return
    with path.open('w',newline='',encoding='utf-8') as f:w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--run',required=True);a=p.parse_args()
    if not re.fullmatch(r'[a-zA-Z0-9_-]+',a.run) or a.run=='v3':p.error('Choose the new candidate run name')
    old=ROOT/'eval/runs/v3';new=ROOT/'eval/runs'/a.run;out=new/'paired_comparison'
    if out.exists():p.error('Paired comparison already exists; preserve it or rename it before re-running')
    cases1=unique(read(old/'cases.csv'));cases2=unique(read(new/'cases.csv'));res1=unique(read(old/'results.csv'));res2=unique(read(new/'results.csv'))
    if set(cases1)!=set(cases2) or set(cases1)!=set(res1) or set(cases2)!=set(res2):raise ValueError('Case IDs differ')
    for cid,c in cases1.items():
        # Reject cases have no draft, but expected routing must still match.
        if c['expected']!=cases2[cid]['expected'] or (c['expected']!='out_of_scope' and c['input']!=cases2[cid]['input']):raise ValueError('Case definitions differ; not a matched comparison')
    rng=random.Random(20261201);pairs=[];key=[];rows=[];counts={'old_live':0,'candidate_live':0,'paired_live':0,'old_candidate_flags':0,'new_candidate_flags':0,'old_final_review_supported':0,'new_final_review_supported':0}
    for cid,c in cases1.items():
        x,y=res1[cid],res2[cid]
        if c['expected']=='out_of_scope':continue
        versions=json.loads(y['versions']);
        if not versions.get('component_b','').endswith(fact_guard.CANDIDATE_PROMPT) or versions.get('bandit')!='off':raise ValueError('New run is not fixed-style v4 candidate')
        old_live=x['component_b_mode']=='gemini_agent';new_live=y['component_b_mode']=='gemini_agent';counts['old_live']+=old_live;counts['candidate_live']+=new_live
        counts['old_final_review_supported']+=x['review']=='True';counts['new_final_review_supported']+=y['review']=='True'
        if not(old_live and new_live):continue
        counts['paired_live']+=1;b1=json.loads(x['outputs'])['component_b'];b2=json.loads(y['outputs'])['component_b'];row=fields(c['input'])
        f1=fact_guard.diagnostics(row,x['predicted'],b1['reply']);f2=fact_guard.diagnostics(row,y['predicted'],b2['reply']);counts['old_candidate_flags']+=bool(f1);counts['new_candidate_flags']+=bool(f2)
        rows.append(dict(id=cid,v3_route=x['predicted'],candidate_route=y['predicted'],v3_latency_s=x['latency_s'],candidate_latency_s=y['latency_s'],v3_cost_eur=x['cost_eur'],candidate_cost_eur=y['cost_eur'],v3_diagnostic_flags=';'.join(f1),candidate_diagnostic_flags=';'.join(f2)))
        swap=rng.random()<.5;drafts=[b2['reply'],b1['reply']] if swap else [b1['reply'],b2['reply']];routes=[y['predicted'],x['predicted']] if swap else [x['predicted'],y['predicted']]
        pairs.append(dict(id=cid,input=c['input'],route_A=routes[0],draft_A=drafts[0],route_B=routes[1],draft_B=drafts[1],label_A='',label_B='',preferred='',comment=''));key.append(dict(id=cid,A=a.run if swap else 'v3',B='v3' if swap else a.run))
    rng.shuffle(pairs);out.mkdir();write(out/'paired_metrics.csv',rows);write(out/'blind_pairs.csv',pairs);write(out/'unblinding_key.csv',key)
    report={'candidate':a.run,**counts,'limitations':['Saved v3 vs new generation, not randomized contemporaneous model calls.','Paired diagnostic warnings are not human labels.','No claim of quality improvement until independent human review.','Latency/cost paired summaries exclude provider failures; full live counts above disclose attrition.']}
    if rows:
        for k in ('v3','candidate'):report[k+'_paired_median_latency_s']=statistics.median(float(r[k+'_latency_s']) for r in rows);report[k+'_paired_mean_cost_eur']=statistics.mean(float(r[k+'_cost_eur']) for r in rows)
    (out/'summary.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
if __name__=='__main__':main()
