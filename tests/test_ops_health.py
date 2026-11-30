import unittest
import pandas as pd
from ops_health import extend_summary,extend_quality

class TestOpsHealth(unittest.TestCase):
    def setUp(self):
        modes=['gemini_agent','gemini_agent','api_error_fallback','offline_demo','not_called','legacy']
        self.logs=pd.DataFrame([{'timestamp':pd.Timestamp('2026-01-01',tz='UTC')+pd.Timedelta(minutes=i),'outputs':{'component_a':{'label':'out_of_scope' if mode=='not_called' else 'routine'},'component_b':{'mode':mode,'quality_flags':['warning'] if i==0 else []}},'latency_s':i+1,'feedback':1 if i==0 else None} for i,mode in enumerate(modes)])
        self.summary=pd.DataFrame(columns=['metric','value']);self.quality=pd.DataFrame(columns=['time','signal','value'])
    def test_correct_denominators(self):
        s=extend_summary(self.logs,self.summary).set_index('metric')['value']
        self.assertEqual(s['fallback share (Gemini attempts only)'],'33.3% (1/3)')
        self.assertEqual(s['automated warning share (live replies only)'],'50.0% (1/2)')
        self.assertEqual(s['feedback coverage (all logged requests)'],'16.7% (1/6)')
        self.assertEqual(s['schema rejections'],'1')
    def test_empty(self):
        self.assertEqual(extend_summary(pd.DataFrame(),self.summary).set_index('metric')['value']['fallback share (Gemini attempts only)'],'not available (0 eligible)')
        self.assertTrue(extend_quality(pd.DataFrame(),self.quality).empty)
    def test_quality_signals(self):
        q=extend_quality(self.logs,self.quality).set_index('signal')['value']
        self.assertAlmostEqual(q['Gemini fallback share (attempted only)'],1/3)
        self.assertAlmostEqual(q['automated warning share (live only)'],.5)
    def test_legacy_rows(self):
        q=extend_summary(pd.DataFrame([{'outputs':None,'latency_s':None}]),self.summary).set_index('metric')['value']
        self.assertEqual(q['unknown / legacy response modes'],'1')
        self.assertEqual(q['p95 latency (Gemini attempts, seconds)'],'not available')
if __name__=='__main__':unittest.main()
