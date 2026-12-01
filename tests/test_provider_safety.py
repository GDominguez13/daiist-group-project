import unittest,os
from unittest.mock import patch
import provider_safety as p

GOOD={'candidates':[{'content':{'parts':[{'text':'OK'}]},'finishReason':'STOP'}], 'usageMetadata':{'promptTokenCount':50,'candidatesTokenCount':12,'totalTokenCount':62}}

class ProviderSafetyTests(unittest.TestCase):
    def test_partial_usage_is_retained_and_exception_sanitized(self):
        def operation():
            p.observe(GOOD)
            raise RuntimeError('private provider text MOCK_SECRET')
        with self.assertRaises(p.ProviderFailure) as c:p.call(operation)
        fields=p.failure_fields(c.exception,lambda i,o: (i+o)/100000)
        self.assertEqual((fields['tokens'],fields['input_tokens'],fields['output_tokens']),(62,50,12));self.assertNotIn('MOCK_SECRET',str(fields));self.assertIsNone(p.ACTIVE_LEDGER.get())
    def test_success_records_both_responses(self):
        def operation():
            p.observe(GOOD);p.observe(GOOD);return {'mode':'gemini_agent'}
        r=p.call(operation);self.assertEqual(r['observed_provider_responses'],2);self.assertEqual(r['responses_with_usage'],2)
    def test_malformed_and_truncated_candidates(self):
        for r in [None,[],{'candidates':[]},{'candidates':[1]},{'candidates':[{'content':{'parts':['bad']}}]},{'candidates':[{'content':{'parts':[{'text':'partial'}]},'finishReason':'MAX_TOKENS'}]}]:
            with self.subTest(r=r),self.assertRaises(RuntimeError):p.extract(r)
        self.assertEqual(p.extract(GOOD)[0]['parts'][0]['text'],'OK')
    def test_corrupted_metadata(self):
        self.assertEqual(p.usage({'promptTokenCount':-1,'candidatesTokenCount':'nan','thoughtsTokenCount':True}),(0,0,0))
        self.assertEqual(p.usage({'promptTokenCount':10,'candidatesTokenCount':3,'thoughtsTokenCount':2,'totalTokenCount':15}),(10,5,15))
    def test_budget_is_shared_across_calls(self):
        with patch.dict(os.environ,{'GEMINI_TRANSACTION_BUDGET_S':'20'}),patch('provider_safety.time.monotonic',side_effect=[100,105,119,121]):
            def operation():
                self.assertEqual(p.remaining_timeout(35),15)
                self.assertEqual(p.remaining_timeout(35),1)
                p.remaining_timeout(35)
            with self.assertRaises(p.ProviderFailure) as c:p.call(operation)
            self.assertEqual(c.exception.category,'TransactionBudgetExceeded')
    def test_backoff_not_started_if_budget_insufficient(self):
        with patch.dict(os.environ,{'GEMINI_TRANSACTION_BUDGET_S':'10'}),patch('provider_safety.time.monotonic',side_effect=[100,109]),patch('provider_safety.time.sleep') as sleep:
            with self.assertRaises(p.ProviderFailure):p.call(lambda:p.retry_wait(2))
            sleep.assert_not_called()
    def test_no_budget_retains_original_timeout(self):
        with patch.dict(os.environ,{'GEMINI_TRANSACTION_BUDGET_S':'0'}):
            def operation():
                self.assertEqual(p.remaining_timeout(35),35);return {'mode':'offline_demo'}
            self.assertEqual(p.call(operation),{'mode':'offline_demo'})
