# Manual-first workspace refinement

This small revision follows the installed `parcelpilot_support_workspace.zip` upgrade. It is not a new backend or a replacement for the evaluated pipeline. It makes normal agent intake the default: no staged message, no preselected category or price, explicit Clear action, optional example presets in a closed accordion. Delay and previous contacts start at zero and the two checkboxes start unchecked; confirm these facts before assessing. An incomplete form is not submitted. Scope/refusal demos remain optional; the `/run` API, model, prompt, logging, approval requirements, original drift thresholds, and historical evaluations remain unchanged. No unrestricted text input or real customer ingestion.

The main Monitoring view now contains a native trend chart for supported specialist review and live Gemini generation success. It uses daily buckets when observations span days, hourly buckets otherwise. Only observed buckets are included (equally spaced categorical UTC labels), with numerators and denominators in tooltips. A series requires sufficient observed buckets for a trend; no fake zeros or customer observations. When the denominator is zero, the point is omitted. The original hourly quality chart and raw PSI remain in technical monitoring. Dashboard top-level KPIs, actual feedback coverage, reason counts, provider fallback separation, and drift cards are unchanged.

## Install on your current workspace branch

Stop the local server with Ctrl+C. From `~/daiist-group-project`, use the existing `support-workspace-ux` branch (or the branch where you installed the workspace). Do not overwrite any teammate's report changes. If you already have the workspace file locally, do not reinstall the earlier ZIP.

```bash
unzip -n ~/Downloads/parcelpilot_workspace_refinement.zip -d .
uv run python tools/refine_support_workspace.py --apply
uv run python -m unittest discover -s tests -v
uv run python tools/check_app_http.py
```

The installer checks the exact original workspace Git blob `584567ed37bf6f1641fe00305cfae20688b50ef5`. If it differs, the installer refuses to overwrite the file. It only patches `support_workspace.py`; it does not edit `app.py` or `REPORT.md`.

```bash
DEMO_MODE=0 ENABLE_FACT_GUARD=0 ENABLE_BANDIT=0 DRIFT_POLICY=legacy LOG_DIR=logs/workspace-ux PORT=7865 uv run python app.py
```

Open http://127.0.0.1:7865. Test manual entry, clear, a supported example, an outside-scope example, and the Monitoring tab. The chosen local log folder is isolated from hosted Postgres; sparse local data are expected. Do not populate the graph with fake observations. On a populated hosted log history the chart shows observed trends; inspect the actual dashboard after deployment. No need to wait for multiple hours solely to test it: fixture tests cover multiple buckets.

## Verification

All ten original workspace tests and five additional refinement tests passed in a local reconstructed presentation-layer setup (Gradio 6.5.1). The actual native chart serialization, callback arity, default form config, omitted missing denominators, and mock-backed HTTP `/run` with four outputs were checked. Full team-repository integration with the locked Gradio version, actual browser rendering, live Gemini and hosted deployment still require local verification. No GitHub writes, model changes, fabricated logs or changes to the report were made. The original scripted preview helper is retained for compatibility with the earlier workspace tests but is no longer used in the visible UI.
