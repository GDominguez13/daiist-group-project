"""ParcelPilot — support operations workspace (Gradio 6).
UI-only: keeps the course's serve(), /run, logging and model contracts.
"""
from __future__ import annotations

import html
import math
import os
import time
from datetime import datetime, timezone

import gradio as gr
import pandas as pd

import env
import logbook
import monitor
import pipeline

env.load_env()
LOG_TARGET = logbook.start()
TITLE = "ParcelPilot | Support operations"

# A restrained, locally rendered design system. No external fonts or assets.
CSS = """
:root { color-scheme: light; }
.gradio-container { --pp-ink:#19283b; --pp-muted:#526174; --pp-line:#dce3eb; --pp-accent:#155bce; --pp-bg:#f3f5f8; --pp-paper:#fff;
  max-width:1420px!important; margin:0 auto!important; padding:24px 36px 36px!important; font-family: -apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif!important; }
body, .gradio-container {background:#f3f5f8!important; color:#19283b!important;}
.gradio-container * {box-sizing:border-box;}
.gradio-container button:focus-visible, .gradio-container input:focus-visible, .gradio-container textarea:focus-visible, .gradio-container [role=combobox]:focus-visible {outline:3px solid #185bd3!important;outline-offset:3px!important;}
#pp-brand, .pp-html {border:0!important;background:transparent!important;padding:0!important;box-shadow:none!important;}
.pp-top {display:flex;align-items:center;justify-content:space-between;gap:16px;padding:4px 0 18px;border-bottom:1px solid var(--pp-line);}
.pp-brand {display:flex;gap:12px;align-items:center;}
.pp-logo {width:40px;height:40px;background:#183754;border-radius:10px;display:grid;place-items:center;flex:none;}
.pp-logo svg {width:25px;height:25px;}
.pp-wordmark {font-size:21px;font-weight:760;letter-spacing:-.7px;line-height:1.15;}
.pp-sub {font-size:12px;color:var(--pp-muted);margin-top:3px;}
.pp-env {display:flex;align-items:center;gap:9px;font-size:12px;color:var(--pp-muted);}
.pp-pill {display:inline-flex;align-items:center;gap:7px;border:1px solid #ccd7e4;background:#fff;padding:6px 10px;border-radius:6px;font-size:12px;font-weight:650;color:#35465d;white-space:nowrap;}
.pp-dot {width:8px;height:8px;border-radius:50%;background:#687b90;display:inline-block;flex:none;}
.pp-dot.ready {background:#19845c;} .pp-dot.offline {background:#b36b16;}
#pp-tabs {border:0!important;background:transparent!important;box-shadow:none!important;}
#pp-tabs > .tab-nav {border-bottom:1px solid var(--pp-line)!important;gap:24px;padding:0!important;}
#pp-tabs > .tab-nav button {padding:14px 3px!important;font-size:14px!important;font-weight:650!important;color:#526174!important;background:transparent!important;border-radius:0!important;}
#pp-tabs > .tab-nav button.selected {color:#155bce!important;border-bottom:2px solid #155bce!important;}
#pp-tabs > .tabitem {padding:0!important;border:0!important;}
.pp-heading {display:flex;justify-content:space-between;align-items:end;gap:16px;padding:18px 0 5px;}
.pp-heading h1 {font-size:31px!important;font-weight:750!important;letter-spacing:-1.1px;line-height:1.18;color:var(--pp-ink)!important;margin:5px 0 7px!important;}
.pp-heading p {font-size:14px;line-height:1.5;color:var(--pp-muted);margin:0;}
.pp-kicker {font-size:11px;letter-spacing:1.1px;font-weight:700;color:#526174;text-transform:uppercase;}
.pp-breadcrumb {font-size:12px;color:var(--pp-muted);white-space:nowrap;}
.pp-card {background:#fff!important;border:1px solid #dce3eb!important;border-radius:12px!important;padding:22px!important;gap:14px!important;box-shadow:0 2px 6px rgba(28,45,68,.035)!important;min-width:min(320px,100%)!important;}
.pp-section {display:flex;align-items:center;gap:11px;margin:0 0 3px;}
.pp-section-icon {display:grid;place-items:center;width:34px;height:34px;background:#edf3fd;border:1px solid #d9e5fa;border-radius:8px;color:#2459a8;font-size:13px;font-weight:750;flex:none;}
.pp-section h2 {font-size:18px!important;color:var(--pp-ink)!important;font-weight:720!important;margin:0!important;letter-spacing:-.3px;line-height:1.25;}
.pp-section p {font-size:12px;color:var(--pp-muted);margin:3px 0 0;line-height:1.35;}
.pp-rule {height:1px;background:var(--pp-line);margin:2px 0;}
.pp-mini {font-size:12px;color:var(--pp-muted);line-height:1.5;}
.pp-label {font-size:12px;font-weight:700;color:var(--pp-ink);margin:0 0 3px;}
.pp-scenarios button {min-height:40px!important;font-size:12px!important;font-weight:650!important;background:#f6f8fb!important;color:#34465e!important;border:1px solid #dce3eb!important;border-radius:7px!important;box-shadow:none!important;}
.pp-scenarios button:hover {background:#edf3fd!important;border-color:#aabfdf!important;}
.pp-field {background:transparent!important;padding:0!important;border:none!important;box-shadow:none!important;}
.pp-field label {font-size:13px!important;font-weight:650!important;color:#27364a!important;}
.pp-field label span {background:transparent!important;color:#27364a!important;}
.pp-field input, .pp-field textarea, .pp-field [role=combobox] {font-size:14px!important;color:#19283b!important;background:#fff!important;box-shadow:none!important;}
.pp-field input:not([type=checkbox]), .pp-field [role=combobox] {min-height:43px!important;border-radius:7px!important;}
.pp-field input[type=checkbox] {accent-color:#155bce!important;}
.pp-field input[type=checkbox]:checked {background:#155bce!important;}
.pp-secondary:disabled {opacity:.55!important;cursor:not-allowed!important;}
#pp-run {min-height:46px!important;background:#155bce!important;border:1px solid #155bce!important;color:#fff!important;border-radius:8px!important;font-weight:700!important;font-size:14px!important;box-shadow:none!important;}
#pp-run:hover {background:#104caa!important;}
#pp-reset, .pp-secondary {min-height:40px!important;background:#fff!important;border:1px solid #cdd7e3!important;color:#35465d!important;border-radius:7px!important;font-weight:650!important;box-shadow:none!important;}
.pp-note {display:flex;gap:9px;align-items:flex-start;color:#526174;font-size:12px;line-height:1.5;background:#f5f7fa;border-radius:7px;padding:11px 12px;}
.pp-note strong {color:#35465d;}
.pp-result {border:1px solid #dce3eb;border-left:4px solid #8a9aaf;border-radius:9px;background:#f7f9fc;padding:17px 18px;}
.pp-result.routine {border-left-color:#24815b;background:#f0f8f3;border-color:#cfe7d8;border-left-color:#24815b;}
.pp-result.review {border-color:#ead6b6;border-left-color:#b97416;background:#fff8ec;}
.pp-result.rejected {border-color:#edc8c8;border-left-color:#b44040;background:#fff4f4;}
.pp-result .pp-kicker {font-size:10px;letter-spacing:.8px;}
.pp-result h3 {font-size:21px!important;letter-spacing:-.35px;margin:5px 0 6px!important;color:#19283b!important;font-weight:730!important;line-height:1.25;}
.pp-result p {font-size:13px;margin:0;color:#425268;line-height:1.5;}
.pp-risk {margin-top:12px;padding-top:12px;border-top:1px solid rgba(77,95,119,.15);}
.pp-risk-top {display:flex;justify-content:space-between;gap:8px;font-size:12px;font-weight:650;color:#3b4c62;}
.pp-track {height:6px;background:#dce4ef;border-radius:10px;overflow:hidden;margin:8px 0 4px;}
.pp-track > span {display:block;height:100%;background:#476a9d;border-radius:10px;}
.pp-risk small {display:block;color:#526174;font-size:11px;line-height:1.4;}
.pp-flow {display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:7px;}
.pp-stage {border:1px solid #dce3eb;border-radius:7px;padding:10px;min-width:0;background:#fff;}
.pp-stage small {font-size:10px;text-transform:uppercase;font-weight:700;letter-spacing:.4px;color:#526174;display:block;}
.pp-stage b {display:block;font-size:13px;color:#25354a;font-weight:650;margin-top:4px;overflow-wrap:anywhere;}
.pp-draft textarea {font-size:15px!important;line-height:1.65!important;min-height:122px!important;border:1px solid #dce3eb!important;border-radius:8px!important;padding:14px!important;background:#fff!important;color:#19283b!important;}
.pp-draft textarea::placeholder {color:#66778b!important;opacity:1!important;}
.pp-draft label span {background:transparent!important;color:#19283b!important;font-weight:700!important;}
.pp-warnings {padding:12px;border:1px solid #ead6b6;border-radius:7px;background:#fff8ec;color:#69440e;font-size:13px;line-height:1.5;}
.pp-warnings ul {margin:5px 0 0 18px;padding:0;}
.pp-metrics {display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px;}
.pp-metric {border:1px solid #dce3eb;border-radius:8px;background:#fff;padding:12px 14px;min-width:0;}
.pp-metric small {color:#526174;font-size:12px;display:block;line-height:1.35;}
.pp-metric b {font-size:22px;font-weight:740;letter-spacing:-.5px;color:#19283b;display:block;margin:4px 0 2px;font-variant-numeric:tabular-nums;overflow-wrap:anywhere;}
.pp-metric em {font-size:11px;color:#526174;font-style:normal;display:block;line-height:1.4;}
.pp-monitor-metrics {grid-template-columns:repeat(4,minmax(0,1fr));}
.pp-monitor-metrics .pp-metric {padding:17px;}
.pp-monitor-metrics .pp-metric b {font-size:29px;}
.pp-empty {border:1px dashed #cbd6e3;background:#f8fafc;border-radius:8px;padding:18px;text-align:center;color:#526174;font-size:13px;line-height:1.5;}
.pp-empty b {display:block;color:#34465e;font-size:14px;margin-bottom:4px;}
.pp-snapshot {color:#526174;font-size:12px;line-height:1.5;background:#f6f8fb;border-radius:6px;padding:9px 11px;overflow-wrap:anywhere;}
.pp-snapshot strong {color:#34465e;}
.pp-drift-list {display:grid;gap:10px;}
.pp-drift-row {display:grid;grid-template-columns:minmax(105px,1fr) minmax(100px,2fr) minmax(105px,auto);align-items:center;gap:12px;font-size:12px;color:#34465e;}
.pp-drift-bar {position:relative;height:9px;border-radius:8px;background:#e7edf4;overflow:hidden;}
.pp-drift-bar i {display:block;height:100%;background:#6689be;border-radius:8px;}
.pp-drift-bar i.alert {background:#b97416;}
.pp-drift-bar span {position:absolute;top:0;bottom:0;width:2px;background:#19283b;}
.pp-drift-value {text-align:right;font-variant-numeric:tabular-nums;}
.pp-footer {display:flex;justify-content:space-between;gap:10px;color:#526174;font-size:12px;padding:16px 0;border-top:1px solid #dce3eb;margin-top:10px;}
@media(max-width:850px){.pp-card{flex-basis:100%!important;width:100%!important;}.gradio-container{padding:18px!important;}.pp-card{padding:16px!important;}.pp-heading h1{font-size:26px!important;}.pp-monitor-metrics{grid-template-columns:repeat(2,minmax(0,1fr));}}
@media(max-width:560px){.gradio-container{padding:12px!important;}.pp-env{align-items:flex-end;flex-direction:column;gap:3px;}.pp-env>span:first-child,.pp-breadcrumb{display:none;}.pp-heading{padding-top:12px;}.pp-flow,.pp-metrics{grid-template-columns:1fr;}.pp-monitor-metrics{grid-template-columns:repeat(2,minmax(0,1fr));}.pp-footer{flex-direction:column;}.pp-drift-row{grid-template-columns:1fr 1fr;}.pp-drift-bar{grid-row:2;grid-column:1/-1;}.pp-drift-value{grid-row:1;grid-column:2;}.pp-card{padding:14px!important;}}
@media(prefers-reduced-motion:reduce){*{scroll-behavior:auto!important;animation-duration:0.01ms!important;transition-duration:0.01ms!important;}}
"""

ISSUES = [("Late delivery", "late_delivery"), ("Damaged item", "damaged_item"),
          ("Missing parcel", "missing_parcel"), ("Refund request", "refund_request"),
          ("Other / unsupported", "other")]
ISSUE_LABELS = {value: label for label, value in ISSUES}
EXAMPLES = [("Routine delay", ("late_delivery", 4, 1, 35, False, False)),
            ("Missing parcel", ("missing_parcel", 6, 3, 80, False, False)),
            ("High-value refund", ("refund_request", 0, 0, 380, False, True))]
DEFAULT = EXAMPLES[0][1]


def esc(value):
    return html.escape(str(value), quote=True)


def section(number, title, description):
    return (f'<div class="pp-section"><span class="pp-section-icon" aria-hidden="true">{esc(number)}</span>'
            f'<div><h2>{esc(title)}</h2><p>{esc(description)}</p></div></div>')


def heading(kicker, title, desc, right):
    return (f'<div class="pp-heading"><div><div class="pp-kicker">{esc(kicker)}</div><h1>{esc(title)}</h1>'
            f'<p>{esc(desc)}</p></div><div class="pp-breadcrumb">{esc(right)}</div></div>')


def metrics(items, monitor_view=False):
    return '<div class="pp-metrics'+ (' pp-monitor-metrics' if monitor_view else '') +'">' + ''.join(
        f'<div class="pp-metric"><small>{esc(k)}</small><b>{esc(v)}</b><em>{esc(note)}</em></div>' for k,v,note in items) + '</div>'


def decision_card(kind, title, detail, risk=None):
    bar = ''
    if risk is not None and math.isfinite(float(risk)):
        val = max(0, min(100, float(risk)*100))
        bar = (f'<div class="pp-risk"><div class="pp-risk-top"><span>Model review score</span><span>{val:.1f}%</span></div>'
               f'<div class="pp-track" aria-hidden="true"><span style="width:{val:.2f}%"></span></div>'
               '<small>Uncalibrated model score; mandatory rules may override it.</small></div>')
    return (f'<div class="pp-result {kind}" role="status" aria-live="polite"><div class="pp-kicker">Handling recommendation</div>'
            f'<h3>{esc(title)}</h3><p>{esc(detail)}</p>{bar}</div>')


def stages(route='Awaiting input', policy='Not called', draft='Not generated'):
    return '<div class="pp-flow">'+''.join(f'<div class="pp-stage"><small>{esc(k)}</small><b>{esc(v)}</b></div>' for k,v in
        [('01 · Classifier',route),('02 · Policy tool',policy),('03 · Draft',draft)])+'</div>'


EMPTY_DECISION = decision_card('empty','No case assessed yet','Enter parcel details on the left, then assess the case to see the routing decision and suggested wording.')
EMPTY_METRICS = metrics([('Response time','—','End-to-end'),('Tokens','—','Model usage'),('Est. API cost','—','Per request')])
EMPTY_SNAPSHOT = '<div class="pp-snapshot">The assessed case details will appear here. No customer identifiers are needed.</div>'
EMPTY_FEEDBACK = 'Assess a case to enable feedback.'


def serve(raw_input: str) -> dict:
    started = time.perf_counter()
    result = pipeline.run(raw_input)
    return logbook.log_request(result | {'latency_s': round(time.perf_counter()-started,3)})


def assess(raw_input: str):
    if raw_input is None or not str(raw_input).strip():
        raise gr.Error('Enter a non-identifying structured case first.')
    record = serve(raw_input)
    a,b = record['outputs']['component_a'],record['outputs']['component_b']
    status = ('Input rejected' if a['label']=='out_of_scope' else 'Staff review required' if record['review'] else 'Routine draft — staff approval required')
    if a['label']!='out_of_scope' and b.get('mode')!='gemini_agent':
        status += ' — local fallback, no live Gemini reply.'
    if b.get('quality_flags'):
        status += '\n\nAutomated draft warnings: ' + ', '.join(map(str,b['quality_flags']))
    status += (f"\n\nModel: `{a['model']}` · Assistant: `{b.get('mode','unknown')}` · Prompt variant: `{b.get('prompt_variant','none')}`"
               f"\n\nLatency: {record['latency_s']:.3f} s · Tokens: {record['tokens']} · Estimated cost: €{record['cost_eur']:.6f}")
    return a,b['reply'],status,record['id'],record


def on_run(raw_input: str):
    return assess(raw_input)[:4]


def clear_result():
    return (EMPTY_DECISION,stages(),'',EMPTY_METRICS,'',EMPTY_SNAPSHOT,'',None,'','',EMPTY_FEEDBACK,
            gr.update(interactive=False),gr.update(interactive=False))


def run_form(issue,days,contacts,value,damaged,refund):
    for number, name, maximum, integer in [(days,'Days late',60,True),(contacts,'Previous contacts',10,True),(value,'Item value',2000,False)]:
        if number is None or not math.isfinite(float(number)) or not 0 <= float(number) <= maximum or (integer and not float(number).is_integer()):
            raise gr.Error(f'{name} must be {"a whole number" if integer else "a number"} between 0 and {maximum}.')
    raw = (f'issue={issue}; days_late={int(days)}; previous_contacts={int(contacts)}; '
           f'item_value_eur={value}; damaged={int(damaged)}; refund_requested={int(refund)}')
    a,reply,status,rid,record = assess(raw)
    b = record['outputs']['component_b']; mode = b.get('mode','unknown')
    flags = b.get('quality_flags') or []; reasons = b.get('review_reasons') or []
    rejected = a['label']=='out_of_scope'; fallback = mode != 'gemini_agent'
    if rejected:
        kind,title,detail = 'rejected','Unsupported case','The input was rejected. Choose a supported issue and check the case details.'
    elif fallback:
        kind,title,detail = 'review','Live drafting unavailable','A local fallback was returned. Staff must review the case; this is not a Gemini-generated reply.'
    elif record['review']:
        kind,title,detail = 'review','Send to staff review','A support specialist should verify the case and decide the next action.'
    elif flags:
        kind,title,detail = 'review','Routine route · draft flagged','The classifier marked this routine, but automated draft checks detected warnings. Inspect before use.'
    else:
        kind,title,detail = 'routine','Routine case','Check the suggested reply before use. No message has been sent.'
    warn = ''
    if flags or reasons or (not rejected and fallback):
        items = [f'Draft check: {str(flag).replace("_"," ")}' for flag in flags] + [f'Staff-only review reason: {r}' for r in reasons]
        if not rejected and fallback: items.append('Gemini was not used for this result.')
        warn = '<div class="pp-warnings" role="status"><strong>Check before responding</strong><ul>'+''.join(f'<li>{esc(i)}</li>' for i in items)+'</ul></div>'
    route = {'routine':'Routine','review':'Staff review','out_of_scope':'Rejected'}.get(a['label'],a['label'])
    tools = b.get('tools_used') or []
    flow = stages(route, 'Policy retrieved' if mode=='gemini_agent' and 'lookup_policy' in tools else 'Not called',
                  'Gemini' if mode=='gemini_agent' else 'Rejected' if rejected else 'Local fallback')
    snapshot = (f'<div class="pp-snapshot"><strong>Assessed case:</strong> {esc(ISSUE_LABELS.get(issue,issue))} · {int(days)} days late · '
                f'{int(contacts)} prior contacts · €{float(value):,.2f} · Damage: {"yes" if damaged else "no"} · Refund: {"yes" if refund else "no"}</div>')
    metric_html = metrics([('Response time',f"{record['latency_s']:.2f}s",'End-to-end'),('Tokens',f"{record['tokens']:,}",'Model usage'),('Est. API cost',f"€{record['cost_eur']:.5f}",'Per request')])
    return (decision_card(kind,title,detail,None if rejected else a.get('review_probability')),flow,reply,metric_html,warn,snapshot,raw,a,status,rid,
            'Was this reply useful after checking it?' if not rejected else 'Rejected inputs do not have a draft to rate.',
            gr.update(interactive=not rejected),gr.update(interactive=not rejected))


def on_feedback(rid,value):
    if not rid:
        return 'Assess a case before rating it.'
    logbook.log_feedback(rid,value)
    return 'Feedback saved: helpful.' if value==1 else 'Feedback saved: needs improvement.'


def drift_visual(frame):
    if frame is None or frame.empty or not frame['psi'].notna().any():
        return f'<div class="pp-empty"><b>No drift comparison yet</b>At least {monitor.MIN_WINDOW} logged requests and a reference set are required.</div>'
    labels={'days_late':'Days late','previous_contacts':'Previous contacts','item_value_eur':'Item value','review_probability':'Review score','confidence':'Model confidence','damaged':'Damage flag','refund_requested':'Refund flag'}
    rows=[]
    for row in frame.sort_values('psi',ascending=False).itertuples():
        if not math.isfinite(float(row.psi)) or not math.isfinite(float(row.threshold)): continue
        ceiling=max(float(row.psi),float(row.threshold),0.01)*1.12
        fill=max(0,float(row.psi))/ceiling*100; marker=max(0,float(row.threshold))/ceiling*100
        label=labels.get(row.feature,str(row.feature).replace('_',' ').capitalize())
        rows.append(f'<div class="pp-drift-row"><span>{esc(label)}</span><div class="pp-drift-bar" aria-hidden="true"><i class="{"alert" if row.alert else ""}" style="width:{fill:.1f}%"></i><span style="left:{marker:.1f}%"></span></div><div class="pp-drift-value">{row.psi:.3f} / {row.threshold:.3f} · {"Alert" if row.alert else "OK"}</div></div>')
    return '<div class="pp-drift-list">'+''.join(rows)+'</div><p class="pp-mini">Bar = observed PSI · dark marker = alert threshold. Each feature has its own scale; compare with its threshold, not other bar lengths.</p>'


def on_refresh():
    logs=logbook.load(); reference=monitor.load_reference(); n=len(logs)
    fired=monitor.alerts(logs,reference) if n else []
    n_rated=int(logs['feedback'].notna().sum()) if n else 0
    negatives=int((pd.to_numeric(logs['feedback'],errors='coerce')<0).sum()) if n else 0
    summary=metrics([('Logged requests',str(n),'All available logs'),('Staff review share',f"{logs['review'].mean():.1%}" if n else '—','Includes rejected and fallback cases'),('Median latency',f"{logs['latency_s'].median():.2f}s" if n else '—','End-to-end response time'),('Negative ratings',f'{negatives/n_rated:.1%}' if n_rated else '—',f'{n_rated} rated requests')],True)
    if fired: title,detail,kind='Operational alert',' · '.join(fired),'review'
    elif reference is None: title,detail,kind='Reference missing','Generate and commit the reference features before monitoring drift.','review'
    elif n<monitor.MIN_WINDOW: title,detail,kind='Collecting data',f'{n} / {monitor.MIN_WINDOW} requests available for drift monitoring. No drift conclusion yet.','empty'
    else: title,detail,kind='No alert triggered','Current signals have not exceeded the configured thresholds. This is not a guarantee of accuracy.','routine'
    alert=f'<div class="pp-result {kind}" role="status"><div class="pp-kicker">Monitoring status</div><h3>{esc(title)}</h3><p>{esc(detail)}</p></div>'
    drift=monitor.drift(reference,monitor.live_features(logs)) if reference is not None and n>=monitor.MIN_WINDOW else None
    recent=[]
    if n:
        for rec in logs.tail(8).iloc[::-1].to_dict('records'):
            a=(rec.get('outputs') or {}).get('component_a') or {}; b=(rec.get('outputs') or {}).get('component_b') or {}
            stamp=pd.to_datetime(rec.get('timestamp'),utc=True,errors='coerce')
            recent.append([stamp.strftime('%d %b %H:%M:%S') if not pd.isna(stamp) else '—',str(a.get('label','—')),str(b.get('mode','—')),'Yes' if rec.get('review') else 'No',f"{float(rec.get('latency_s',0)):.2f}",f"{float(rec.get('cost_eur',0)):.6f}"])
    recent_df=pd.DataFrame(recent,columns=['Time (UTC)','Route','Draft mode','Review','Seconds','Est. €'])
    q=monitor.quality(logs)
    empty='<div class="pp-empty"><b>No quality signals yet</b>Assess a case in App, then refresh monitoring.</div>' if q.empty else ''
    return (summary,alert,empty,gr.update(value=q,visible=not q.empty),drift_visual(drift),drift,monitor.summary(logs),recent_df,monitor.prompt_feedback(logs),
            'Updated '+datetime.now(timezone.utc).strftime('%H:%M:%S UTC')+' · '+str(n)+' logged requests')


def choose_example(values):
    def choose(): return (*values,*clear_result())
    return choose


def component_html(value='',**kwargs):
    return gr.HTML(value,elem_classes=['pp-html'],**kwargs)


with gr.Blocks(title=TITLE) as demo:
    configured=bool(os.environ.get('GEMINI_API_KEY')) and os.environ.get('DEMO_MODE')!='1'
    brand=( '<div class="pp-top"><div class="pp-brand"><div class="pp-logo" aria-hidden="true"><svg viewBox="0 0 28 28" fill="none" xmlns="http://www.w3.org/2000/svg"><path d="M4 8l10-5 10 5v12l-10 5-10-5V8Z" stroke="#fff" stroke-width="1.7" stroke-linejoin="round"/><path d="M4 8l10 5 10-5M14 13v12M9 5.5l10 5" stroke="#fff" stroke-width="1.7" stroke-linejoin="round"/><path d="m18 18 2 2 4-5" stroke="#83d6b7" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg></div><div><div class="pp-wordmark">ParcelPilot</div><div class="pp-sub">Support operations</div></div></div><div class="pp-env"><span>Academic prototype</span><span class="pp-pill"><span class="pp-dot '+('ready' if configured else 'offline')+'"></span>'+('Gemini configured' if configured else 'Offline mode')+'</span></div></div>')
    gr.HTML(brand,elem_id='pp-brand')
    with gr.Tabs(elem_id='pp-tabs'):
        with gr.Tab('App'):
            rid=gr.State('')
            component_html(heading('Support desk / New assessment','Case workspace','Assess a parcel complaint, review the recommended route and prepare a customer reply.','Fictional data only'))
            with gr.Row(equal_height=False):
                with gr.Column(scale=5,min_width=320,elem_classes=['pp-card']):
                    component_html(section('01','Case details','Enter the six facts used by the routing model.'))
                    component_html('<div class="pp-label">Start with an example</div><div class="pp-mini">Populate the fields, then assess. Examples are fictional.</div>')
                    with gr.Row(elem_classes=['pp-scenarios']):
                        example_buttons=[gr.Button(label,min_width=95,size='sm') for label,_ in EXAMPLES]
                    component_html('<div class="pp-rule"></div>')
                    issue=gr.Dropdown(choices=ISSUES,value=DEFAULT[0],label='Issue type',elem_classes=['pp-field'])
                    with gr.Row():
                        days=gr.Number(label='Days late',value=DEFAULT[1],minimum=0,maximum=60,precision=0,elem_classes=['pp-field'],min_width=110)
                        contacts=gr.Number(label='Previous contacts',value=DEFAULT[2],minimum=0,maximum=10,precision=0,elem_classes=['pp-field'],min_width=110)
                    value=gr.Number(label='Item value (€)',value=DEFAULT[3],minimum=0,maximum=2000,precision=2,elem_classes=['pp-field'])
                    component_html('<div class="pp-label">Additional circumstances</div>')
                    with gr.Row():
                        damaged=gr.Checkbox(label='Item damaged',value=False,elem_classes=['pp-field'])
                        refund=gr.Checkbox(label='Refund requested',value=False,elem_classes=['pp-field'])
                    component_html('<div class="pp-rule"></div>')
                    with gr.Row():
                        run_button=gr.Button('Assess case',variant='primary',elem_id='pp-run',scale=4)
                        reset=gr.Button('Reset',elem_id='pp-reset',scale=1,min_width=80)
                    component_html('<div class="pp-note"><span aria-hidden="true">ⓘ</span><span><strong>Privacy by design.</strong> Do not enter names, tracking IDs, addresses or other customer identifiers. No message is sent automatically.</span></div>')
                with gr.Column(scale=7,min_width=350,elem_classes=['pp-card']):
                    component_html(section('02','Assessment','Review the routing decision and proposed customer wording.'))
                    decision=component_html(EMPTY_DECISION)
                    flow=component_html(stages())
                    snapshot=component_html(EMPTY_SNAPSHOT)
                    warning=component_html('')
                    reply=gr.Textbox(label='Suggested customer reply',placeholder='The suggested reply appears here after assessment.',lines=5,interactive=False,buttons=['copy'],elem_classes=['pp-draft','pp-field'])
                    perf=component_html(EMPTY_METRICS)
                    component_html('<div class="pp-rule"></div><div class="pp-mini"><strong>Human approval required.</strong> Check the facts and policy before using any wording.</div>')
                    with gr.Row():
                        up=gr.Button('Helpful draft',interactive=False,elem_classes=['pp-secondary'])
                        down=gr.Button('Needs improvement',interactive=False,elem_classes=['pp-secondary'])
                    feedback=gr.Markdown(EMPTY_FEEDBACK)
                    with gr.Accordion('Technical details and model output',open=False):
                        assessed=gr.Textbox(label='Submitted structured fields',interactive=False)
                        out_a=gr.JSON(label='Routing model output')
                        status=gr.Markdown()
            inputs=[issue,days,contacts,value,damaged,refund]
            results=[decision,flow,reply,perf,warning,snapshot,assessed,out_a,status,rid,feedback,up,down]
            for button,(_,example) in zip(example_buttons,EXAMPLES):
                button.click(choose_example(example),None,inputs+results,api_name=False,concurrency_id="case-workspace")
            reset.click(choose_example(DEFAULT),None,inputs+results,api_name=False,concurrency_id="case-workspace")
            for field in inputs:
                field.input(clear_result,None,results,api_name=False,show_progress='hidden',concurrency_id="case-workspace")
            # Clear stale feedback before the model runs; normal Gradio queue provides progress.
            run_button.click(clear_result,None,results,api_name=False,show_progress='hidden',concurrency_id="case-workspace").then(run_form,inputs,results,api_name=False,show_progress='full',concurrency_id="case-workspace")
            up.click(lambda request_id:on_feedback(request_id,1),rid,feedback,api_name=False)
            down.click(lambda request_id:on_feedback(request_id,-1),rid,feedback,api_name=False)
            # Separate hidden API outputs so programmatic requests cannot overwrite the operator's panel.
            api_input=gr.Textbox(visible=False); api_button=gr.Button(visible=False)
            api_a=gr.JSON(visible=False); api_reply=gr.Textbox(visible=False); api_status=gr.Markdown(visible=False); api_rid=gr.State('')
            api_button.click(on_run,api_input,[api_a,api_reply,api_status,api_rid],api_name='run')
        with gr.Tab('Monitoring') as monitoring_tab:
            component_html(heading('Operations / System health','Monitoring','Review actual logged traffic, quality signals and input drift.','Live logs · provisional thresholds'))
            with gr.Row():
                refreshed=gr.Markdown('Refresh to load operational data.')
                refresh=gr.Button('Refresh monitoring',scale=0,min_width=160,elem_classes=['pp-secondary'])
            summary=component_html(metrics([('Logged requests','—','All available logs'),('Staff review share','—','Includes rejected and fallback cases'),('Median latency','—','End-to-end'),('Negative ratings','—','Rated requests only')],True))
            alert=component_html('<div class="pp-empty">Refresh to check alerts.</div>')
            with gr.Row(equal_height=False):
                with gr.Column(scale=6,min_width=320,elem_classes=['pp-card']):
                    component_html(section('01','Quality over time','Operational signals from logged requests, grouped hourly.'))
                    q_empty=component_html('<div class="pp-empty">No data loaded yet.</div>')
                    quality_plot=gr.LinePlot(x='time',y='value',color='signal',height=280,y_lim=[0,1],y_axis_format='.0%',x_title='Time',y_title='Share / score',color_title='Signal',show_label=False,visible=False,color_map={'share sent to review':'#155bce','share 👎 (rated only)':'#b97416','mean classifier confidence':'#24815b'})
                    component_html('<div class="pp-mini">Feedback and classifier confidence are proxies, not verified accuracy. Unrated requests are excluded from negative-rating share.</div>')
                with gr.Column(scale=5,min_width=320,elem_classes=['pp-card']):
                    component_html(section('02','Input drift','Population Stability Index compared with the reference set.'))
                    drift_html=component_html('<div class="pp-empty">No drift data loaded yet.</div>')
                    with gr.Accordion('Full PSI table',open=False):
                        drift_table=gr.Dataframe(interactive=False,headers=['feature','psi','threshold','alert'])
            with gr.Column(elem_classes=['pp-card']):
                component_html(section('03','Recent requests','Latest eight anonymous request records · UTC.'))
                recent=gr.Dataframe(headers=['Time (UTC)','Route','Draft mode','Review','Seconds','Est. €'],interactive=False,show_label=False)
                with gr.Accordion('Operational totals',open=False):
                    summary_table=gr.Dataframe(interactive=False)
                with gr.Accordion('Experimental prompt feedback / RL',open=False):
                    bandit=gr.Dataframe(interactive=False)
                    component_html('<div class="pp-mini">Feedback from live agent requests only. Observed reward is not causal evidence of improved response quality.</div>')
            monitored=[summary,alert,q_empty,quality_plot,drift_html,drift_table,summary_table,recent,bandit,refreshed]
            refresh.click(on_refresh,None,monitored,api_name=False)
            monitoring_tab.select(on_refresh,None,monitored,api_name=False)
    component_html('<div class="pp-footer"><span>ParcelPilot · Decision support, not automated customer service</span><span>Course prototype · Human approval required</span></div>')


if __name__=='__main__':
    theme=gr.themes.Base(primary_hue='blue',neutral_hue='slate',radius_size='sm',spacing_size='sm',font=['-apple-system','BlinkMacSystemFont','Segoe UI','Arial','sans-serif']).set(
        body_background_fill='#f3f5f8',body_background_fill_dark='#f3f5f8',body_text_color='#19283b',body_text_color_dark='#19283b',
        background_fill_primary='#ffffff',background_fill_primary_dark='#ffffff',background_fill_secondary='#f6f8fb',background_fill_secondary_dark='#f6f8fb',
        block_background_fill='#ffffff',block_background_fill_dark='#ffffff',block_label_background_fill='transparent',block_label_background_fill_dark='transparent',
        block_label_text_color='#27364a',block_label_text_color_dark='#27364a',input_background_fill='#ffffff',input_background_fill_dark='#ffffff',
        input_border_color='#ccd7e4',input_border_color_dark='#ccd7e4',input_border_width='1px',body_text_color_subdued='#526174',body_text_color_subdued_dark='#526174')
    demo.launch(server_name='0.0.0.0',server_port=int(os.environ.get('PORT',7860)),theme=theme,css=CSS,footer_links=['api'])
