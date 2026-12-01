"""Validate the completed four-arm run and summarize separately disclosed AI review.
No API requests, no app feedback, no changes to the human worksheet or checkpoints.
Run from repo root: uv run python eval/analyze_live_evidence.py
"""
from pathlib import Path
import argparse, csv, hashlib, json, collections
ROOT=Path(__file__).resolve().parents[1]
ARMS=('rules_template','hybrid_template','hybrid_v3','hybrid_v4')
EXPECTED_MANIFEST='95f36eda9e90ad9e749ddc821a60de91e9adf8e0ed07fd1c29c3fdf9a2b284c2'
def read_csv(p):
    with p.open(encoding='utf-8',newline='') as f:return list(csv.DictReader(f))
def sha(s):return hashlib.sha256(s).hexdigest()
def load_run(folder):
    manifest_bytes=(folder/'manifest.json').read_bytes(); digest=sha(manifest_bytes)
    if digest!=EXPECTED_MANIFEST:raise ValueError('This AI review belongs to the exact original live-four-arm manifest')
    manifest=json.loads(manifest_bytes); order=[tuple(x) for x in manifest['order']]
    if manifest['mode']!='live' or len(order)!=184 or len(set(order))!=184:raise ValueError('Unexpected plan')
    rows={}
    for p in (folder/'checkpoints').glob('*.json'):
        x=json.loads(p.read_bytes());k=(x['id'],x['arm'])
        if k in rows or x['manifest_sha256']!=digest:raise ValueError('Duplicate or mismatched checkpoint')
        rows[k]=x
    if set(rows)!=set(order):raise ValueError('Run incomplete')
    blind=read_csv(folder/'blind_review.csv');key=read_csv(folder/'unblinding_key.csv')
    lookup={x['blind_id']:(x['case_id'],x['arm']) for x in key}
    if len(lookup)!=len(key) or len({x['blind_id'] for x in blind})!=len(blind):raise ValueError('Duplicate blind ID')
    by_id={x['blind_id']:x for x in blind}
    if set(by_id)!=set(lookup) or set(lookup.values())!={k for k,x in rows.items() if x['eligible_for_human_review']}:raise ValueError('Review coverage differs')
    for bid,k in lookup.items():
        x=by_id[bid];r=rows[k]
        if x['case_id']!=r['id'] or x['route']!=r['route'] or x['draft']!=r['draft']:raise ValueError('Review draft changed')
    return manifest,rows,by_id,lookup

def analyze(folder,ratings_path):
    manifest,rows,blind,lookup=load_run(folder)
    ratings=read_csv(ratings_path);rate={x['blind_id']:x for x in ratings}
    if len(rate)!=len(ratings) or set(rate)!=set(blind):raise ValueError('AI review coverage differs')
    for bid,x in rate.items():
        if (x['case_id'],x['arm'])!=lookup[bid] or x['assessor']!='ChatGPT_AI_not_human' or x['ai_label'] not in ('PASS','FAIL') or x['draft_sha256']!=sha(blind[bid]['draft'].encode()) or x['input_sha256']!=sha(blind[bid]['input'].encode()) or x['route']!=blind[bid]['route']:raise ValueError('Rating provenance or content mismatch')
    labels={lookup[bid]:x['ai_label'] for bid,x in rate.items()}
    out={'manifest_sha256':EXPECTED_MANIFEST,'assessment':'ChatGPT qualitative review, not human or calibrated judge; evaluator knew arms and prior failures.','complete_checkpoints':len(rows),'reviewable_drafts':len(rate),'nonempty_human_label_cells':sum(bool(x['label'].strip()) for x in blind.values()),'arms':{},'paired_live':{},'fallback_replay':{},'limitations':['Same curated development cases, no independent holdout.','AI labels are not human labels and do not validate the LLM judge.','Provider metadata records observed responses, not root cause or billed usage.','Contingency substitutes already generated template text; not a new live run, and all existing staff review decisions remain unchanged.','Scenario costs assume 6000 supported cases/month, 18 EUR/h, 30 s routine approval, 4 min review. No human timing measured.']}
    ids=sorted({i for (i,a),x in rows.items() if x['expected']!='out_of_scope'})
    for a in ARMS:
        allr=[x for (i,arm),x in rows.items() if arm==a]; s=[rows[i,a] for i in ids]; available=[x for x in s if x['eligible_for_human_review']];fail=[x for x in s if x['mode']=='api_error_fallback'];passes=[x for x in available if labels[x['id'],a]=='PASS'];reviews=sum(x['review'] for x in s);cost=sum(x['observed_cost_eur'] for x in s)
        out['arms'][a]={'supported':len(s),'available':len(available),'ai_pass':len(passes),'ai_fail_ids':sorted(x['id'] for x in available if labels[x['id'],a]=='FAIL'),'ai_joint_correct_including_refusals':sum(x['route']==x['expected'] for x in passes)+sum(x['route']==x['expected']=='out_of_scope' for x in allr),'supported_review':reviews,'fallbacks':len(fail),'fallbacks_by_observed_response_count':dict(collections.Counter(str(x['provider_metadata']['observed_provider_responses']) for x in fail)),'fallback_observed_tokens':sum(x['observed_tokens'] for x in fail),'fallback_observed_eur':round(sum(x['observed_cost_eur'] for x in fail),9),'observed_cost_eur':round(cost,9),'observed_tokens':sum(x['observed_tokens'] for x in s),'diagnostic_flag_ids':sorted(x['id'] for x in available if x['common_diagnostic_flags']),'ai_fail_flagged':sum(bool(x['common_diagnostic_flags']) for x in available if labels[x['id'],a]=='FAIL'),'monthly_scenario_eur':round(6000*((len(s)-reviews)*.5+reviews*4)/len(s)/60*18+6000*cost/len(s),2),'projected_reviews_per_300_supported':round(300*reviews/len(s),2)}
    for i in ids:
        a,b=rows[i,'hybrid_v3'],rows[i,'hybrid_v4'];key=('live' if a['eligible_for_human_review'] else 'failed')+'_'+('live' if b['eligible_for_human_review'] else 'failed');out['paired_live'][key]=out['paired_live'].get(key,0)+1
    paired=[i for i in ids if (i,'hybrid_v3') in labels and (i,'hybrid_v4') in labels]
    out['paired_ai_ratings']={'n':len(paired),'counts':dict(collections.Counter(labels[i,'hybrid_v3']+'_'+labels[i,'hybrid_v4'] for i in paired))}
    out['identical_template_pairs']=sum(rows[i,'rules_template']['draft']==rows[i,'hybrid_template']['draft'] for i in ids)
    replay=[]
    for a in ('hybrid_v3','hybrid_v4'):
        for i in ids:
            x=rows[i,a];replace=x['mode']=='api_error_fallback';y=rows[i,'hybrid_template'] if replace else x
            if replace and (not x['review'] or x['route']!=y['route'] or not y['eligible_for_human_review']):raise ValueError('Unsafe substitution')
            replay.append({'arm':a,'id':i,'original_mode':x['mode'],'source':'existing_hybrid_template' if replace else 'original_live_reply','review_preserved':x['review'],'ai_label':labels[i,y['arm']],'route':x['route'],'expected':x['expected'],'draft_sha256':sha(y['draft'].encode())})
        r=[x for x in replay if x['arm']==a];out['fallback_replay'][a]={'available':len(r),'substitutions':sum(x['source']=='existing_hybrid_template' for x in r),'ai_pass':sum(x['ai_label']=='PASS' for x in r),'review_unchanged':sum(x['review_preserved'] for x in r),'ai_joint_correct_including_refusals':sum(x['ai_label']=='PASS' and x['route']==x['expected'] for x in r)+7,'no_new_provider_calls':True}
    return out,replay

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--run-dir',type=Path,default=ROOT/'eval/controlled_runs/live-four-arm');p.add_argument('--out',type=Path,default=ROOT/'eval/audit/live_four_arm');a=p.parse_args();out,replay=analyze(a.run_dir,a.out/'ai_review.csv');a.out.mkdir(parents=True,exist_ok=True);(a.out/'analysis.json').write_text(json.dumps(out,indent=2)+'\n');
    with (a.out/'contingency_replay.csv').open('w',newline='',encoding='utf-8') as f:w=csv.DictWriter(f,fieldnames=list(replay[0]));w.writeheader();w.writerows(replay)
    print(json.dumps(out,indent=2))
if __name__=='__main__':main()
