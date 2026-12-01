import unittest
import fact_guard as f

class FactGuardTests(unittest.TestCase):
    def row(self,issue='late_delivery',days=4,contacts=1,damaged=0,refund=0):
        return {'issue':issue,'days_late':days,'previous_contacts':contacts,'damaged':damaged,'refund_requested':refund,'item_value_eur':35.0}
    def test_previous_and_current_counts(self):
        row=self.row(contacts=5)
        self.assertIn('current_contact_ordinal_mismatch', f.diagnostics(row,'review','This is your fifth time contacting us.'))
        self.assertEqual(f.diagnostics(row,'review','You have already contacted us five times. This is your sixth contact.'),[])
        self.assertIn('previous_contact_count_mismatch',f.diagnostics(row,'review','You already contacted us twice.'))
    def test_numeric_delay_and_followup(self):
        row=self.row(days=4)
        self.assertIn('delay_count_mismatch',f.diagnostics(row,'routine','Your parcel is 5 days late.'))
        self.assertEqual(f.diagnostics(row,'routine','Your parcel is four days past its expected delivery date. Reply if it has not arrived within three working days.'),[])
    def test_damage_ambiguity(self):
        row=self.row('damaged_item',days=0)
        self.assertIn('unestablished_damage_detail',f.diagnostics(row,'routine','The packaging for your delivery arrived damaged.'))
        self.assertEqual(f.diagnostics(row,'routine','We are sorry about the reported delivery issue. Keep the item and packaging.'),[])
        self.assertEqual(f.diagnostics(row,'routine','The item is not marked damaged.'),[])
    def test_return_requires_receipt_confirmation(self):
        row=self.row('refund_request',days=2,refund=1)
        self.assertIn('return_before_receipt_confirmed',f.diagnostics(row,'routine','You can start a return from your order page.'))
        self.assertEqual(f.diagnostics(row,'routine','If you have received the item, start a return. Otherwise follow tracking.'),[])
        self.assertEqual(f.diagnostics(row,'review','Do not start a return yet.'),[])
    def test_refund_decision_distinguished_from_promise(self):
        row=self.row('refund_request',days=0,refund=1)
        self.assertIn('possible_refund_promise',f.diagnostics(row,'routine','The refund will be processed.'))
        self.assertEqual(f.diagnostics(row,'routine','The refund decision will be processed according to policy.'),[])
    def test_prompt_facts(self):
        s=' '.join(f.safe_facts(self.row('refund_request',contacts=5,refund=1)))
        for phrase in ('before this message: 5','total is 6','Delivery receipt is unknown','Do not infer damage'):self.assertIn(phrase,s)
