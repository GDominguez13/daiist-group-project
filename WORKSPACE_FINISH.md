# Compact support workspace

Final presentation-only cleanup for the already installed manual-first workspace refinement. Select one of four supported issue categories using native radio controls styled as compact tiles. These are inputs to the existing pipeline, not canned responses. Optional sample cases prefill the six structured facts; outside-scope remains available only through the dedicated sample and the original API. No unrestricted message input is added. No simulated customer message is displayed. The old classify/draft/approve strip is no longer rendered; its existing return slot is retained in state to preserve the app contract. The form starts with no selected issue or price. Delay/contact counts default to zero and checkboxes to false; verify all facts before assessment.

The UI removes academic-prototype branding and repeated instructions. A short fictional/non-identifying data instruction and staff approval reminder remain. The application cannot send a reply, transfer a case, approve a refund or access order records. Draft feedback remains helpfulness rather than approval. The existing operational chart, workload denominators, provider outcomes, drift alerts and technical details are preserved. No additional model, policy, training, logging, dependency or report edits.

## Install on the existing workspace branch

Stop the local server with Ctrl+C. From the original repository, on your current workspace branch:

```bash
unzip -n ~/Downloads/parcelpilot_workspace_finish.zip -d .
uv run python tools/finish_workspace_ui.py --apply
uv run python -m unittest discover -s tests -v
uv run python tools/check_app_http.py
```

The installer checks the exact prior refined `support_workspace.py` blob (`b998793283fbdcce9deb9c8572756ede111cd7d7`). It refuses to modify a changed file; do not bypass the guard. It writes only the presentation module and preserves previous tests. Expected full suite: 108 tests if the original 88 and all three workspace test sets (10 + 5 + 5) are present; actual count may differ if teammates added other tests.

```bash
DEMO_MODE=0 ENABLE_FACT_GUARD=0 ENABLE_BANDIT=0 DRIFT_POLICY=legacy LOG_DIR=logs/workspace-ux PORT=7865 uv run python app.py
```

Open http://127.0.0.1:7865. Inspect the normal unselected form, category selection, Reset, optional sample cases, a supported live draft, refusal and Monitoring. Verify labels and controls in your browser and at a narrow width. Your local logs are separate from Render. Do not generate fake requests to decorate charts. The prior trend chart appears with sufficient observed time buckets.

## Verification and release limits

Tested the guarded installer on the exact reconstructed previous refinement, all 20 presentation-layer tests in Gradio 6.5.1, and actual local HTTP `/run` with a fixture backend (four outputs). No browser visual/render check, full locked-repository test, real Gemini call or hosted deployment verification was performed for this revision. The native radio choices and event contracts are tested, but CSS rendering must be inspected on the actual locked version. Do not merge until the actual repository tests and browser check pass. Keep report work separate and verify the final deployed revision before submission. No GitHub writes or historical-evidence changes were made.
