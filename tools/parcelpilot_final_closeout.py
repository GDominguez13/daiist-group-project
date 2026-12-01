#!/usr/bin/env python3
"""Final documentation cleanup and optional real human timing-quality assessment.
Run from the root of the latest ParcelPilot checkout. No API calls or generated votes.
"""
import argparse, csv, json, hashlib, math, sys, re
from pathlib import Path
ROOT=Path.cwd(); E=ROOT/'eval'; A=E/'audit'; S=E/'sprint'
sys.path[:0]=[str(ROOT),str(ROOT/'tools')]

def read(p):
    with p.open(newline='',encoding='utf-8-sig') as f: return list(csv.DictReader(f))
def write(p,rows):
    with p.open('w',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
def save(p,x): p.write_text(json.dumps(x,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def rows_for_review():
    import pipeline
    cases={x['id']:x for x in read(E/'cases.csv')}
    result=[]
    for r in read(A/'timing_blind_review.csv'):
        case=cases[r['case_id']]; issue=pipeline.parse_input(case['input'])['issue']
        result.append({'review_id':r['review_id'],'case_id':r['case_id'],'case_facts':case['input'],'policy':pipeline.POLICIES[issue], 'review_next_step':pipeline.REVIEW_NEXT_STEPS[issue], 'final_route':r['final_route'],'final_reply':r['final_reply'],'label':'','comment':''})
    if len(result)!=20 or len({r['review_id'] for r in result})!=20: raise ValueError('Expected 20 unique original replies; do not regenerate or change study.')
    return result

def prepare():
    import evidence_sprint as helper
    helper.OUT=A
    rows=rows_for_review()
    if (A/'timing_final_blank.csv').exists():
        if read(A/'timing_final_blank.csv')!=rows: raise ValueError('Existing frozen review differs; inspect instead of overwriting.')
    if not (A/'timing_final_review.html').exists():
        helper.worksheet('timing_final',rows,['PASS','FAIL','unsure'],helper.RUBRIC+' '+helper.RULES+' You are the third reviewer of final human-written/edited replies. Do not look at workflow, participants or timings. Use the same criteria for all cases; consider stated uncertainty and handoff policy. Provide a brief reason for FAIL where possible. Do not use AI to choose labels.')
    print('Share ONLY eval/audit/timing_final_review.html with a human reviewer who did not take part in timing. Export timing_final_labels.csv.')

def quality(path,reviewer):
    if not reviewer.strip() or reviewer.strip().lower() in {'alejandra','emilia','ai','chatgpt','claude'}: raise ValueError('Use the actual third human reviewer name, not either participant or AI.')
    original=read(A/'timing_blind_review.csv'); expected=rows_for_review(); incoming=read(path)
    if read(A/'timing_final_blank.csv')!=expected: raise ValueError('Frozen worksheet changed')
    labels={r['review_id']:r for r in incoming}
    if len(incoming)!=20 or len(labels)!=20 or set(labels)!={r['review_id'] for r in expected}: raise ValueError('IDs differ')
    for r in expected:
        x=labels[r['review_id']]
        if any(x.get(k)!=v for k,v in r.items() if k not in ('label','comment')): raise ValueError('Case or reply changed: '+r['review_id'])
        if x['label'] not in ('PASS','FAIL'): raise ValueError('All 20 replies require genuine PASS/FAIL; do not guess if unsure.')
    key={r['review_id']:r['workflow'] for r in read(A/'timing_review_key.csv')}
    # Match the hidden key to the original participant records, not just row IDs.
    observations={(r['case_id'],r['workflow']):r for f in ('timing_A.csv','timing_B.csv') for r in read(A/f)}
    pairs={}; metrics={}
    for r in original:
        i=r['review_id']; x=labels[i]; mode=key[i]; obs=observations[(r['case_id'],mode)]
        if any(obs[k]!=r[k] for k in ('final_route','final_reply')): raise ValueError('Key does not match saved original observation')
        if r['label'] and r['label']!=x['label']: raise ValueError('Existing label differs: '+i)
        r['label']=x['label'];r['comment']=x['comment'];pairs.setdefault(r['case_id'],{})[mode]=x['label']
    if len(pairs)!=10 or any(set(p)!={'manual','assisted'} for p in pairs.values()):raise ValueError('Expected ten complete matched pairs')
    for mode in ('manual','assisted'):
        n=sum(p[mode]=='PASS' for p in pairs.values()); metrics[mode]={'pass':n,'rated':10,'rate':n/10}
    mo=sum(p['manual']=='PASS' and p['assisted']=='FAIL' for p in pairs.values()); ao=sum(p['assisted']=='PASS' and p['manual']=='FAIL' for p in pairs.values()); n=mo+ao
    p=min(1.,2*sum(math.comb(n,k) for k in range(min(mo,ao)+1))/2**n)
    result={'reviewer':reviewer.strip(),'source':'Third team member human labels, workflow hidden; team must verify authorship','manual':metrics['manual'],'assisted':metrics['assisted'],'pairs':10,'manual_only_pass':mo,'assisted_only_pass':ao,'both_pass':sum(all(v=='PASS' for v in x.values()) for x in pairs.values()),'both_fail':sum(all(v=='FAIL' for v in x.values()) for x in pairs.values()),'exact_paired_mcnemar_p':p,'limitations':'Small fictional sample, one quality rater, wording may reveal workflow, no real customer outcomes. Does not establish equivalence or causal effect.'}
    write(A/'timing_blind_review.csv',original);write(A/'timing_final_labels.csv',incoming);save(A/'timing_quality_summary.json',result)
    print(json.dumps(result,indent=2)); return result

def cleanup(q=None):
    changed=[]
    def edit(path,fn):
        old=path.read_text(encoding='utf-8');new=fn(old)
        if new!=old:path.write_text(new,encoding='utf-8');changed.append(str(path.relative_to(ROOT)))
    def report(s):
        s=s.replace('- **Audited implementation:** the `final` tag; the tests and release checks were re-run on the final code on 1 December 2026','- **Audited implementation:** merged evaluation sprint (PR #33); local offline rehearsal passed on 1 December 2026. The submission revision is identified by the team-approved `final` tag.')
        s=s.replace('On the final code, the 86 unit tests and the full rehearsal with the report check passed again, run with AI assistance in offline demo mode.', 'At that earlier stage, 86 unit tests and the full rehearsal passed. After the interface changes and comparative sprint, 110/110 unit tests and all nine offline release stages passed locally. The [post-merge CI for PR #33](https://github.com/GDominguez13/daiist-group-project/actions/runs/46747555934) also passed the unit, drift, local HTTP and routing-invariant checks. These are offline checks, not a new hosted verification.')
        s=s.replace('a first draft is always ready','a first draft is available when generation succeeds (provider failures require staff handling)')
        s=s.replace('which is the range where the real pass rate probably lies','which quantifies sampling uncertainty under binomial assumptions, not population generalizability')
        s=s.replace('with templates, someone has to write and maintain a sentence by hand for every combination of the six fields, and a new policy means changing code. The Gemini agent writes the reply from the facts of the case and the policy it looks up, so a policy change only means editing the policy text.', 'the Gemini agent may offer more flexible wording from retrieved policy text. Both templates and prompts require maintenance and validation after policy changes; any maintenance advantage is a hypothesis, not a measured result.')
        if q:
            a,b=q['manual']['pass'],q['assisted']['pass']; line=f'The third human reviewer ({q["reviewer"]}) rated all 20 final replies with workflow identities hidden: manual {a}/10 PASS, assisted {b}/10 PASS (exact paired McNemar p = {q["exact_paired_mcnemar_p"]:.3g}). This small study does not establish equivalent quality. See [`eval/audit/timing_quality_summary.json`](eval/audit/timing_quality_summary.json).'
            s=s.replace('the reply quality of the 20 final replies still has to be rated blind by a third team member ([`eval/audit/timing_blind_review.csv`](eval/audit/timing_blind_review.csv); the key is in `timing_review_key.csv`).','one third team member rated the final replies with workflow hidden. '+line)
            s=s.replace('quality comparison pending blind rating',f'blind final-reply approval: manual {a}/10, assisted {b}/10')
            if '| Blind final-reply quality |' not in s:
                s=s.replace('| Correct final route | 10/10 | 10/10 |','| Correct final route | 10/10 | 10/10 |\n| Blind final-reply quality | '+f'{a}/10 PASS | {b}/10 PASS |')
        return s
    def index(s):
        s=s.replace('Manual handling and template comparisons; time and wage assumptions, not measured labour savings.', 'Measured counterbalanced timing: 77.0 s manual vs 88.7 s assisted; monthly volumes and wages are assumptions, not observed savings. See [paired timings](eval/audit/timing_paired.csv).')
        s=s.replace('A small held-out check (15 new cases, 13/15 human PASS)', 'A small held-out check (15 new cases, first rater 13/15 PASS, second 12/15; agreement 14/15, kappa 0.76)')
        s=s.replace('Optional v4 factual checks, joint-window calibration and adaptive style', 'Optional v4 and post-draft factual checks, joint-window calibration and adaptive style')
        if q and 'timing_quality_summary.json' not in s:s+='\n- [Blind final-reply quality](eval/audit/timing_quality_summary.json) and [human ratings](eval/audit/timing_blind_review.csv).\n'
        return s
    def findings(s):
        s=s.replace('if the audit script is included at that path','') .replace('`  .','`.').replace('` .','`.')
        start='The separate human timing study must be incorporated using its actual methodology'
        if start in s:
            pos=s.index(start);s=s[:pos]+'The counterbalanced timing study is complete: two participants, ten matched fictional cases, mean manual handling 77.0 s versus 88.7 s assisted, and medians 63.0 versus 70.8 s. The assisted workflow was faster in four of ten pairs; all ten assisted generations were live. Excluding the documented interrupted n21 observation gives 82.2 versus 74.9 s. The full sample is primary; the exclusion is sensitivity only. At assumed 6,000 cases/month and EUR 18/hour, the report projects about EUR 353 additional monthly cost for assistance including estimated API cost, not observed commercial losses. See [the main report](../../REPORT.md) and [paired observations](../audit/timing_paired.csv). Final-reply quality has not yet been blindly rated. The study does not establish time savings or generalize to real agents. No additional RL bonus evidence is claimed here.\n'
        if q:s=s.replace('Final-reply quality has not yet been blindly rated.',f'The third human reviewer rated all 20 final replies with workflow hidden: manual {q["manual"]["pass"]}/10 PASS, assisted {q["assisted"]["pass"]}/10 PASS; see [quality summary](../audit/timing_quality_summary.json).')
        s=s.replace('subject to handling-time and quality measurements','subject to further representative handling-time and quality validation')
        return s
    def contrib(s):
        line='| 2026-12-01 | Gonzalo | Integrated and ran the AI-assisted comparative evidence sprint (PR #33): 24 routing and 24 draft judgments supplied by team reviewers, 60 human-labelled fictional training cases, candidate and failure audit, optional factual safeguard, 110 unit tests and full offline release rehearsal. Actual reviewer identities should be confirmed by the team. |'
        if 'comparative evidence sprint (PR #33)' not in s:s=s.rstrip()+'\n'+line+'\n'
        if q and 'Third blind timing-quality review' not in s:s=s.rstrip()+f'\n| 2026-12-01 | {q["reviewer"]} | Third blind timing-quality review: personally rated all 20 saved final replies without workflow identities; AI-assisted worksheet and scoring. |\n'
        return s
    for p,fn in [(ROOT/'REPORT.md',report),(ROOT/'EVIDENCE_INDEX.md',index),(S/'FINDINGS.md',findings),(ROOT/'CONTRIBUTIONS.md',contrib)]:edit(p,fn)
    print('Updated:',', '.join(changed) or 'already up to date')
    print('Team must confirm actual contributions (including TBF rows and reviewer names), final report decisions and tag. No fabricated contributions.')

def rl():
    path=S/'bandit_final_attempt.json'
    data=json.loads(path.read_text(encoding='utf-8'))
    if data.get('source')!='actual app logs, no simulated rewards' or data.get('snapshot_or_selection_mismatches')!=0: raise ValueError('Not a clean actual-log audit')
    events={x['sequence']:x for x in data.get('decisions',[])}; transitions=data.get('verified_preference_changes_followed_by_exploitation',[])
    if not transitions:
        print('No qualifying transition. Keep the existing no-bonus conclusion.'); return
    t=transitions[0]; old=events[t['from_sequence']]; new=events[t['to_sequence']]
    if not all(x.get('verified') and x.get('strategy')=='exploit' and x['selected']==x['greedy'] for x in (old,new)) or old['scope']!=new['scope'] or old['selected']==new['selected'] or not t.get('feedback_changed') or not t.get('prior_exploitation_observed'): raise ValueError('Transition audit mismatch')
    if not set([old['selected'],new['selected']])<={'concise','empathetic','steps'}:raise ValueError('Unexpected style')
    note=(f"**Additional actual-log demonstration.** In a local team session, the read-only audit reconstructed {data['live_adaptive_decisions']} live adaptive decisions, {data['rated_adaptive_requests']} rated requests and {data['verified_reward_update_events']} verified reward updates, with zero selection mismatches. "
          f"The audit observed {len(transitions)} feedback-driven exploitation transition(s): for example, decision {old['sequence']} exploited {old['selected']} and decision {new['sequence']} exploited {new['selected']} after changed feedback in the same model/prompt scope. The new decision used {new['eligible_ratings_at_selection']} prior eligible ratings. See [`eval/sprint/bandit_final_attempt.json`](eval/sprint/bandit_final_attempt.json). "
          "This session may overlap the earlier pilot, so counts must not be added. Team feedback on fictional cases is not independent customer evidence or proof of quality improvement. Warm-up and simulated rewards do not count as real transitions. The demo must show the actual style/feedback loop and the team must confirm the authenticity of votes. Default evaluated configuration remains fixed v3, bandit off. The trace supports the closed-loop bonus requirement, subject to instructor assessment.")
    p=ROOT/'REPORT.md';s=p.read_text();marker='**Additional actual-log demonstration.**'
    if marker in s:
        s=re.sub(r'\*\*Additional actual-log demonstration\.\*\*.*?(?=\n\n## 9\.)',note+'\n',s,flags=re.S)
    else:
        s=s.replace('This is why we do not claim the bonus.','This initial session did not establish the bonus.')
        s=s.replace('## 9. Reproducibility, deployment and submission',note+'\n\n## 9. Reproducibility, deployment and submission',1)
    p.write_text(s)
    p=ROOT/'EVIDENCE_INDEX.md';s=p.read_text();link='[Additional actual-log adaptive trace](eval/sprint/bandit_final_attempt.json)'
    if link not in s:p.write_text(s+'\n- '+link+': verified feedback-driven exploitation transition; no claim of quality improvement.\n')
    p=S/'FINDINGS.md';s=p.read_text();s=s.replace('No additional RL bonus evidence is claimed here.','A separate actual-log adaptive continuation is documented in [the main report](../../REPORT.md) and [the new audit](bandit_final_attempt.json).');p.write_text(s)
    print('Recorded verified transition:',old['selected'],'->',new['selected']); print('Review report and demonstrate actual style changes; instructor determines bonus.')

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('action',choices=['prepare','docs','score','rl']);p.add_argument('--labels',type=Path);p.add_argument('--reviewer',default='');a=p.parse_args()
    if not (ROOT/'REPORT.md').is_file() or not (S/'FINDINGS.md').is_file():raise SystemExit('Run from latest merged ParcelPilot repository root.')
    if a.action=='prepare':prepare()
    elif a.action=='rl':rl()
    elif a.action=='docs':cleanup(json.loads((A/'timing_quality_summary.json').read_text()) if (A/'timing_quality_summary.json').exists() else None)
    else:
        if not a.labels:p.error('score requires --labels and actual --reviewer')
        q=quality(a.labels,a.reviewer);cleanup(q)
if __name__=='__main__':main()
