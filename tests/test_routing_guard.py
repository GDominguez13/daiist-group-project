import unittest
from routing_guard import mandatory_reasons,apply_guard

class TestRoutingGuard(unittest.TestCase):
    def setUp(self):
        self.case=dict(issue='late_delivery',days_late=0,previous_contacts=0,item_value_eur=20,damaged=0,refund_requested=0)
        self.model=dict(label='routine',review_probability=.12,forced_review=False)
    def test_exact_boundaries(self):
        for field,below,at in [('days_late',7,8),('previous_contacts',2,3),('item_value_eur',219.99,220)]:
            with self.subTest(field=field):
                self.assertFalse(mandatory_reasons(self.case|{field:below}))
                self.assertTrue(mandatory_reasons(self.case|{field:at}))
    def test_interaction(self):
        self.assertFalse(mandatory_reasons(self.case|{'damaged':1}))
        self.assertFalse(mandatory_reasons(self.case|{'refund_requested':1}))
        self.assertTrue(mandatory_reasons(self.case|{'damaged':1,'refund_requested':1}))
    def test_missing(self):
        self.assertEqual(apply_guard(self.case|{'issue':'missing_parcel'},self.model)['label'],'review')
    def test_preserves_model_score_and_escalation(self):
        result=apply_guard(self.case|{'days_late':8},self.model)
        self.assertEqual(result['label'],'review');self.assertEqual(result['review_probability'],.12)
        self.assertEqual(result['model_route_before_guard'],'routine');self.assertFalse(self.model['forced_review'])
        self.assertEqual(apply_guard(self.case,self.model|{'label':'review'})['label'],'review')
if __name__=='__main__':unittest.main()
