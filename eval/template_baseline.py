"""Deterministic policy/template benchmark, not human timing or human labels.
Run from repo root: uv run python eval/template_baseline.py
No external requests, no changes to the production pipeline, no raw input export.
"""
from __future__ import annotations
import argparse
import csv
import json
import re
import statistics
from pathlib import Path
from time import perf_counter_ns

ROOT = Path(__file__).resolve().parents[1]
FIELDS = {'issue','days_late','previous_contacts','item_value_eur','damaged','refund_requested'}
ISSUES = {'late_delivery','damaged_item','missing_parcel','refund_request'}
LIMITS = {'days_late':60,'previous_contacts':10,'item_value_eur':2000,'damaged':1,'refund_requested':1}
BASELINE_VERSION = 'policy-template-v1-ai-assisted-development'


def parse(raw):
    """Independent implementation of the six-field public input contract."""
    if not isinstance(raw,str) or not raw.strip() or len(raw)>500:
        raise ValueError('unsupported input')
    values={}
    for piece in raw.split(';'):
        if not piece.strip(): continue
        if '=' not in piece: raise ValueError('unsupported input')
        key,value=(p.strip().lower() for p in piece.split('=',1))
        if key not in FIELDS or key in values or not re.fullmatch(r'[a-z_]+|[0-9]+(?:\.[0-9]{1,2})?',value,re.ASCII):
            raise ValueError('unsupported input')
        values[key]=value
    if set(values)!=FIELDS or values['issue'] not in ISSUES: raise ValueError('unsupported input')
    row={'issue':values['issue']}
    for key,high in LIMITS.items():
        n=float(values[key])
        if not 0<=n<=high or (key!='item_value_eur' and not n.is_integer()): raise ValueError('unsupported input')
        row[key]=n if key=='item_value_eur' else int(n)
    return row


def route(row):
    return 'review' if (row['issue']=='missing_parcel' or row['days_late']>=8 or row['previous_contacts']>=3 or row['item_value_eur']>=220 or (row['damaged'] and row['refund_requested'])) else 'routine'


def draft(row,label):
    issue=row['issue']; days=row['days_late']; contacts=row['previous_contacts']; value=row['item_value_eur']
    if issue=='late_delivery':
        first=f'We are sorry about the {days}-day delay to your parcel.' if days else 'Your parcel is still within its expected delivery window.'
    elif issue=='damaged_item':
        first='We are sorry your item arrived damaged.' if row['damaged'] else 'We are sorry about the reported delivery issue.'
    elif issue=='missing_parcel': first='We are sorry you have not received your parcel.'
    else: first=f'We understand you would like a refund for your €{value:.2f} item.'
    if contacts: first+=f' Thank you for getting in touch again; we understand you have already contacted us {contacts} time'+('s.' if contacts!=1 else '.')
    if row['refund_requested'] and issue!='refund_request': first+=' We understand you have requested a refund.'
    if label=='review':
        step={
            'late_delivery':'You can continue to follow the tracking link in your shipping confirmation email; there is no need to contact us again about this case.',
            'missing_parcel':'While you wait, you can check with neighbours or building reception and follow the tracking link; there is no need to contact us again about this case.',
            'damaged_item':'Please keep the item and packaging and do not send anything back yet.',
            'refund_request':'Please do not start a return or send anything back yet.',
        }[issue]
        return first+' A member of our support team will look at your case. '+step
    if issue=='late_delivery':
        step='You can follow the tracking link in your shipping confirmation email and reply to this message if the parcel has not arrived within three working days.'
    elif issue=='damaged_item':
        step='Please keep the item and its packaging; you can request a replacement or return through the order page in your account.'
    elif issue=='refund_request':
        step=('If you have received the item, you can start a return from your order page; the refund decision follows the return policy after receipt and inspection. If it has not arrived, please check the tracking link before starting a return.' if days else 'You can start a return from your order page; the refund decision follows the return policy after receipt and inspection.')
    else: raise ValueError('missing parcel must be reviewed')
    return first+' '+step


def predict(raw):
    try: row=parse(raw)
    except ValueError: return 'out_of_scope','This case is outside the supported process. Please use the approved support channel.'
    label=route(row)
    return label,draft(row,label)


def flags(reply,label):
    """Same four narrow structural warnings as v3; NOT a human quality rating."""
    if label=='out_of_scope': return []
    f=[]
    if re.search(r'classif|routine|triage|probabilit|drafting assistant|\bml\b|model|identifier|system review|tool',reply,re.I): f.append('internal_jargon')
    if label=='routine' and re.search(r'(staff|colleague|team|agent|specialist|someone)\b.{0,40}\b(review|check|look|investigat|contact)',reply,re.I): f.append('staff_promise_in_routine')
    if label=='review' and not re.search(r'colleague|team|staff|specialist',reply,re.I): f.append('missing_handoff')
    if re.search(r'\bthe customer\b',reply,re.I): f.append('third_person')
    return f


def read(path):
    with path.open(newline='',encoding='utf-8-sig') as f: return list(csv.DictReader(f))


def write(path,rows):
    with path.open('w',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)


def scenario_rows():
    # Assumptions only; API waiting and correction effort belong in check/review minutes.
    rows=[]; n=6000; wage=18; api_per=.0151144/39
    for manual in (2,4,6):
        for routine in (.5,1,2,3):
            for review_share in (13/39,.5,.75):
                review_minutes=manual
                cost=n*((1-review_share)*routine+review_share*review_minutes)/60*wage+n*api_per
                base=n*manual/60*wage
                rows.append(dict(manual_minutes_assumed=manual,routine_minutes_assumed=routine,review_minutes_assumed=review_minutes,review_share_assumed=review_share,monthly_requests=n,hourly_wage_eur_assumed=wage,manual_monthly_eur=round(base,2),assisted_monthly_eur=round(cost,2),difference_eur=round(base-cost,2),routine_break_even_minutes=round(manual-api_per*60/(wage*(1-review_share)),4)))
    return rows


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--cases',type=Path,default=ROOT/'eval/runs/v3/cases.csv');p.add_argument('--out',type=Path,default=ROOT/'eval/audit');args=p.parse_args()
    cases=read(args.cases)
    if len({c['id'] for c in cases})!=len(cases) or not cases: raise ValueError('duplicate or empty cases')
    # Warm-up then benchmark only local parsing, routing and template composition.
    for c in cases: predict(c['input'])
    timings=[]
    for _ in range(100):
        for c in cases:
            start=perf_counter_ns();predict(c['input']);timings.append(perf_counter_ns()-start)
    rows=[]
    for c in cases:
        label,reply=predict(c['input']);f=flags(reply,label)
        rows.append(dict(id=c['id'],kind=c['kind'],expected=c['expected'],template_route=label,route_correct=label==c['expected'],template_reply=reply,structural_warnings=';'.join(f),human_label='NOT_COLLECTED' if label!='out_of_scope' else 'NOT_APPLICABLE'))
    supported=[r for r in rows if r['expected']!='out_of_scope'];live=[r for r in supported if r['template_route']!='out_of_scope'];required=[r for r in supported if r['expected']=='review'];correct=sum(r['route_correct'] for r in rows)
    ordered=sorted(timings);p95=ordered[int(.95*(len(ordered)-1))]/1000
    summary=dict(baseline_version=BASELINE_VERSION,cases=len(rows),routing_correct=correct,routing_accuracy=correct/len(rows),supported=len(supported),required_reviews=len(required),required_reviews_detected=sum(r['template_route']=='review' for r in required),supported_reviews=sum(r['template_route']=='review' for r in supported),correct_rejections=sum(r['expected']==r['template_route']=='out_of_scope' for r in rows),supported_structural_warnings=sum(bool(r['structural_warnings']) for r in live),supported_human_ratings=0,external_api_calls=0,external_tokens=0,external_api_cost_eur=0,local_compute_only=dict(repetitions=len(timings),median_microseconds=statistics.median(timings)/1000,p95_microseconds=p95),limitations=['Post-hoc templates written with knowledge of failure modes; same development cases, not a held-out test.','No human quality or human timing measurements for this comparator. Structural warnings are not quality labels.','Local compute excludes UI, logging, approval and operator work; not comparable to total human handling time.','External API cost zero does not mean total cost zero.','Manual workflow financial projections are assumed, not observed.'])
    args.out.mkdir(parents=True,exist_ok=True);write(args.out/'template_baseline_results.csv',rows);write(args.out/'business_sensitivity.csv',scenario_rows());(args.out/'template_baseline_summary.json').write_text(json.dumps(summary,indent=2)+'\n');print(json.dumps(summary,indent=2))

if __name__=='__main__':main()
