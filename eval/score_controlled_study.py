"""Score actual human labels from the blinded worksheet. Never fill them in.
Unlabelled and unavailable drafts stay unknown, not PASS/FAIL. Pairwise contrasts
use only shared rated cases. No causal inference from this development set.
"""
from __future__ import annotations
import argparse,csv,json,math
from pathlib import Path
from controlled_study import ARMS,digest,atomic,read_completed,cases_from
from historical_tradeoffs import wilson
ROOT=Path(__file__).resolve().parents[1]

def read(path):
    with path.open(newline='',encoding='utf-8-sig') as f:rows=list(csv.DictReader(f))
    if len({r['blind_id'] for r in rows})!=len(rows):raise ValueError('Duplicate blind ID')
    return {r['blind_id']:r for r in rows}

def score(rows,key,labels,mode,case_inputs=None):
    if set(key)!=set(labels):raise ValueError('Worksheet/key IDs differ')
    bypair={(r['id'],r['arm']):r for r in rows};ratings={};seen=set()
    for bid,k in key.items():
        pair=k['case_id'],k['arm'];l=labels[bid]
        if pair not in bypair or pair in seen or not bypair[pair]['eligible_for_human_review'] or l['case_id']!=pair[0]:raise ValueError('Incompatible worksheet/key')
        seen.add(pair);r=bypair[pair]
        if l['draft']!=r['draft'] or l['route']!=r['route']:raise ValueError('Draft or route modified during labelling')
        if case_inputs is not None and l['input']!=case_inputs[pair[0]]:raise ValueError('Case input modified during labelling')
        label=l['label'].strip().upper()
        if label not in ('','PASS','FAIL'):raise ValueError('Labels must be PASS, FAIL, or blank')
        if label:ratings[pair]=label
    if seen!={p for p,r in bypair.items() if r['eligible_for_human_review']}:raise ValueError('Incomplete worksheet')
    out={}
    for arm in ARMS:
        a=[r for r in rows if r['arm']==arm];eligible=[r for r in a if r['eligible_for_human_review']];rated=[r for r in eligible if (r['id'],arm) in ratings];passed=sum(ratings[r['id'],arm]=='PASS' for r in rated);known=sum(r['expected']==r['route']=='out_of_scope' or (r['expected']==r['route']!='out_of_scope' and ratings.get((r['id'],arm))=='PASS') for r in a);possible=sum(r['expected']==r['route']!='out_of_scope' and r['eligible_for_human_review'] and (r['id'],arm) not in ratings for r in a)
        out[arm]={'completed':len(a),'eligible':len(eligible),'rated':len(rated),'human_pass':passed,'human_fail':len(rated)-passed,'human_pass_wilson_95':wilson(passed,len(rated)),'human_pass_rate':passed/len(rated) if rated else None,'joint_known_success':known,'joint_upper_possible_success':known+possible,'joint_success_lower_rate':known/len(a) if a else None,'joint_success_upper_rate':(known+possible)/len(a) if a else None}
    comparisons={}
    for old,new in (('rules_template','hybrid_template'),('hybrid_template','hybrid_v3'),('hybrid_v3','hybrid_v4')):
        ids=sorted({cid for cid,arm in ratings if arm==old and (cid,new) in ratings});gain=sum(ratings[cid,old]=='FAIL' and ratings[cid,new]=='PASS' for cid in ids);loss=sum(ratings[cid,old]=='PASS' and ratings[cid,new]=='FAIL' for cid in ids)
        comparisons[f'{old} -> {new}']={'matched_rated_cases':len(ids),'improved':gain,'regressed':loss,'net_pass_difference':(gain-loss)/len(ids) if ids else None}
    return {'mode':mode,'arms':out,'matched_human_comparisons':comparisons,'limitations':['Labels supplied by reviewer, not authenticated by script; disclose who rated and how.','Same development cases; randomized output ordering does not guarantee blinding because writing styles differ.','Paired results exclude unavailable or unlabelled drafts; full operational counts are in summary.json.','Offline results contain templates only; no Gemini quality claims.']}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--name',required=True);a=p.parse_args()
    if not a.name.replace('-','').replace('_','').isalnum():p.error('Invalid run name')
    folder=ROOT/'eval/controlled_runs'/a.name;manifest=folder/'manifest.json';m=json.loads(manifest.read_text());order=[tuple(x) for x in m['order']];rows,seen=read_completed(folder/'checkpoints',digest(manifest),order)
    if set(order)!=seen:raise ValueError('Finish the experiment before scoring')
    case_path=ROOT/'eval/cases.csv'
    if digest(case_path)!=m['case_sha256']:raise ValueError('Case definitions changed since experiment')
    result=score(rows,read(folder/'unblinding_key.csv'),read(folder/'blind_review.csv'),m['mode'],{c['id']:c['input'] for c in cases_from(case_path)});result['manifest_sha256']=digest(manifest);atomic(folder/'human_summary.json',result);print(json.dumps(result,indent=2))
if __name__=='__main__':main()
