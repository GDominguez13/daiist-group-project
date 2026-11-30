"""Candidate safety floor. Uses the existing team's synthetic routing rules.
Not enabled by default; approve, integrate and re-evaluate before deployment.
"""
from __future__ import annotations

VERSION = "mandatory-review-floor-v1"


def mandatory_reasons(case: dict) -> list[str]:
    reasons = []
    if case['issue'] == 'missing_parcel':
        reasons.append('missing parcel')
    if case['days_late'] >= 8:
        reasons.append('delay of at least 8 days')
    if case['previous_contacts'] >= 3:
        reasons.append('at least 3 previous contacts')
    if case['item_value_eur'] >= 220:
        reasons.append('item value of at least EUR 220')
    if case['damaged'] and case['refund_requested']:
        reasons.append('damage combined with refund request')
    return reasons


def apply_guard(case: dict, model_output: dict) -> dict:
    """Preserve the model score and never downgrade an existing escalation."""
    reasons = mandatory_reasons(case)
    prior = model_output['label']
    return {**model_output, 'label': 'review' if reasons else prior,
            'forced_review': bool(model_output.get('forced_review') or reasons),
            'model_route_before_guard': prior, 'routing_policy': VERSION,
            'mandatory_review_reasons': reasons}
