"""Counterbalanced two-participant staff-work study on fictional cases only.
Record REAL time and a human-finalized draft; never manufacture observations.
Run two sessions: --participant A and --participant B. Combine with --summary.
"""
from __future__ import annotations
import argparse,csv,os,random,statistics,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import env,pipeline
from routing_guard import mandatory_reasons
OUT=ROOT/'eval'/'audit'
# Predeclared small mixed sample, selected for coverage, not prevalence.
IDS=('n01','n03','n09','n16','n21','h02','h03','h08','r02','r05')
FIELDS=('case_id','participant','workflow','elapsed_seconds','final_route','expected_route','generation_mode','final_reply')
def read(path):
    with path.open(newline='',encoding='utf-8-sig') as f:return list(csv.DictReader(f))
def write(path,rows):
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('w',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=FIELDS);w.writeheader();w.writerows(rows)
def run(participant):
    env.load_env()
    if not os.environ.get('GEMINI_API_KEY') or os.environ.get('DEMO_MODE')=='1':
        raise SystemExit('Set GEMINI_API_KEY in .env and disable DEMO_MODE for a real timing trial.')
    cases={r['id']:r for r in read(ROOT/'eval'/'cases.csv')};path=OUT/f'timing_{participant}.csv'
    existing=read(path) if path.exists() else [];done={r['case_id'] for r in existing}
    order=list(IDS);random.Random(20261130+(participant=='B')).shuffle(order)
    print('Fictional data only. Do not view eval labels or previous replies.\nBoth workflows use the same policy and team-approved routing rules. A and B must be different people.\nRead the case, choose the route, and type the final customer-facing response after verification.\nFor assisted cases the timer includes the actual Gemini call and any fallback. Ctrl+C saves completed cases only.')
    for i,cid in enumerate(order):
        if cid in done:continue
        c=cases[cid]; row=pipeline.parse_input(c['input'])
        assisted=(IDS.index(cid)%2==0)==(participant=='A');workflow='assisted' if assisted else 'manual'
        input(f'\nCase {i+1}/{len(order)} · {workflow.upper()}. Press Enter when ready to start (case facts are hidden).')
        start=time.perf_counter();print('\nCASE:',c['input']);print('\nPOLICY:',pipeline.POLICIES[row['issue']]);print('Mandatory staff review: missing parcel, 8+ days late, 3+ previous contacts, EUR 220+, or damage AND refund.')
        mode='manual'
        if assisted:
            record=pipeline.run(c['input']);a,b=record['outputs']['component_a'],record['outputs']['component_b'];mode=b['mode']
            print('\nAI route:',a['label'],'| final review gate:',record['review'],'| mode:',mode,'\nAI draft:',b['reply'])
        while True:
            route=input('Final human route (routine/review): ').strip().lower()
            if route in ('routine','review'):break
        while True:
            reply=input('Final checked customer reply (one line, no real identifiers): ').strip()
            if reply:break
        elapsed=round(time.perf_counter()-start,3)
        existing.append(dict(case_id=cid,participant=participant,workflow=workflow,elapsed_seconds=elapsed,final_route=route,expected_route=c['expected'],generation_mode=mode,final_reply=reply));write(path,existing)
        print(f'Saved actual observation ({elapsed:.1f} seconds).')
    print('Session complete:',path)
def summary():
    rows=read(OUT/'timing_A.csv')+read(OUT/'timing_B.csv'); groups={}
    for r in rows:
        pair=groups.setdefault(r['case_id'],{})
        if r['workflow'] in pair:raise ValueError('Duplicate workflow for case '+r['case_id'])
        pair[r['workflow']]=r
    complete=[(cid,p) for cid,p in groups.items() if set(p)=={'manual','assisted'}]
    if not complete:raise SystemExit('No complete pairs yet.')
    out=[]
    for cid,pair in complete:
        m,a=pair['manual'],pair['assisted'];out.append({'case_id':cid,'manual_seconds':float(m['elapsed_seconds']),'assisted_seconds':float(a['elapsed_seconds']),'assisted_mode':a['generation_mode']})
    path=OUT/'timing_paired.csv'
    with path.open('w',newline='',encoding='utf-8') as f:w=csv.DictWriter(f,fieldnames=out[0]);w.writeheader();w.writerows(out)
    differences=[r['manual_seconds']-r['assisted_seconds'] for r in out]
    print(f'Complete pairs: {len(out)}/{len(IDS)}; mean manual seconds: {statistics.mean(r["manual_seconds"] for r in out):.2f}; mean assisted seconds: {statistics.mean(r["assisted_seconds"] for r in out):.2f}; mean saved seconds: {statistics.mean(differences):.2f}')
    for mode in ('manual','assisted'):
        subset=[pair[mode] for _,pair in complete];print(f'{mode} final human routing correct: {sum(r["final_route"]==r["expected_route"] for r in subset)}/{len(subset)}')
    print('Live Gemini assisted cases:',sum(r['assisted_mode']=='gemini_agent' for r in out),'/',len(out));print('Small mixed sample, two people, no independent reply-quality ratings yet. Report these limitations. Timing includes elapsed waiting; not a direct measure of all active labor.')
    # Blind final drafts for a third reviewer; source key remains separate.
    blind=OUT/'timing_blind_review.csv'
    if blind.exists() and any(r.get('label','').strip() for r in read(blind)):
        print('Existing human review labels preserved. No new blind file generated.');return
    shuffled=[r for _,pair in complete for r in pair.values()];random.Random(20261130).shuffle(shuffled)
    with (OUT/'timing_blind_review.csv').open('w',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=['review_id','case_id','final_route','final_reply','label','comment']);w.writeheader();w.writerows(dict(review_id=f't{i:02}',case_id=r['case_id'],final_route=r['final_route'],final_reply=r['final_reply'],label='',comment='') for i,r in enumerate(shuffled,1))
    with (OUT/'timing_review_key.csv').open('w',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=['review_id','workflow']);w.writeheader();w.writerows(dict(review_id=f't{i:02}',workflow=r['workflow']) for i,r in enumerate(shuffled,1))
    print('Third reviewer: use timing_blind_review.csv without opening timing_review_key.csv. Do not rerun summary after labels are entered (would reset blind-review file).')
def quality_summary():
    ratings=read(OUT/'timing_blind_review.csv');key={r['review_id']:r['workflow'] for r in read(OUT/'timing_review_key.csv')}
    if len(key)!=len(ratings) or {r['review_id'] for r in ratings}!=set(key):raise ValueError('Blind-review IDs do not match key')
    for workflow in ('manual','assisted'):
        all_rows=[r for r in ratings if key[r['review_id']]==workflow];labels=[r['label'].strip().upper() for r in all_rows]
        if any(v not in ('','PASS','FAIL') for v in labels):raise ValueError('Labels must be PASS, FAIL, or blank')
        n=labels.count('PASS')+labels.count('FAIL');print(f'{workflow}: {labels.count("PASS")} PASS / {n} rated, {len(labels)-n} unrated (of {len(labels)}); rate {labels.count("PASS")/n:.1%}' if n else f'{workflow}: no ratings yet')
def main():
    p=argparse.ArgumentParser(description=__doc__);g=p.add_mutually_exclusive_group(required=True);g.add_argument('--participant',choices=('A','B'));g.add_argument('--summary',action='store_true');g.add_argument('--quality',action='store_true');args=p.parse_args()
    if args.summary:summary()
    elif args.quality:quality_summary()
    else:run(args.participant)
if __name__=='__main__':main()
