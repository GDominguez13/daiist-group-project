"""Actual pipeline integration, transport mocked; no API key or real traffic."""
import os,unittest
from unittest.mock import patch
import pipeline,fact_guard
FIRST={'candidates':[{'content':{'role':'model','parts':[{'functionCall':{'name':'lookup_policy','args':{'issue':'damaged_item'},'id':'mock'}}]},'finishReason':'STOP'}],'usageMetadata':{'promptTokenCount':50,'candidatesTokenCount':12,'totalTokenCount':62}}
RAW='issue=damaged_item; days_late=0; previous_contacts=0; item_value_eur=75; damaged=0; refund_requested=0'
BAD='Your packaging arrived damaged. Keep the item and packaging.'
GOOD='We are sorry about the reported delivery issue. Please keep the item and packaging.'
def second(text):return {'candidates':[{'content':{'role':'model','parts':[{'text':text}]},'finishReason':'STOP'}],'usageMetadata':{'promptTokenCount':80,'candidatesTokenCount':22,'totalTokenCount':102}}
@unittest.skipUnless(hasattr(pipeline,'post_draft_guard_enabled'),'Install the optional guard candidate first')
class PostDraftGuard(unittest.TestCase):
    def run_case(self,reply,guard='0',v4='0',responses=None):
        with patch.dict(os.environ,{'DEMO_MODE':'0','ENABLE_BANDIT':'0','ENABLE_FACT_GUARD':v4,'ENABLE_POST_DRAFT_GUARD':guard,'GEMINI_TRANSACTION_BUDGET_S':'0','GEMINI_API_KEY':'MOCK'}),patch.object(pipeline,'_api_request',side_effect=responses or [FIRST,second(reply)]) as api:
            record=pipeline.run(RAW);calls=[x.args[0] for x in api.call_args_list]
        return record,calls
    def test_exact_v3_payload_preserved(self):
        base,payload=self.run_case(BAD);candidate,changed=self.run_case(BAD,'1')
        self.assertEqual(payload,changed);self.assertEqual(base['tokens'],candidate['tokens']);self.assertEqual(base['cost_eur'],candidate['cost_eur']);self.assertEqual(base['outputs']['component_b']['reply'],candidate['outputs']['component_b']['reply']);self.assertEqual(len(changed),2)
        self.assertNotIn('fact_guard',base['outputs']['component_b']);self.assertIn('unestablished_damage_detail',candidate['outputs']['component_b']['quality_flags']);self.assertTrue(candidate['review']);self.assertNotEqual(base['versions']['component_b'],candidate['versions']['component_b']);self.assertTrue(candidate['versions']['component_b'].endswith(pipeline.PROMPT_VERSION+'+'+fact_guard.VERSION))
    def test_good_reply_not_flagged(self):
        result,_=self.run_case(GOOD,'1');self.assertEqual(result['outputs']['component_b']['factual_flags'],[]);self.assertFalse(result['review'])
    def test_v4_precedence(self):
        result,_=self.run_case(BAD,'1','1');self.assertTrue(result['versions']['component_b'].endswith(fact_guard.CANDIDATE_PROMPT));self.assertEqual(result['outputs']['component_b']['fact_guard_mode'],'prompt_and_postcheck')
    def test_provider_failure_never_auto_approved(self):
        result,_=self.run_case(BAD,'1',responses=[FIRST,RuntimeError('test error')]);self.assertEqual(result['outputs']['component_b']['mode'],'api_error_fallback');self.assertTrue(result['review']);self.assertEqual(result['tokens'],62)
