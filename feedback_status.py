"""Read-only summaries of genuine feedback. No changes to the selection algorithm."""
from bandit_policy import VARIANTS, as_dict, eligible, summarize, vote_value


def find_live(records, rid):
    if not isinstance(rid, str) or not rid:
        return None
    for record in records:
        if record.get('id') == rid:
            outputs = as_dict(record.get('outputs'))
            b = as_dict(outputs.get('component_b'))
            return record if b.get('mode') == 'gemini_agent' else None
    return None


def snapshot(records, scope):
    counts, greedy = summarize(records, scope)
    return {'counts': counts, 'greedy': greedy,
            'rated': sum(c['rated'] for c in counts.values())}


def message(before, after, record, scope, enabled, value):
    saved = 'Feedback saved — helpful.' if value == 1 else 'Feedback saved — needs improvement.'
    if not eligible(record, scope):
        return saved + ' This draft belongs to another configuration; its rating does not update the current policy.'
    if not enabled:
        return saved + ' Adaptive style is off. This rating is stored for the matching configuration.'
    old, new = before['greedy'], after['greedy']
    scores = ' · '.join(f"{v}: {after['counts'][v]['score']:.3f} ({after['counts'][v]['rated']} rated)" for v in VARIANTS)
    change = f'Preference changed: {old} → {new}.' if old != new else f'Current preference: {new} (unchanged).'
    return f'{saved}\n\n{change} {after["rated"]} eligible rated requests.\n\n{scores}\n\nThe next live request normally uses the current preference; exploration can choose another style. Ratings measure helpfulness, not verified accuracy.'


def valid_vote(value):
    return type(value) is int and vote_value(value) is not None
