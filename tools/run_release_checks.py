"""One-command offline release check; no API use, no secret/log export."""
from pathlib import Path
import json,os,subprocess,sys,tempfile
ROOT=Path(__file__).resolve().parents[1]

def main():
    with tempfile.TemporaryDirectory(prefix='parcelpilot-check-') as tmp:
        t=Path(tmp); env=dict(os.environ,DEMO_MODE='1',ENABLE_BANDIT='0',LOG_DIR=str(t/'logs'))
        cmds=[['-m','unittest','discover','-s','tests','-v'],['main.py','drift-demo'],['eval/submission_audit.py','--run','v3','--out',str(t/'audit')],['eval/template_baseline.py','--out',str(t/'baseline')],['eval/routing_invariants.py']]
        for args in cmds:
            print('\n>>>', ' '.join(args),flush=True);subprocess.run([sys.executable,*args],cwd=ROOT,env=env,check=True)
        v3=json.loads((t/'audit'/'v3_audit.json').read_text()); b=json.loads((t/'baseline'/'template_baseline_summary.json').read_text())
        assert (v3['human_passes'],v3['joint_confirmed_success'],v3['actual_supported_final_review'])==(36,42,13),'Saved v3 evidence differs; investigate rather than overwriting it.'
        assert (b['routing_correct'],b['supported'],b['required_reviews_detected'])==(46,39,12),'Baseline differs; investigate.'
    print('\nOFFLINE RELEASE CHECKS PASSED. No live Gemini, PostgreSQL, Render or user-feedback claim.')
if __name__=='__main__':main()
