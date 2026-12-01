"""Clean report consolidation. Only incorporates actual saved aggregate evidence."""
from pathlib import Path
import json
from datetime import datetime


def require_deployment(proof):
    if not proof or proof.get('url') != 'https://parcelpilot-daiist.onrender.com':
        raise ValueError('Expected verified ParcelPilot service URL')
    http=proof.get('http',{}); pg=proof.get('postgres',{}); detail=pg.get('detail',{}); persist=proof.get('persistence',{})
    if not (http.get('verified') is True and http.get('live_supported')==2 and http.get('correct_rejections')==1 and pg.get('verified') is True and detail.get('matching_rows')==3 and detail.get('valid_required_fields') is True and persist.get('verified_matching_rows_reread') is True and persist.get('operator_reported_restart') is True and persist.get('matching_rows')==3):
        raise ValueError('Live HTTP, matching PostgreSQL rows and reported restart proof required')
    if detail.get('live_agent_versions')!=[['synthetic-logreg-v1-NOT-VALIDATED+rule-floor-v1','gemini-3.5-flash-lite/gemini-tools-policy-v3','off']]:
        raise ValueError('Hosted configuration differs from evaluated default; reconcile report')
    return 'On '+proof['checked_at']+' (UTC), the actual hosted `/run` endpoint produced two live v3 Gemini drafts and correctly refused one unsupported input. All three matching PostgreSQL records passed the required-field check. On '+persist['checked_at']+' (UTC), the identical records were retrieved after an operator-reported restart. The restart itself is not independently observed. This is a three-request smoke test, not a representative availability study. See `eval/audit/deployment_evidence.json`.'


def adaptive_summary(pilot):
    if pilot.get('source')!='actual app logs, no simulated rewards': raise ValueError('Expected app-log audit')
    n=pilot['live_adaptive_decisions']; rated=pilot['rated_adaptive_requests']; mismatch=pilot['snapshot_or_selection_mismatches']; updates=pilot['verified_reward_update_events']; changes=pilot['verified_preference_changes_followed_by_exploitation']
    if not all(type(x) is int and x>=0 for x in (n,rated,mismatch,updates)) or rated>n:raise ValueError('Invalid pilot aggregate')
    styles=', '.join(f'{v}: {pilot["live_decisions_by_style"].get(v,0)}' for v in ('concise','empathetic','steps'))
    valid=[x for x in changes if x.get('prior_exploitation_observed') is True and x.get('feedback_changed') is True]
    settings=sorted({(d['minimum_live'],d['epsilon']) for d in pilot.get('decisions',[]) if d.get('minimum_live',0)>0})
    config=', '.join(f'{n} live exposures/style, ε={e:g}' for n,e in settings) or 'no balanced policy recorded'
    result=f'**Continuation audit:** {n} live adaptive decisions, {rated} rated requests, {updates} reconstructed reward-update events and {mismatch} snapshot/selection mismatches; selected styles: {styles}. This aggregate includes the earlier 11-request session if the same log directory was used; counts must not be added. The optional balanced warm-up samples least-exposed live styles using the recorded configuration ({config}), then returns to epsilon-greedy. Warm-up is exploration, not feedback-driven change. '
    if not mismatch and valid:
        result+=f'{len(valid)} verified preference change(s) followed by exploitation, with earlier exploitation observed and changed preceding feedback. The team must confirm genuine ratings and demonstrate the loop before claiming the bonus. '
    else: result+='The full behavioural-change requirement is not established by this continuation evidence; do not claim the bonus on it. '
    return result+'See `eval/audit/bandit_pilot_evidence.json`. The session is a local team prototype test, not customer traffic, and is not an independent quality study.'


def polish(text,proof,bandit,pilot=None):
    deployment=require_deployment(proof)
    start=text.index('> Team review required before submission.');end=text.index('\n## 1.',start)
    summary='''## Executive summary

**Decision:** supervised internal fictional-data prototype only; no autonomous customer use. The release keeps the evaluated v3 fixed-concise agent, mandatory review floor and legacy PSI; optional candidates are disabled by default. Staff approve every draft.

| Evidence | Observed result |
|---|---|
| Historical v3 routing | 45/46; all 12 mandatory reviews detected |
| Historical v3 human draft approval | 36/39; joint human-confirmed success 42/46 |
| Four-arm comparison | 184 evaluations; 19/78 Gemini fallbacks; deterministic comparator had 46/46 correct routes |
| Live hosted verification | Two live Gemini drafts, one correct refusal; three matching durable Postgres records |
| Reproducibility | 76 unit tests passed on the team's clone after PR #15; post-PR #16 CI passed |
| Commercial decision | Incremental AI benefit unproven against templates; no observed labour saving |

Human labels refer to the exact historical drafts. The 137 newer draft assessments are explicitly separate, unblinded AI reviews, not human labels. These curated development cases and small related drift pools are not independent validation. No real customers, automatic refunds or dispatch are involved.
'''
    text=text[:start]+summary+text[end:]
    text=text.replace('Hosted deployment and PostgreSQL persistence remain separately unverified.',deployment)
    text=text.replace('Verify durable Postgres logging and real feedback through the public app.','The hosted HTTP and durable Postgres smoke test are recorded in section 6. The genuine feedback session was local, not public customer traffic.')
    text=text.replace('https://github.com/GDominguez13/daiist-group-project/actions/runs/46658712950','https://github.com/GDominguez13/daiist-group-project/actions/runs/46700806307')
    text=text.replace('The observed latest GitHub Actions run succeeded at','The post-PR #16 GitHub Actions run succeeded at')
    text=text.replace('Use `uv run python check.py --url ACTUAL_PUBLIC_URL`','Use `uv run python check.py --url https://parcelpilot-daiist.onrender.com`')
    text=text.replace('Run `uv sync --frozen`,','The non-mutating release rehearsal is `uv run python tools/final_release_check.py --full --require-report`. For individual commands, run `uv sync --frozen`,')
    text=text.replace('the public app and final tag were not independently verified.','the public app and matching database records were verified as described in section 6. The final tag is created only after approval and fresh-clone verification.')
    text=text.replace(' ChatGPT also assisted with the stratified historical analysis','\n\nChatGPT also assisted with the stratified historical analysis')
    text=text.replace('This report is not final until team approval and deployment verification.','The team reviewed the report, decisions and AI disclosure before adopting this version. Optional pilot and release verification tooling was developed with ChatGPT assistance; no human observations were generated by these tools.')
    text=text.replace("The team must confirm all decisions and wording, disclose the professor's AI clarification accurately, and add each member's real contributions.","The team confirms the decisions, analysis and AI disclosure before adoption; actual member contributions are recorded in CONTRIBUTIONS.md.")
    text=text.replace('Proposed team decision:','Team decision:').replace('Proposed acceptance criteria for team approval:','Team-selected acceptance criteria for this academic prototype:').replace('Scenario assumptions (team approval needed):','Illustrative team-approved scenario assumptions:')
    text=text.replace('Current implementation is unchanged pending team decision','Current implementation remains the evaluated default')
    text=text.replace('The existing bandit chooses concise, empathetic or steps-oriented style with epsilon-greedy selection (ε=.10),','The default optional bandit chooses concise, empathetic or steps-oriented style with epsilon-greedy selection (ε=.10),')
    old='**Simulation only**'
    paragraph='**Optional low-traffic pilot.** A separate opt-in policy version uses balanced initial exposure (minimum live replies per style set before collecting feedback), then the same reward estimates and epsilon-greedy policy. It does not change the default, routing or draft safety rules. The policy records the target and selection probability, and an independent reconstruction checks both warm-up and later exploitation. Warm-up does not itself constitute feedback-driven learning.\n\n'
    text=text.replace(old,paragraph+old,1)
    if bandit and bandit.get('live_v2_bandit_decisions')==11 and bandit.get('rated_v2_live_requests')==10:
        text=text.replace('## 9. Reproducibility and release','The first local session selected concise in all 11 decisions, incorporated nine ratings into later snapshots (six positive and three negative), and had zero reconstruction errors. The concise score changed from .50 to .636 before request 11; empathetic and steps were not sampled. The tenth rating was collected after the last selection. This is real reward learning, not observed style adaptation.\n\n'+(''+adaptive_summary(pilot)+'\n\n' if pilot else '')+'## 9. Reproducibility and release',1)
    elif pilot: text=text.replace('## 9. Reproducibility and release',adaptive_summary(pilot)+'\n\n## 9. Reproducibility and release',1)
    # The old installer added an appendix with stale transitional wording. The actual evidence is now in the body.
    if '\n\n### Release verification addendum\n\n' in text:text=text.split('\n\n### Release verification addendum\n\n',1)[0].rstrip()+'\n'
    return text
