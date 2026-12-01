# ParcelPilot | Support workspace usability revision

This is a candidate UI-only upgrade, based on `app.py` Git blob `537bbfd6c168a77f5a0f681bb26c1600bfa2c91f` (main `7e0ba96482ff78234e2b3dcf3e73c5c2ad90d71e`, after PRs #19–21). It does not modify the report, pipeline, monitoring calculations, logger, dependencies, original assignment checker, or historical evidence. It does not add natural-language extraction or a customer-facing chatbot.

## Product workflow

The support agent starts with a fictional example customer message, confirms six aggregate facts, gets a handling recommendation and policy-based draft, then checks the draft before copying it into their own support system. The app does not send anything or transfer a ticket. Manual mode accepts only the existing six structured fields; no free-text ingestion. The fifth scenario is an explicitly selected demonstration of the product's scope, not automatic classification of arbitrary messages. The unsupported category appears in the dropdown only when that example is loaded. On input rejection, the UI explains the next action and leaves the customer-draft field empty, while the instructor's `/run` API still returns its original refusal and four outputs. The example message is static presentation text and is never passed to Gemini or logged. Editing the facts changes the example to manual intake and clears the previous result. The controls are disabled during assessment and reenabled afterwards; stale votes are disabled until a new live draft exists. No fake feedback.

Monitoring now separates all logged requests, supported specialist workload, successful Gemini attempts, live feedback coverage, live latency and API cost. The daily supported review proportion is calculated only for observed UTC days. The case-mix chart shows actual PSI divided by the existing reported threshold, capped visually at 4x with the exact value beside it. The original official alert rules, original quality proxy time series, detailed metrics, raw PSI table and optional bandit table remain accessible. All logs include demonstration/test traffic; they cannot be treated as real customer traffic. The original review-rate alert still counts all requests including refusals. The new workload KPI excludes them. The recent reasons table excludes rejected inputs from the same existing last-100-request window. These are display/denominator changes, not new alert thresholds.

## Install on a separate branch

Use the original repo, not the fresh verification clone. Do not edit the team's active report. If `git status --short` shows tracked edits, stop and preserve them first.

```bash
cd ~/daiist-group-project
git switch main
git pull --ff-only origin main
git status --short
git switch -c support-workspace-ux
unzip -n ~/Downloads/parcelpilot_support_workspace.zip -d .
uv run python tools/install_support_workspace.py --apply
uv run python -m unittest discover -s tests -v
uv run python tools/check_app_http.py
```

The installer checks the exact audited app hash. If a teammate changed `app.py`, it stops instead of overwriting their changes. Existing `serve`, `on_run`, `run_form`, review explanations, `on_feedback`, `monitor.py` and `pipeline.py` are preserved. No new dependency. Gradio 6 launch CSS and Base theme are passed to `demo.launch`.

## Inspect the real local UI before merging

```bash
DEMO_MODE=0 ENABLE_FACT_GUARD=0 ENABLE_BANDIT=0 DRIFT_POLICY=legacy LOG_DIR=logs/workspace-ux PORT=7865 uv run python app.py
```

Open http://127.0.0.1:7865. Try Routine delivery delay, Missing parcel, Damaged item, High-value refund, Outside parcel support, then manual mode. Check explanations, source label, draft, copy, feedback enabled only for live Gemini, case changes clearing the old draft, and restoration of controls after errors. Test narrow screen and dark mode. Open Monitoring, refresh, inspect supported-only workload and original thresholds. This isolated log directory is new; sparse data should be explained, not filled with invented logs. To view actual historic logs, use the existing private log-export workflow, but do not mix experiment logs or commit them.

Stop with Ctrl+C. Run `uv run python tools/check_app_http.py --live` to verify actual Gemini and `uv run python tools/final_release_check.py --require-report` for offline regression. Only after visual inspection and team approval, stage explicit paths:

```bash
git add app.py support_workspace.py tools/install_support_workspace.py tests/test_support_workspace.py WORKSPACE_REVIEW.md
git commit -m "Make support workflow message-led and monitoring actionable"
git push -u origin support-workspace-ux
```

Open a PR to the group main, inspect CI, then verify the hosted application again after deployment. Tell the report team about the UI-only change and the supported-denominator distinction. Do not claim arbitrary message ingestion, measured time savings or independent validation. No need to re-run historical live experiments merely because the display changed; the evaluated pipeline is unchanged, but regression and visual checks are required.

## Verification performed in preparation

Ten new local tests passed with installed Gradio 6.5.1 and pandas 2.2.3. Tests exercise scenario presets, refusal, manual mode, screenshot denominator reconstruction, fallback separation, empty/NaN state, time signal, drift HTML, patch structure, and Gradio event/output arity. A mock-backed Gradio HTTP server was launched and returned all four `/run` outputs via `gradio_client`. This was not the actual team's repo or a real Gemini run. GitHub source was inspected using the connected repository; direct cloning in the build environment failed DNS. Exact locked Gradio 6.31.0 integration, browser layout, actual repo tests, live API and Render are not yet verified for this candidate. No remote write was performed.
