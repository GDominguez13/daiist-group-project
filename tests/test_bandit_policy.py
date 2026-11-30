import importlib.util, pathlib, unittest, random
from datetime import datetime, timezone, timedelta
from bandit_policy import VARIANTS, VERSION, select, summarize

ROOT=pathlib.Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('bandit_evidence',ROOT/'eval'/'bandit_evidence.py'); evidence=importlib.util.module_from_spec(spec);spec.loader.exec_module(evidence)
SCOPE={'component_a':'model+floor','component_b':'gemini/v3'}
BASE=datetime(2026,1,1,tzinfo=timezone.utc)
def stamp(s):return (BASE+timedelta(seconds=s)).isoformat()
def rec(rid='1',variant='concise',vote=None,scope=None,mode='gemini_agent',timestamp=0):
    return {'id':rid,'timestamp':stamp(timestamp),'versions':dict(SCOPE if scope is None else scope,prompt_variant=variant),'outputs':{'component_b':{'mode':mode}},'feedback':vote}
class StubRNG:
    def __init__(self,x,chosen='steps'):self.x=x;self.chosen=chosen
    def random(self):return self.x
    def choice(self,options):return self.chosen
class TestScopedBandit(unittest.TestCase):
    def test_cold_start(self):
        d=select([],SCOPE,enabled=True,rng=StubRNG(.99));self.assertEqual(d['selected'],'concise');self.assertEqual(d['strategy'],'exploit');self.assertAlmostEqual(d['selection_probability'],.9+.1/3)
    def test_real_vote_reverses_preference(self):
        d=select([rec(vote=-1)],SCOPE,enabled=True,rng=StubRNG(.99));self.assertEqual(d['selected'],'empathetic');self.assertAlmostEqual(d['counts']['concise']['score'],1/3)
    def test_scope_and_non_live(self):
        counts,_=summarize([rec('a',vote=-1,scope=dict(SCOPE,component_b='gemini/v2')),rec('b',vote=-1,mode='offline_demo'),rec('c',vote=-1,mode='api_error_fallback'),rec('d',vote=-1,scope={'component_b':'gemini/v3'})],SCOPE);self.assertEqual(sum(v['rated'] for v in counts.values()),0)
    def test_unrated_and_duplicate(self):
        counts,_=summarize([rec('a',vote=1),rec('a',vote=1),rec('b',vote=float('nan')),rec('c',vote=1.5),rec('d',vote=True)],SCOPE);self.assertEqual(counts['concise']['live'],4);self.assertEqual(counts['concise']['rated'],1)
    def test_exploration_observable(self):
        d=select([],SCOPE,enabled=True,rng=StubRNG(.01));self.assertEqual(d['selected'],'steps');self.assertEqual(d['strategy'],'explore');self.assertAlmostEqual(d['selection_probability'],.1/3)
    def test_off_does_not_change_style(self):
        d=select([rec(vote=-1)],SCOPE);self.assertEqual(d['selected'],'concise');self.assertEqual(d['policy_version'],'off')
    def test_log_failure_falls_back_to_fixed_style(self):
        d=select([],SCOPE,enabled=True,rng=StubRNG(.01),source="unavailable");self.assertEqual(d["selected"],"concise");self.assertEqual(d["strategy"],"logs_unavailable")
    def test_exact_trace_with_feedback(self):
        a=rec('a',timestamp=2);d=select([],SCOPE,enabled=True,rng=StubRNG(.99));d['selected_at']=stamp(1);a['bandit_decision']=d
        b=rec('b',variant='empathetic',timestamp=5);d=select([rec('a',vote=-1,timestamp=2)],SCOPE,enabled=True,rng=StubRNG(.99));d['selected_at']=stamp(4);b['bandit_decision']=d
        r=evidence.audit([a,b],[{'id':'a','timestamp':stamp(3),'feedback':-1}]);self.assertEqual(r['snapshot_or_selection_mismatches'],0);self.assertEqual(len(r['verified_preference_changes_followed_by_exploitation']),1)
    def test_missing_feedback_is_not_evidence(self):
        a=rec('a',timestamp=2);d=select([rec('missing',vote=-1)],SCOPE,enabled=True,rng=StubRNG(.99));d['selected_at']=stamp(1);a['bandit_decision']=d
        r=evidence.audit([a],[]);self.assertEqual(r['snapshot_or_selection_mismatches'],1);self.assertFalse(r['verified_preference_changes_followed_by_exploitation'])
    def test_latest_feedback_wins_in_reconstruction(self):
        a=rec('a',timestamp=1);b=rec('b',timestamp=5);d=select([rec('a',vote=1)],SCOPE,enabled=True,rng=StubRNG(.99));d['selected_at']=stamp(4);b['bandit_decision']=d
        votes=[{'id':'a','timestamp':stamp(2),'feedback':-1},{'id':'a','timestamp':stamp(3),'feedback':1}]
        self.assertEqual(evidence.audit([a,b],votes)['snapshot_or_selection_mismatches'],0)
if __name__=='__main__':unittest.main()
