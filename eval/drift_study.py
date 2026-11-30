"""Offline reproducible alert stress test. Does not call Gemini or alter logs.
Uses the existing frozen monitor implementation and the existing team datasets.
Bootstrap windows are illustrative resamples, NOT independent live traffic.
"""
from __future__ import annotations
import argparse,csv,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]; sys.path.insert(0,str(ROOT))
import numpy as np
import pandas as pd
import pipeline,monitor

def inputs(name,normal=False):
    with (ROOT/'eval'/name).open(newline='',encoding='utf-8-sig') as f:
        return [r['input'] for r in csv.DictReader(f) if not normal or r['kind']=='normal']

def features(raw):
    row=pipeline.parse_input(raw); a=pipeline.component_a(row)
    return {**{k:float(row[k]) for k in ('days_late','previous_contacts','item_value_eur','damaged','refund_requested')},
            'issue_code':float(pipeline.ISSUES.index(row['issue'])),'review_probability':float(a['review_probability']),
            'confidence':float(a['confidence']),'out_of_scope':0.0}

def compare(ref,current):
    return monitor.drift(ref,current)

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--repetitions',type=int,default=200);p.add_argument('--seed',type=int,default=20261130);args=p.parse_args()
    if not 1<=args.repetitions<=5000:p.error('repetitions must be 1..5000')
    ref=monitor.load_reference(); assert ref is not None,'Missing committed reference features'
    normal_raw=inputs('cases.csv',True); shifted_raw=inputs('shifted.csv'); ref_raw=inputs('reference.csv')
    normal=pd.DataFrame([features(r) for r in normal_raw]);shifted=pd.DataFrame([features(r) for r in shifted_raw]);fresh_ref=pd.DataFrame([features(r) for r in ref_raw])
    if list(ref.columns)!=list(fresh_ref.columns) or len(ref)!=len(fresh_ref) or not np.allclose(ref.to_numpy(),fresh_ref.to_numpy(),atol=1e-4):
        raise SystemExit('Reference does not match the current classifier. Investigate/rebuild reference before interpreting drift.')
    rng=np.random.default_rng(args.seed);rows=[];feature_rows=[];candidate_rows=[]
    candidates=[('current',monitor.NOISE_MULTIPLE,monitor.PSI_ALERT),('noise_x3',3,.25),('noise_x4',4,.25),('noise_x4_floor_0.5',4,.5),('noise_x5_floor_0.75',5,.75)]
    # Use the distinct normal cases, not the reference itself, for null resampling.
    for size in (20,50,100):
        for fraction in (0,.25,.5,.75,1):
            n_shift=round(size*fraction); detected=0; counts={k:0 for k in ref.columns}; alternative={name:0 for name,_,_ in candidates}
            for _ in range(args.repetitions):
                current=pd.concat([normal.iloc[rng.integers(len(normal),size=size-n_shift)],shifted.iloc[rng.integers(len(shifted),size=n_shift)]],ignore_index=True)
                result=compare(ref,current); detected+=bool(result['alert'].any())
                for feature in result.loc[result['alert'],'feature']:counts[feature]+=1
                raw=[(monitor.psi(ref[k],current[k]),monitor.psi_noise(int(ref[k].notna().sum()),int(current[k].notna().sum()))) for k in ref.columns]
                for name,multiple,floor in candidates:
                    alternative[name]+=any(np.isfinite(v) and v>max(floor,multiple*noise) for v,noise in raw)
            rows.append({'window':size,'shift_fraction':fraction,'repetitions':args.repetitions,'alerts':detected,'alert_rate':detected/args.repetitions})
            candidate_rows.extend({'window':size,'shift_fraction':fraction,'candidate':name,'noise_multiple':multiple,'psi_floor':floor,'alert_rate':alternative[name]/args.repetitions} for name,multiple,floor in candidates)
            feature_rows.extend({'window':size,'shift_fraction':fraction,'feature':k,'alert_rate':v/args.repetitions} for k,v in counts.items())
    out=ROOT/'eval'/'audit';out.mkdir(parents=True,exist_ok=True)
    pd.DataFrame(rows).to_csv(out/'drift_stress.csv',index=False);pd.DataFrame(feature_rows).to_csv(out/'drift_features.csv',index=False);pd.DataFrame(candidate_rows).to_csv(out/'drift_candidates.csv',index=False)
    fixed={name:compare(ref,df).to_dict(orient='records') for name,df in [('normal',normal),('shifted',shifted)]}
    data={'seed':args.seed,'repetitions':args.repetitions,'reference_count':len(ref),'normal_count':len(normal),'shifted_count':len(shifted),'raw_reference_overlap':len(set(ref_raw)&set(normal_raw)),'monitor_policy':{'psi_alert':monitor.PSI_ALERT,'noise_multiple':monitor.NOISE_MULTIPLE,'min_window':monitor.MIN_WINDOW,'window':monitor.WINDOW},'fixed_examples':fixed,'windows':rows,'candidate_thresholds':candidate_rows,'limitations':'Resamples from small team-designed pools; correlated cases; not a measured live false-alarm rate. No thresholds selected or modified.'}
    (out/'drift_study.json').write_text(json.dumps(data,indent=2)+'\n');print(pd.DataFrame(rows).to_string(index=False));print('Saved fixed and bootstrap results under eval/audit/.')
if __name__=='__main__':main()
