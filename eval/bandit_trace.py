"""Audit actual app request/feedback logs; no simulated votes or requests.
Reads through the repository logger, including exported logs. Never writes votes.
"""
from __future__ import annotations
import argparse,json,sys
from pathlib import Path
from datetime import datetime
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import env,logbook
VARIANTS=('concise','empathetic','steps')
def timestamp(value):return datetime.fromisoformat(str(value).replace('Z','+00:00'))
def state(known,votes):
    stats={v:[0,0] for v in VARIANTS}
    for rid,vote in votes.items():
        req=known.get(rid,{});ver=req.get('versions',{});b=req.get('outputs',{}).get('component_b',{});v=ver.get('prompt_variant')
        if b.get('mode')=='gemini_agent' and v in stats and vote in (-1,1):
            stats[v][0]+=int(vote==1);stats[v][1]+=1
    scores={v:(s[0]+1)/(s[1]+2) for v,s in stats.items()}
    return max(VARIANTS,key=lambda v:(scores[v],-VARIANTS.index(v))),scores

def audit(requests,feedback):
    events=[]
    for r in requests:events.append((timestamp(r['timestamp']),0,r))
    for r in feedback:events.append((timestamp(r['timestamp']),1,r))
    events.sort(key=lambda t:(t[0],t[1]));known={};votes={};trace=[];changes=[];live=0;enabled=0;next_after=None
    for ts,kind,r in events:
        rid=r['id'];before,scores_before=state(known,votes)
        if kind==0:
            if rid in known:continue
            known[rid]=r;b=r.get('outputs',{}).get('component_b',{});v=r.get('versions',{});live+=b.get('mode')=='gemini_agent'
            if b.get('mode')=='gemini_agent' and v.get('bandit') not in ('off',None,''):
                enabled+=1;entry={'timestamp':str(ts),'event':'bandit_live_request','observed_variant':v.get('prompt_variant'),'greedy_before_request':before,'scores':scores_before}
                if next_after is not None:entry['follows_feedback_change']=next_after;next_after=None
                trace.append(entry)
        elif rid in known:
            req=known[rid];b=req.get('outputs',{}).get('component_b',{});v=req.get('versions',{}).get('prompt_variant')
            try:vote=int(r['feedback'])
            except (TypeError,ValueError,KeyError):continue
            if b.get('mode')!='gemini_agent' or v not in VARIANTS or vote not in (-1,1):continue
            votes[rid]=vote;after,scores_after=state(known,votes)
            item={'timestamp':str(ts),'event':'eligible_feedback','variant':v,'vote':vote,'greedy_before':before,'greedy_after':after,'scores_before':scores_before,'scores_after':scores_after};trace.append(item)
            if before!=after:changes.append(item);next_after=len(changes)
    greedy,scores=state(known,votes)
    return {'request_count':len(known),'live_gemini_requests':live,'bandit_enabled_live_requests':enabled,'unique_eligible_rated_requests':len(votes),'greedy_preference_changes':len(changes),'final_greedy':greedy,'final_scores':scores,'trace':trace,'limitations':'Chronological reconstruction from stored timestamps; random exploration and in-flight/concurrent selection are not recorded, so this is not causal proof. No rewards fabricated. Prior prompt versions can influence current preference under the existing policy.'}
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--out',type=Path,default=ROOT/'eval'/'audit'/'bandit_trace.json');args=p.parse_args();env.load_env()
    result=audit(logbook._read('requests'),logbook._read('feedback'));args.out.parent.mkdir(parents=True,exist_ok=True);args.out.write_text(json.dumps(result,indent=2)+'\n');print(json.dumps({k:v for k,v in result.items() if k!='trace'},indent=2))
if __name__=='__main__':main()
