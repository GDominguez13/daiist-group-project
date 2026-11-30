import importlib.util
import pathlib
import unittest
P=pathlib.Path(__file__).resolve().parents[1]/'eval'/'template_baseline.py'
spec=importlib.util.spec_from_file_location('template_baseline',P); m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
def case(issue='late_delivery',days=0,contacts=0,value=10,damage=0,refund=0):
    return f'issue={issue}; days_late={days}; previous_contacts={contacts}; item_value_eur={value}; damaged={damage}; refund_requested={refund}'
class BaselineTest(unittest.TestCase):
    def test_boundaries(self):
        for a,b in [(case(days=7),case(days=8)),(case(contacts=2),case(contacts=3)),(case(value=219.99),case(value=220)),(case(damage=1),case(damage=1,refund=1)),(case(),case(issue='missing_parcel'))]:
            self.assertEqual(m.predict(a)[0],'routine'); self.assertEqual(m.predict(b)[0],'review')
    def test_rejection(self):
        for raw in ('arbitrary free text',case(days=-1),case(value=2001),case()+'; issue=late_delivery',case(issue='unsupported')):
            label,reply=m.predict(raw);self.assertEqual(label,'out_of_scope');self.assertNotIn(raw,reply)
    def test_ambiguity(self):
        self.assertIn('If you have received',m.predict(case(issue='refund_request',days=2,refund=1))[1]);self.assertNotIn('arrived damaged',m.predict(case(issue='damaged_item'))[1]);self.assertIn('already contacted us 5 times',m.predict(case(contacts=5))[1])
    def test_review_handoff(self):
        label,reply=m.predict(case(issue='missing_parcel'));self.assertEqual(label,'review');self.assertFalse(m.flags(reply,label))
    def test_cost_scenario(self):
        row=next(r for r in m.scenario_rows() if r['manual_minutes_assumed']==4 and r['routine_minutes_assumed']==.5 and r['review_share_assumed']==13/39)
        self.assertEqual(row['manual_monthly_eur'],7200);self.assertEqual(row['assisted_monthly_eur'],3002.33)
if __name__=='__main__':unittest.main()
