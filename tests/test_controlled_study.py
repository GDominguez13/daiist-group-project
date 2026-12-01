import sys,unittest,tempfile,json,os
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'eval'))
import controlled_study as c
import score_controlled_study as s
import historical_tradeoffs as h

class ControlledStudyTests(unittest.TestCase):
    def test_counterbalanced_order(self):
        cases=[{'id':str(i)} for i in range(8)];plan=c.plan(cases)
        self.assertEqual(len(plan),32);self.assertEqual(len(set(plan)),32)
        for arm in c.ARMS:
            self.assertEqual(sum(plan[i][1]==arm for i in range(0,32,4)),2)
        self.assertEqual(plan,c.plan(cases))
    def test_checkpoints_reject_mismatch(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t);c.atomic(p/'a.json',{'id':'1','arm':c.ARMS[0],'manifest_sha256':'x'})
            rows,seen=c.read_completed(p,'x',[('1',c.ARMS[0])]);self.assertEqual(len(rows),1);self.assertIn(('1',c.ARMS[0]),seen)
            with self.assertRaises(ValueError):c.read_completed(p,'y',[('1',c.ARMS[0])])
    def fixture(self):
        cases=[{'id':'n01','input':'anonymous','expected':'routine'}];rows=[]
        for arm in c.ARMS:
            rows.append(dict(id='n01',arm=arm,expected='routine',route='routine',mode='gemini_agent' if arm.startswith('hybrid_v') else 'deterministic_template',review=False,version='x',latency_s=1.,observed_cost_eur=.001 if arm.startswith('hybrid_v') else 0.,observed_tokens=1,tool_lookup_used=1,provider_metadata=None,quality_flags=[],common_diagnostic_flags=[],draft='draft '+arm,eligible_for_human_review=True))
        return cases,rows
    def test_blind_no_arm_and_blank_labels(self):
        cases,rows=self.fixture();blind,key=c.blinded(rows,cases)
        self.assertEqual(len(blind),4);self.assertTrue(all('arm' not in r and r['label']=='' for r in blind));self.assertEqual(len(key),4)
    def test_unknown_labels_not_pass(self):
        cases,rows=self.fixture();blind,key=c.blinded(rows,cases);r=s.score(rows,{x['blind_id']:x for x in key},{x['blind_id']:x for x in blind},'live')
        self.assertIsNone(r['arms']['hybrid_v4']['human_pass_rate']);self.assertEqual(r['arms']['hybrid_v4']['joint_success_lower_rate'],0);self.assertEqual(r['arms']['hybrid_v4']['joint_success_upper_rate'],1)
    def test_scoring_detects_edited_draft(self):
        cases,rows=self.fixture();blind,key=c.blinded(rows,cases);blind[0]['draft']='edited'
        with self.assertRaises(ValueError):s.score(rows,{x['blind_id']:x for x in key},{x['blind_id']:x for x in blind},'live')
    def test_failure_retained_in_denominator(self):
        cases,rows=self.fixture();rows[-1].update(mode='api_error_fallback',eligible_for_human_review=False,draft='',review=True,latency_s=25.)
        r=c.summarize(rows,cases,'live')['arms']['hybrid_v4'];self.assertEqual(r['supported_planned'],1);self.assertEqual(r['provider_fallbacks'],1);self.assertEqual(r['eligible_drafts'],0);self.assertEqual(r['over_20s'],1)
    def test_historical_pair(self):
        a={'a':dict(predicted='routine',expected='review',live=True,label='PASS')};b={'a':dict(predicted='review',expected='review',live=True,label='PASS')};self.assertEqual(h.paired(a,b,'joint')['improved'],['a']);self.assertEqual(h.paired(a,b,'human')['improved'],[])
    def test_wilson(self):
        self.assertAlmostEqual(h.wilson(36,39)[0],.7967892883);self.assertIsNone(h.wilson(0,0))
    def test_actual_measure_routing_versions_and_nonlive(self):
        case={'id':'n01','input':'x','expected':'routine'}
        template=SimpleNamespace(predict=lambda raw:('routine','template'),draft=lambda row,label:'template',flags=lambda reply,label:[])
        fact=SimpleNamespace(CANDIDATE_PROMPT='v4',diagnostics=lambda row,route,reply:[])
        def run(raw):return dict(outputs={'component_a':{'label':'routine'},'component_b':{'reply':'offline','mode':'offline_demo'}},versions={'component_b':'model/v4' if os.environ.get('ENABLE_FACT_GUARD')=='1' else 'model/v3','bandit':'off'},review=True,cost_eur=0,tokens=0)
        pipeline=SimpleNamespace(parse_input=lambda raw:{},component_a=lambda row:{'label':'review'},run=run,PROMPT_VERSION='v3',InputProblem=ValueError)
        with patch.dict(sys.modules,{'pipeline':pipeline,'template_baseline':template,'fact_guard':fact}),patch.dict(os.environ,{},clear=False):
            self.assertEqual(c.measure(case,'hybrid_template')['route'],'review');self.assertEqual(c.measure(case,'hybrid_v4')['version'],'model/v4');self.assertFalse(c.measure(case,'hybrid_v3')['eligible_for_human_review'])
if __name__=='__main__':unittest.main()
