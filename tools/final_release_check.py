"""Offline release rehearsal with isolated logs and temporary audit outputs.
No external API calls, no fabricated feedback; never rewrites saved experiments.
"""
import argparse, csv, hashlib, json, math, os, re, subprocess, sys, tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'eval')]
from release_report import require_deployment


def read(path):return json.loads(Path(path).read_text(encoding='utf-8'))
def digest(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def require(condition,reason):
    if not condition:raise ValueError(reason)


def saved_evidence():
    from analyze_live_evidence import analyze
    from historical_tradeoffs import audit,load
    base=ROOT/'eval';a=base/'audit';run=base/'controlled_runs/live-four-arm'
    result,_=analyze(run,a/'live_four_arm/ai_review.csv')
    original=read(a/'live_four_arm/analysis.json')
    # Genuine human labels may be added later; the original operational/AI metrics must not change.
    for k in ('manifest_sha256','complete_checkpoints','reviewable_drafts','arms','paired_live','fallback_replay','paired_ai_ratings','identical_template_pairs'):
        require(result[k]==original[k],'Controlled study differs: '+k)
    hist=audit(load(base/'runs/v2'),load(base/'runs/v3'))
    for k,expected in [('v2',(24,41,28)),('v3',(36,45,42))]:
        m=hist[k]['overall'];require((m['human_pass'],m['route_correct'],m['joint_correct'])==expected,'Historical metrics differ: '+k)
    proof=read(a/'deployment_evidence.json');require_deployment(proof)
    bandit=read(a/'bandit_v2_real_evidence.json')
    require(bandit['source']=='actual app logs, no simulated rewards' and (bandit['live_v2_bandit_decisions'],bandit['rated_v2_live_requests'],bandit['snapshot_or_selection_mismatches'])==(11,10,0),'Original RL evidence differs')
    pilot_path=a/'bandit_pilot_evidence.json'
    pilot=read(pilot_path) if pilot_path.exists() else None
    if pilot:require(pilot['source']=='actual app logs, no simulated rewards' and pilot['snapshot_or_selection_mismatches']==0,'Pilot audit has mismatches')
    return {'historical_human_pass_v3':36,'historical_joint_v3':42,'four_arm_checkpoints':184,'separate_ai_assessments':137,'original_bandit_live':11,'original_bandit_rated':10,'pilot_evidence_present':pilot is not None,'pilot_verified_transitions':len(pilot['verified_preference_changes_followed_by_exploitation']) if pilot else 0,'saved_deployment_evidence_valid':True,'saved_deployment_sha256':digest(a/'deployment_evidence.json'),'limitation':'Checks committed aggregate evidence and replays saved experiments; does not itself reach Render, Gemini, PostgreSQL or authenticate ratings.'}


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--full',action='store_true',help='Also rerun joint calibration and bandit simulation in a temp directory');p.add_argument('--out',type=Path,help='Optional aggregate local receipt; no secrets or raw logs');p.add_argument('--require-report',action='store_true',help='Require adopted report, confirmed metadata and real URL');a=p.parse_args()
    if a.require_report:
        report=(ROOT/'REPORT.md').read_text(encoding='utf-8')
        require('- **App URL**: https://parcelpilot-daiist.onrender.com' in report and '## Executive summary' in report and '[Blackboard team name]' not in report and '[section]' not in report,'Official report not adopted or metadata incomplete')
        require('[Confirm any reused assignment code' not in report,'Code reuse attribution missing')
        contrib=(ROOT/'CONTRIBUTIONS.md').read_text(encoding='utf-8')
        require('| | | |' not in contrib,'Complete actual team member rows or remove unused rows before submission')
    receipt=saved_evidence()
    with tempfile.TemporaryDirectory(prefix='parcelpilot-final-') as tmp:
        t=Path(tmp);env=dict(os.environ,DEMO_MODE='1',ENABLE_BANDIT='0',ENABLE_FACT_GUARD='0',GEMINI_TRANSACTION_BUDGET_S='0',DRIFT_POLICY='legacy',BANDIT_MIN_LIVE_PER_STYLE='0',LOG_DIR=str(t/'logs'))
        steps=[]
        def run(name,*args,capture=False):
            print('\n>>> '+name,flush=True)
            result=subprocess.run([sys.executable,*args],cwd=ROOT,env=env,check=True,text=True,capture_output=capture)
            if capture:
                print(result.stdout);print(result.stderr,file=sys.stderr)
                match=re.search(r'Ran (\d+) tests? in ',result.stderr+result.stdout)
                require(match is not None,'Could not parse unit-test count');receipt['unit_tests_passed']=int(match.group(1))
            steps.append(name)
        run('unit tests','-m','unittest','discover','-s','tests','-v',capture=True)
        run('official normal/shifted drift demo','main.py','drift-demo')
        run('actual local Gradio /run integration','tools/check_app_http.py')
        run('synthetic invariant grid','eval/routing_invariants.py','--out',str(t/'routing.json'))
        run('historical v3 audit','eval/submission_audit.py','--run','v3','--out',str(t/'historical'))
        run('deterministic comparator','eval/template_baseline.py','--out',str(t/'baseline'))
        run('factual diagnostic replay','eval/fact_guard_audit.py','--out',str(t/'facts'))
        v3=read(t/'historical/v3_audit.json');require((v3['human_passes'],v3['joint_confirmed_success'],v3['actual_supported_final_review'])==(36,42,13),'v3 audit mismatch')
        b=read(t/'baseline/template_baseline_summary.json');require((b['routing_correct'],b['supported'],b['required_reviews_detected'])==(46,39,12),'Baseline mismatch')
        f=next(x for x in read(t/'facts/fact_guard_replay.json')['runs'] if x['run']=='v3');require((f['candidate_flagged_fail'],f['candidate_flagged_pass'],f['additional_routine_reviews'])==(3,0,2),'Factual replay mismatch')
        if a.full:
            run('joint drift calibration (88,500 resampling windows)','eval/calibrate_joint_drift.py','--out',str(t/'calibration'),'--manifest',str(t/'thresholds.json'))
            new,old=read(t/'thresholds.json'),read(ROOT/'monitoring/joint_thresholds.json')
            nm,om=new.pop('multipliers'),old.pop('multipliers')
            require(new==old and nm.keys()==om.keys() and all(math.isclose(nm[k],om[k],abs_tol=1e-10,rel_tol=1e-10) for k in nm),'Calibrated manifest differs')
            run('bandit simulation (simulated feedback only)','eval/bandit_simulation.py','--out',str(t/'bandit.csv'))
            with (t/'bandit.csv').open(newline='') as f1,(ROOT/'eval/audit/bandit_simulation.csv').open(newline='') as f2:require(list(csv.DictReader(f1))==list(csv.DictReader(f2)),'Simulation differs')
        receipt['offline_steps_passed']=steps
    receipt['report_required']=a.require_report
    if a.out:
        a.out.parent.mkdir(parents=True,exist_ok=True);a.out.write_text(json.dumps(receipt,indent=2)+'\n')
    print('\nOFFLINE FINAL RELEASE CHECK PASSED\n'+json.dumps(receipt,indent=2))
    print('Saved production evidence verified for internal consistency; this run made no new live verification or user-feedback claim.')
if __name__=='__main__':main()
