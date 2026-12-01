"""Optional exposure-balanced exploration; rewards still come only from app feedback.
Default fixed/v2 behaviour is delegated unchanged. Warm-up is not a reward update.
"""
from datetime import datetime, timezone
import os, random
from bandit_policy import VARIANTS, VERSION, select, summarize

PILOT_VERSION = 'epsilon-greedy-v3-balanced-exposure'


def warmup_target(value=None):
    raw = os.environ.get('BANDIT_MIN_LIVE_PER_STYLE', '') if value is None else value
    if raw in ('', None): return 0
    if str(raw) not in ('0','1','2','3','4','5'):
        raise ValueError('BANDIT_MIN_LIVE_PER_STYLE must be an integer from 0 to 5')
    return int(raw)


def candidates(counts, target):
    least = min(counts[v]['live'] for v in VARIANTS)
    return tuple(v for v in VARIANTS if counts[v]['live'] == least) if least < target else ()


def choose(records, scope, *, enabled=False, epsilon=.1, minimum_live=0, rng=None, source='logs'):
    if not enabled or minimum_live == 0:
        return select(records, scope, enabled=enabled, epsilon=epsilon, rng=rng, source=source)
    if type(minimum_live) is not int or not 1 <= minimum_live <= 5 or not 0 <= epsilon <= 1:
        raise ValueError('Invalid pilot policy configuration')
    records = list(records)
    counts, greedy = summarize(records, scope)
    options = candidates(counts, minimum_live) if source != 'unavailable' else ()
    if options:
        rng = rng or random.SystemRandom()
        selected = rng.choice(options)
        return {'policy_version': PILOT_VERSION, 'scope': dict(scope),
                'selected_at': datetime.now(timezone.utc).isoformat(), 'source': source,
                'epsilon': epsilon, 'minimum_live': minimum_live, 'strategy': 'warmup',
                'selected': selected, 'greedy': greedy, 'selection_probability': 1/len(options),
                'counts': counts}
    result = select(records, scope, enabled=True, epsilon=epsilon, rng=rng, source=source)
    return dict(result, policy_version=PILOT_VERSION, minimum_live=minimum_live)
