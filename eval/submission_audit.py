"""Offline audit of saved runs, routing alternatives, and optional timing observations.
Run from repo root: uv run python eval/submission_audit.py --run v2
No Gemini calls, no fabricated labels, no modifications to historical runs.
"""
from __future__ import annotations
import argparse, csv, json, math, statistics, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from routing_guard import mandatory_reasons, apply_guard

CLASSES = ('routine','review','out_of_scope')

def read_index(path):
    with path.open(newline='', encoding='utf-8-sig') as f:
        rows = list(csv.DictReader(f))
    index = {r['id']: r for r in rows}
    if len(index) != len(rows) or '' in index:
        raise ValueError(f'Duplicate or missing case IDs: {path}')
    return index

def truth(x):
    return str(x).strip().lower() == 'true'

def parse_case(raw):
    row = dict(part.strip().split('=',1) for part in raw.split(';'))
    return {k: (v if k == 'issue' else float(v)) for k,v in row.items()}

def rate(n,d):
    return n/d if d else None

def wilson(n,d):
    if not d: return None
    z=1.959963984540054; p=n/d; den=1+z*z/d
    center=(p+z*z/(2*d))/den
    half=z*math.sqrt(p*(1-p)/d+z*z/(4*d*d))/den
    return [max(0,center-half),min(1,center+half)]

def quantile(values, q):
    if not values: return None
    v=sorted(values); i=q*(len(v)-1); j=int(i)
    return v[j]+(v[min(j+1,len(v)-1)]-v[j])*(i-j)

def metrics(expected,predicted):
    pairs=list(zip(expected,predicted)); pc={}
    for c in CLASSES:
        tp=sum(a==c and b==c for a,b in pairs)
        fp=sum(a!=c and b==c for a,b in pairs)
        fn=sum(a==c and b!=c for a,b in pairs)
        pc[c]={'tp':tp,'fp':fp,'fn':fn,'precision':rate(tp,tp+fp),
               'recall':rate(tp,tp+fn),'f1':rate(2*tp,2*tp+fp+fn)}
    supported=[(a,b) for a,b in pairs if a!='out_of_scope']
    return {'correct':sum(a==b for a,b in pairs),'n':len(pairs),
            'accuracy':rate(sum(a==b for a,b in pairs),len(pairs)),
            'macro_f1':statistics.mean([v['f1'] or 0 for v in pc.values()]),
            'per_class':pc,'missed_reviews':sum(a=='review' and b!='review' for a,b in supported),
            'unnecessary_reviews':sum(a=='routine' and b=='review' for a,b in supported),
            'supported_reviews':sum(b=='review' for a,b in supported),'supported_n':len(supported)}

def audit(run_dir):
    cases=read_index(run_dir/'cases.csv'); results=read_index(run_dir/'results.csv')
    humans=read_index(run_dir/'human_labels.csv')
    if cases.keys()!=results.keys(): raise ValueError('Case/result IDs do not match exactly')
    if not humans.keys() <= cases.keys(): raise ValueError('Human labels contain unknown IDs')
    expected=[]; saved=[]; rule=[]; hybrid=[]; detail=[]; live=[]; ratings=[]; joint=0; unknown_joint=0; rejected=0
    judged=[]; flags=[]; scored=[]
    for cid,c in cases.items():
        r=results[cid]; exp=c['expected']; pred=r['predicted']; o=json.loads(r['outputs']); a=o['component_a']; b=o['component_b']
        if r['expected']!=exp or pred!=a['label']: raise ValueError(f'Inconsistent routing data: {cid}')
        expected.append(exp); saved.append(pred)
        is_live=b.get('mode')=='gemini_agent'; label=humans.get(cid,{}).get('label','').upper().strip()
        if pred=='out_of_scope':
            rp=hp='out_of_scope'; reasons=[]
        else:
            row=parse_case(c['input']); reasons=mandatory_reasons(row); rp='review' if reasons else 'routine'; hp=apply_guard(row,a)['label']
            scored.append((exp,float(a['review_probability']),row['issue']))
        rule.append(rp); hybrid.append(hp)
        if exp=='out_of_scope' and pred==exp: rejected+=1; joint+=1
        elif exp!='out_of_scope' and pred==exp and is_live:
            if label=='PASS': joint+=1
            elif label not in ('PASS','FAIL'): unknown_joint+=1
        if is_live:
            live.append(r)
            if label in ('PASS','FAIL'):
                ratings.append(label)
                j=r.get('judge_label','').upper().strip()
                if j in ('PASS','FAIL'): judged.append((label,j))
                flags.append((label,bool(b.get('quality_flags',[]))))
        detail.append({'id':cid,'kind':c['kind'],'expected':exp,'saved':pred,'rules_only':rp,'hybrid':hp,'mandatory_reasons':'; '.join(reasons),'human_label':label,'live':is_live})
    options={'current':metrics(expected,saved),'rules_only':metrics(expected,rule),'hybrid':metrics(expected,hybrid)}
    # Counterfactual routing only: old Gemini drafts cannot be reused as new-chain evidence.
    for v in options.values():
        v['illustrative_error_cost_units']={str(k):k*v['missed_reviews']+v['unnecessary_reviews'] for k in (1,5,10,20)}
    sweep=[]
    for t in (0.10,0.15,0.20,0.25,0.30,0.35,0.40,0.50,0.60,0.70):
        yy=[a for a,_,_ in scored]; pp=['review' if i=='missing_parcel' or p>=t else 'routine' for _,p,i in scored]
        tn=sum(a=='routine' and b=='routine' for a,b in zip(yy,pp)); fp=sum(a=='routine' and b=='review' for a,b in zip(yy,pp)); fn=sum(a=='review' and b=='routine' for a,b in zip(yy,pp)); tp=sum(a=='review' and b=='review' for a,b in zip(yy,pp))
        sweep.append({'score_cutoff':t,'review_recall':rate(tp,tp+fn),'routine_specificity':rate(tn,tn+fp),'missed_reviews':fn,'unnecessary_reviews':fp,'review_count':tp+fp})
    passes=ratings.count('PASS'); failures=ratings.count('FAIL'); jconf={f'{h}_{j}':sum(a==h and b==j for a,b in judged) for h in ('PASS','FAIL') for j in ('PASS','FAIL')}
    live_lat=[float(r['latency_s']) for r in live]
    result={'run':run_dir.name,'warning':'Retrospective development-set comparisons; no production or independent holdout claim.',
      'cases':len(cases),'live_replies':len(live),'human_rated':len(ratings),'human_passes':passes,'human_fails':failures,'human_pass_rate':rate(passes,len(ratings)),'human_pass_wilson_95':wilson(passes,len(ratings)),
      'joint_confirmed_success':joint,'joint_unknown_possible_success':unknown_joint,'joint_success_lower':rate(joint,len(cases)),'joint_success_upper':rate(joint+unknown_joint,len(cases)), 'correct_rejections':rejected,
      'automated_e2e_passes':sum(truth(r['end_to_end_check']) for r in results.values()),
      'judge_pairs':len(judged),'judge_agreement':rate(sum(h==j for h,j in judged),len(judged)),'judge_confusion':jconf,'judge_fail_recall':rate(jconf['FAIL_FAIL'],jconf['FAIL_FAIL']+jconf['FAIL_PASS']),
      'existing_quality_flags':{'human_fail_flagged':sum(h=='FAIL' and f for h,f in flags),'human_pass_flagged':sum(h=='PASS' and f for h,f in flags),'human_fail_count':failures},
      'live_latency_seconds':{'median':quantile(live_lat,.5),'p95':quantile(live_lat,.95),'max':max(live_lat) if live_lat else None},
      'live_mean_input_tokens':statistics.mean(float(r['input_tokens']) for r in live) if live else None,'live_mean_output_tokens':statistics.mean(float(r['output_tokens']) for r in live) if live else None,
      'live_mean_cost_eur':statistics.mean(float(r['cost_eur']) for r in live) if live else None,'all_mean_cost_eur':statistics.mean(float(r['cost_eur']) for r in results.values()),
      'actual_supported_final_review':sum(truth(results[cid]['review']) for cid,c in cases.items() if c['expected']!='out_of_scope'),
      'supported_cases':sum(c['expected']!='out_of_scope' for c in cases.values()),'routing_options':options,'threshold_sweep':sweep}
    return result,detail

def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--run',default='v2'); p.add_argument('--out',type=Path,default=ROOT/'eval'/'audit'); args=p.parse_args()
    if Path(args.run).name!=args.run or args.run in ('.','..'): p.error('Choose an existing run folder name')
    summary,detail=audit(ROOT/'eval'/'runs'/args.run); args.out.mkdir(parents=True,exist_ok=True)
    (args.out/f'{args.run}_audit.json').write_text(json.dumps(summary,indent=2,allow_nan=False)+'\n')
    with (args.out/f'{args.run}_routing_comparison.csv').open('w',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=detail[0].keys()); w.writeheader();w.writerows(detail)
    print(json.dumps(summary,indent=2,allow_nan=False))

if __name__=='__main__': main()
