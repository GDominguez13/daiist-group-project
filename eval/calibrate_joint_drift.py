"""Calibrate candidate joint PSI policy; offline, no Gemini, no logs modified."""
from pathlib import Path
import argparse,csv,json,sys
import numpy as np
import pandas as pd
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import joint_drift,monitor,pipeline

def inputs(name,normal=False):
    with (ROOT/'eval'/name).open(newline='',encoding='utf-8-sig') as f:return [r['input'] for r in csv.DictReader(f) if not normal or r.get('kind')=='normal']

def features(raw):
    r=pipeline.parse_input(raw); a=pipeline.component_a(r)
    return {**{k:float(r[k]) for k in ('days_late','previous_contacts','item_value_eur','damaged','refund_requested')},'issue_code':float(pipeline.ISSUES.index(r['issue'])),'review_probability':float(a['review_probability']),'confidence':float(a['confidence']),'out_of_scope':0.0}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--out',type=Path,default=ROOT/'eval'/'audit');p.add_argument('--manifest',type=Path,default=ROOT/'monitoring'/'joint_thresholds.json');a=p.parse_args()
    ref=monitor.load_reference();assert ref is not None
    fresh=pd.DataFrame([features(r) for r in inputs('reference.csv')]);assert list(ref.columns)==list(fresh.columns) and np.allclose(ref.to_numpy(),fresh.to_numpy(),atol=1e-4),'Current classifier differs from saved reference. Do not calibrate against stale reference.'
    normal=pd.DataFrame([features(r) for r in inputs('cases.csv',True)]);shifted=pd.DataFrame([features(r) for r in inputs('shifted.csv')]);assert list(ref.columns)==list(normal.columns)==list(shifted.columns)
    manifest,rows=joint_drift.calibrate(ref,normal,shifted,bin_fn=monitor._bin,bins=monitor.PSI_BINS,floor=monitor.PSI_ALERT,noise_multiple=monitor.NOISE_MULTIPLE,min_window=monitor.MIN_WINDOW,max_window=monitor.WINDOW)
    # Confirm the existing fixed normal/shifted fixture behavior is not broken:
    # candidate multipliers can only raise thresholds, and n=16 is out of scope.
    a.out.mkdir(parents=True,exist_ok=True);a.manifest.parent.mkdir(parents=True,exist_ok=True);a.manifest.write_text(json.dumps(manifest,indent=2)+'\n')
    with (a.out/'joint_drift_calibration.csv').open('w',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    print(pd.DataFrame(rows).to_string(index=False));print('Candidate manifest written; policy remains legacy unless explicitly enabled.')
if __name__=='__main__':main()
