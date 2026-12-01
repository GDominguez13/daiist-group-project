import json, tempfile, os, unittest
from pathlib import Path
from unittest.mock import patch
import numpy as np
import pandas as pd
import joint_drift as j

# Same binning as monitor._bin, so the pure calibration tests require no app.
def bins(values,reference,b):
    unique=np.unique(reference)
    if len(unique)<=b:
        idx=np.searchsorted(unique,values);found=(idx<len(unique))&(unique[np.minimum(idx,len(unique)-1)]==values)
        return np.where(found,idx,len(unique))
    edges=np.unique(np.quantile(reference,np.linspace(0,1,b+1)[1:-1]));return np.searchsorted(edges,values,side='right')

class JointDriftTests(unittest.TestCase):
    def test_exact_scalar_psi_parity(self):
        ref=pd.DataFrame({'a':[0,0,1,1,2,2],'b':[.1,.2,.3,.4,.5,.6]});normal=ref.iloc[:3];shifted=pd.DataFrame({'a':[3,4],'b':[.8,.9]});pool=pd.concat([normal,shifted],ignore_index=True);counts=np.array([[2,1,0,2,1],[0,0,1,2,3]])
        actual=j.max_ratios(ref,normal,shifted,counts,bins=5,bin_fn=bins,floor=.25,noise_multiple=2)
        expected=[]
        for c in counts:
            sample=pool.iloc[np.repeat(np.arange(len(pool)),c)];raw=[]
            for k in ref:
                a,b=bins(ref[k].to_numpy(),ref[k].to_numpy(),5),bins(sample[k].to_numpy(),ref[k].to_numpy(),5);n=max(a.max(),b.max())+1
                pa=np.clip(np.bincount(a,minlength=n)/len(ref),1e-4,None);pb=np.clip(np.bincount(b,minlength=n)/len(sample),1e-4,None);raw.append(((pb-pa)*np.log(pb/pa)).sum())
            expected.append(max(raw)/max(.25,2*4*(1/len(ref)+1/len(sample))))
        np.testing.assert_allclose(actual,expected)
    def test_reference_signature_and_fallbacks(self):
        ref=pd.DataFrame({'x':[0.,1.],'out_of_scope':[0.,0.]});cur=ref.copy();d={'version':j.VERSION,'reference_signature':j.signature(ref),'floor':.25,'noise_multiple':2,'bins':5,'multipliers':{'2':1.7}}
        with tempfile.TemporaryDirectory() as t:
            path=Path(t)/'m.json';path.write_text(json.dumps(d));kwargs=dict(floor=.25,noise_multiple=2,bins=5,manifest=path)
            with patch.dict(os.environ,{'DRIFT_POLICY':j.VERSION}):
                self.assertEqual(j.lookup_multiplier(ref,cur,**kwargs),(1.7,j.VERSION))
                self.assertEqual(j.lookup_multiplier(ref,cur[['out_of_scope','x']],**kwargs),(1.7,j.VERSION))
                for invalid in [cur.iloc[:1],cur.assign(out_of_scope=1),cur.assign(x=np.nan),cur.rename(columns={'x':'other'})]:self.assertEqual(j.lookup_multiplier(ref,invalid,**kwargs)[0],1.0)
                self.assertEqual(j.lookup_multiplier(ref.assign(x=5),cur,**kwargs)[0],1.0)
            with patch.dict(os.environ,{'DRIFT_POLICY':'legacy'}):self.assertEqual(j.lookup_multiplier(ref,cur,**kwargs),(1.0,'legacy'))
    def test_calibration_reproducibility(self):
        ref=pd.DataFrame({'a':[0,0,1,2,2]});normal=ref.copy();shifted=pd.DataFrame({'a':[3,4]});kw=dict(bin_fn=bins,calibration_reps=30,test_reps=20,min_window=20,max_window=22,seed=12)
        m1,r1=j.calibrate(ref,normal,shifted,**kw);m2,r2=j.calibrate(ref,normal,shifted,**kw)
        self.assertEqual((m1,r1),(m2,r2));self.assertEqual(set(m1['multipliers']),{'20','21','22'});self.assertTrue(all(v>=1 for v in m1['multipliers'].values()))
