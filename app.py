"""ParcelPilot support workspace. UI-only upgrade; preserves serve() and /run."""
from __future__ import annotations

import os
import json
import time
import html
import gradio as gr
import pandas as pd
import env
import logbook
import monitor
import pipeline

env.load_env()
LOG_TARGET = logbook.start()
TITLE = "ParcelPilot | Support workspace"
CSS = """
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
.route small,.route strong,.route p,.route div,.route b,.route ul,.route li {color:inherit !important;}
.dark .route.routine {background:#0f2a1e;color:#bfeed4;border-color:#2c5e45;border-left-color:#4cc38a;}
.dark .route.review {background:#2e2209;color:#f6dc9c;border-color:#6e5316;border-left-color:#e0a82e;}
.dark .route.rejected {background:#331314;color:#f6c0bc;border-color:#723033;border-left-color:#e06060;}
.dark .route .why {border-top-color:rgba(255,255,255,.16);}
.kpis {display:grid;grid-template-columns:repeat(auto-fit,minmax(120px,1fr));gap:8px;margin:8px 0;}
.kpi {border:1px solid var(--border-color-primary);padding:11px 12px;border-radius:9px;background:var(--background-fill-primary);min-width:0;}
.kpi small {display:block;color:var(--body-text-color-subdued);font-size:11px;}
.kpi b {display:block;font-size:19px;margin-top:4px;font-variant-numeric:tabular-nums;overflow-wrap:anywhere;}
.pipeline-strip {display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:6px;margin:6px 0;}
.pipeline-strip div {border:1px solid var(--border-color-primary);border-radius:8px;padding:8px;min-width:0;}
.pipeline-strip b {font-size:11px;display:block;margin-bottom:3px;}
.pipeline-strip small {font-size:11px;color:var(--body-text-color-subdued);display:block;}
.route .case-line {margin:10px 0 0;font-size:12.5px;font-variant-numeric:tabular-nums;opacity:.92;}
.route .why {margin:10px 0 0;padding-top:9px;border-top:1px solid rgba(0,0,0,.12);}
.route .why b {font-size:10px;font-weight:700;letter-spacing:1px;text-transform:uppercase;}
.route .why ul {margin:5px 0 0;padding-left:18px;}
.route .why li {font-size:13px;margin:2px 0;}
.kpi span {display:block;font-size:11px;color:var(--body-text-color-subdued);margin-top:3px;}
.pipeline-strip div.done {border-color:#3b6fb6;background:var(--background-fill-secondary);}
.pipeline-strip div.stop {border-color:#a42e2e;}
.pipeline-strip div.todo {border-style:dashed;}
#footer {color:var(--body-text-color-subdued); font-size:12px; margin:10px 0;}
@media(max-width:600px){.gradio-container{padding:10px!important;}#hero{padding:15px;}#hero h1{font-size:24px;}.panel{padding:12px;}.pipeline-strip{grid-template-columns:1fr;}.kpis{grid-template-columns:repeat(2,minmax(0,1fr));}}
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
                   f"feedback source: {policy['source']}. "
                   f"Exploration ε: {policy['epsilon']:.0%}; minimum live exposures per style: {policy.get('minimum_live',0)}.")
    flags = b.get("quality_flags", [])
    if flags:
        status += "\n\n**Automated quality warnings:** " + ", ".join(str(flag) for flag in flags) + ". Staff must investigate."
    reasons = b.get("review_reasons", [])
    if reasons:
        status += "\n\n**Internal review reasons:** " + "; ".join(str(reason) for reason in reasons)
    return a,b["reply"],status,record["id"],record["review"],record


def on_run(raw_input: str):
    return assess(raw_input)[:4]


def route_card(kind, heading, detail, summary="", reasons=(), why_label="Why"):
    extra = f'<div class="case-line">{html.escape(summary)}</div>' if summary else ""
    if reasons:
        extra += (f'<div class="why"><b>{html.escape(why_label)}</b><ul>'
                  + "".join(f"<li>{html.escape(reason)}</li>" for reason in reasons) + "</ul></div>")
    return (f'<div class="route {kind}"><small>HANDLING DECISION</small>'
            f'<strong>{html.escape(heading)}</strong><p>{html.escape(detail)}</p>{extra}</div>')


def cards(items):
    """KPI tiles from (label, value) or (label, value, small note) tuples."""
    def tile(item):
        label, value, *note = item
        small = f"<span>{html.escape(str(note[0]))}</span>" if note else ""
        return f'<div class="kpi"><small>{html.escape(str(label))}</small><b>{html.escape(str(value))}</b>{small}</div>'
    return '<div class="kpis">' + ''.join(tile(item) for item in items) + '</div>'

EMPTY = route_card("empty", "Ready for assessment", "Choose a scenario or enter anonymous case details.")

# --- Display-only helpers: they explain data already in the record and change no decision. ---
ISSUE_NAMES = {"late_delivery": "Late delivery", "damaged_item": "Damaged item",
               "missing_parcel": "Missing parcel", "refund_request": "Refund request"}
FLAG_NAMES = {"internal_jargon": "internal wording", "missing_handoff": "no hand-off to a colleague",
              "staff_promise_in_routine": "promises staff review on a routine case",
              "third_person": "calls the customer 'the customer'"}


def case_summary(issue, days, contacts, value, damaged, refund) -> str:
    """The six fields in plain words, for the agent only."""
    days, contacts = int(days), int(contacts)
    parts = [ISSUE_NAMES.get(issue, "Unsupported issue"),
             "not late" if days == 0 else f"{days} day{'s' * (days != 1)} late",
             "first contact" if contacts == 0 else f"{contacts} previous contact{'s' * (contacts != 1)}",
             f"€{float(value):,.2f} item", "item damaged" if damaged else "not damaged"]
    if refund:
        parts.append("refund requested")
    return " · ".join(parts)


def why_review(record) -> list[str]:
    """Every reason the case goes to a colleague, taken from the logged outputs."""
    a, b = record["outputs"]["component_a"], record["outputs"]["component_b"]
    reasons = [text[:1].upper() + text[1:] for text in a.get("rule_reasons", [])]
    if a.get("ml_label") == "review":
        verdict = "is unsure about this case" if a.get("uncertain") else "flags this case"
        reasons.append(f"The routing model {'also ' if reasons else ''}{verdict} "
                       f"(review score {a['review_probability']:.0%})")
    if b.get("mode") == "api_error_fallback":
        reasons.append("Gemini was unavailable, so the draft is a local fallback text")
    elif b.get("mode") == "offline_demo":
        reasons.append("No live Gemini draft: offline demo mode")
    if b.get("quality_flags"):
        reasons.append("The draft check flagged: " + ", ".join(
            FLAG_NAMES.get(flag, str(flag).replace("_", " ")) for flag in b["quality_flags"]))
    return reasons


FLOW_DEFAULT = (("01 · Classify", "ML + review rules", ""), ("02 · Draft", "Gemini + policy lookup", ""),
                ("03 · Approve", "Human decision", ""))


def flow_strip(steps=FLOW_DEFAULT) -> str:
    return ('<div class="pipeline-strip" aria-label="Processing workflow">' + "".join(
        f'<div class="{state}"><b>{html.escape(title)}</b><small>{html.escape(text)}</small></div>'
        for title, text, state in steps) + "</div>")


def flow_result(record, issue) -> str:
    """The same three steps, filled in with what happened to this case."""
    a, b = record["outputs"]["component_a"], record["outputs"]["component_b"]
    if a["label"] == "out_of_scope":
        return flow_strip((("01 · Classify", "Rejected at the input check", "stop"),
                           ("02 · Draft", "Not called", "todo"), ("03 · Approve", "Fix the case fields", "todo")))
    step1 = (("Review · rule applied" if a.get("rule_reasons") else "Review · model score")
             if a["label"] == "review" else f"Routine · score {a['review_probability']:.0%}")
    step2 = {"gemini_agent": f"Gemini + {ISSUE_NAMES.get(issue, issue).lower()} policy",
             "api_error_fallback": "Gemini down · fallback text",
             "offline_demo": "Offline demo · no live AI"}.get(b.get("mode"), str(b.get("mode")))
    step3 = "A colleague checks it" if record["review"] else "You check, copy & rate"
    return flow_strip((("01 · Classify", step1, "done"), ("02 · Draft", step2, "done"), ("03 · Approve", step3, "")))


REASON_GROUPS = (("missing parcel", "Missing parcel (rule)"), ("days late", "8+ days late (rule)"),
                 ("contacted us", "3+ previous contacts (rule)"), ("high value", "Item worth €220+ (rule)"),
                 ("damaged and a refund", "Damaged + refund requested (rule)"))


def review_reason_counts(logs: pd.DataFrame) -> pd.DataFrame | None:
    """Why recent cases went to a colleague. A case can count under several reasons."""
    if logs.empty or "outputs" not in logs:
        return None
    reviewed = logs.tail(monitor.WINDOW)
    reviewed = reviewed[reviewed["review"].astype(bool)]
    if reviewed.empty:
        return pd.DataFrame({"reason": ["No case sent to a colleague yet"], "cases": [0], "share of reviewed": ["—"]})
    counts: dict[str, int] = {}
    for outputs in reviewed["outputs"]:
        outputs = json.loads(outputs) if isinstance(outputs, str) else (outputs or {})
        a, b = outputs.get("component_a", {}), outputs.get("component_b", {})
        found = {next((name for key, name in REASON_GROUPS if key in text), "Other rule")
                 for text in a.get("rule_reasons") or []}
        if a.get("label") == "out_of_scope":
            found.add("Input rejected (out of scope)")
        if a.get("ml_label") == "review":
            found.add("Routing model score")
        if b.get("mode") == "api_error_fallback":
            found.add("Gemini unavailable (fallback)")
        if b.get("mode") == "offline_demo":
            found.add("Offline demo (no live AI)")
        if b.get("quality_flags"):
            found.add("Draft quality flag")
        for name in found or {"Older log without reasons"}:
            counts[name] = counts.get(name, 0) + 1
    table = pd.DataFrame(sorted(counts.items(), key=lambda item: -item[1]), columns=["reason", "cases"])
    table["share of reviewed"] = (table["cases"] / len(reviewed)).map("{:.0%}".format)
    return table


def run_form(issue,days,contacts,value,damaged,refund):
    if any(n is None for n in (days,contacts,value)):
        raise gr.Error("Complete the numerical fields before assessing.")
    raw = (f"issue={issue}; days_late={days}; previous_contacts={contacts}; "
           f"item_value_eur={value}; damaged={int(damaged)}; refund_requested={int(refund)}")
    a,reply,status,rid,needs_review,record = assess(raw)
    b = record["outputs"]["component_b"]
    mode = b.get("mode","unknown")
    summary = case_summary(issue,days,contacts,value,damaged,refund)
    if a["label"] == "out_of_scope":
        decision = route_card("rejected","Input rejected","This case is outside the supported process or has invalid fields.")
    elif needs_review:
        detail = "A support specialist must review this case before responding."
        if mode != "gemini_agent": detail = "Live Gemini unavailable. Local fallback only; staff review required."
        decision = route_card("review","Staff review required",detail,summary,why_review(record),"Why a colleague checks it")
    elif b.get("quality_flags"):
        decision = route_card("review","Routine route · draft warning","Automated checks flagged this draft. Inspect the warnings before use. The logged routing decision is unchanged.",summary,why_review(record),"Draft warning")
    else:
        decision = route_card("routine","Routine case","Check the suggested draft before sending it. No message has been sent.",summary,
                              [f"No review rule applies and the routing model does not flag it (review score {a['review_probability']:.0%})."],"Why it is routine")
    risk = "Not applicable" if a["label"] == "out_of_scope" else f"{a['review_probability']:.0%}"
    source_label = {"gemini_agent":"Live Gemini", "not_called":"Not called", "offline_demo":"Offline demo", "api_error_fallback":"Local fallback"}.get(mode,"Other mode")
    metrics = cards([("Draft source",source_label),("Model review score",risk,"uncalibrated"),
                     ("Response time",f"{record['latency_s']:.2f} s"),
                     ("Estimated cost",f"€{record['cost_eur']:.5f}",f"{record['tokens']:,} tokens")])
    eligible = mode == "gemini_agent"
    feedback_text = "Rate the latest live draft after checking it." if eligible else "Feedback disabled for non-live replies."
    return decision,reply,metrics,raw,a,status,rid if eligible else "",feedback_text,flow_result(record,issue)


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
    # Show the chart and the PSI table only when they can say something; otherwise say why not.
    signals = monitor.quality(logs)
    enough_time = signals is not None and not signals.empty and signals["time"].nunique() >= 2
    quality_note = "" if enough_time else ("The chart plots hourly averages, so it appears once logged requests "
                                           "span at least two hours.")
    enough_rows = reference is not None and len(logs) >= monitor.MIN_WINDOW
    drift_table = monitor.drift(reference,monitor.live_features(logs)) if enough_rows else None
    if reference is None:
        drift_note = "Reference features unavailable, so drift cannot be computed."
    elif not enough_rows:
        drift_note = f"The PSI table appears after {monitor.MIN_WINDOW} logged requests (now {len(logs)})."
    else:
        drift_note = ""
    return (metrics,alert,monitor.summary(logs),gr.update(value=signals if enough_time else None,visible=enough_time),
            gr.update(value=drift_table,visible=enough_rows),monitor.prompt_feedback(logs),
            quality_note,drift_note,review_reason_counts(logs))


with gr.Blocks(title=TITLE) as demo:
    gr.HTML('<div id="hero"><div class="brand-row"><div class="brand-mark" aria-hidden="true">PP</div><div class="brand-copy"><h1>ParcelPilot</h1><p>Support operations · Case assessment &amp; policy drafting</p></div><span class="hero-tag">Fictional data · Human approval</span></div></div>')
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
                flow=gr.HTML(flow_strip())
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
                    return (*values,EMPTY,"","","",None,"","","Assess the new case before rating.",flow_strip())
                return choose
            button.click(make_choice(example),inputs=None,outputs=inputs+[decision,reply,metrics,assessed,out_a,status,rid,feedback,flow],api_name=False)
        def clear_assessment():
            return EMPTY,"","","",None,"","","Assess the edited case before rating.",flow_strip()
        for field in inputs:
            field.input(clear_assessment, inputs=None, outputs=[decision,reply,metrics,assessed,out_a,status,rid,feedback,flow],api_name=False)
        run_button.click(run_form,inputs,[decision,reply,metrics,assessed,out_a,status,rid,feedback,flow],api_name=False)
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
                gr.Markdown("### Quality signals over time")
                quality_note=gr.Markdown()
                quality_plot=gr.LinePlot(x="time",y="value",color="signal",label="Quality signals over time",show_label=False,height=310)
                gr.Markdown("Review share, confidence and negative ratings are operational proxies, not ground-truth accuracy.")
                reasons_table=gr.Dataframe(label=f"Why cases went to a colleague · last {monitor.WINDOW} requests (a case can have several reasons)",interactive=False,wrap=True)
            with gr.Column(scale=2,elem_classes=["panel"]):
                summary_table=gr.Dataframe(label="Operational summary",interactive=False,wrap=True,column_widths=["60%","40%"])
        with gr.Group(elem_classes=["panel"]):
            gr.Markdown("### Input distribution drift\nPopulation Stability Index (PSI) compares recent request features with the saved reference. The policy column identifies legacy or calibrated thresholds and fallback. An alert is a signal to investigate, not proof of model failure.")
            drift_note=gr.Markdown()
            drift_table=gr.Dataframe(label=f"PSI · last {monitor.WINDOW} requests",interactive=False)
        with gr.Accordion("Experimental prompt feedback / optional RL",open=False):
            bandit_table=gr.Dataframe(label="Observed feedback from live agent requests",interactive=False)
            gr.Markdown("Reward scores use live replies from the current model, prompt and routing version only. The greedy preference is the highest smoothed score. The optional balanced pilot first explores least-exposed styles, then uses 10% epsilon-greedy exploration. Warm-up choices are not evidence of reward-driven adaptation. Ratings may be biased and do not establish correctness.")
        monitored=[dashboard,alert_box,summary_table,quality_plot,drift_table,bandit_table,quality_note,drift_note,reasons_table]
        refresh.click(on_refresh,None,monitored,api_name=False)
        monitoring_tab.select(on_refresh,None,monitored,api_name=False)
    gr.Markdown("ParcelPilot · Academic prototype · No customer identifiers · Human approval required",elem_id="footer")

if __name__ == "__main__":
    demo.launch(server_name="0.0.0.0",server_port=int(os.environ.get("PORT",7860)),theme=gr.themes.Soft(primary_hue="blue",neutral_hue="slate"),css=CSS)
