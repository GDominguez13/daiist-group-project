"""Exact-source guarded polish of PR16 main. No tag, commits, uploads or votes."""
from pathlib import Path
import argparse, ast, hashlib, re
ROOT=Path(__file__).resolve().parents[1]
BASE={
 'app.py':'bd310c74a7a7e5eb8e2ecda09cdf89f093763da9',
 'pipeline.py':'00b74203af2a673f6ec008764e378757b8d26593',
 '.env.example':'d944007e24af661206dce3ff014fa872585e5259',
 'README.md':'31b6654e8f70e67d74f8bdc67a350c7cc5146800',
 'CONTRIBUTIONS.md':'477e5d4a69cd55aa1e308f33564b22117555e45f',
 'tools/finalize_report.py':'90533f880ceda8623256f10ff358e7cd5a269e41',
}
CSS='''
.gradio-container {max-width: 1280px !important; margin: auto !important; padding: 18px !important;}
#hero {background:#14263c; border:1px solid #253b55; border-radius:14px; padding:18px 22px; color:white; margin-bottom:8px;}
#hero .brand-row {display:flex; align-items:center; gap:14px; flex-wrap:wrap;}
#hero .brand-mark {display:flex;align-items:center;justify-content:center; width:48px;height:48px;background:#fff;border-radius:11px;color:#14263c;font-weight:800;font-size:17px;letter-spacing:-.7px;flex-shrink:0;}
#hero .brand-copy {flex:1;min-width:170px;}
#hero h1 {font-size:26px; letter-spacing:-.8px; margin:0;line-height:1.15;color:white;}
#hero p {color:#ced9e7; margin:4px 0 0; font-size:13px;}
#hero .hero-tag {display:inline-flex;align-items:center;gap:7px; border:1px solid #647a95; padding:7px 10px; border-radius:6px; font-size:11px; color:#f1f5f9;font-weight:600;}
#hero .hero-tag:before {content:"";width:7px;height:7px;border-radius:50%;background:#91d5b9;}
.panel {border:1px solid var(--border-color-primary); border-radius:12px; padding:18px; background:var(--background-fill-primary);}
.section-head h2 {margin:0; font-size:19px; letter-spacing:-.35px;}
.section-head p {font-size:13px; color:var(--body-text-color-subdued); margin:4px 0 12px;}
#run-btn {min-height:44px; font-weight:650;}
#decision-card {min-height:84px;}
.route {padding:14px 16px; border-radius:9px; border:1px solid; border-left-width:4px; margin:4px 0;}
.route small {font-size:10px;font-weight:700;letter-spacing:1px;}
.route strong {display:block;font-size:20px;margin:4px 0;}
.route p {margin:5px 0 0;font-size:13px;}
.route.routine {background:#e8f6ef;color:#145537;border-color:#a9d8bd;border-left-color:#22734e;}
.route.review {background:#fff3d9;color:#754500;border-color:#e6c77e;border-left-color:#b7791f;}
.route.rejected {background:#fce8e7;color:#8a2929;border-color:#efb3b0;border-left-color:#a42e2e;}
.route.empty {background:var(--background-fill-secondary);color:var(--body-text-color);border-color:var(--border-color-primary);}
.kpis {display:grid;grid-template-columns:repeat(auto-fit,minmax(120px,1fr));gap:8px;margin:8px 0;}
.kpi {border:1px solid var(--border-color-primary);padding:11px 12px;border-radius:9px;background:var(--background-fill-primary);min-width:0;}
.kpi small {display:block;color:var(--body-text-color-subdued);font-size:11px;}
.kpi b {display:block;font-size:19px;margin-top:4px;font-variant-numeric:tabular-nums;overflow-wrap:anywhere;}
.pipeline-strip {display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:6px;margin:6px 0;}
.pipeline-strip div {border:1px solid var(--border-color-primary);border-radius:8px;padding:8px;min-width:0;}
.pipeline-strip b {font-size:11px;display:block;margin-bottom:3px;}
.pipeline-strip small {font-size:11px;color:var(--body-text-color-subdued);display:block;}
#footer {color:var(--body-text-color-subdued); font-size:12px; margin:10px 0;}
@media(max-width:600px){.gradio-container{padding:10px!important;}#hero{padding:15px;}#hero h1{font-size:24px;}.panel{padding:12px;}.pipeline-strip{grid-template-columns:1fr;}.kpis{grid-template-columns:repeat(2,minmax(0,1fr));}}
'''
OLD_HERO='''    gr.HTML('<div id="hero"><div class="eyebrow">Operations workspace / AI-assisted support</div><h1>ParcelPilot</h1><p>Assess parcel issues, draft policy-guided responses and keep people in control.</p><span class="hero-tag">COURSE PROTOTYPE · FICTIONAL DATA ONLY</span></div>')'''
NEW_HERO='''    gr.HTML('<div id="hero"><div class="brand-row"><div class="brand-mark" aria-hidden="true">PP</div><div class="brand-copy"><h1>ParcelPilot</h1><p>Support operations · Case assessment &amp; policy drafting</p></div><span class="hero-tag">Fictional data · Human approval</span></div></div>')'''
OLD_FLOW='''                gr.Markdown("**How it works:** logistic regression → routing label → Gemini policy lookup → suggested response.")'''
NEW_FLOW='''                gr.HTML('<div class="pipeline-strip" aria-label="Processing workflow"><div><b>01 · Classify</b><small>ML + review rules</small></div><div><b>02 · Draft</b><small>Gemini + policy lookup</small></div><div><b>03 · Approve</b><small>Human decision</small></div></div>')'''
OLD_METRICS='''    metrics = cards([("Review score (uncalibrated)",risk),("Latency",f"{record['latency_s']:.2f} s"),("Tokens",record["tokens"]),("Estimated cost",f"€{record['cost_eur']:.5f}")])'''
NEW_METRICS='''    source_label = {"gemini_agent":"Live Gemini", "not_called":"Not called", "offline_demo":"Offline demo", "api_error_fallback":"Local fallback"}.get(mode,"Other mode")
    metrics = cards([("Draft source",source_label),("Review score (uncalibrated)",risk),("Latency",f"{record['latency_s']:.2f} s"),("Tokens",record["tokens"]),("Estimated cost",f"€{record['cost_eur']:.5f}")])'''
OLD_PILOT='''                   f"feedback source: {policy['source']}.")'''
NEW_PILOT='''                   f"feedback source: {policy['source']}. "
                   f"Exploration ε: {policy['epsilon']:.0%}; minimum live exposures per style: {policy.get('minimum_live',0)}.")'''
OLD_MONITOR='''The greedy preference is the highest smoothed score; 10% of enabled selections explore.'''
NEW_MONITOR='''The greedy preference is the highest smoothed score. The optional balanced pilot first explores least-exposed styles, then uses 10% epsilon-greedy exploration. Warm-up choices are not evidence of reward-driven adaptation.'''


def blob(data):return hashlib.sha1(f'blob {len(data)}\0'.encode()+data).hexdigest()
def once(s,old,new):
    if s.count(old)!=1:raise ValueError('Expected exactly one patch anchor: '+old[:100])
    return s.replace(old,new,1)


def patch(path,s):
    if path=='app.py':
        start=s.index('CSS = """')+len('CSS = """');end=s.index('"""',start)
        s=s[:start]+CSS+s[end:]
        for old,new in [(OLD_HERO,NEW_HERO),(OLD_FLOW,NEW_FLOW),(OLD_METRICS,NEW_METRICS),(OLD_PILOT,NEW_PILOT),(OLD_MONITOR,NEW_MONITOR),('primary_hue="teal"','primary_hue="blue"')]:s=once(s,old,new)
        return s
    if path=='pipeline.py':
        s=once(s,'    from bandit_policy import select\n    enabled = os.environ.get("ENABLE_BANDIT", "0") == "1"','    from pilot_policy import choose, warmup_target\n    enabled = os.environ.get("ENABLE_BANDIT", "0") == "1"')
        return once(s,'    return select(records, bandit_scope(), enabled=enabled,\n                  epsilon=BANDIT_EPSILON, rng=random.SystemRandom(), source=source)','    return choose(records, bandit_scope(), enabled=enabled,\n                  epsilon=BANDIT_EPSILON, minimum_live=warmup_target() if enabled else 0,\n                  rng=random.SystemRandom(), source=source)')
    if path=='.env.example':return s.rstrip()+'\nBANDIT_MIN_LIVE_PER_STYLE= # (optional) 0/default: original policy; 1–5: balanced live-exposure warm-up when bandit is enabled\n'
    if path=='README.md':
        s=once(s,'[Release verification](RELEASE_CLOSURE.md).','[Release verification](RELEASE_CLOSURE.md) · [Final evidence map](EVIDENCE_INDEX.md) · [Public app](https://parcelpilot-daiist.onrender.com).')
        return once(s,'The original course assignment follows unchanged.','The live HTTP and matching PostgreSQL records, including restart persistence, are documented in the evidence map. The original course assignment follows unchanged.')
    if path=='CONTRIBUTIONS.md':
        return s.rstrip()+'\n| 2026-12-01 | Gonzalo | Integrated release verification and immediate feedback updates (PR #15); ran all 76 tests and the local HTTP check, and collected ten genuine ratings across eleven live adaptive requests. |\n| 2026-12-01 | Gonzalo | Verified the public Render endpoint, two live Gemini responses, one refusal and three matching PostgreSQL records, then reread the same records after a reported service restart (PR #16). |\n'
    if path=='tools/finalize_report.py':
        return once(s,'    text=build(source.read_text(),team,section,url,reuse,proof,bandit,context)\n','    text=build(source.read_text(),team,section,url,reuse,proof,bandit,context)\n    from release_report import polish\n    pilot_path=ROOT/"eval/audit/bandit_pilot_evidence.json"\n    pilot=json.loads(pilot_path.read_text()) if pilot_path.exists() else None\n    text=polish(text,proof,bandit,pilot)\n')
    raise ValueError(path)


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--apply',action='store_true');a=p.parse_args();updates={}
    for path,sha in BASE.items():
        b=(ROOT/path).read_bytes()
        if blob(b)!=sha:raise SystemExit(f'{path} differs from audited PR16 main. No files written; reconcile first.')
        s=patch(path,b.decode('utf-8'))
        if path.endswith('.py'):ast.parse(s,filename=path)
        updates[path]=s
    for path,s in updates.items():
        print(('Updating ' if a.apply else 'Would update ')+path)
        if a.apply:(ROOT/path).write_text(s,encoding='utf-8')
    print('Applied guarded polish. Run final release checks before publishing.' if a.apply else 'Preview only; no files written.')
if __name__=='__main__':main()
