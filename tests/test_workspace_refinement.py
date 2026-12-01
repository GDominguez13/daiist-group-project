import unittest
from types import SimpleNamespace
import pandas as pd
import support_workspace as w
from workspace_trends import trend_data

def row(mode,label,review,ts):
    return {'timestamp':ts,'outputs':{'component_a':{'label':label},'component_b':{'mode':mode}},'review':review,'feedback':None,'latency_s':1.5,'cost_eur':0.0004}

def fixture():
    return pd.DataFrame([row('gemini_agent','routine',False,'2026-11-28T12:00:00Z'),row('not_called','out_of_scope',True,'2026-11-28T12:01:00Z'),row('gemini_agent','review',True,'2026-12-01T10:00:00Z'),row('api_error_fallback','routine',True,'2026-12-01T10:01:00Z'),row('offline_demo','routine',True,'2026-12-01T10:02:00Z')])

class Refinement(unittest.TestCase):
    def test_denominators(self):
        data,ready,note=trend_data(w.records(fixture()));self.assertTrue(ready)
        self.assertEqual(list(data.time.unique()),['2026-11-28','2026-12-01'])
        d={(r.time,r.signal):(r.percent,r.numerator,r.eligible) for r in data.itertuples()}
        self.assertEqual(d['2026-11-28','Specialist review'],(0,0,1));self.assertEqual(d['2026-12-01','Specialist review'],(100,3,3));self.assertEqual(d['2026-12-01','Live generation'],(50,1,2))
        self.assertIn('Daily',note)
    def test_empty_and_rejected_only(self):
        for df in [pd.DataFrame(),fixture().iloc[[1]]]:
            d,ready,note=trend_data(w.records(df));self.assertTrue(d.empty);self.assertFalse(ready)
    def test_single_bucket_and_hourly(self):
        d,ready,note=trend_data(w.records(fixture().iloc[2:]));self.assertFalse(ready);self.assertEqual(len(d),2)
        f=fixture().iloc[[0,2]].copy();f.loc[f.index[0],'timestamp']='2026-12-01T08:00:00Z';d,ready,note=trend_data(w.records(f));self.assertTrue(ready);self.assertIn('Hourly',note);self.assertEqual(len(d.time.unique()),2)
    def test_bad_timestamp_and_missing_denom(self):
        f=fixture().iloc[[1,4]].copy();f.loc[f.index[0],'timestamp']='invalid';d,ready,note=trend_data(w.records(f));self.assertEqual(list(d.signal),['Specialist review']);self.assertFalse(ready)
    def test_workspace_ui_callbacks(self):
        import gradio as gr
        logs=fixture();monitor=SimpleNamespace(WINDOW=100,MIN_WINDOW=20,load_reference=lambda:None,alerts=lambda l,r:[],quality=lambda l:pd.DataFrame(),summary=lambda l:pd.DataFrame(),prompt_feedback=lambda l:pd.DataFrame())
        called=[]
        def form(*vals):
            called.append(vals);return ('card','reply','metrics','facts',{'label':'routine'},'status','rid','rate','flow')
        demo=w.build_workspace(title='Fixture',run_form=form,on_run=lambda raw:({'label':'routine'},'reply','status','id'),on_feedback=lambda rid,v:'saved',flow_strip=lambda:'flow',monitor=monitor,logbook=SimpleNamespace(load=lambda:logs),review_reason_counts=lambda l:None,live_enabled=True)
        f={x.fn.__name__:x for x in demo.fns.values() if x.fn is not None}
        out=f['load_example'].fn('manual');self.assertIsNone(out[0]['value']);self.assertIsNone(out[3]);self.assertEqual(out[6],'')
        for name,args in [('clear_case',()),('edit_fields',()),('load_example',('delay',)),('assess_case',(None,0,0,None,False,False)),('refresh_view',()),('begin',()),('unlock',())]:
            res=f[name].fn(*args);self.assertEqual(len(res),len(f[name].outputs),name)
        self.assertEqual(called,[])
        self.assertNotIn('FICTIONAL CUSTOMER MESSAGE',str(f['load_example'].fn('delay')))
        out=f['refresh_view'].fn();self.assertTrue(out[-2]['visible']);self.assertEqual(len(out[-2]['value']),4)
        plot=f['refresh_view'].outputs[-2];data=plot.postprocess(out[-2]['value']);self.assertIn('eligible',data.columns)
        self.assertEqual(len([x for x in demo.fns.values() if x.api_name=='run'][0].outputs),4)

if __name__=='__main__':unittest.main()
