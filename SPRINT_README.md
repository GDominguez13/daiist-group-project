# ParcelPilot — targeted evidence and engineering sprint

Audited against repository main `8396cfc3eb48a51338db0938fe260a8c0fe152de` (PR #28, December 1, 2026). This package adds separate experiments, an opt-in v3 post-draft guard, and candidate integration tests. It does **not** overwrite the official report, application, historical labels, saved experiments, or default release settings. The only existing files modified by the optional installer are `pipeline.py` and `.env.example`, and it verifies the exact Git blobs first.

## Start first: parallel human work

From the existing repository root, on a separate branch, after checking `git status --short` and preserving any existing changes:

```bash
# Mac; adjust path if the ZIP is stored elsewhere
unzip -n ~/Downloads/parcelpilot_targeted_sprint.zip -d .
uv run python tools/evidence_sprint.py prepare
```

This produces `eval/sprint/routing_review.html` and `eval/sprint/draft_review.html`, answer keys kept separate, and a manifest of immutable worksheet hashes. Open the HTML files in a browser. Share **only** the review HTMLs (not the keys) with different teammates who have not looked at the answers. Each reviewer selects actual judgments, clicks Download labels CSV, and sends the file back. Save these as `eval/sprint/routing_labels.csv` and `eval/sprint/draft_labels.csv`. No Gemini calls are made. The separately supplied ready-to-use worksheets were reconstructed from the same audited source/model and selected saved drafts; their facts and IDs are checked by the scorer against the newly generated sheets. If it refuses them, stop and use the newly generated sheets rather than weakening the checks.

```bash
uv run python tools/evidence_sprint.py score
```

Open `eval/sprint/summary.json`. The routing comparison deliberately over-samples model/rule disagreement; **do not call this population accuracy**. The saved draft comparison is conditional on successful Gemini generation and uses the existing development cases; report fallback rates separately. The guard replay and holdout-label sensitivity run during preparation and do not require new human labels. The original PASS/FAIL files are unchanged.

## Actual three-way handling-time study

Three different team members use their own clones and private Gemini keys, or the same computer sequentially. Run each participant once on a separate local Gradio process. No production logs or requests are written; the experiment calls the actual Gemini pipeline directly. Do not copy test fixtures or invent observations.

```bash
uv run python tools/timing_sprint.py A
uv run python tools/timing_sprint.py B
uv run python tools/timing_sprint.py C
```

Each participant handles six fictional cases, two per workflow. Click Start next case when ready. Manual cases start blank; template and AI cases offer editable drafts and a route. Read the facts and policy, verify/correct the route and reply, and click Save final checked reply / stop timer. Take breaks between cases only. If the terminal is stopped, completed cases are preserved. Each session writes `eval/sprint/timing_A.csv` (or B/C). Copy the three files into one repository's `eval/sprint/` folder. This is measured elapsed triage/draft/approval time, not measured active labor or specialist case resolution. Provider generation occurs before the participant sees the facts for assisted cases, so the design measures a blocking workflow, not parallel work.

```bash
uv run python tools/timing_sprint.py score
```

This computes matched three-way timing, route correctness and an illustrative cost using €18/hour. When all six cases have all three observations, it creates `timing_quality_review.html`. A fourth person who did not write the replies opens only that file, independently rates the final drafts, and exports `timing_quality_labels.csv` into `eval/sprint/`. Run the score command again. Do not claim quality or complete timing if measurements are missing. Review all final replies/comments for accidental personal data before committing anything.

## Opt-in v3 factual guard candidate

The existing diagnostic code was independently replayed on the 39 historical v3 human-rated replies and 15 holdout replies. It flagged 3/3 and 2/2 human failures, respectively, and 0/36 and 0/13 approved drafts; four additional specialist reviews (one failed draft was already in review). The same saved-output replay also reports a combined judge-plus-guard screen (FAIL if either the existing judge fails or the guard flags). Historical v3 agreement would rise from 35/39 to 38/39, and holdout from 14/15 to 15/15, using official labels. Retrospective only; small related samples and v3 post-hoc rule development. The guard does not correct a reply or prove it is safe.

```bash
uv run python tools/install_guard_candidate.py         # preview
uv run python tools/install_guard_candidate.py --apply # guarded change
uv run python -m unittest discover -s tests -v
uv run python tools/check_app_http.py
uv run python main.py drift-demo
```

If the installer says STOP, the source changed; do not bypass the hash check. The new environment flag `ENABLE_POST_DRAFT_GUARD=1` enables the existing factual checks after the unchanged v3 generation. It uses no extra provider calls; version suffix separates the candidate's feedback from historical v3. `ENABLE_FACT_GUARD=1` retains the v4 behavior, taking precedence. The default remains v3 unguarded. To try the candidate in a separate local service (macOS/Linux):

```bash
DEMO_MODE=0 ENABLE_FACT_GUARD=0 ENABLE_POST_DRAFT_GUARD=1 ENABLE_BANDIT=0 LOG_DIR=logs/postguard-candidate PORT=7868 uv run python app.py
```

Open http://127.0.0.1:7868. Try the historical x06 and x09 inputs and normal and review cases; real Gemini generations can differ from saved outputs. Confirm factual warnings and specialist review when a warning occurs. Use the existing tests to verify exact mocked payload equality, two provider calls, logging version separation, good reply not flagged, v4 precedence and failure remains reviewed. Do not change the default Render configuration solely on this retrospective evidence. Candidate testing is separate; historical results still describe the unguarded v3 prompt.

## Optional independently labelled training candidate

Only if the team has time after collecting routing and timing observations:

```bash
uv run python tools/train_candidate_sprint.py prepare
```

Open `eval/sprint/train_review.html`. New fictional inputs are disjoint from the diagnostic, development, holdout and reference sets. The tool samples cases for coverage; **the team supplies every target label**. Have separate reviewers for training vs diagnostic set where possible. Export `train_labels.csv` to `eval/sprint/`. At least 40 genuine labels and both classes are required, plus at least 12 diagnostic labels.

```bash
uv run python tools/train_candidate_sprint.py score
```

The candidate uses the original optimizer, regularization and fixed cutoff. It compares rules, original synthetic ML/hybrid, and human-labelled ML/hybrid on the frozen diagnostic labels, development and holdout. Outputs `eval/sprint/candidate_train.csv` and `train_candidate_summary.json`. This file is NOT placed in `data/train.csv` automatically, because that would silently change the production model, reference features and version. If you choose a new production model, run a new locked evaluation, review thresholds, rebuild reference features, recheck alerts, repeat live evaluation, and record new human labels on new drafts. No claim of real customer outcomes from fictional human labels.

## Operational trade-offs

```bash
uv run python tools/ops_sprint.py offline
```

Analyzes the actual saved four-arm checkpoint latencies and calibration rates. Includes illustrative expected alert error loss (false alert vs missed shift), and a historical latency screen. No API calls. If time and provider quota permit, optional actual 12-second cooperative retry-budget pilot, with six fixed holdout cases and alternating budget order:

```bash
uv run python tools/ops_sprint.py live
```

This makes 12 supported requests with real Gemini; records live/fallback modes, latency, cost and route. It does not evaluate human quality or promise a hard deadline. Keep the results separate and do not activate the retry budget until the trade-off is acceptable.

## Report actual results, not promises

- Use `summary.json` for blind routing and draft ratings, `timing_summary.json` for elapsed time and quality, and optional `train_candidate_summary.json`, `ops_offline_summary.json`, `budget_live_summary.json` for later experiments. All go under `eval/sprint/`.
- The current holdout's 13/15 PASS rate would be 8/15 under the first-reading stricter treatment of five disputed handoffs. This is a sensitivity scenario, not replacement human labels. Keep official labels and ask the team to resolve the policy ambiguity before commercial use.
- Historical v3 + holdout actual latency: 48/54 live replies completed within 12 seconds; six exceeded it. Historical maximum 69.074 s, holdout maximum 34.513 s. A short budget may lose some of these successes; actual budget results require live testing.
- The four-arm study observed 19/78 Gemini fallbacks; local templates may be useful but need human comparison. Do not claim a new fallback implementation or real-time savings that were not tested.
- Drift calibration at 25% shift: legacy/candidate detection 79.8%/5.0% at 20, 94.0%/61.0% at 50, 99.8%/93.4% at 100. False-alert rates 44.8%/5.0%, 42.2%/6.8%, 43.8%/3.4%. Conditional trade-off: at 10% assumed shifted windows and fivefold cost of a miss, the expected-loss model favors legacy at 20 and calibrated at 50/100. These are assumptions, not measured production error rates. Keep official policy unless the team explicitly approves and re-verifies a candidate.
- Do not claim the RL bonus without a genuine, observed feedback-driven exploitation transition. Continue the existing isolated local pilot only with genuine feedback. Preserve the existing audit by using a new `--out eval/sprint/bandit_new_audit.json` path. Warm-up/exploration alone is not evidence; do not coordinate votes to force a desired style.
- AI disclosure: new experimental code, fictional candidate inputs and candidate guard installer are AI-assisted; actual human ratings and timings must be supplied by real team members. Explain who rated and how, the limits of each experiment, and the final team decision. Never commit `.env`, private logs, raw credentials or unrelated local files.

## Validation and limitations of this package

Python syntax compiled for all new scripts. Tested browser worksheet JavaScript syntax, immutable worksheet checks, blind comparison scoring, matched timing allocation/scoring, and the real Gradio 6.5.1 component/event construction with mocked pipeline callbacks. Reconstructed the exact original NumPy logistic training algorithm; two held-out scores matched saved scores to four decimals and the optional-case grid had ample disagreements. Independently replayed the diagnostic regex logic against actual saved GitHub replies. The installer transformation was tested on exact matching code fragments. Full locked-repository integration and real Gemini calls **were not possible in the assistant environment** (repository connector is read-only for branch creation and full clone/download was unavailable); run the commands above in your actual clone. No experimental fixtures or invented labels are included. The previous report-only patch is not part of this package.
