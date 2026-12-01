"""Empirical joint-window PSI calibration (candidate, off by default).

Calibration uses the max normalized PSI over correlated features, rather than
interpreting nine individual comparisons as a window-wide 5% error guarantee.
Reference signature and exact window size must match, or revert to legacy PSI.
"""
from __future__ import annotations
import hashlib,json,os
from pathlib import Path
import numpy as np

VERSION='joint-psi-bootstrap-v1'
MANIFEST=Path(__file__).resolve().parent/'monitoring'/'joint_thresholds.json'

def signature(frame):
    arr=np.asarray(frame,dtype='<f8');return hashlib.sha256(json.dumps(list(frame.columns),separators=(',',':')).encode()+arr.tobytes(order='C')).hexdigest()

def lookup_multiplier(reference,current,*,floor,noise_multiple,bins,manifest=None):
    """Return threshold multiplier and human-readable policy name.

    Never silently extrapolate to uncalibrated windows or incomplete features.
    Rejected inputs have missing/structural features: use legacy fallback,
    rather than misrepresenting the calibration's false-alarm rate.
    """
    if os.environ.get('DRIFT_POLICY','legacy')!=VERSION:return 1.0,'legacy'
    try:
        data=json.loads((manifest or MANIFEST).read_text())
        if data['version']!=VERSION or data['reference_signature']!=signature(reference):raise ValueError('reference mismatch')
        if (data['floor'],data['noise_multiple'],data['bins'])!=(floor,noise_multiple,bins):raise ValueError('legacy settings changed')
        if len(reference.columns)!=len(current.columns) or set(reference.columns)!=set(current.columns):raise ValueError('feature mismatch')
        if not np.isfinite(np.asarray(current,dtype=float)).all():raise ValueError('incomplete features')
        if 'out_of_scope' in current and (current['out_of_scope']!=0).any():raise ValueError('unsupported cases are outside calibration population')
        multiplier=float(data['multipliers'][str(len(current))])
        if not np.isfinite(multiplier) or multiplier<1:raise ValueError('invalid multiplier')
        return multiplier,VERSION
    except (OSError,ValueError,TypeError,KeyError,AttributeError):return 1.0,'legacy (uncalibrated window/reference)'

def max_ratios(reference,normal,shifted,counts,*,bins,bin_fn,floor,noise_multiple):
    """Exact vectorized PSI for bootstrap windows, with row-level multinomial draws.

    Counts shape: number of windows by (normal + shifted pool size). The same
    row counts are used for every feature, retaining within-case dependence.
    """
    ref=np.asarray(reference,dtype=float);pool=np.concatenate([np.asarray(normal,dtype=float),np.asarray(shifted,dtype=float)],axis=0)
    if not np.isfinite(ref).all() or not np.isfinite(pool).all():raise ValueError('Calibration requires complete numeric feature rows')
    counts=np.asarray(counts,dtype=np.int64); sizes=counts.sum(axis=1)
    if np.any(sizes<=0) or not np.all(sizes==sizes[0]):raise ValueError('Expected equal positive window sizes')
    n=int(sizes[0]);threshold=max(floor,noise_multiple*(bins-1)*(1/len(ref)+1/n)); ratios=[]
    for i in range(ref.shape[1]):
        a=bin_fn(ref[:,i],ref[:,i],bins);p=bin_fn(pool[:,i],ref[:,i],bins)
        nbin=max(a.max(),p.max())+1
        pa=np.clip(np.bincount(a,minlength=nbin)/len(ref),1e-4,None)
        onehot=np.eye(nbin,dtype=np.int64)[p]
        pb=np.clip(counts@onehot/n,1e-4,None)
        ratios.append(((pb-pa)*np.log(pb/pa)).sum(axis=1)/threshold)
    return np.max(np.stack(ratios,axis=1),axis=1)

def counts_for(rng,n,frac,normals,shifts,repetitions):
    ns=round(n*frac);nn=n-ns
    return np.concatenate([rng.multinomial(nn,np.full(normals,1/normals),size=repetitions),rng.multinomial(ns,np.full(shifts,1/shifts),size=repetitions)],axis=1)

def calibrate(reference,normal,shifted,*,bin_fn,bins=5,floor=.25,noise_multiple=2,seed=20261201,calibration_reps=1000,test_reps=500,target=.05,min_window=20,max_window=100):
    # Separate random streams; shared source pools, NOT independent traffic.
    rng_cal,rng_test=[np.random.default_rng(s) for s in np.random.SeedSequence(seed).spawn(2)]
    args=dict(bins=bins,bin_fn=bin_fn,floor=floor,noise_multiple=noise_multiple)
    multipliers={};rows=[]
    for n in range(min_window,max_window+1):
        counts=counts_for(rng_cal,n,0,len(normal),len(shifted),calibration_reps)
        scores=max_ratios(reference,normal,shifted,counts,**args)
        multipliers[str(n)]=float(max(1,np.quantile(scores,1-target,method='higher')))
        if n in (min_window,50,max_window):
            for f in (0,.10,.25,.50,1):
                counts=counts_for(rng_test,n,f,len(normal),len(shifted),test_reps)
                scores=max_ratios(reference,normal,shifted,counts,**args)
                rows.append(dict(window=n,shift_fraction=f,repetitions=test_reps,legacy_alert_rate=float(np.mean(scores>1)),calibrated_alert_rate=float(np.mean(scores>multipliers[str(n)])),joint_multiplier=multipliers[str(n)]))
    manifest=dict(version=VERSION,reference_signature=signature(reference),reference_rows=len(reference),normal_pool_rows=len(normal),shift_pool_rows=len(shifted),seed=seed,calibration_repetitions_per_size=calibration_reps,test_repetitions_per_cell=test_reps,target_window_alert_rate=target,floor=floor,noise_multiple=noise_multiple,bins=bins,multipliers=multipliers,limitations=['Bootstrap calibration/test windows use separate random streams but the same small curated normal and shifted pools.','The target is a simulation objective, not a production false-alarm guarantee.','Strictly complete supported windows matching the reference schema; other windows revert to the legacy rule.','Candidate policy off by default.'])
    return manifest,rows
