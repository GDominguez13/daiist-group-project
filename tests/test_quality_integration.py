"""Installed-pipeline tests. All Gemini transport responses are mocked."""
import os,unittest
from unittest.mock import patch
import pipeline
import fact_guard

FIRST={'candidates':[{'content':{'role':'model','parts':[{'functionCall':{'name':'lookup_policy','args':{'issue':'late_delivery'},'id':'mock'}}]},'finishReason':'STOP'}],'usageMetadata':{'promptTokenCount':50,'candidatesTokenCount':12,'totalTokenCount':62}}

def second(text):return {'candidates':[{'content':{'role':'model','parts':[{'text':text}]},'finishReason':'STOP'}],'usageMetadata':{'promptTokenCount':80,'candidatesTokenCount':22,'totalTokenCount':102}}

class QualityIntegrationTests(unittest.TestCase):
    def run_with(self,responses,*,raw=None,candidate='0'):
        with patch.dict(os.environ,{'DEMO_MODE':'0','ENABLE_BANDIT':'0','ENABLE_FACT_GUARD':candidate,'GEMINI_TRANSACTION_BUDGET_S':'0','GEMINI_API_KEY':'MOCK'}),patch.object(pipeline,'_api_request',side_effect=responses) as api:
            result=pipeline.run(raw or pipeline.EXAMPLE)
        return result,api
    def test_partial_provider_accounting_through_run(self):
        r,_=self.run_with([FIRST,RuntimeError('MOCK_PRIVATE_BODY')]);b=r['outputs']['component_b'];self.assertEqual(b['mode'],'api_error_fallback');self.assertTrue(r['review']);self.assertEqual(r['tokens'],62);self.assertGreater(r['cost_eur'],0);self.assertNotIn('MOCK_PRIVATE_BODY',str(r))
    def test_malformed_provider_data_fails_closed(self):
        r,_=self.run_with([FIRST,{'candidates':[{'content':{'parts':[None]}}]}]);self.assertEqual(r['outputs']['component_b']['mode'],'api_error_fallback');self.assertTrue(r['review']);self.assertEqual(r['tokens'],62)
    def test_both_successful_responses_accounted(self):
        r,_=self.run_with([FIRST,second('Your parcel is four days late. Follow the tracking link.')]);self.assertEqual(r['tokens'],164);self.assertEqual(r['outputs']['component_b']['observed_provider_responses'],2);self.assertEqual(r['versions']['component_b'].split('/')[-1],pipeline.PROMPT_VERSION)
    def test_candidate_flags_and_versions(self):
        raw='issue=damaged_item; days_late=0; previous_contacts=0; item_value_eur=24.99; damaged=0; refund_requested=0';reply='Your packaging arrived damaged. Keep the item and packaging.'
        r,api=self.run_with([FIRST,second(reply)],raw=raw,candidate='1');b=r['outputs']['component_b'];self.assertIn('unestablished_damage_detail',b['quality_flags']);self.assertTrue(r['review']);self.assertTrue(r['versions']['component_b'].endswith(fact_guard.CANDIDATE_PROMPT));self.assertIn('Do not infer damage',str(api.call_args_list[0]));self.assertNotIn('Only the box or packaging',str(api.call_args_list[0]));self.assertIn('damaged_item',str(api.call_args_list[1]))
    def test_v3_default_preserved(self):
        r,_=self.run_with([FIRST,second('Your packaging arrived damaged.')],raw='issue=damaged_item; days_late=0; previous_contacts=0; item_value_eur=24.99; damaged=0; refund_requested=0');self.assertNotIn('fact_guard',r['outputs']['component_b']);self.assertTrue(r['versions']['component_b'].endswith(pipeline.PROMPT_VERSION))
    def test_bandit_scopes_separated(self):
        with patch.dict(os.environ,{'ENABLE_FACT_GUARD':'0'}):a=pipeline.bandit_scope()
        with patch.dict(os.environ,{'ENABLE_FACT_GUARD':'1'}):b=pipeline.bandit_scope()
        self.assertEqual(a['component_a'],b['component_a']);self.assertNotEqual(a['component_b'],b['component_b'])

    def test_operational_review_alert_without_reference(self):
        import pandas as pd, monitor
        logs=pd.DataFrame({'review':[True]*20,'feedback':[None]*20})
        self.assertTrue(any('Staff-review rate' in text for text in monitor.alerts(logs,None)))
