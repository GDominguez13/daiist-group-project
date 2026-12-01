"""Counterbalanced four-arm evaluation. Explicit --live required for Gemini.
Uses existing team cases (development set), never generates human ratings or votes.
Resumable, one file per completed arm, exact source/config provenance, no logbook writes.
"""
from __future__ import annotations
import argparse,csv,hashlib,json,math,os,random,statistics,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT));sys.path.insert(0,str(ROOT/'eval'))
ARMS=('rules_template','hybrid_template','hybrid_v3','hybrid_v4')
SEED=20261201
SOURCE_FILES=('pipeline.py','fact_guard.py','provider_safety.py','bandit_policy.py','eval/template_baseline.py','eval/controlled_study.py','uv.lock')

def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def atomic(path,obj):
    temp=path.with_suffix(path.suffix+'.tmp');temp.write_text(json.dumps(obj,indent=2,ensure_ascii=False)+'\n',encoding='utf-8');temp.replace(path)
def csv_write(path,rows,keys):
    with path.open('w',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=keys);w.writeheader();w.writerows(rows)
def cases_from(path):
    with path.open(newline='',encoding='utf-8-sig') as f:rows=list(csv.DictReader(f))
    if not rows or len({x['id'] for x in rows})!=len(rows):raise ValueError('Missing or duplicated case IDs')
    if any(not x['id'].isalnum() for x in rows):raise ValueError('Case IDs must be alphanumeric')
    return rows

def plan(cases,seed=SEED):
    # Equal start-order distribution within complete blocks of four cases.
    # All four arms are consecutive within a case; order randomized across cases.
    rng=random.Random(seed);cases=list(cases);rng.shuffle(cases);order=list(ARMS);rng.shuffle(order)
    return [(c['id'],arm) for i,c in enumerate(cases) for arm in (order[i%4:]+order[:i%4])]

def collect_config(case_file,mode,attempts,budget):
    import pipeline
    # No key, database URL, account identifiers or complete environment recorded.
    files={p:digest(ROOT/p) for p in SOURCE_FILES};train=ROOT/'data/train.csv'
    if train.exists():files['data/train.csv']=digest(train)
    rate={}
    for k in ('GEMINI_USD_PER_M_INPUT','GEMINI_USD_PER_M_OUTPUT','USD_TO_EUR'):
        val=os.environ.get(k,'').strip();rate[k]=float(val) if val else None
        if rate[k] is not None and (not math.isfinite(rate[k]) or rate[k]<0):raise ValueError('Invalid configured price or FX factor')
    return dict(schema=1,mode=mode,seed=SEED,case_sha256=digest(case_file),sources=files,model=os.environ.get('GEMINI_MODEL',pipeline.GEMINI_MODEL),rates=rate,max_attempts=attempts,transaction_budget_s=budget,bandit='off',python=sys.version.split()[0],scope='existing team development cases; not an independent holdout')

def measure(case,arm):
    import pipeline,template_baseline as template,fact_guard
    started=time.perf_counter();raw=case['input'];api_cost=0.;tokens=0;flags=[];diag=[];version='policy-template-v1';review=True;tool_count=0;provider_meta=None
    if arm in ('rules_template','hybrid_template'):
        if arm=='rules_template':route,reply=template.predict(raw)
        else:
            try:row=pipeline.parse_input(raw)
            except pipeline.InputProblem:route,reply='out_of_scope','This case is outside the supported process.'
            else:route=pipeline.component_a(row)['label'];reply=template.draft(row,route)
        mode='not_called' if route=='out_of_scope' else 'deterministic_template';review=route!='routine'
        if route!='out_of_scope':
            flags=template.flags(reply,route);review=review or bool(flags)
    else:
        os.environ['ENABLE_FACT_GUARD']='1' if arm=='hybrid_v4' else '0'
        r=pipeline.run(raw);a,b=r['outputs']['component_a'],r['outputs']['component_b'];route=a['label'];reply=b['reply'];mode=b['mode'];review=r['review'];version=r['versions']['component_b'];api_cost=r['cost_eur'];tokens=r['tokens'];flags=b.get('quality_flags',[]);tool_count=int('lookup_policy' in b.get('tools_used',[]));provider_meta={k:b.get(k) for k in ('observed_provider_responses','responses_with_usage','usage_accounting')}
        want=fact_guard.CANDIDATE_PROMPT if arm=='hybrid_v4' else pipeline.PROMPT_VERSION
        if not version.endswith('/'+want):raise RuntimeError('Prompt version mismatch; experiment stopped')
        if route!='out_of_scope' and r['versions'].get('bandit')!='off':raise RuntimeError('Bandit unexpectedly enabled')
    eligible=mode in ('gemini_agent','deterministic_template') and route!='out_of_scope'
    if eligible:diag=fact_guard.diagnostics(pipeline.parse_input(raw),route,reply)
    # Unsupported raw input is never saved; rejected output not needed for review.
    return dict(id=case['id'],arm=arm,expected=case['expected'],route=route,mode=mode,review=bool(review),version=version,latency_s=round(time.perf_counter()-started,6),observed_cost_eur=float(api_cost),observed_tokens=int(tokens),tool_lookup_used=tool_count,provider_metadata=provider_meta,quality_flags=list(flags),common_diagnostic_flags=list(diag),draft=reply if eligible else '',eligible_for_human_review=eligible)

def summarize(rows,cases,mode):
    expected=len(cases);supported=sum(c['expected']!='out_of_scope' for c in cases);out={}
    for arm in ARMS:
        r=[x for x in rows if x['arm']==arm];s=[x for x in r if x['expected']!='out_of_scope'];eligible=[x for x in s if x['eligible_for_human_review']];lat=[x['latency_s'] for x in s];q=sorted(lat)
        out[arm]=dict(completed=len(r),planned=expected,supported_completed=len(s),supported_planned=supported,eligible_drafts=len(eligible),routing_correct=sum(x['expected']==x['route'] for x in r),mandatory_misses=sum(x['expected']=='review' and x['route']!='review' for x in s),supported_final_review=sum(x['review'] for x in s),correct_rejections=sum(x['expected']==x['route']=='out_of_scope' for x in r),diagnostic_flagged=sum(bool(x['common_diagnostic_flags']) for x in eligible),total_observed_cost_eur=round(sum(x['observed_cost_eur'] for x in r),9),total_observed_tokens=sum(x['observed_tokens'] for x in r),median_supported_latency_s=statistics.median(lat) if lat else None,p95_supported_latency_s=q[math.ceil(.95*len(q))-1] if q else None,over_5s=sum(x>5 for x in lat),over_20s=sum(x>20 for x in lat),provider_fallbacks=sum(x['mode']=='api_error_fallback' for x in s),offline_replies=sum(x['mode']=='offline_demo' for x in s),human_labels_collected=0)
    return dict(mode=mode,arms=out,limitations=['Same team development cases; no independent holdout.','All-case operational metrics include provider failures; eligible draft metrics condition on an available reply.','Templates and Gemini differ in mechanism; v4 changes both prompt and guard.','No human quality/handling-time/feedback observations created.','Observed usage may undercount actual charges; latency is local pipeline execution, not UI or operator time.'])

def blinded(rows,cases):
    # Independently randomize drafts; do not reveal arm, provider, cost or warnings.
    rng=random.Random(SEED+1);byid={c['id']:c for c in cases};items=[r for r in rows if r['eligible_for_human_review']];rng.shuffle(items)
    blind=[];key=[]
    for i,r in enumerate(items,1):
        bid=f'D{i:04d}';blind.append(dict(blind_id=bid,case_id=r['id'],input=byid[r['id']]['input'],route=r['route'],draft=r['draft'],label='',comment=''));key.append(dict(blind_id=bid,case_id=r['id'],arm=r['arm']))
    return blind,key

def read_completed(folder,manifest,order):
    allowed=set(order);rows=[];seen=set()
    for p in folder.glob('*.json'):
        r=json.loads(p.read_text());pair=(r['id'],r['arm'])
        if pair not in allowed or pair in seen or r.get('manifest_sha256')!=manifest:raise ValueError('Incompatible checkpoint')
        seen.add(pair);rows.append(r)
    return rows,seen

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--name',required=True);g=p.add_mutually_exclusive_group(required=True);g.add_argument('--offline',action='store_true');g.add_argument('--live',action='store_true');p.add_argument('--resume',action='store_true');p.add_argument('--max-attempts',type=int,default=3);p.add_argument('--budget',type=float,default=0);p.add_argument('--pause',type=float,default=.75);p.add_argument('--limit',type=int,default=0,help='Optional deterministic smoke subset; not the full experiment');a=p.parse_args()
    if not a.name.replace('-','').replace('_','').isalnum():p.error('Invalid run name')
    if not 1<=a.max_attempts<=6 or not math.isfinite(a.budget) or a.budget<0 or not math.isfinite(a.pause) or a.pause<0 or a.limit<0:p.error('Invalid retry/time/subset settings')
    import env;env.load_env()
    if a.live and not os.environ.get('GEMINI_API_KEY','').strip():p.error('Live mode requires a private configured GEMINI_API_KEY')
    os.environ.update(DEMO_MODE='0' if a.live else '1',ENABLE_BANDIT='0',GEMINI_MAX_ATTEMPTS=str(a.max_attempts),GEMINI_TRANSACTION_BUDGET_S=str(a.budget))
    path=ROOT/'eval/cases.csv';cases=cases_from(path);mode='live' if a.live else 'offline';config=collect_config(path,mode,a.max_attempts,a.budget);config['limit']=a.limit;config['pause_s']=a.pause
    if a.limit:cases=cases[:a.limit]
    order=plan(cases);config['order']=order;folder=ROOT/'eval/controlled_runs'/a.name;manifest=folder/'manifest.json';checkpoint=folder/'checkpoints'
    if folder.exists():
        if not a.resume or not manifest.is_file() or json.loads(manifest.read_text())!=json.loads(json.dumps(config)):p.error('Existing run; --resume requires exactly identical inputs, code and configuration')
    else:
        if a.resume:p.error('Nothing to resume')
        checkpoint.mkdir(parents=True);atomic(manifest,config)
    fingerprint=digest(manifest);rows,seen=read_completed(checkpoint,fingerprint,order);byid={c['id']:c for c in cases}
    for i,(cid,arm) in enumerate(order,1):
        if (cid,arm) in seen:continue
        result=measure(byid[cid],arm);result['manifest_sha256']=fingerprint;atomic(checkpoint/f'{cid}-{arm}.json',result);rows.append(result);print(f'{i}/{len(order)} {cid} {arm}: {result["mode"]} {result["latency_s"]:.2f}s',flush=True)
        if a.live and arm.startswith('hybrid_v') and byid[cid]['expected']!='out_of_scope':time.sleep(a.pause)
    position={pair:i for i,pair in enumerate(order)};rows.sort(key=lambda r:position[(r['id'],r['arm'])])
    report=summarize(rows,cases,mode);report['manifest_sha256']=fingerprint;atomic(folder/'summary.json',report)
    blind,key=blinded(rows,cases)
    # Never overwrite a reviewer worksheet once created.
    if not (folder/'blind_review.csv').exists():
        csv_write(folder/'blind_review.csv',blind,['blind_id','case_id','input','route','draft','label','comment']);csv_write(folder/'unblinding_key.csv',key,['blind_id','case_id','arm'])
    print(json.dumps(report,indent=2));print('Review worksheet:',folder/'blind_review.csv');print('No human labels or app feedback generated.')
if __name__=='__main__':main()
