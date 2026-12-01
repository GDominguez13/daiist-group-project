"""Replay narrow factual checks on exact saved v2/v3 Gemini replies.

No new calls or labels; development-set analysis after seeing historical errors.
A warning is not a verdict, and catching a review case is not repairing it.
"""
from pathlib import Path
import argparse,csv,json,sys
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import fact_guard

def read(path):
    with path.open(newline='',encoding='utf-8-sig') as f:return list(csv.DictReader(f))

def unique(rows):
    out={r['id']:r for r in rows}
    if len(out)!=len(rows):raise ValueError('Duplicate case IDs')
    return out

def fields(raw):
    row=dict(part.strip().split('=',1) for part in raw.split(';') if part.strip())
    for key in ('days_late','previous_contacts','damaged','refund_requested'):row[key]=int(row[key])
    row['item_value_eur']=float(row['item_value_eur']);return row

def audit(folder):
    cases=unique(read(folder/'cases.csv')); labels=unique(read(folder/'human_labels.csv'));results=unique(read(folder/'results.csv'))
    if set(cases)!=set(results):raise ValueError('Case/result IDs do not match')
    rows=[]
    for cid,r in results.items():
        if r['component_b_mode']!='gemini_agent':continue
        b=json.loads(r['outputs'])['component_b']; row=fields(cases[cid]['input']); route=r['predicted']; human=labels.get(cid,{}).get('label','UNRATED')
        flags=fact_guard.diagnostics(row,route,b['reply']);old=b.get('quality_flags') or []
        rows.append(dict(run=folder.name,id=cid,route=route,human_label=human,old_flags=';'.join(old),candidate_flags=';'.join(flags),additional_routine_review=bool(flags and not old and r['review']=='False')))
    def count(label,field):return sum(r['human_label']==label and bool(r[field]) for r in rows)
    fails=sum(r['human_label']=='FAIL' for r in rows);passes=sum(r['human_label']=='PASS' for r in rows)
    return rows,dict(run=folder.name,live=len(rows),human_fail=fails,human_pass=passes,unrated=len(rows)-fails-passes,old_flagged_fail=count('FAIL','old_flags'),old_flagged_pass=count('PASS','old_flags'),candidate_flagged_fail=count('FAIL','candidate_flags'),candidate_flagged_pass=count('PASS','candidate_flags'),additional_routine_reviews=sum(r['additional_routine_review'] for r in rows),flagged_ids=[r['id'] for r in rows if r['candidate_flags']])

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--out',type=Path,default=ROOT/'eval'/'audit');a=p.parse_args();a.out.mkdir(parents=True,exist_ok=True)
    results=[];summary=[]
    for run in ('v2','v3'):
        rows,s=audit(ROOT/'eval'/'runs'/run);results+=rows;summary.append(s)
    report={'version':fact_guard.VERSION,'runs':summary,'limitations':['Checks designed after seeing the v2/v3 failures; retrospective development data only.','An ambiguity warning does not prove that a reply is false.','Routing to staff does not fix a draft, and flagging a case already in review adds no new review.','No independent human labels, new Gemini responses or validated v4 performance.']}
    with (a.out/'fact_guard_replay.csv').open('w',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=list(results[0]));w.writeheader();w.writerows(results)
    (a.out/'fact_guard_replay.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
if __name__=='__main__':main()
