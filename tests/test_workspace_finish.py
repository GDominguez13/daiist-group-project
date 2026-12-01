import unittest
from types import SimpleNamespace
import pandas as pd
import support_workspace as w

class FinishedWorkspace(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        mon=SimpleNamespace(WINDOW=100,MIN_WINDOW=20,load_reference=lambda:None,alerts=lambda l,r:[],quality=lambda l:pd.DataFrame(),summary=lambda l:pd.DataFrame(),prompt_feedback=lambda l:pd.DataFrame())
        cls.calls=[]
        def form(*vals):
            cls.calls.append(vals)
            a={'label':'out_of_scope' if vals[0]=='other' else 'routine'}
            return ('card','reply','metrics','facts',a,'status','' if vals[0]=='other' else 'rid','rate','flow')
        cls.demo=w.build_workspace(title='Fixture',run_form=form,on_run=lambda raw:({'label':'routine'},'reply','status','id'),on_feedback=lambda rid,v:'saved',flow_strip=lambda:'old instructional strip',monitor=mon,logbook=SimpleNamespace(load=lambda:pd.DataFrame()),review_reason_counts=lambda l:None,live_enabled=True)
        cls.f={f.fn.__name__:f for f in cls.demo.fns.values() if f.fn is not None}
        cls.cfg=cls.demo.config['components']
    def test_native_categories_no_dropdown(self):
        self.assertNotIn('dropdown',[c['type'] for c in self.cfg])
        issue=next(c['props'] for c in self.cfg if c['props'].get('elem_id')=='pp-issue')
        self.assertEqual(len(issue['choices']),4);self.assertIsNone(issue.get('value'));self.assertTrue(issue['show_label'])
        self.assertEqual(set(x[1] for x in issue['choices']),{'late_delivery','damaged_item','missing_parcel','refund_request'})
    def test_presets_are_secondary(self):
        acc=next(c['props'] for c in self.cfg if c['props'].get('elem_id')=='pp-samples');self.assertFalse(acc['open'])
        x=self.f['load_example'].fn('outside');self.assertEqual(x[0]['value'],'other');self.assertEqual(len(x[0]['choices']),5)
        x=self.f['load_example'].fn('manual');self.assertEqual(len(x[0]['choices']),4);self.assertIsNone(x[0]['value']);self.assertIsNone(x[3])
    def test_no_classroom_copy_or_visible_flow(self):
        visible=' '.join(str(c['props'].get('value','')) for c in self.cfg if c['props'].get('visible',True) and c['type'] in ('html','markdown','textbox'))
        for s in ('Academic prototype','FICTIONAL CUSTOMER MESSAGE','old instructional strip','01 · Classify'):
            self.assertNotIn(s,visible)
        self.assertIn('Staff approval required',visible);self.assertIn('non-identifying case facts',visible)
        self.assertEqual(self.f['assess_case'].outputs[8].__class__.__name__,'State')
    def test_form_and_refusal_contract(self):
        self.calls.clear();out=self.f['assess_case'].fn(None,0,0,None,False,False);self.assertEqual(self.calls,[]);self.assertFalse(out[-1]['interactive'])
        out=self.f['assess_case'].fn('late_delivery',4,1,35,False,False);self.assertEqual(self.calls[-1],('late_delivery',4,1,35,False,False));self.assertTrue(out[-1]['interactive'])
        out=self.f['assess_case'].fn('other',0,0,0,False,False);self.assertEqual(out[1],'');self.assertFalse(out[-1]['interactive'])
        for name,args in [('clear_case',()),('edit_fields',()),('begin',()),('unlock',())]:
            self.assertEqual(len(self.f[name].fn(*args)),len(self.f[name].outputs))
    def test_monitoring_and_api_preserved(self):
        self.assertEqual(len(self.f['refresh_view'].fn()),14)
        self.assertEqual(len([f for f in self.demo.fns.values() if f.api_name=='run'][0].outputs),4)
        self.assertTrue(any(c['props'].get('name')=='lineplot' and c['props'].get('y')=='percent' for c in self.cfg))

if __name__=='__main__':unittest.main()
