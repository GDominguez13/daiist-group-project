"""Pure fixture tests; no external service calls or fabricated user evidence."""
import sys,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
import feedback_status as fs
from verify_live_release import validate_url,verify_records,row_digest
from finalize_report import build
from enable_release_closure import OLD,NEW,once
SCOPE={'component_a':'model-a','component_b':'prompt-v3'}
def row(id='a',variant='concise',feedback=None,mode='gemini_agent',scope=None,route='routine'):
    return {'id':id,'versions':{**(SCOPE if scope is None else scope),'prompt_variant':variant,'bandit':'off'},'outputs':{'component_a':{'label':route},'component_b':{'mode':mode,'observed_provider_responses':2 if mode=='gemini_agent' else 0}},'review':route!='routine','tokens':10 if mode=='gemini_agent' else 0,'feedback':feedback}
class ReleaseClosureTests(unittest.TestCase):
    def test_vote_validation(self):
        self.assertTrue(fs.valid_vote(1));self.assertTrue(fs.valid_vote(-1))
        for v in (0,True,None,1.0,'1'):self.assertFalse(fs.valid_vote(v))
    def test_only_live_request_can_be_rated(self):
        self.assertIsNotNone(fs.find_live([row()], 'a'))
        self.assertIsNone(fs.find_live([row(mode='offline_demo')],'a'));self.assertIsNone(fs.find_live([row()],'b'))
    def test_feedback_preference_change(self):
        before=fs.snapshot([row()],SCOPE);after=fs.snapshot([row(feedback=-1)],SCOPE)
        self.assertEqual(before['greedy'],'concise');self.assertEqual(after['greedy'],'empathetic')
        self.assertIn('Preference changed: concise → empathetic',fs.message(before,after,row(),SCOPE,True,-1))
    def test_disabled_and_other_scope(self):
        b=fs.snapshot([],SCOPE)
        self.assertIn('Adaptive style is off',fs.message(b,b,row(),SCOPE,False,1))
        self.assertIn('another configuration',fs.message(b,b,row(scope={'component_a':'model-a','component_b':'v4'}),SCOPE,True,1))
    def test_exact_database_match(self):
        r=[row('a'),row('b',route='review'),row('c',route='out_of_scope',mode='not_called')]
        e=[{'request_id':x['id'],'route':x['outputs']['component_a']['label']} for x in r]
        self.assertEqual(verify_records(e,r,lambda r:[])['matching_rows'],3)
        with self.assertRaises(ValueError):verify_records(e,r[:-1],lambda r:[])
        with self.assertRaises(ValueError):verify_records(e,[r[0],r[0],r[2]],lambda r:[])
        r[0]['outputs']['component_b']['mode']='offline_demo'
        with self.assertRaises(ValueError):verify_records(e,r,lambda r:[])
    def test_url_and_digest(self):
        self.assertEqual(validate_url('https://example.invalid/'),'https://example.invalid')
        for u in ('http://example.invalid','https://user:pw@example.invalid','https://example.invalid/?key=abc','https://example.invalid/foo'):
            with self.assertRaises(ValueError):validate_url(u)
        a,b=row('a'),row('b');self.assertEqual(row_digest([a,b]),row_digest([b,a]));b['tokens']=11;self.assertNotEqual(row_digest([a,b]),row_digest([a,row('b')]))
    def test_latest_report_metadata_and_no_false_proof(self):
        s='[Blackboard team name]\n[section]\n- **Public app:** [actual verified Render URL]\n[Confirm any reused assignment code and its author, or explicitly state none.]'
        text=build(s,'Test team','Test section','https://example.invalid','None confirmed')
        self.assertIn('- **App URL**: https://example.invalid',text);self.assertIn('not yet established',text)
        with self.assertRaises(ValueError):build(s,'Test team','Test section','https://example.invalid','None',{'url':'https://different.invalid','http':{'verified':True,'live_supported':2}})
    def test_feedback_patch_syntax(self):
        compile(once(OLD,OLD,NEW),'patch.py','exec')
        with self.assertRaises(ValueError):once(OLD+OLD,OLD,NEW)
if __name__=='__main__':unittest.main()
