"""Read-only reconstruction of original v2 and optional balanced pilot decisions.
Does not invent ratings, send requests, or export request IDs/draft text. Warm-up
choices are not evidence of feedback-driven style changes. Preserve v2 evidence.
"""
from __future__ import annotations
import argparse, collections, json, math, sys
from datetime import datetime
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from bandit_policy import VARIANTS, VERSION, eligible, summarize, vote_value
from pilot_policy import PILOT_VERSION, candidates


def stamp(value): return datetime.fromisoformat(str(value).replace('Z','+00:00'))


def valid_selection(d, counts, greedy, record):
    e = d.get('epsilon')
    if type(e) not in (int,float) or not 0 <= e <= 1: return False
    if d.get('selected') != record['versions'].get('prompt_variant') or d.get('selected') not in VARIANTS: return False
    if record['versions'].get('bandit') != d.get('policy_version'): return False
    if d.get('source') != 'logs' or d.get('greedy') != greedy or d.get('counts') != counts: return False
    target = d.get('minimum_live',0)
    if d['policy_version'] == PILOT_VERSION:
        if type(target) is not int or not 1 <= target <= 5: return False
    elif target != 0: return False
    opts = candidates(counts,target)
    strategy, selected = d.get('strategy'), d['selected']
    if opts:
        ok = strategy == 'warmup' and selected in opts; probability = 1/len(opts)
    else:
        ok = (strategy == 'exploit' and e < 1 and selected == greedy) or (strategy == 'explore' and e > 0)
        probability = e/len(VARIANTS) + ((1-e) if selected == greedy else 0)
    p = d.get('selection_probability')
    return ok and type(p) in (int,float) and math.isclose(p,probability,rel_tol=0,abs_tol=1e-12)


def audit(requests, feedback):
    known = {}
    for r in requests:
        rid = r['id']
        if rid in known and known[rid] != r: raise ValueError('Conflicting duplicate request records')
        known[rid] = r
    votes = collections.defaultdict(list)
    for f in sorted(feedback,key=lambda x:stamp(x['timestamp'])):
        val = vote_value(f.get('feedback'))
        if f['id'] in known and val is not None: votes[f['id']].append((stamp(f['timestamp']),val))
    events=[]; transitions=[]; last_exploit={}; previous={}; scopes={}; prior_rated=set(); rated_adaptive=set(); mismatches=0; skipped=0; updates=0
    for r in sorted(known.values(),key=lambda x:stamp(x['timestamp'])):
        d=r.get('bandit_decision') or {}
        if d.get('policy_version') not in (VERSION,PILOT_VERSION): continue
        scope=d['scope']; key=tuple(sorted(scope.items())); scopes[key]=scope
        if not eligible(r,scope): skipped+=1; continue
        if votes[r['id']]: rated_adaptive.add(r['id'])
        t=stamp(d['selected_at']); past=[]; reward_sig={}
        for rid,req in known.items():
            if not eligible(req,scope) or stamp(req['timestamp'])>t: continue
            vs=[v for ts,v in votes[rid] if ts<=t]
            past.append(dict(req,feedback=vs[-1] if vs else None))
            if vs: reward_sig[rid]=vs[-1]; prior_rated.add(rid)
        counts,greedy=summarize(past,scope)
        verified = valid_selection(d,counts,greedy,r)
        mismatches += not verified
        event={'sequence':len(events)+1,'scope':scope,'policy_version':d['policy_version'],'strategy':d['strategy'],
               'selected':d['selected'],'greedy':d['greedy'],'epsilon':d['epsilon'],'minimum_live':d.get('minimum_live',0),
               'selection_probability':d['selection_probability'],'eligible_ratings_at_selection':sum(c['rated'] for c in counts.values()),
               'scores':{v:counts[v]['score'] for v in VARIANTS},'counts':counts,'verified':verified}
        if verified:
            prev=previous.get(key)
            if prev and prev[0]['scores']!=event['scores'] and prev[1]!=reward_sig: updates+=1
            previous[key]=(event,reward_sig)
            if event['strategy']=='exploit':
                old=last_exploit.get(key)
                if old and old[0]['greedy']!=greedy and old[1]!=reward_sig and reward_sig:
                    transitions.append({'from_sequence':old[0]['sequence'],'to_sequence':event['sequence'],
                        'old_policy':old[0]['policy_version'],'new_policy':event['policy_version'],
                        'old_preference':old[0]['greedy'],'new_preference':greedy,'new_observed_style':event['selected'],
                        'ratings_at_new_decision':event['eligible_ratings_at_selection'],'prior_exploitation_observed':True,
                        'feedback_changed':True})
                last_exploit[key]=(event,reward_sig)
        events.append(event)
    final=[]
    for key,scope in scopes.items():
        counts,greedy=summarize([dict(r,feedback=votes[rid][-1][1] if votes[rid] else None) for rid,r in known.items()],scope)
        final.append({'scope':scope,'counts':counts,'greedy':greedy})
    return {'source':'actual app logs, no simulated rewards','unique_logged_requests':len(known),
      'live_adaptive_decisions':len(events),'rated_adaptive_requests':len(rated_adaptive),'eligible_prior_rated_requests':len(prior_rated),
      'live_decisions_by_policy':dict(collections.Counter(x['policy_version'] for x in events)),
      'live_decisions_by_style':dict(collections.Counter(x['selected'] for x in events)),
      'live_decisions_by_strategy':dict(collections.Counter(x['strategy'] for x in events)),
      'non_live_adaptive_decisions_excluded':skipped,'snapshot_or_selection_mismatches':mismatches,
      'verified_reward_update_events':updates,'verified_preference_changes_followed_by_exploitation':transitions,
      'final_rewards_by_scope':final,'decisions':events,
      'limitations':['Warm-up is exploration, not reward-driven adaptation. A transition requires two verified exploitation decisions with different greedy choices and changed prior feedback.',
      'Log reconstruction is not authenticated user identity or proof of improved quality. Votes may be selective; fixed-style history can warm-start the same scope.',
      'The original v2 session and continuation overlap when using the same log directory. Do not add their counts. No production customer inference.']}


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--out',type=Path,default=ROOT/'eval/audit/bandit_pilot_evidence.json');a=p.parse_args()
    import env,logbook
    env.load_env(); result=audit(logbook._read('requests'),logbook._read('feedback'))
    a.out.parent.mkdir(parents=True,exist_ok=True); a.out.write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({k:v for k,v in result.items() if k!='decisions'},indent=2))
    return int(result['snapshot_or_selection_mismatches']!=0)
if __name__=='__main__':raise SystemExit(main())
