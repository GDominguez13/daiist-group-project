"""ParcelPilot Gradio interface; keeps required serve() and /run API."""
from __future__ import annotations

import os
import time

import gradio as gr

import env
import logbook
import monitor
import pipeline

env.load_env()
LOG_TARGET = logbook.start()
TITLE = "ParcelPilot | Privacy-first parcel-support triage"
DESCRIPTION = (
    "**Experimental assistant:** a trained *tabular* risk classifier passes its label "
    "to a tool-using Gemini policy assistant. Staff retain all decisions. "
    "This is a course prototype, **not a live customer-support service**."
)


def serve(raw_input: str) -> dict:
    """Keep this signature: check.py and the hosted /run endpoint rely on it."""
    started = time.perf_counter()
    result = pipeline.run(raw_input)
    return logbook.log_request(result | {"latency_s": round(time.perf_counter() - started, 3)})


def assess(raw_input: str):
    if raw_input is None or not str(raw_input).strip():
        raise gr.Error("Enter an aggregate case. You can click an example first.")
    record = serve(raw_input)
    a, b = record["outputs"]["component_a"], record["outputs"]["component_b"]
    status = "⚠️ **Staff review required**" if record["review"] else "✅ **Routine draft (not an action)**"
    mode = b.get("mode", "unknown")
    if mode != "gemini_agent":
        status += " — **No Gemini LLM was used**; output is a rule-based demonstration or fallback."
    if a["label"] == "out_of_scope":
        status = "⛔ **Input rejected.** Only non-identifying aggregate fields are accepted."
    status += (f"\n\nModel: `{a['model']}` · Policy assistant mode: `{mode}` · "
               f"Prompt variant: `{b.get('prompt_variant', 'none')}` · "
               f"Latency: {record['latency_s']:.3f} s · "
               f"Tokens: {record['tokens']} · Est. cost: €{record['cost_eur']:.6f}")
    if mode == "api_error_fallback":
        status += f"\n\n⚠️ Gemini error: `{b.get('error_message', 'Unknown error')}`"
    if b.get("staff_review_reasons"):
        status += "\n\nWhy a colleague checks it (staff only): " + "; ".join(b["staff_review_reasons"]) + "."
    if b.get("quality_flags"):
        status += f"\n\n⚠️ Draft sent to review: the quality check flagged `{', '.join(b['quality_flags'])}`."
    return a, b["reply"], status, record["id"], record["review"]


def on_run(raw_input: str):
    return assess(raw_input)[:4]


def on_feedback(request_id, value):
    if not request_id:
        gr.Warning("Run a request before rating its output.")
        return
    logbook.log_feedback(request_id, value)
    gr.Info("Feedback saved to the logs. This does not override staff decisions.")


def on_refresh():
    logs = logbook.load()
    reference = monitor.load_reference()
    fired = monitor.alerts(logs, reference) if not logs.empty else []
    if reference is None:
        alert_text = "Reference missing. Run `DEMO_MODE=1 uv run python main.py reference` and commit `monitoring/reference_features.csv`."
    elif fired:
        alert_text = "### 🚨 Alerts\n" + "\n".join(f"- {message}" for message in fired)
    elif len(logs) < monitor.MIN_WINDOW:
        alert_text = f"### Collecting drift data\n\n{len(logs)} of {monitor.MIN_WINDOW} requests available for the input drift check."
    else:
        alert_text = "### ✅ No alerts (thresholds and reference are provisional)"
    if reference is None:
        drift_table = None
    elif len(logs) >= monitor.MIN_WINDOW:
        drift_table = monitor.drift(reference, monitor.live_features(logs))
    else:
        drift_table = monitor.drift(reference, reference.head(0))
    return alert_text, monitor.summary(logs), monitor.quality(logs), drift_table, monitor.prompt_feedback(logs)


def run_form(issue, days, contacts, value, damaged, refund):
    if any(number is None for number in (days, contacts, value)):
        raise gr.Error("Fill in days late, previous contacts and item value.")
    raw = (f"issue={issue}; days_late={days}; previous_contacts={contacts}; "
           f"item_value_eur={value}; damaged={int(damaged)}; refund_requested={int(refund)}")
    a, reply, details, rid, needs_review = assess(raw)
    if a["label"] == "out_of_scope":
        decision = "Input rejected"
    elif needs_review:
        decision = "Send to staff for review"
    else:
        decision = "Routine case · check draft before use"
    return decision, raw, reply, a, details, rid


with gr.Blocks(title="ParcelPilot | Support desk") as demo:
    gr.Markdown("# ParcelPilot\nParcel support desk · Course prototype")
    if not os.environ.get("GEMINI_API_KEY") or os.environ.get("DEMO_MODE") == "1":
        gr.Markdown("**Offline mode** · Drafts use the local fallback.")
    with gr.Tab("App"):
        request_id = gr.State("")
        with gr.Row():
            with gr.Column():
                gr.Markdown("## Parcel details\nUse fictional cases. Leave out all customer identifiers.")
                issue = gr.Dropdown(
                    choices=[("Late delivery", "late_delivery"), ("Damaged item", "damaged_item"),
                             ("Missing parcel", "missing_parcel"), ("Refund request", "refund_request"),
                             ("Other / unsupported", "other")],
                    value="late_delivery", label="Issue")
                with gr.Row():
                    days = gr.Number(label="Days late", value=4, minimum=0, maximum=60, precision=0)
                    contacts = gr.Number(label="Previous contacts", value=1, minimum=0, maximum=10, precision=0)
                value = gr.Number(label="Item value (€)", value=35, minimum=0, maximum=2000, precision=2)
                with gr.Row():
                    damaged = gr.Checkbox(label="Item damaged")
                    refund = gr.Checkbox(label="Refund requested")
                run_button = gr.Button("Assess case and draft reply", variant="primary")
            with gr.Column():
                gr.Markdown("## Latest assessment")
                decision = gr.Textbox(label="Handling decision", interactive=False)
                reply = gr.Textbox(label="Suggested customer reply", lines=6, interactive=False)
                gr.Markdown("A staff member approves the wording. ParcelPilot sends no messages.")
                with gr.Row():
                    up = gr.Button("👍 Helpful draft")
                    down = gr.Button("👎 Unhelpful draft")
                with gr.Accordion("Case assessed and model details", open=False):
                    assessed = gr.Textbox(label="Submitted fields", interactive=False)
                    out_a = gr.JSON(label="Routing model output")
                    status = gr.Markdown()
        run_button.click(run_form, [issue, days, contacts, value, damaged, refund],
                         [decision, assessed, reply, out_a, status, request_id], api_name=False)
        up.click(lambda rid: on_feedback(rid, 1), request_id, None, api_name=False)
        down.click(lambda rid: on_feedback(rid, -1), request_id, None, api_name=False)
        # Preserve the original single-string API and its four outputs for the course checker.
        api_input = gr.Textbox(visible=False)
        api_button = gr.Button(visible=False)
        api_button.click(on_run, api_input, [out_a, reply, status, request_id], api_name="run")
    with gr.Tab("Monitoring") as monitoring_tab:
        gr.Markdown("These metrics are based on **actual app logs**. Demo thresholds have not been calibrated.")
        refresh = gr.Button("Refresh monitoring")
        alert_box = gr.Markdown()
        summary_table = gr.Dataframe(label="Operational summary", interactive=False)
        quality_plot = gr.LinePlot(x="time", y="value", color="signal", label="Quality over time", height=300)
        drift_table = gr.Dataframe(
            label=f"Input drift: PSI over last {monitor.WINDOW} requests against reference", interactive=False
        )
        bandit_table = gr.Dataframe(label="Optional RL: prompt variant feedback from actual live agent calls", interactive=False)
        gr.Markdown("Feedback totals include only requests that received a rating.")
        monitored = [alert_box, summary_table, quality_plot, drift_table, bandit_table]
        refresh.click(on_refresh, inputs=None, outputs=monitored, api_name=False)
        monitoring_tab.select(on_refresh, inputs=None, outputs=monitored, api_name=False)

if __name__ == "__main__":
    demo.launch(server_name="0.0.0.0", server_port=int(os.environ.get("PORT", 7860)))

