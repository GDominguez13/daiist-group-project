import sys, unittest, importlib.util
from pathlib import Path
import pandas as pd
import support_workspace as w


def row(mode,label,review,rating=None,latency=1.5,day='2026-12-01'):
    return {'timestamp':day+'T12:00:00Z','outputs':{'component_a':{'label':label},'component_b':{'mode':mode}},'review':review,'feedback':rating,'latency_s':latency,'cost_eur':.0004}

class WorkspaceTests(unittest.TestCase):
    def test_examples_are_prefilled(self):
        self.assertEqual(len(w.SCENARIOS),5)
        for k,(_,msg,values) in w.SCENARIOS.items():
            self.assertEqual(w.select_scenario(k),values);self.assertEqual(len(values),6);self.assertIn('FICTIONAL CUSTOMER MESSAGE',w.preview(k))
        self.assertNotIn('other',dict(w.ISSUE_CHOICES).values())
    def test_manual_not_a_fake_message(self):
        self.assertIn('MANUAL INTAKE',w.preview(w.MANUAL));self.assertNotIn('FICTIONAL CUSTOMER MESSAGE',w.preview(w.MANUAL))
    def test_refusal_explains_handoff(self):
        self.assertIn('appropriate support team',w.refusal_decision('other'));self.assertIn('Gemini was not called',w.refusal_decision('other'))
        self.assertIn('Correct the case details',w.refusal_decision('late_delivery'))
    def test_screenshot_denominators(self):
        df=pd.DataFrame([row('gemini_agent','review',True) for _ in range(8)]+[row('gemini_agent','routine',False,1)]+[row('gemini_agent','routine',False) for _ in range(12)]+[row('not_called','out_of_scope',True) for _ in range(7)])
        s=w.statistics(w.records(df));self.assertEqual((s['total'],s['supported'],s['review'],s['rejected'],s['live'],s['rated']),(28,21,8,7,21,1));self.assertIn('38.1%',w.kpis(s));self.assertIn('4.8%',w.kpis(s))
    def test_fallback_not_counted_as_live(self):
        df=pd.DataFrame([row('gemini_agent','routine',False),row('api_error_fallback','routine',True,1),row('offline_demo','routine',True),row('not_called','out_of_scope',True)])
        s=w.statistics(w.records(df));self.assertEqual((s['supported'],s['review'],s['live'],s['attempts'],s['rated']),(3,2,1,2,0));self.assertIn('50.0%',w.kpis(s))
    def test_empty_unknown_and_nan(self):
        s=w.statistics(w.records(pd.DataFrame()));self.assertIsNone(s['median']);self.assertIn('—',w.kpis(s));self.assertIn('No logged requests',w.daily_table([]))
        s=w.statistics(w.records(pd.DataFrame([row('unknown','routine',pd.NA,latency=float('nan'))])));self.assertEqual((s['unknown'],s['review']),(1,0));self.assertIsNone(s['median'])
    def test_daily_rate_excludes_rejections(self):
        s=w.daily_table(w.records(pd.DataFrame([row('gemini_agent','review',True),row('gemini_agent','routine',False),row('not_called','out_of_scope',True),row('gemini_agent','review',True,day='2026-11-28')])));self.assertIn('50.0%',s);self.assertIn('100.0%',s);self.assertNotIn('11-29',s)
    def test_drift_uses_reported_threshold_and_escapes(self):
        df=pd.DataFrame([{'feature':'<script>','psi':2.0,'threshold':.5,'alert':True},{'feature':'days_late','psi':.2,'threshold':.5,'alert':False}]);s=w.drift_cards(df,28,20,True);self.assertIn('1/2 features alerted',s);self.assertIn('4.00×',s);self.assertIn('&lt;script&gt;',s);self.assertNotIn('<script>',s);self.assertIn('collecting data',w.drift_cards(None,19,20,True))
    def test_patch_preserves_backend(self):
        from tools.install_support_workspace import patch
        prefix='TITLE="x"\nCSS=""\ndef serve(raw_input):\n    return raw_input\n'
        old='with gr.Blocks(title=TITLE) as demo:\n    pass\n\nif __name__ == "__main__":\n    demo.launch(theme=gr.themes.Soft(primary_hue="blue",neutral_hue="slate"),css=CSS)\n'
        result=patch(prefix+old);self.assertTrue(result.startswith(prefix));self.assertIn('build_workspace(',result);self.assertIn('gr.themes.Base',result)
        with self.assertRaises(ValueError):patch(prefix)
    def test_gradio_event_contract(self):
        from types import SimpleNamespace
        import gradio as gr
        fake_monitor=SimpleNamespace(WINDOW=100,MIN_WINDOW=20,load_reference=lambda:None,alerts=lambda l,r:[],quality=lambda l:pd.DataFrame(),summary=lambda l:pd.DataFrame(),prompt_feedback=lambda l:pd.DataFrame())
        def form(*vals):
            a={'label':'out_of_scope' if vals[0]=='other' else 'routine'}
            return ('old card','old reply','metrics','facts',a,'status','' if vals[0]=='other' else 'live-id','rate','flow')
        demo=w.build_workspace(title='Fixture',run_form=form,on_run=lambda raw:({'label':'routine'},'reply','status','id'),on_feedback=lambda rid,v:'saved',flow_strip=lambda:'flow',monitor=fake_monitor,logbook=SimpleNamespace(load=lambda:pd.DataFrame()),review_reason_counts=lambda l:None,live_enabled=True)
        functions={f.fn.__name__:f for f in demo.fns.values() if f.fn is not None}
        for name,args in [('load_example',('outside',)),('edit_fields',()),('assess_case',('other',0,0,0,False,False)),('begin',()),('unlock',()),('refresh_view',())]:
            f=functions[name];out=f.fn(*args);self.assertEqual(len(out),len(f.outputs),name)
        rejected=functions['assess_case'].fn('other',0,0,0,False,False);self.assertEqual(rejected[1],'');self.assertFalse(rejected[-1]['interactive'])
        live=functions['assess_case'].fn('late_delivery',4,1,35,False,False);self.assertTrue(live[-1]['interactive'])
        api=[f for f in demo.fns.values() if f.api_name=='run'];self.assertEqual(len(api),1);self.assertEqual(len(api[0].outputs),4)

if __name__=='__main__':unittest.main()
