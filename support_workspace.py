"""Presentation layer only: fictional message examples, case intake and operations.
No free-text customer ingestion, no new model calls, no policy or log changes.
"""
from __future__ import annotations
import html
import math
from collections import Counter
import pandas as pd
from workspace_trends import trend_data

ISSUE_CHOICES = [("Late delivery", "late_delivery"), ("Damaged item", "damaged_item"),
                 ("Missing parcel", "missing_parcel"), ("Refund request", "refund_request")]
OUTSIDE_CHOICE = ("Outside parcel support", "other")
MANUAL = "manual"
# These are fictional illustrations of the facts, not messages obtained from customers.
# The staff member selects the category and verifies facts; no NLP extraction is claimed.
SCENARIOS = {
    "delay": ("Routine delivery delay", "My parcel is four days late. I contacted support once already. Could you tell me what I should do next?", ("late_delivery",4,1,35.0,False,False)),
    "missing": ("Missing parcel · specialist", "My parcel still hasn't arrived six days after the expected date. I've contacted support three times. Can someone investigate?", ("missing_parcel",6,3,80.0,False,False)),
    "damage": ("Damaged item", "The product arrived damaged. What should I do to resolve this?", ("damaged_item",0,0,45.0,True,False)),
    "refund": ("High-value refund · specialist", "I'd like to request a refund for an item worth €380. How do I proceed?", ("refund_request",0,0,380.0,False,True)),
    "outside": ("Outside parcel support · refusal", "I can't sign in to my account. Could you help me reset my password?", ("other",0,0,0.0,False,False)),
}
FEATURE_NAMES={"days_late":"Delivery delay", "previous_contacts":"Previous contacts", "item_value_eur":"Item value", "damaged":"Item damage", "refund_requested":"Refund requested", "issue_code":"Issue mix", "review_probability":"Model review score", "confidence":"Model confidence", "out_of_scope":"Outside-scope share"}
MODE_NAMES={"gemini_agent":"Live drafts", "api_error_fallback":"Provider fallbacks", "offline_demo":"Offline drafts", "rejected":"Rejected", "unknown":"Other / legacy"}

def esc(s): return html.escape(str(s))
def ratio(n,d):return f"{n/d:.1%}" if d else "—"
def _dict(v):return v if isinstance(v,dict) else {}
def _finite(x):
    try:
        y=float(x);return y if math.isfinite(y) else None
    except (TypeError,ValueError):return None

def preview(scenario):
    if scenario not in SCENARIOS:
        return '<div class="pp-message pp-manual"><span class="pp-eyebrow">MANUAL INTAKE</span><strong>Enter verified case facts below.</strong><p>Use fictional, non-identifying data only. Do not paste customer messages, names, order numbers or contact details.</p></div>'
    label,message,_=SCENARIOS[scenario]
    return (f'<div class="pp-message"><div class="pp-message-head"><span class="pp-eyebrow">FICTIONAL CUSTOMER MESSAGE</span><span class="pp-pill">Example</span></div>'
            f'<p class="pp-quote">“{esc(message)}”</p><p class="pp-small">{esc(label)} · Case facts are prefilled below. Review them before generating a draft.</p></div>')

def select_scenario(scenario):
    return SCENARIOS[scenario][2] if scenario in SCENARIOS else ("late_delivery",0,0,0.0,False,False)

def empty_decision():
    return '<div class="pp-await"><span class="pp-eyebrow">RECOMMENDED NEXT ACTION</span><strong>Ready to assess a case</strong><p>Select the issue category and complete the case details.</p></div>'

def refusal_decision(issue):
    if issue=="other":
        title="Route to the appropriate support team"; detail="This is not a parcel-support issue. No customer reply was generated and Gemini was not called. Handle it using the relevant support process."
    else:
        title="Correct the case details";detail="The case did not pass the input check. Check the six fields and try again. No customer reply was generated."
    return f'<div class="route rejected"><small>INPUT CHECK · STOPPED</small><strong>{esc(title)}</strong><p>{esc(detail)}</p></div>'

def records(logs):
    """Classify the *observed* log records, never infer missing live status."""
    out=[]
    for r in logs.to_dict(orient="records"):
        outputs=_dict(r.get("outputs"));a=_dict(outputs.get("component_a"));b=_dict(outputs.get("component_b"))
        label=a.get("label");mode=b.get("mode")
        if label=="out_of_scope" or mode=="not_called": mode="rejected"
        elif mode not in ("gemini_agent","api_error_fallback","offline_demo"):mode="unknown"
        supported=label in ("routine","review") and mode!="rejected"
        rating=_finite(r.get("feedback")); latency=_finite(r.get("latency_s"));cost=_finite(r.get("cost_eur"))
        reviewed=r.get("review");reviewed=False if pd.isna(reviewed) else bool(reviewed)
        out.append({"timestamp":r.get("timestamp"),"mode":mode,"supported":supported,"review":reviewed,
                    "rated":mode=="gemini_agent" and rating in (-1,1),"negative":mode=="gemini_agent" and rating==-1,
                    "latency":latency,"cost":cost,"flagged":bool(b.get("quality_flags"))})
    return out

def statistics(rows):
    modes=Counter(r["mode"] for r in rows);support=sum(r["supported"] for r in rows)
    review=sum(r["supported"] and r["review"] for r in rows)
    live=modes["gemini_agent"];attempts=live+modes["api_error_fallback"]
    rated=sum(r["rated"] for r in rows);negative=sum(r["negative"] for r in rows)
    times=[r["latency"] for r in rows if r["mode"]=="gemini_agent" and r["latency"] is not None]
    return dict(total=len(rows),supported=support,review=review,rejected=modes["rejected"],live=live,attempts=attempts,
                fallback=modes["api_error_fallback"],offline=modes["offline_demo"],unknown=modes["unknown"],rated=rated,negative=negative,
                median=float(pd.Series(times).median()) if times else None,
                p95=float(pd.Series(times).quantile(.95)) if times else None,
                cost=sum(r["cost"] or 0 for r in rows),modes=modes)

def kpis(s):
    data=[("Requests received",str(s['total']),f"{s['rejected']} rejected · includes tests"),
          ("Specialist workload",ratio(s['review'],s['supported']),f"{s['review']} of {s['supported']} supported cases"),
          ("Live generation",ratio(s['live'],s['attempts']),f"{s['live']} of {s['attempts']} Gemini attempts"),
          ("Drafts rated",ratio(s['rated'],s['live']),f"{s['rated']} of {s['live']} live drafts"),
          ("Live median latency",f"{s['median']:.2f} s" if s['median'] is not None else "—",f"p95 {s['p95']:.2f} s" if s['p95'] is not None else "No live latency"),
          ("Estimated API cost",f"€{s['cost']:.5f}","All logged requests; not an invoice")]
    return '<div class="pp-kpis">'+''.join(f'<div class="pp-kpi"><span>{esc(a)}</span><strong>{esc(b)}</strong><small>{esc(c)}</small></div>' for a,b,c in data)+'</div>'

def request_mix(s):
    parts=[]
    for key,label in MODE_NAMES.items():
        n=s['modes'][key]; pct=n/s['total']*100 if s['total'] else 0
        parts.append(f'<div class="pp-mix-row"><span>{esc(label)}</span><div class="pp-track"><i class="pp-{key}" style="width:{pct:.3f}%"></i></div><b>{n}</b></div>')
    return '<div class="pp-card"><h3>Request outcomes</h3><p class="pp-small">All logged traffic, including demonstrations and tests.</p>'+''.join(parts)+'</div>'

def daily_table(rows):
    """Observed UTC calendar days only; no fabricated zero-traffic samples."""
    groups={}
    for r in rows:
        ts=pd.to_datetime(r['timestamp'],utc=True,errors='coerce')
        if pd.isna(ts):continue
        groups.setdefault(ts.strftime('%Y-%m-%d'),[]).append(r)
    if not groups:return '<div class="pp-card"><h3>Daily specialist workload</h3><p>No logged requests yet.</p></div>'
    blocks=[]
    for day,rs in sorted(groups.items())[-14:]:
        s=statistics(rs);pct=s['review']/s['supported']*100 if s['supported'] else 0
        blocks.append(f'<div class="pp-day"><span>{esc(day[5:])}</span><div class="pp-track"><i style="width:{pct:.3f}%"></i></div><b>{esc(ratio(s["review"],s["supported"]))}</b><small>{s["review"]}/{s["supported"]}</small></div>')
    return '<div class="pp-card"><h3>Daily specialist workload</h3><p class="pp-small">Share of supported cases sent to a specialist · observed days (UTC), up to 14. Tests included.</p>'+''.join(blocks)+'</div>'

def drift_cards(table,window_n,min_window,has_ref):
    if not has_ref: return '<div class="pp-card"><h3>Case mix · reference unavailable</h3><p>Generate reference features before interpreting input drift.</p></div>'
    if window_n<min_window: return f'<div class="pp-card"><h3>Case mix · collecting data</h3><p>{window_n} of {min_window} required requests. No drift conclusion yet.</p></div>'
    rows=table.to_dict(orient='records') if table is not None else []
    if not rows:return '<div class="pp-card"><h3>Case mix · no comparable features</h3></div>'
    flagged=sum(bool(x['alert']) for x in rows)
    bars=[]
    for x in sorted(rows,key=lambda x:(bool(x['alert']),(_finite(x['psi']) or 0)/max(_finite(x['threshold']) or 0,1e-12)),reverse=True):
        p,t=_finite(x['psi']),_finite(x['threshold']);known=p is not None and t is not None and t>0
        q=p/t if known else 0; fired=bool(x['alert']); name=FEATURE_NAMES.get(x['feature'],x['feature'])
        # Display scale 0–4× threshold; exact ratio and PSI shown even when clipped.
        bars.append(f'<div class="pp-drift-row"><div><b>{esc(name)}</b><small>{esc(f"PSI {p:.3f} / {t:.3f}" if known else "No comparable values")}</small></div><div class="pp-drift-track"><i class="{"pp-hot" if fired else ""}" style="width:{min(q/4,1)*100:.3f}%"></i><em></em></div><span class="pp-drift-value {"pp-hot-text" if fired else ""}">{esc(f"{q:.2f}×" if known else "—")}<small>{"Above threshold" if fired else "Within threshold" if known else "Unavailable"}</small></span></div>')
    return (f'<div class="pp-card"><div class="pp-flex"><div><h3>Case mix · distribution shift</h3><p class="pp-small">Last {window_n} logged requests vs saved normal reference. Includes rejected inputs with sentinel features.</p></div><span class="pp-pill {"pp-warn" if flagged else ""}">{flagged}/{len(rows)} features alerted</span></div>'
            '<p class="pp-small">Bars show PSI relative to its existing threshold (marker = 1×; scale capped at 4×). Drift is not proof of inaccurate replies.</p>'+''.join(bars)+'</div>')

def health_message(s,fired,window_n,min_window,has_ref):
    # Keep official alert semantics separate from the workload denominator.
    if fired: title="Investigate recent case mix";detail=f"{len(fired)} official alert(s) fired. Compare recent requests with the reference and inspect the alerts below. Test and refused inputs can change distributions."
    elif not has_ref: title="Reference unavailable";detail="Input drift cannot be evaluated until reference features are available."
    elif window_n<min_window:title="Collecting observations";detail=f"Need {min_window} logged requests before drawing a drift conclusion."
    else:title="No official alert triggered";detail="No threshold crossed in the current window. This does not establish accuracy or safety."
    if s['fallback']: detail+=f" {s['fallback']} provider fallback(s) recorded across all traffic."
    rating=f"Feedback: {s['rated']} rated live drafts; {s['negative']} negative. Ratings are helpfulness signals, not verified accuracy."
    return f'<div class="pp-health {"pp-attention" if fired else ""}"><span class="pp-eyebrow">MANAGER ACTION</span><strong>{esc(title)}</strong><p>{esc(detail)}</p><small>{esc(rating)}</small></div>'

WORKSPACE_CSS = r"""
.gradio-container{max-width:1360px!important;padding:22px!important;font-family:system-ui,-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif!important;}
.pp-hero{background:#10263b;color:#fff;padding:22px 24px;border-radius:12px;display:flex;align-items:center;gap:14px;flex-wrap:wrap;border:1px solid #26465f;margin-bottom:8px;}
.pp-hero h1{font-size:27px!important;font-weight:750!important;letter-spacing:-.7px;margin:0;color:#fff!important;line-height:1.15;}.pp-hero p{margin:5px 0 0;color:#d0dfec!important;font-size:13px;}.pp-hero-copy{flex:1;min-width:210px;}.pp-mark{width:44px;height:44px;border-radius:9px;display:flex;align-items:center;justify-content:center;background:#e8f4ff;color:#10263b;font-weight:800;font-size:17px;}.pp-hero-tag{font-size:11px;color:#d5eee5;border:1px solid #537d80;border-radius:5px;padding:7px 10px;}
.pp-panel{padding:18px!important;border:1px solid var(--border-color-primary)!important;border-radius:12px!important;background:var(--background-fill-primary)!important;gap:12px!important;}.pp-panel h2{font-size:18px!important;letter-spacing:-.3px!important;margin:0!important;}.pp-panel h3,.pp-card h3{font-size:15px!important;margin:0!important;letter-spacing:-.2px;}.pp-small{font-size:12px!important;color:var(--body-text-color-subdued)!important;line-height:1.5;margin:6px 0;}.pp-eyebrow{font-size:10px;font-weight:750;letter-spacing:1.1px;color:var(--body-text-color-subdued);display:block;}.pp-pill{display:inline-block;font-size:10px;font-weight:650;border:1px solid var(--border-color-primary);padding:4px 8px;border-radius:5px;white-space:nowrap;}.pp-warn{background:#fff0d6;color:#805000;border-color:#e4c283;}.dark .pp-warn{background:#392909;color:#f8da9c;}.pp-message,.pp-await,.pp-health{border:1px solid var(--border-color-primary);background:var(--background-fill-secondary);border-radius:8px;padding:15px;}.pp-message{border-left:3px solid #3878bc;}.pp-message-head,.pp-flex{display:flex;justify-content:space-between;align-items:flex-start;gap:8px;flex-wrap:wrap;}.pp-quote{font-size:15px!important;font-weight:500;line-height:1.55!important;margin:12px 0!important;}.pp-message strong,.pp-await strong,.pp-health strong{display:block;font-size:20px;letter-spacing:-.35px;margin:7px 0;}.pp-await p,.pp-health p{font-size:13px;line-height:1.5;margin:6px 0;}.pp-health{border-left:4px solid #547f8d;}.pp-attention{border-left-color:#c58b22;}.pp-health small{color:var(--body-text-color-subdued);font-size:12px;}.pp-manual{border-left-color:#8a9aaa;}.pp-kpis{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px;}.pp-kpi{padding:14px;border:1px solid var(--border-color-primary);border-radius:9px;background:var(--background-fill-primary);min-width:0;}.pp-kpi span,.pp-kpi small{display:block;color:var(--body-text-color-subdued);font-size:11px;}.pp-kpi strong{display:block;font-size:24px;letter-spacing:-.6px;font-variant-numeric:tabular-nums;margin:5px 0;}.pp-card{border:1px solid var(--border-color-primary);border-radius:10px;padding:16px;background:var(--background-fill-primary);}.pp-mix-row,.pp-day,.pp-drift-row{display:grid;align-items:center;gap:12px;margin:12px 0;font-size:12px;}.pp-mix-row{grid-template-columns:minmax(100px,1fr) 2fr 28px;}.pp-day{grid-template-columns:45px 2fr 55px 45px;}.pp-day small,.pp-drift-row small{color:var(--body-text-color-subdued);font-size:10px;display:block;}.pp-track,.pp-drift-track{height:9px;border-radius:3px;background:var(--border-color-primary);position:relative;overflow:hidden;}.pp-track i,.pp-drift-track i{height:100%;display:block;background:#487fbd;border-radius:3px;}.pp-track .pp-gemini_agent{background:#268577;}.pp-track .pp-rejected{background:#94a3b8;}.pp-track .pp-api_error_fallback{background:#c78d36;}.pp-track .pp-offline_demo{background:#8c91b4;}.pp-drift-row{grid-template-columns:minmax(145px,1.3fr) 2fr 112px;}.pp-drift-track em{position:absolute;height:100%;width:2px;left:25%;background:var(--body-text-color);top:0;}.pp-drift-track .pp-hot{background:#c18b2d;}.pp-drift-value{text-align:right;font-weight:700;font-variant-numeric:tabular-nums;}.pp-drift-value small{font-weight:400;}.pp-hot-text{color:#94630f;}.dark .pp-hot-text{color:#e8b960;}.pp-next{border-left:3px solid #3884b8;padding:9px 12px;background:var(--background-fill-secondary);border-radius:4px;}.pp-next p{margin:0;font-size:12px;}.pp-toolbar{align-items:center!important;}.pp-panel label>span{font-size:12px!important;font-weight:600!important;background:transparent!important;color:var(--body-text-color)!important;}.pp-panel .label-wrap{background:transparent!important;}#pp-run{min-height:44px;font-weight:650!important;}#pp-reply textarea{font-size:15px!important;line-height:1.6!important;}#pp-footer{font-size:11px;color:var(--body-text-color-subdued);margin-top:14px;}
@media(max-width:720px){.gradio-container{padding:10px!important;}.pp-hero{padding:15px;}.pp-panel{padding:12px!important;}.pp-kpis{grid-template-columns:repeat(2,minmax(0,1fr));}.pp-kpi strong{font-size:20px;}.pp-drift-row{grid-template-columns:minmax(95px,1.2fr) 1fr 85px;gap:8px;}.pp-day{grid-template-columns:38px 1fr 45px 35px;gap:5px;}}
"""

def build_workspace(*,title,run_form,on_run,on_feedback,flow_strip,monitor,logbook,review_reason_counts,live_enabled):
    import gradio as gr
    def cleared(note="Generate a live draft before rating it."):
        return (empty_decision(),"","","",None,"","",note,flow_strip(),gr.update(interactive=False),gr.update(interactive=False))
    def load_example(key):
        values=select_scenario(key)
        choices=ISSUE_CHOICES+([OUTSIDE_CHOICE] if key=="outside" else [])
        if key==MANUAL:
            values=(None,0,0,None,False,False)
        note=('<div class="pp-small">Example facts loaded. Adjust them if needed.</div>' if key in SCENARIOS else '')
        return (gr.update(choices=choices,value=values[0]),*values[1:],note,*cleared())
    def edit_fields():
        return MANUAL,"",*cleared("Assess the case before rating.")
    def assess_case(*values):
        if any(v is None for v in values[:4]):
            result=list(cleared("Choose a category and complete the numeric fields."))
            result[0]='<div class="route rejected"><small>CASE DETAILS REQUIRED</small><strong>Complete the case</strong><p>Choose a category and enter all numeric facts. No request was submitted.</p></div>'
            return tuple(result)
        result=list(run_form(*values))
        if len(result)!=9:raise ValueError("Unexpected run_form contract")
        if result[4].get("label")=="out_of_scope":result[0]=refusal_decision(values[0]);result[1]=""
        enabled=bool(result[6])
        return (*result,gr.update(interactive=enabled),gr.update(interactive=enabled))
    def refresh_view():
        logs=logbook.load();reference=monitor.load_reference();rs=records(logs);s=statistics(rs)
        w=min(len(logs),monitor.WINDOW);alerts=monitor.alerts(logs,reference) if not logs.empty else []
        table=monitor.drift(reference,monitor.live_features(logs)) if reference is not None and w>=monitor.MIN_WINDOW else None
        signals=monitor.quality(logs);enough=signals is not None and not signals.empty and signals['time'].nunique()>=2
        # Use the same last-WINDOW scope as the existing reasons table, then exclude rejects.
        recent=logs.tail(monitor.WINDOW);recent_rs=records(recent);subset=recent.iloc[[i for i,r in enumerate(recent_rs) if r['supported']]]
        reason_table=review_reason_counts(subset)
        detail="\n".join(f"- {a}" for a in alerts) if alerts else "No official alert currently reported."
        detail+="\n\nThe original review-rate alert uses all logged requests (including refusals); the workload KPI above uses supported cases only."
        trend,trend_ready,trend_note=trend_data(rs)
        return (kpis(s),health_message(s,alerts,w,monitor.MIN_WINDOW,reference is not None),request_mix(s),daily_table(rs),
                drift_cards(table,w,monitor.MIN_WINDOW,reference is not None),reason_table,detail,monitor.summary(logs),
                gr.update(value=signals if enough else None,visible=enough),
                "Hourly proxy chart appears after observations in at least two hourly buckets." if not enough else "Hourly logged proxy averages; gaps do not imply observed traffic.",
                gr.update(value=table,visible=table is not None),monitor.prompt_feedback(logs),
                gr.update(value=trend if trend_ready else None,visible=trend_ready),trend_note)
    with gr.Blocks(title=title) as demo:
        gr.HTML('<div class="pp-hero"><div class="pp-mark">PP</div><div class="pp-hero-copy"><h1>ParcelPilot</h1><p>Case assessment &amp; reply drafting</p></div><span class="pp-hero-tag">Staff approval required</span></div>')
        if not live_enabled:gr.Markdown("**Offline demonstration:** live Gemini is not enabled. Local fallback text requires specialist review.")
        with gr.Tab("App"):
            rid=gr.State("")
            with gr.Row(equal_height=False):
                with gr.Column(scale=5,min_width=320,elem_classes=["pp-panel"]):
                    gr.Markdown("## New case")
                    issue=gr.Radio(choices=ISSUE_CHOICES,value=None,label="Issue category",show_label=True,container=True,interactive=True,elem_id="pp-issue")
                    with gr.Row():
                        days=gr.Number(label="Days overdue",value=0,minimum=0,maximum=60,precision=0,info="0 if on time",container=True,show_label=True,elem_classes=["pp-field"])
                        contacts=gr.Number(label="Prior contacts",value=0,minimum=0,maximum=10,precision=0,info="Before this case",container=True,show_label=True,elem_classes=["pp-field"])
                    value=gr.Number(label="Item value (€)",value=None,minimum=0,maximum=2000,precision=2,placeholder="Enter amount",container=True,show_label=True,elem_classes=["pp-field"])
                    with gr.Row():
                        damaged=gr.Checkbox(label="Product damaged",container=True,elem_classes=["pp-check"])
                        refund=gr.Checkbox(label="Refund requested",container=True,elem_classes=["pp-check"])
                    with gr.Row():
                        run=gr.Button("Assess & draft reply",variant="primary",elem_id="pp-run",scale=4)
                        reset=gr.Button("Reset",scale=1,elem_id="pp-reset")
                    gr.Markdown("Use fictional, non-identifying case facts only.",elem_classes=["pp-footnote"])
                    with gr.Accordion("Sample cases",open=False,elem_id="pp-samples"):
                        scenario=gr.Radio(choices=[("Manual entry",MANUAL),("Delivery delay","delay"),("Missing parcel","missing"),("Damaged item","damage"),("High-value refund","refund"),("Outside parcel support","outside")],value=MANUAL,label="Case presets",container=False,show_label=False,interactive=True,elem_id="pp-preset")
                        message=gr.State("")
                    # Preserve the ninth run_form output without rendering the old instructional strip.
                    flow=gr.State("")
                with gr.Column(scale=7,min_width=320,elem_classes=["pp-panel"]):
                    gr.Markdown("## Recommendation & reply")
                    decision=gr.HTML(empty_decision())
                    reply=gr.Textbox(label="Suggested reply",placeholder="Your draft will appear here.",lines=6,interactive=False,buttons=["copy"],elem_id="pp-reply",container=True,show_label=True)
                    gr.Markdown("Check facts and policy before copying. Do not send unverified or fallback text. ParcelPilot does not send replies or transfer cases.",elem_classes=["pp-footnote"])
                    metrics=gr.HTML()
                    gr.Markdown("### Draft feedback")
                    with gr.Row():
                        up=gr.Button("Helpful",size="sm",interactive=False,elem_classes=["pp-vote"])
                        down=gr.Button("Needs improvement",size="sm",interactive=False,elem_classes=["pp-vote"])
                    feedback=gr.Markdown("Rate usefulness after reviewing a live draft.",elem_classes=["pp-footnote"])
                    with gr.Accordion("Assessment details",open=False):
                        assessed=gr.Textbox(label="Assessed fields",interactive=False)
                        out_a=gr.JSON(label="Routing model output")
                        status=gr.Markdown()
            fields=[issue,days,contacts,value,damaged,refund]
            result=[decision,reply,metrics,assessed,out_a,status,rid,feedback,flow,up,down]
            scenario.input(load_example,scenario,fields+[message]+result,api_name=False,queue=False)
            for field in fields:field.input(edit_fields,None,[scenario,message]+result,api_name=False,queue=False)
            def clear_case():
                return (MANUAL,*load_example(MANUAL))
            reset.click(clear_case,None,[scenario]+fields+[message]+result,api_name=False,queue=False)
            # Clear stale draft and lock intake during assessment. Unlock after either success or failure.
            controls=[scenario,*fields,run,reset]
            def begin():
                return (*[gr.update(interactive=False) for _ in controls],*cleared("Assessment in progress…"))
            def unlock():return tuple(gr.update(interactive=True) for _ in controls)
            run.click(begin,None,controls+result,api_name=False,queue=False).then(
                assess_case,fields,result,api_name=False).then(unlock,None,controls,api_name=False,queue=False)
            up.click(lambda request_id:on_feedback(request_id,1),rid,feedback,api_name=False)
            down.click(lambda request_id:on_feedback(request_id,-1),rid,feedback,api_name=False)
            # Keep instructor-facing API identical and separate from the UI.
            api_input=gr.Textbox(visible=False);api_button=gr.Button(visible=False);api_route=gr.JSON(visible=False)
            api_reply=gr.Textbox(visible=False);api_status=gr.Markdown(visible=False);api_id=gr.Textbox(visible=False)
            api_button.click(on_run,api_input,[api_route,api_reply,api_status,api_id],api_name="run")
        with gr.Tab("Monitoring") as tab:
            with gr.Row(elem_classes=["pp-toolbar"]):
                with gr.Column(scale=5):gr.Markdown("## Operations dashboard\nWorkload, generation reliability and changes in case mix. Includes test traffic.")
                refresh=gr.Button("Refresh live metrics",variant="secondary",size="sm",scale=1)
            dashboard=gr.HTML();health=gr.HTML()
            with gr.Group(elem_classes=["pp-trend"]):
                gr.Markdown("### Workload & generation over time")
                trend_note_box=gr.Markdown()
                trend_plot=gr.LinePlot(x="time",y="percent",color="signal",x_title="Observed buckets (UTC)",y_title="Share (%)",color_title="Signal",sort="x",y_lim=[0,100],color_map={"Specialist review":"#b7791f","Live generation":"#268577"},tooltip=["time","signal","percent","numerator","eligible"],height=300,show_label=False,visible=False)
            with gr.Row(equal_height=False):
                mix=gr.HTML();daily=gr.HTML()
            drift=gr.HTML()
            with gr.Accordion("Specialist review reasons",open=False):
                gr.Markdown(f"Most recent {monitor.WINDOW} logged requests, excluding rejected inputs. One case can have several reasons.")
                reasons=gr.Dataframe(interactive=False,wrap=True)
            with gr.Accordion("Monitoring details",open=False):
                detail=gr.Markdown();summary=gr.Dataframe(label="All-request operational metrics",interactive=False,wrap=True)
                note=gr.Markdown();plot=gr.LinePlot(x="time",y="value",color="signal",label="Hourly quality proxies",height=310)
                raw_drift=gr.Dataframe(label="Original PSI, threshold, alert and policy",interactive=False)
            with gr.Accordion("Reply-style performance",open=False):
                gr.Markdown("Optional bandit, scoped by model and prompt. The default evaluated configuration has adaptive style off. Feedback measures helpfulness, not accuracy; sparse or selective votes cannot establish a superior style.")
                bandit=gr.Dataframe(label="Observed live feedback",interactive=False)
            outputs=[dashboard,health,mix,daily,drift,reasons,detail,summary,plot,note,raw_drift,bandit,trend_plot,trend_note_box]
            refresh.click(refresh_view,None,outputs,api_name=False);tab.select(refresh_view,None,outputs,api_name=False)
    return demo

WORKSPACE_CSS += """
.pp-trend{border:1px solid var(--border-color-primary);border-radius:10px;padding:14px!important;}
.pp-panel{gap:9px!important;}
.pp-hero{padding:16px 20px;}
.pp-panel .pp-next{margin:0;}
"""

WORKSPACE_CSS += r"""
/* Compact, native controls. Radio inputs remain keyboard accessible. */
.pp-hero{padding:15px 20px;margin-bottom:4px;}
.pp-hero-tag{font-size:12px;letter-spacing:0;border-color:#58758b;color:#e5f1fb;text-transform:none;}
.pp-panel{padding:22px!important;gap:14px!important;border-radius:12px!important;}
.pp-panel h2{font-size:20px!important;margin-bottom:2px!important;}
#pp-issue,#pp-reply,.pp-field,.pp-check{border:0!important;box-shadow:none!important;padding:0!important;background:transparent!important;}
#pp-issue .wrap{display:grid!important;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px;}
#pp-issue label:has(input[type="radio"]){display:flex;align-items:center;gap:8px;min-height:44px;padding:10px 12px;border:1px solid var(--border-color-primary);border-radius:8px;background:var(--background-fill-primary);cursor:pointer;margin:0!important;}
#pp-issue label:has(input[type="radio"]:checked){border-color:#3b75b8;background:var(--background-fill-secondary);box-shadow:inset 0 0 0 1px #3b75b8;}
#pp-issue label:has(input[type="radio"]:focus-visible){outline:2px solid #3b75b8;outline-offset:2px;}
#pp-issue label:has(input:disabled){cursor:default;}
#pp-issue label span{font-size:13px!important;font-weight:600!important;}
#pp-preset .wrap{display:flex;flex-wrap:wrap;gap:6px;}
#pp-preset label:has(input[type="radio"]){padding:6px 9px;border:1px solid var(--border-color-primary);border-radius:6px;background:var(--background-fill-primary);}
#pp-preset label span{font-size:12px!important;font-weight:450!important;}
#pp-samples{margin-top:0!important;}
.pp-field input[type="number"],#pp-reply textarea{border:1px solid var(--border-color-primary)!important;border-radius:7px!important;background:var(--background-fill-primary)!important;box-shadow:none!important;}
.pp-field input[type="number"]{min-height:40px;padding:9px 10px!important;}
#pp-reply textarea{min-height:150px;padding:13px!important;line-height:1.55!important;}
.pp-check{min-height:32px;}
.pp-footnote,.pp-footnote p{font-size:12px!important;line-height:1.45!important;color:var(--body-text-color-subdued)!important;margin:0!important;}
#pp-run,#pp-reset{min-height:44px;border-radius:7px;box-shadow:none!important;}
#pp-reset,.pp-vote{border:1px solid var(--border-color-primary)!important;background:var(--background-fill-primary)!important;box-shadow:none!important;}
.pp-vote:disabled{opacity:.55;}
.pp-await{padding:16px;}
.pp-await strong{font-size:19px;}
.pp-toolbar h2{margin-bottom:3px!important;}
@media(max-width:720px){.pp-panel{padding:14px!important;gap:11px!important;}}
@media(max-width:420px){#pp-issue .wrap{grid-template-columns:1fr;}}
"""

WORKSPACE_CSS += r"""
/* Clean form surfaces */
.pp-panel {
    --pp-control: #ffffff;
    --pp-edge: #d6dee7;
    --pp-selected: #eef5ff;
    --pp-accent: #2864cc;
    padding: 24px !important;
    gap: 16px !important;
}
.dark .pp-panel {
    --pp-control: #172230;
    --pp-edge: #405165;
    --pp-selected: #1b3555;
    --pp-accent: #80aeff;
}
/* Gradio BaseForm paints a background using the border colour. */
.pp-panel .form {
    background: transparent !important;
    border: 0 !important;
    box-shadow: none !important;
    gap: 12px !important;
    overflow: visible !important;
}
#pp-issue, .pp-field, .pp-check, #pp-reply {
    background: transparent !important;
    padding: 0 !important;
    box-shadow: none !important;
}
#pp-issue .wrap { gap: 8px !important; }
#pp-issue label:has(input[type="radio"]) {
    background: var(--pp-control) !important;
    border: 1px solid var(--pp-edge) !important;
    border-radius: 6px !important;
    min-height: 42px;
    padding: 9px 12px !important;
    box-shadow: none !important;
}
#pp-issue label:has(input[type="radio"]:checked) {
    background: var(--pp-selected) !important;
    border-color: var(--pp-accent) !important;
}
#pp-issue label span { font-weight: 500 !important; }
.pp-field input[type="number"], #pp-reply textarea {
    background: var(--pp-control) !important;
    border: 1px solid var(--pp-edge) !important;
    border-radius: 6px !important;
    box-shadow: none !important;
}
.pp-field input[type="number"]:focus-visible {
    outline: 2px solid var(--pp-accent) !important;
    outline-offset: 1px;
}
.pp-check label {background: transparent !important;}
.pp-panel label>span {font-weight: 500 !important;}
#pp-samples {border: 0 !important; border-top: 1px solid var(--pp-edge) !important; border-radius: 0 !important; background: transparent !important;}
#pp-run, #pp-reset {min-height: 42px;}
@media (max-width:720px) { .pp-panel {padding: 16px !important; gap: 12px !important;} }
"""
