"""Apply a small UI/documentation patch to inspected PR14 main. Preview by default."""
from pathlib import Path
import argparse, hashlib
ROOT=Path(__file__).resolve().parents[1]
BASE={
 'app.py':'555d3075e46fb2143543bd8aae9270cf8e0164ae',
 '.env.example':'9513516a12d99cfa2e360803114d173e82888879',
 'README.md':'d242a3d4a5192a1dbb2aa82db96ce1e6edb4fd8b',
 'eval/README.md':'03cb153671933ec893640d6dead68d3e94af1f11',
 'CONTRIBUTIONS.md':'0855dd3073878f84675e238362bd1957ac566534',
 'tools/adopt_consolidated_report.py':'838d7632867a1e4dbb8150090e521abc00a58d8d',
}
OLD='''def on_feedback(rid,value):
    if not rid:
        gr.Warning("Assess a case before rating it.")
        return "No assessment to rate yet."
    logbook.log_feedback(rid,value)
    return "Feedback saved — helpful." if value == 1 else "Feedback saved — needs improvement."
'''
NEW='''def on_feedback(rid,value):
    import feedback_status as fs
    if not rid or not fs.valid_vote(value):
        gr.Warning("Assess a live case before rating it.")
        return "No valid assessment to rate yet."
    try:
        records = logbook.load().to_dict(orient="records")
        record = fs.find_live(records, rid)
        if record is None:
            return "No matching live draft. Feedback not saved."
        scope = pipeline.bandit_scope()
        before = fs.snapshot(records, scope)
        logbook.log_feedback(rid,value)
    except Exception:
        return "Could not save feedback. Check the log connection and try again."
    try:
        after = fs.snapshot(logbook.load().to_dict(orient="records"), scope)
        return fs.message(before, after, record, scope, os.environ.get("ENABLE_BANDIT") == "1", value)
    except Exception:
        return "Feedback saved. Refresh Monitoring to see the updated preference."
'''
README_START='''ParcelPilot routes structured parcel-support cases and drafts a policy-based reply for staff. Start with [setup](SETUP.md), [evaluation evidence and reruns](eval/README.md), or the [team report draft](REPORT.md).'''
README_NEW='''ParcelPilot routes anonymous structured parcel-support cases using tabular logistic regression and a mandatory review floor, then drafts a response using a Gemini policy-lookup agent. Staff approve every draft; the prototype sends nothing and never authorizes refunds.

**Start here:** [Setup](SETUP.md) · [Official report](REPORT.md) · [Evaluation evidence](eval/README.md) · [Release verification](RELEASE_CLOSURE.md).

```bash
uv sync --frozen
DEMO_MODE=1 uv run python app.py  # offline demonstration only
# With a privately configured GEMINI_API_KEY:
DEMO_MODE=0 ENABLE_FACT_GUARD=0 ENABLE_BANDIT=0 DRIFT_POLICY=legacy uv run python app.py
```

The evaluated default uses prompt v3 and legacy PSI; v4 and joint PSI remain optional candidates. The historical human-rated v3 experiment and the newer four-arm operational study are distinct. See REPORT.md for the decision and limitations. The original course assignment follows unchanged.'''
EVAL_ADD='''
## Evidence index (release)

- Historical v1: files directly under `eval/`; v2 and v3: `eval/runs/v2/` and `eval/runs/v3/`. Use `uv run python eval/submission_audit.py --run v3` for the historical human-rated metrics.
- Comparative template baseline: `eval/audit/template_baseline_summary.json`; drift, bandit simulation, routing safety, and factual replay results are under `eval/audit/`.
- Controlled live study: `eval/controlled_runs/live-four-arm/` contains all 184 checkpoints and a separate blank human-review worksheet. `uv run python eval/analyze_live_evidence.py` checks the saved operational results and AI assessments; these are not human labels. Do not overwrite this run. `uv run python eval/score_controlled_study.py --name live-four-arm` scores genuine human labels only if supplied in the worksheet.
- Real feedback: `uv run python eval/bandit_evidence.py` reads local app logs, not the simulation. See [release verification](../RELEASE_CLOSURE.md) for a hosted/database check. Keep raw logs and credentials out of Git.
'''
CONTRIB='''| 2026-12-01 | Gonzalo | Integrated AI-assisted factual safeguards, provider failure accounting, joint drift calibration, anonymization and HTTP checks (PR #13); verified all 59 tests and local HTTP logging. |
| 2026-12-01 | Gonzalo | Integrated and ran the four-arm controlled study (PR #14), 184 evaluations and 68 tests; reproduced the separate ChatGPT assessment and contingency replay without adding human labels. |
'''

def blob(data):return hashlib.sha1(f'blob {len(data)}\0'.encode()+data).hexdigest()
def once(text,old,new):
    if text.count(old)!=1:raise ValueError('Expected exactly one patch anchor')
    return text.replace(old,new,1)
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--apply',action='store_true');a=p.parse_args()
    sources={}
    for name,want in BASE.items():
        raw=(ROOT/name).read_bytes()
        if blob(raw)!=want:raise SystemExit(f'{name} has changed since PR14; no files written. Reconcile rather than force.')
        sources[name]=raw.decode()
    sources['app.py']=once(sources['app.py'],OLD,NEW)
    sources['.env.example']=sources['.env.example'].rstrip()+'\nLOGS_DATABASE_URL=       # (optional) external Postgres URL for local read-only verification/export\n'
    sources['.env.example']=once(sources['.env.example'],'starter default 0.10','model-specific default (see pipeline.py)')
    sources['.env.example']=once(sources['.env.example'],'starter default 0.40','model-specific default (see pipeline.py)')
    sources['README.md']=once(sources['README.md'],README_START,README_NEW)
    sources['eval/README.md']=sources['eval/README.md'].rstrip()+'\n'+EVAL_ADD
    sources['CONTRIBUTIONS.md']=sources['CONTRIBUTIONS.md'].rstrip()+'\n'+CONTRIB
    sources['tools/adopt_consolidated_report.py']='"""Compatibility entry point: use the latest PR14 consolidation, not the old draft."""\nfrom finalize_report import main\nif __name__ == "__main__": main()\n'
    compile(sources['app.py'],'app.py','exec')
    compile(sources['tools/adopt_consolidated_report.py'],'adopt_consolidated_report.py','exec')
    for name in sources:print(('Updating ' if a.apply else 'Would update ')+name)
    if a.apply:
        for name,value in sources.items():(ROOT/name).write_text(value,encoding='utf-8')
        print('Applied guarded release closure patch. Verify actual app and tests before publishing.')
if __name__=='__main__':main()
