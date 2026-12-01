"""Synthetic policy fixtures only: no user evidence generated or saved."""
import importlib.util, json, pathlib, sys, unittest
from datetime import datetime, timezone, timedelta
from unittest.mock import patch
from bandit_policy import VARIANTS, VERSION
from pilot_policy import PILOT_VERSION, choose, warmup_target
ROOT=pathlib.Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'eval'),str(ROOT/'tools')]
from bandit_pilot_audit import audit
from enable_final_polish import patch as patch_source, OLD_HERO, OLD_FLOW, OLD_METRICS, OLD_PILOT, OLD_MONITOR
from release_report import require_deployment, adaptive_summary
SCOPE={'component_a':'model+floor','component_b':'gemini/v3'}
BASE=datetime(2026,1,1,tzinfo=timezone.utc)
def ts(i):return (BASE+timedelta(seconds=i)).isoformat()
class Rng:
    def random(self):return .99
    def choice(self,options):return options[0]
def record(rid,variant='concise',feedback=None,scope=None,mode='gemini_agent',time=0):
    return {'id':rid,'timestamp':ts(time),'versions':dict(SCOPE if scope is None else scope,prompt_variant=variant),'outputs':{'component_b':{'mode':mode}},'feedback':feedback}
def decided(rid,prior,time,minimum=0):
    d=choose(prior,SCOPE,enabled=True,minimum_live=minimum,rng=Rng());d['selected_at']=ts(time)
    r=record(rid,d['selected'],time=time+1);r['versions']['bandit']=d['policy_version'];r['bandit_decision']=d;return r

def fixture():
    a=decided('private-a',[],1);v=[{'id':a['id'],'timestamp':ts(3),'feedback':-1}]
    b=decided('private-b',[dict(a,feedback=-1)],4,minimum=1)
    v.append({'id':b['id'],'timestamp':ts(6),'feedback':1})
    c=decided('private-c',[dict(a,feedback=-1),dict(b,feedback=1)],7,minimum=1)
    v.append({'id':c['id'],'timestamp':ts(9),'feedback':-1})
    d=decided('private-d',[dict(a,feedback=-1),dict(b,feedback=1),dict(c,feedback=-1)],10,minimum=1)
    return [a,b,c,d],v
class FinalPolish(unittest.TestCase):
    def test_default_and_off(self):
        self.assertEqual(choose([],SCOPE,enabled=True,rng=Rng())['policy_version'],VERSION)
        self.assertEqual(choose([],SCOPE,minimum_live=2)['policy_version'],'off')
    def test_validate_target(self):
        self.assertEqual(warmup_target(''),0);self.assertEqual(warmup_target('2'),2)
        for v in ('-1','6','2.1','foo'):
            with self.assertRaises(ValueError):warmup_target(v)
    def test_warmup_and_propensity(self):
        d=choose([record('a')],SCOPE,enabled=True,minimum_live=2,rng=Rng())
        self.assertEqual((d['selected'],d['strategy'],d['policy_version']),('empathetic','warmup',PILOT_VERSION));self.assertEqual(d['selection_probability'],.5)
    def test_warmup_ignores_offline_and_other_scope(self):
        d=choose([record('a','concise'),record('b','empathetic',mode='offline_demo'),record('c','steps',scope={'component_a':'other','component_b':'gemini/v3'})],SCOPE,enabled=True,minimum_live=1,rng=Rng())
        self.assertEqual(d['selected'],'empathetic');self.assertEqual(d['counts']['steps']['live'],0)
    def test_exploitation_resumes(self):
        d=choose([record('a','concise',-1),record('b','empathetic',1),record('c','steps',-1)],SCOPE,enabled=True,minimum_live=1,rng=Rng())
        self.assertEqual((d['selected'],d['strategy']),('empathetic','exploit'));self.assertAlmostEqual(d['selection_probability'],.9+.1/3)
    def test_unavailable_logs_no_explore(self):
        d=choose([],SCOPE,enabled=True,minimum_live=2,source='unavailable',rng=Rng());self.assertEqual(d['strategy'],'logs_unavailable');self.assertEqual(d['selected'],'concise')
    def test_audit_transition_across_warmup(self):
        r,v=fixture();x=audit(r,v);self.assertEqual(x['snapshot_or_selection_mismatches'],0);self.assertEqual(x['live_decisions_by_strategy'],{'exploit':2,'warmup':2});self.assertEqual(len(x['verified_preference_changes_followed_by_exploitation']),1);self.assertNotIn('private-a',json.dumps(x));self.assertEqual(x['rated_adaptive_requests'],3)
    def test_warmup_alone_not_transition(self):
        r,v=fixture();x=audit(r[:3],v);self.assertEqual(x['snapshot_or_selection_mismatches'],0);self.assertEqual(x['verified_preference_changes_followed_by_exploitation'],[])
    def test_wrong_propensity_and_missing_vote(self):
        r,v=fixture();r[3]['bandit_decision']['selection_probability']=.25;x=audit(r,v);self.assertEqual(x['snapshot_or_selection_mismatches'],1);self.assertFalse(x['verified_preference_changes_followed_by_exploitation']);self.assertGreater(audit(r,[])['snapshot_or_selection_mismatches'],0)
    def test_no_fake_deployment(self):
        for v in (None,{}, {'url':'https://parcelpilot-daiist.onrender.com','http':{'verified':True}}):
            with self.assertRaises(ValueError):require_deployment(v)
    def test_pilot_report_disclaims_warmup(self):
        r,v=fixture();t=adaptive_summary(audit(r[:3],v));self.assertIn('not feedback-driven change',t);self.assertIn('not established',t)
    def test_app_patch_anchors(self):
        # Compile exact replaced fragments in representative surrounding structure.
        app='CSS = """old"""\n'+ '\n'.join([OLD_HERO,OLD_FLOW,OLD_METRICS,OLD_PILOT,OLD_MONITOR,'primary_hue="teal"'])
        result=patch_source('app.py',app);self.assertIn('Draft source',result);self.assertIn('balanced pilot',result);self.assertIn('primary_hue="blue"',result)
        self.assertNotIn('linear-gradient',result)
if __name__=='__main__':unittest.main()
