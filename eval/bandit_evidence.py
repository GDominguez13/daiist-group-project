"""Read-only evidence from actual app logs. No invented user votes.
Usage: uv run python eval/bandit_evidence.py [--out path]
Outputs aggregate counts and sequence numbers, never request IDs or draft text.
"""
from __future__ import annotations
import argparse, json, sys
from pathlib import Path
from datetime import datetime
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from bandit_policy import VARIANTS, VERSION, eligible, summarize, vote_value

def time_of(value): return datetime.fromisoformat(str(value).replace('Z','+00:00'))

def audit(requests, feedback):
    # Deduplicate the same request exported to more than one log file.
    known={r['id']:r for r in requests}; votes={}
    for r in sorted(feedback,key=lambda x:time_of(x['timestamp'])):
        v=vote_value(r.get('feedback'))
        if r['id'] in known and v is not None: votes.setdefault(r['id'],[]).append((time_of(r['timestamp']),v))
    decisions=[]; transitions=[]; last={}; eligible_rated=set(); skipped=0; mismatches=0
    for r in sorted(known.values(),key=lambda x:time_of(x['timestamp'])):
        d=r.get('bandit_decision') or {}
        if d.get('policy_version') != VERSION:continue
        scope=d['scope']; key=tuple(sorted(scope.items()))
        if not eligible(r,scope):skipped+=1;continue
        t=time_of(d['selected_at']); past=[]
        for rid,req in known.items():
            if not eligible(req,scope) or time_of(req['timestamp'])>t:continue
            v=[value for stamp,value in votes.get(rid,[]) if stamp<=t]
            past.append(dict(req,feedback=v[-1] if v else None))
            if v:eligible_rated.add(rid)
        counts,greedy=summarize(past,scope)
        recorded=d['counts']; matches=counts==recorded and greedy==d['greedy'] and d['source']=='logs'
        consistent=d['selected']==r['versions'].get('prompt_variant') and (d['strategy']!='exploit' or d['selected']==d['greedy'])
        mismatches+=not (matches and consistent)
        n=sum(c['rated'] for c in recorded.values()); event={'sequence':len(decisions)+1,'scope':scope,'selected':d['selected'],'greedy':d['greedy'],'strategy':d['strategy'],'selection_probability':d['selection_probability'],'eligible_ratings_at_selection':n,'scores':{v:recorded[v]['score'] for v in VARIANTS},'snapshot_matches_predecision_logs':matches,'selection_consistent':consistent}
        prior=last.get(key)
        # Strong evidence: two observed exploitation choices, changed preference, both snapshots
        # agree with logged feedback, and the later request contains at least one rated case.
        if prior and prior['greedy']!=event['greedy']:
            if all(x['snapshot_matches_predecision_logs'] and x['selection_consistent'] for x in (prior,event)) and n and event['strategy']=='exploit':
                transitions.append({'from_sequence':prior['sequence'],'to_sequence':event['sequence'],'old_preference':prior['greedy'],'new_preference':event['greedy'],'new_observed_style':event['selected'],'ratings_at_new_decision':n,'prior_exploitation_observed':prior['strategy']=='exploit'})
        last[key]=event;decisions.append(event)
    final_rated=sum(bool(votes.get(rid)) and eligible(req,(req.get('bandit_decision') or {}).get('scope',{})) for rid,req in known.items() if (req.get('bandit_decision') or {}).get('policy_version')==VERSION)
    return {'source':'actual app logs, no simulated rewards','unique_logged_requests':len(known),'live_v2_bandit_decisions':len(decisions),'eligible_prior_rated_requests':len(eligible_rated),'rated_v2_live_requests':final_rated,'non_live_v2_decisions_excluded':skipped,'snapshot_or_selection_mismatches':mismatches,'verified_preference_changes_followed_by_exploitation':transitions,'decisions':decisions,'limitations':['Ratings are user preferences, not independent correctness.','Snapshots can disagree if logs were exported incompletely or feedback arrived concurrently.','A change of style demonstrates adaptation, not improved quality or causal business value.']}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--out',type=Path,default=ROOT/'eval'/'audit'/'bandit_v2_real_evidence.json');a=p.parse_args()
    import env,logbook
    env.load_env(); result=audit(logbook._read('requests'),logbook._read('feedback'));a.out.parent.mkdir(parents=True,exist_ok=True);a.out.write_text(json.dumps(result,indent=2)+'\n');print(json.dumps({k:v for k,v in result.items() if k!='decisions'},indent=2))
if __name__=='__main__':main()
