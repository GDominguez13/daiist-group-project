"""Adopt the latest reviewed consolidation, with real team metadata and explicit approval.
No network calls. Does not tag, commit, push or invent proof.
"""
from pathlib import Path
import argparse,hashlib,json,re
ROOT=Path(__file__).resolve().parents[1]
BASE='5118c923b8fb0399f1ff318437ca0d6fdcd65a8d'
SOURCE='969bd52812f96861c42bee582519ec4921719d41'

def blob(data):return hashlib.sha1(f'blob {len(data)}\0'.encode()+data).hexdigest()
def once(text,old,new):
    if text.count(old)!=1:raise ValueError('Expected exactly one report anchor: '+old[:60])
    return text.replace(old,new,1)
def clean(value):
    value=value.strip()
    if not value or '\n' in value or '\r' in value or '[' in value or ']' in value:raise ValueError('Provide real single-line metadata')
    return value

def bandit_paragraph(evidence,context):
    if evidence.get('source')!='actual app logs, no simulated rewards':raise ValueError('Expected genuine app-log audit output')
    n=evidence['live_v2_bandit_decisions'];rated=evidence['rated_v2_live_requests'];mismatches=evidence['snapshot_or_selection_mismatches']
    transitions=[x for x in evidence['verified_preference_changes_followed_by_exploitation'] if x.get('prior_exploitation_observed') is True]
    if not all(type(v) is int and v>=0 for v in (n,rated,mismatches)) or rated>n:raise ValueError('Invalid aggregate feedback counts')
    description=f'In a team-reported {clean(context)} session, the aggregate app-log audit recorded {n} live scoped-bandit decisions, {rated} rated live bandit requests, {mismatches} snapshot/selection mismatches and {len(transitions)} preference changes with exploitation observed before and after.'
    if transitions:
        description+=' The audit supports observed adaptation from app feedback in that session; it does not demonstrate improved correctness, business value or independent customer satisfaction. The team must confirm the ratings were genuine and show the loop in the demo before claiming the bonus.'
    else:description+=' No qualifying change with exploitation before and after was established; the bonus is not claimed on this evidence.'
    return '**Actual feedback audit:** '+description+' See `eval/audit/bandit_v2_real_evidence.json`. The separate simulation is not user feedback.'

def build(text,team,section,url,reuse,proof=None,bandit=None,context=None):
    from verify_live_release import validate_url
    team,section,reuse=map(clean,(team,section,reuse));url=validate_url(url)
    text=once(text,'[Blackboard team name]',team)
    text=once(text,'[section]',section)
    text=once(text,'- **Public app:** [actual verified Render URL]','- **App URL**: '+url)
    text=once(text,'[Confirm any reused assignment code and its author, or explicitly state none.]','Reused assignment code (team-confirmed): '+reuse)
    text=text.replace('merged main `dbd8bb8981747cc60f56965d78de1ece072afbb4` (PR #13)','merged main `bd7a70ab710fcbc8570c5bb8dc33e525e300c62b` (PR #14)')
    text=text.replace('https://github.com/GDominguez13/daiist-group-project/actions/runs/46545220320','https://github.com/GDominguez13/daiist-group-project/actions/runs/46658712950')
    if bandit is not None:
        if not context:raise ValueError('Describe the actual feedback session')
        old=re.search(r'^\*\*Real-data bonus status:\*\*[^\n]*',text,re.M)
        if not old:raise ValueError('Bandit report anchor missing')
        text=once(text,old.group(),bandit_paragraph(bandit,context))
    if proof:
        if proof.get('url')!=url or not proof.get('http',{}).get('verified') or proof['http'].get('live_supported')!=2:raise ValueError('Deployment evidence does not match URL or live check')
        detail='Two supported live responses and one correct rejection were verified over hosted HTTP.'
        pg=proof.get('postgres',{})
        if pg.get('verified') and pg.get('detail',{}).get('matching_rows')==3:detail+=' All three exact request records were located in Postgres and validated.'
        else:detail+=' Matching Postgres records were not verified.'
        if proof.get('persistence',{}).get('verified_matching_rows_reread') and pg.get('verified'):detail+=' The same rows were reread after an operator-reported restart; the restart itself is not independently observed.'
        else:detail+=' Persistence across restart remains unverified.'
        text+='\n\n### Release verification addendum\n\n'+detail+' See `eval/audit/deployment_evidence.json` for the timestamped aggregate evidence. Earlier statements about unverified deployment refer to the audit preceding this check.\n'
    else:
        text+='\n\n### Release verification addendum\n\nThe listed service URL is supplied by the team; live Gemini, matching Postgres records and restart persistence are not yet established by this report.\n'
    return text

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--apply',action='store_true');p.add_argument('--team');p.add_argument('--section');p.add_argument('--url');p.add_argument('--reuse',help='Actual reused assignment code and author, or confirmed none');p.add_argument('--feedback-context',help='Actual team or user session description, only if genuine feedback audit exists');a=p.parse_args()
    report=ROOT/'REPORT.md';source=ROOT/'docs/archive/REPORT_LIVE_EVIDENCE.md'
    if blob(report.read_bytes())!=BASE or blob(source.read_bytes())!=SOURCE:raise SystemExit('Report or latest source differs from audited version. Stop; no changes made.')
    print('Latest source: docs/archive/REPORT_LIVE_EVIDENCE.md (PR14). Old report preserved until explicit approval.')
    if not a.apply:
        print('Preview only. Read the source, then run with --apply and team-confirmed metadata. No changes written.');return
    team=a.team or input('Actual Blackboard team name: ');section=a.section or input('Section: ');url=a.url or input('Actual public HTTPS app URL: ');reuse=a.reuse or input('Reused assignment code + author (or confirmed none): ')
    evidence=ROOT/'eval/audit/deployment_evidence.json';proof=json.loads(evidence.read_text()) if evidence.exists() else None
    bandit_path=ROOT/'eval/audit/bandit_v2_real_evidence.json';bandit=json.loads(bandit_path.read_text()) if bandit_path.exists() else None
    context=(a.feedback_context or input('Actual feedback session context (e.g. local team prototype test): ')) if bandit is not None else None
    text=build(source.read_text(),team,section,url,reuse,proof,bandit,context)
    from release_report import polish
    pilot_path=ROOT/"eval/audit/bandit_pilot_evidence.json"
    pilot=json.loads(pilot_path.read_text()) if pilot_path.exists() else None
    text=polish(text,proof,bandit,pilot)
    if input('Confirm the team has reviewed/approved the report, decisions and AI disclosure (type APPROVE): ').strip()!='APPROVE':raise SystemExit('Not approved. No changes written.')
    report.write_text(text,encoding='utf-8');print('Official REPORT.md updated from latest consolidation. Verify actual feedback evidence, remaining team contributions and release tag separately.')
if __name__=='__main__':main()
