"""One-command offline quality/reliability release verification."""
from pathlib import Path
import json,os,subprocess,sys
ROOT=Path(__file__).resolve().parents[1]

def main():
    env=dict(os.environ,DEMO_MODE='1',ENABLE_BANDIT='0',ENABLE_FACT_GUARD='0',GEMINI_TRANSACTION_BUDGET_S='0',DRIFT_POLICY='legacy')
    def run(*args,settings=None):
        print('\n>>>',' '.join(args),flush=True);subprocess.run([sys.executable,*args],cwd=ROOT,env=dict(env,**(settings or {})),check=True)
    run('tools/run_release_checks.py')
    run('eval/fact_guard_audit.py')
    audit=json.loads((ROOT/'eval/audit/fact_guard_replay.json').read_text());v3=next(x for x in audit['runs'] if x['run']=='v3');v2=next(x for x in audit['runs'] if x['run']=='v2')
    assert (v3['candidate_flagged_fail'],v3['candidate_flagged_pass'],v3['additional_routine_reviews'])==(3,0,2),'Historical v3 candidate diagnostic replay differs; investigate rather than changing evidence.'
    assert (v2['candidate_flagged_fail'],v2['candidate_flagged_pass'])==(3,0),'Historical v2 candidate diagnostic replay differs.'
    run('eval/calibrate_joint_drift.py')
    run('main.py','drift-demo',settings={'DRIFT_POLICY':'joint-psi-bootstrap-v1'})
    run('tools/check_app_http.py')
    print('\nQUALITY RELEASE CHECKS PASSED. No new live Gemini, production deployment, human labels or feedback claim.')
if __name__=='__main__':main()
