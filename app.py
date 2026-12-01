"""ParcelPilot support workspace. UI-only upgrade; preserves serve() and /run."""
from __future__ import annotations

import os
import time
import html
import gradio as gr
import env
import logbook
import monitor
import pipeline

env.load_env()
LOG_TARGET = logbook.start()
TITLE = "ParcelPilot | Support workspace"
CSS = """
.gradio-container {max-width: 1280px !important; margin: auto !important;}
#hero {background: linear-gradient(120deg,#102b46,#155e75); border-radius: 20px; padding: 28px 32px; color: white; margin-bottom: 12px;}
#hero h1 {font-size: 34px; letter-spacing: -1.5px; margin: 3px 0; color:white;}
#hero p {color:#cbdde8; margin: 6px 0; font-size:15px;}
.eyebrow {font-size:11px; font-weight:700; letter-spacing:2px; text-transform:uppercase; color:#99e5d7;}
.hero-tag {display:inline-block; border:1px solid #6b9caf; padding:5px 10px; border-radius:30px; margin-top:12px; font-size:11px; color:#e4f4f6;}
.panel {border:1px solid var(--border-color-primary); border-radius:16px; padding:20px; background:var(--background-fill-primary);}
.section-head h2 {margin:0; font-size:20px; letter-spacing:-.4px;}
.section-head p {font-size:13px; color:var(--body-text-color-subdued); margin:5px 0 12px;}
#run-btn {min-height:48px; font-weight:650;}
#decision-card {min-height:84px;}
.route {padding:16px; border-radius:12px; border:1px solid; margin:4px 0;}
.route strong {display:block;font-size:19px;margin:3px 0;}
.route p {margin:5px 0;font-size:13px;}
.route.routine {background:#e8f6ef;color:#145537;border-color:#a9d8bd;}
.route.review {background:#fff3d9;color:#754500;border-color:#e6c77e;}
.route.rejected {background:#fce8e7;color:#8a2929;border-color:#efb3b0;}
.route.empty {background:var(--background-fill-secondary);color:var(--body-text-color);border-color:var(--border-color-primary);}
.kpis {display:grid;grid-template-columns:repeat(auto-fit,minmax(135px,1fr));gap:10px;margin:12px 0;}
.kpi {border:1px solid var(--border-color-primary);padding:14px;border-radius:12px;background:var(--background-fill-primary);}
.kpi small {display:block;color:var(--body-text-color-subdued);font-size:12px;}
.kpi b {display:block;font-size:22px;margin-top:5px;}
#footer {color:var(--body-text-color-subdued); font-size:12px; margin:12px 0;}
@media(max-width:600px){#hero{padding:20px;}#hero h1{font-size:28px;}.panel{padding:12px;}}
"""

def serve(raw_input: str) -> dict:
    started = time.perf_counter()
    result = pipeline.run(raw_input)
    return logbook.log_request(result | {"latency_s": round(time.perf_counter()-started,3)})


def assess(raw_input: str):
    if raw_input is None or not str(raw_input).strip():
        raise gr.Error("Enter an aggregate case first.")
    record = serve(raw_input)
    a,b = record["outputs"]["component_a"],record["outputs"]["component_b"]
    mode = b.get("mode", "unknown")
    status = "**Staff review required**" if record["review"] else "**Routine draft — staff approval required**"
    if a["label"] == "out_of_scope":
        status = "**Input rejected.** Only non-identifying aggregate fields are accepted."
    elif mode != "gemini_agent":
        status += " — No live Gemini response; local fallback only."
    status += (f"\n\nModel: `{a['model']}` · Assistant: `{mode}` · "
               f"Prompt variant: `{b.get('prompt_variant','none')}` · "
               f"Latency: {record['latency_s']:.3f} s · Tokens: {record['tokens']} · "
               f"Estimated API cost: €{record['cost_eur']:.6f}")
    policy = record.get("bandit_decision", {})
    if policy.get("policy_version") not in (None, "off"):
        status += (f"\n\n**Adaptive style:** {policy['selected']} ({policy['strategy']}); "
                   f"current preference: {policy['greedy']}. "
                   f"Eligible ratings: {sum(c['rated'] for c in policy['counts'].values())}; "
                   f"feedback source: {policy['source']}.")
    flags = b.get("quality_flags", [])
    if flags:
        status += "\n\n**Automated quality warnings:** " + ", ".join(str(flag) for flag in flags) + ". Staff must investigate."
    reasons = b.get("review_reasons", [])
    if reasons:
        status += "\n\n**Internal review reasons:** " + "; ".join(str(reason) for reason in reasons)
    return a,b["reply"],status,record["id"],record["review"],record


def on_run(raw_input: str):
    return assess(raw_input)[:4]


def route_card(kind, heading, detail):
    return (f'<div class="route {kind}"><small>HANDLING DECISION</small>'
            f'<strong>{html.escape(heading)}</strong><p>{html.escape(detail)}</p></div>')


def cards(items):
    return '<div class="kpis">' + ''.join(f'<div class="kpi"><small>{html.escape(str(k))}</small><b>{html.escape(str(v))}</b></div>' for k,v in items) + '</div>'

EMPTY = route_card("empty", "Ready for assessment", "Choose a scenario or enter anonymous case details.")


def run_form(issue,days,contacts,value,damaged,refund):
    if any(n is None for n in (days,contacts,value)):
        raise gr.Error("Complete the numerical fields before assessing.")
    raw = (f"issue={issue}; days_late={days}; previous_contacts={contacts}; "
           f"item_value_eur={value}; damaged={int(damaged)}; refund_requested={int(refund)}")
    a,reply,status,rid,needs_review,record = assess(raw)
    b = record["outputs"]["component_b"]
    mode = b.get("mode","unknown")
    if a["label"] == "out_of_scope":
        decision = route_card("rejected","Input rejected","This case is outside the supported process or has invalid fields.")
    elif needs_review:
        detail = "A support specialist must review this case before responding."
        if mode != "gemini_agent": detail = "Live Gemini unavailable. Local fallback only; staff review required."
        decision = route_card("review","Staff review required",detail)
    elif b.get("quality_flags"):
        decision = route_card("review","Routine route · draft warning","Automated checks flagged this draft. Inspect the warnings before use. The logged routing decision is unchanged.")
    else:
        decision = route_card("routine","Routine case","Check the suggested draft before sending it. No message has been sent.")
    risk = "Not applicable" if a["label"] == "out_of_scope" else f"{a['review_probability']:.0%}"
    metrics = cards([("Review score (uncalibrated)",risk),("Latency",f"{record['latency_s']:.2f} s"),("Tokens",record["tokens"]),("Estimated cost",f"€{record['cost_eur']:.5f}")])
    eligible = mode == "gemini_agent"
    feedback_text = "Rate the latest live draft after checking it." if eligible else "Feedback disabled for non-live replies."
    return decision,reply,metrics,raw,a,status,rid if eligible else "",feedback_text


def on_feedback(rid,value):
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


def on_refresh():
    logs = logbook.load()
    reference = monitor.load_reference()
    fired = monitor.alerts(logs,reference) if not logs.empty else []
    if reference is None:
        alert = "### Reference unavailable\nGenerate and commit the reference features using the setup guide."
        if fired:
            alert += "\n\n**Other operational alerts**\n" + "\n".join(f"- {message}" for message in fired)
    elif fired:
        alert = "### Attention required\n" + "\n".join(f"- {message}" for message in fired)
    elif len(logs) < monitor.MIN_WINDOW:
        alert = f"### Collecting drift data\n{len(logs)} of {monitor.MIN_WINDOW} required requests. No drift conclusion yet."
    else:
        alert = "### No alert triggered\nThis does not prove that the system is safe or accurate."
    if logs.empty:
        metrics = cards([("Requests",0),("Review share","—"),("Median latency","—"),("Rated requests",0)])
    else:
        metrics = cards([("Requests",len(logs)),("Review share",f"{logs['review'].mean():.1%}"),("Median latency",f"{logs['latency_s'].median():.2f} s"),("Rated requests",int(logs['feedback'].notna().sum()))])
    drift_table = None if reference is None else monitor.drift(reference,monitor.live_features(logs) if len(logs)>=monitor.MIN_WINDOW else reference.head(0))
    return metrics,alert,monitor.summary(logs),monitor.quality(logs),drift_table,monitor.prompt_feedback(logs)


with gr.Blocks(title=TITLE) as demo:
    gr.HTML('<div id="hero"><div class="eyebrow">Operations workspace / AI-assisted support</div><h1>ParcelPilot</h1><p>Assess parcel issues, draft policy-guided responses and keep people in control.</p><span class="hero-tag">COURSE PROTOTYPE · FICTIONAL DATA ONLY</span></div>')
    if not os.environ.get("GEMINI_API_KEY") or os.environ.get("DEMO_MODE") == "1":
        gr.Markdown("**Offline demonstration:** Gemini is not enabled. Local fallback responses are not live AI results.")
    with gr.Tab("App"):
        rid = gr.State("")
        with gr.Row(equal_height=False):
            with gr.Column(scale=5, min_width=320, elem_classes=["panel"]):
                gr.Markdown("## 01 / Case intake\nEnter aggregate facts only. Never include a name, address, email or tracking number.",elem_classes=["section-head"])
                with gr.Row():
                    ex1=gr.Button("Routine delay",size="sm")
                    ex2=gr.Button("Missing parcel",size="sm")
                    ex3=gr.Button("High-value refund",size="sm")
                issue=gr.Dropdown(choices=[("Late delivery","late_delivery"),("Damaged item","damaged_item"),("Missing parcel","missing_parcel"),("Refund request","refund_request"),("Other / unsupported","other")],value="late_delivery",label="Issue type")
                with gr.Row():
                    days=gr.Number(label="Days late",value=4,minimum=0,maximum=60,precision=0)
                    contacts=gr.Number(label="Previous contacts",value=1,minimum=0,maximum=10,precision=0)
                value=gr.Number(label="Item value (€)",value=35,minimum=0,maximum=2000,precision=2)
                with gr.Row():
                    damaged=gr.Checkbox(label="Item damaged")
                    refund=gr.Checkbox(label="Refund requested")
                run_button=gr.Button("Assess case & draft reply",variant="primary",elem_id="run-btn")
                gr.Markdown("**How it works:** logistic regression → routing label → Gemini policy lookup → suggested response.")
            with gr.Column(scale=7,min_width=320,elem_classes=["panel"]):
                gr.Markdown("## 02 / Assessment\nReview the recommended handling decision and suggested wording.",elem_classes=["section-head"])
                decision=gr.HTML(EMPTY,elem_id="decision-card")
                reply=gr.Textbox(label="Suggested customer reply",placeholder="Your draft will appear here after assessment.",lines=7,interactive=False,buttons=["copy"])
                metrics=gr.HTML()
                gr.Markdown("No replies are sent automatically. All drafts require staff approval.")
                with gr.Row():
                    up=gr.Button("Helpful draft",size="sm")
                    down=gr.Button("Needs improvement",size="sm")
                feedback=gr.Markdown("Rate the latest draft after checking it.")
                with gr.Accordion("Technical details & quality warnings",open=False):
                    assessed=gr.Textbox(label="Assessed fields",interactive=False)
                    out_a=gr.JSON(label="Routing model output")
                    status=gr.Markdown()
        inputs=[issue,days,contacts,value,damaged,refund]
        for button,example in [(ex1,("late_delivery",4,1,35,False,False)),(ex2,("missing_parcel",6,3,80,False,False)),(ex3,("refund_request",0,0,380,False,True))]:
            # Bind each example by value; clear stale results and request ID on selection.
            def make_choice(values):
                def choose():
                    return (*values,EMPTY,"","","",None,"","","Assess the new case before rating.")
                return choose
            button.click(make_choice(example),inputs=None,outputs=inputs+[decision,reply,metrics,assessed,out_a,status,rid,feedback],api_name=False)
        def clear_assessment():
            return EMPTY,"","","",None,"","","Assess the edited case before rating."
        for field in inputs:
            field.input(clear_assessment, inputs=None, outputs=[decision,reply,metrics,assessed,out_a,status,rid,feedback],api_name=False)
        run_button.click(run_form,inputs,[decision,reply,metrics,assessed,out_a,status,rid,feedback],api_name=False)
        up.click(lambda request_id:on_feedback(request_id,1),rid,feedback,api_name=False)
        down.click(lambda request_id:on_feedback(request_id,-1),rid,feedback,api_name=False)
        api_input=gr.Textbox(visible=False)
        api_button=gr.Button(visible=False)
        api_route=gr.JSON(visible=False)
        api_reply=gr.Textbox(visible=False)
        api_status=gr.Markdown(visible=False)
        api_id=gr.Textbox(visible=False)
        api_button.click(on_run,api_input,[api_route,api_reply,api_status,api_id],api_name="run")
    with gr.Tab("Monitoring") as monitoring_tab:
        gr.Markdown("## Operations overview\nActual logged requests and user feedback. Thresholds are provisional; feedback is not verified correctness.")
        refresh=gr.Button("Refresh monitoring",variant="primary")
        dashboard=gr.HTML()
        alert_box=gr.Markdown()
        with gr.Row(equal_height=False):
            with gr.Column(scale=3,elem_classes=["panel"]):
                quality_plot=gr.LinePlot(x="time",y="value",color="signal",label="Quality signals over time",height=310)
                gr.Markdown("Review share, confidence and negative ratings are operational proxies, not ground-truth accuracy.")
            with gr.Column(scale=2,elem_classes=["panel"]):
                summary_table=gr.Dataframe(label="Operational summary",interactive=False)
        with gr.Group(elem_classes=["panel"]):
            gr.Markdown("### Input distribution drift\nPopulation Stability Index (PSI) compares recent request features with the saved reference. The policy column identifies legacy or calibrated thresholds and fallback. An alert is a signal to investigate, not proof of model failure.")
            drift_table=gr.Dataframe(label=f"PSI · last {monitor.WINDOW} requests",interactive=False)
        with gr.Accordion("Experimental prompt feedback / optional RL",open=False):
            bandit_table=gr.Dataframe(label="Observed feedback from live agent requests",interactive=False)
            gr.Markdown("Reward scores use live replies from the current model, prompt and routing version only. The greedy preference is the highest smoothed score; 10% of enabled selections explore. Ratings may be biased and do not establish correctness.")
        monitored=[dashboard,alert_box,summary_table,quality_plot,drift_table,bandit_table]
        refresh.click(on_refresh,None,monitored,api_name=False)
        monitoring_tab.select(on_refresh,None,monitored,api_name=False)
    gr.Markdown("ParcelPilot · Academic prototype · No customer identifiers · Human approval required",elem_id="footer")

if __name__ == "__main__":
    demo.launch(server_name="0.0.0.0",server_port=int(os.environ.get("PORT",7860)),theme=gr.themes.Soft(primary_hue="teal",neutral_hue="slate"),css=CSS)
