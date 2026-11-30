"""Exhaustive synthetic boundary checks of the routing safety floor; not human evaluation.
No LLM calls. Does not alter the team-authored 46 cases or historical scores.
"""
import argparse,itertools,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import pipeline

def required(r):
    return r['issue']=='missing_parcel' or r['days_late']>=8 or r['previous_contacts']>=3 or r['item_value_eur']>=220 or bool(r['damaged'] and r['refund_requested'])
def audit():
    axes={'issue':('late_delivery','damaged_item','missing_parcel','refund_request'),'days_late':(0,1,7,8,9,60),'previous_contacts':(0,1,2,3,10),'item_value_eur':(0,1,219.99,220,220.01,2000),'damaged':(0,1),'refund_requested':(0,1)}
    counts={'grid_cases':0,'mandatory_cases':0,'mandatory_missed':0,'optional_cases':0,'optional_ml_escalations':0,'label_consistency_violations':0,'invalid_accepted':0,'invalid_tested':0};failures=[]; scores={}
    for vals in itertools.product(*axes.values()):
        r=dict(zip(axes,vals));raw='; '.join(f'{k}={v}' for k,v in r.items());a=pipeline.component_a(pipeline.parse_input(raw));must=required(r);counts['grid_cases']+=1;counts['mandatory_cases' if must else 'optional_cases']+=1
        if must and a['label']!='review':counts['mandatory_missed']+=1;failures.append({'case':r,'failure':'mandatory review missed'})
        if not must and a['label']=='review':counts['optional_ml_escalations']+=1
        expected='review' if must or a['ml_label']=='review' else 'routine'
        if a['label']!=expected:counts['label_consistency_violations']+=1
        scores[vals]=a['review_probability']
    base='issue=late_delivery; days_late=0; previous_contacts=0; item_value_eur=20; damaged=0; refund_requested=0'
    invalid=['', 'unsupported free text',base+'; damaged=1',base.replace('days_late=0','days_late=61'),base.replace('previous_contacts=0','previous_contacts=11'),base.replace('item_value_eur=20','item_value_eur=2000.01'),base.replace('damaged=0','damaged=2'),base.replace('refund_requested=0','refund_requested=0.5'),base.replace('late_delivery','unknown'),base.replace('days_late=0','days_late=-1'),base.replace('item_value_eur=20','item_value_eur=NaN'),base.replace('damaged=0; ',''),base+'; extra=1']
    for raw in invalid:
        counts['invalid_tested']+=1
        try:pipeline.parse_input(raw)
        except pipeline.InputProblem:continue
        counts['invalid_accepted']+=1
    monotonic={}
    for j,key in enumerate(axes):
        if key=='issue':continue
        vals=axes[key];checked=bad=0
        for k,score in scores.items():
            i=vals.index(k[j]);
            if i==len(vals)-1:continue
            nxt=k[:j]+(vals[i+1],)+k[j+1:];checked+=1;bad+=int(scores[nxt]+1e-8<score)
        monotonic[key]={'adjacent_pairs':checked,'score_decreases':bad}
    return {**counts,'score_monotonicity_diagnostic':monotonic,'failures':failures,'configuration':pipeline.bandit_scope() if hasattr(pipeline,'bandit_scope') else pipeline.VERSIONS,'limitations':'AI-designed exhaustive synthetic policy grid. No independent human labels, no Gemini replies, no production generalization claim. Optional reviews are not automatically errors.'}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--out',type=Path,default=ROOT/'eval'/'audit'/'routing_invariants.json');a=p.parse_args();r=audit();a.out.parent.mkdir(parents=True,exist_ok=True);a.out.write_text(json.dumps(r,indent=2)+'\n');print(json.dumps(r,indent=2));return int(any(r[k] for k in ('mandatory_missed','label_consistency_violations','invalid_accepted')))
if __name__=='__main__':raise SystemExit(main())
