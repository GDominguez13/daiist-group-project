# ParcelPilot submission evidence and reliability kit

This package is additive: it does not overwrite your app, report, evaluation history, pipeline, monitoring code or teammate's PR. Prepared against `main` SHA `3caeea8e8b8b06409a0327e851b9630ff280eefa` and inspected PR #6 head `40b790c893b0f41fc899c8584a38a27c5aa15b75`. GitHub connector read access worked; branch creation returned HTTP 403. Direct cloning in the execution environment was blocked by network/DNS. Install locally, test, then commit. Do not merge PR #6 until its author approves.

## 1. Install in VS Code (Mac)

Download `parcelpilot_submission_kit.zip` into Downloads. Stop a running app with Control+C. In the existing cloned project terminal run each line, checking for errors:

```bash
git status
# Stop if there are modified/untracked files you need to preserve.
git switch main
git pull --ff-only origin main
git switch -c submission-evidence-and-reliability
unzip -n ~/Downloads/parcelpilot_submission_kit.zip -d .
uv sync --frozen
uv run python -m unittest discover -s tests -v
uv run python eval/submission_audit.py --run v2
uv run python eval/drift_study.py
DEMO_MODE=1 uv run python main.py drift-demo
```

`unzip -n` will not overwrite existing files. The archive has root-relative paths, not a nested project folder. Results are in `eval/audit/`. The audit needs no API calls. Verify results against report draft. If v3 has been merged, also run `uv run python eval/submission_audit.py --run v3`; the script handles incomplete labels as lower/upper joint-success bounds. If a folder is missing, don't substitute another run or copy labels.

## 1b. Enable the independent operational monitoring upgrade

The new monitoring module adds live Gemini count, provider fallbacks, offline and rejected counts, correct denominator fallback and quality-warning rates, feedback coverage and p95 latency. It also adds time-series fallback and warning rates. No routing logic or alert thresholds change. Preview then apply on this evidence branch:

```bash
uv run python tools/enable_ops_metrics.py
uv run python tools/enable_ops_metrics.py --apply
git diff -- monitor.py
uv run python -m unittest discover -s tests -v
PORT=7864 uv run python app.py
```

Open http://127.0.0.1:7864, assess a fictional case and refresh Monitoring. Stop with Control+C. If any test or callback fails, don't merge the `monitor.py` change: `git restore monitor.py` will undo it **only if your branch had no unrelated edits to that file**. Adding `ops_health.py` alone is harmless. The upgrade never presents warnings or lack of warnings as verified draft quality.

## 2. Read and finalize report

`REPORT_EVIDENCE_DRAFT.md` consolidates actual saved evidence and explicitly marks what is hypothetical, experimental, or pending. Use it as the starting point for the team-reviewed `REPORT.md` (not a finished submission). Fill group, section, real public URL, configuration, final tag, baseline observations, team decisions and disclosures. Preserve source evidence and update if the final pipeline differs. Update `CONTRIBUTIONS.md` with the actual team members and truthful account of your own work. Do not claim you personally authored AI-generated work without disclosure.

## 3. Choose routing policy WITH the team

The candidate `routing_guard.py` preserves model score and escalation and adds mandatory policy reasons. Adding the module changes nothing in production. The retrospective comparison shows 45/46 hybrid vs 41/46 current and 46/46 rules-only, but the expected routes closely encode the policy. There is no independent validation and no new live draft evaluation yet. Do not switch solely to chase this number.

If the team wants to integrate the guard after PR #6 is resolved, do it on a separate branch from the latest main. Keep the existing evidence kit merged first. Preview:

```bash
uv run python tools/enable_guard.py
```

Only after approval, and on the correct new branch:

```bash
uv run python tools/enable_guard.py --apply
git diff -- pipeline.py
uv run python -m unittest discover -s tests -v
DEMO_MODE=1 uv run python main.py drift-demo
```

The patch is anchor-checked and refuses unfamiliar changes rather than overwriting the whole pipeline. It passes the combined route to Gemini and logs the candidate routing version and reasons. It does not change `component_a()` raw model scores or drift features. Then perform a fresh live run (`uv run python evaluate.py --run hybrid-v3-final` or another unused descriptive name) and collect human labels for those exact drafts, followed by `--judge-only --run hybrid-v3-final`. If the team cannot finish in time, keep the already evaluated pipeline and report the candidate as an experiment. Do not relabel old outputs as new results.

## 4. Run the staff-time baseline (two different people)

Only real observations count. Use the actual final candidate config and private Gemini key. Both participants should understand the same policy, but not see saved answers/labels. This terminal trial measures elapsed workflow time including actual API wait, and both participants must write/verify the final response. It is not a production study or an exact measure of active labor. Two people each do 10 cases, alternating manual/assisted; case order is seeded and opposite assignment for A/B so each case has both workflows. Participant A runs:

```bash
uv run python eval/timing_trial.py --participant A
```

Participant B independently runs:

```bash
uv run python eval/timing_trial.py --participant B
```

Use the same cloned project or copy the generated anonymous `eval/audit/timing_B.csv` into A's project (only fictional inputs/drafts). Do not open the other person's answers while working. Ctrl+C can stop, and completed cases are retained. Run:

```bash
uv run python eval/timing_trial.py --summary
uv run python eval/summarize_timing.py eval/audit/timing_paired.csv
```

A third teammate should review `timing_blind_review.csv` against the case facts and fictional policy without opening `timing_review_key.csv`. Fill PASS/FAIL and a short comment, then run `uv run python eval/timing_trial.py --quality` to cross-match by review ID and summarize human reply quality. Report paired elapsed times, final routing quality, reply quality and fallback count; acknowledge the small sample, different operators, curated cases and terminal workflow. Don't invent results if this isn't completed. No real identifiers in any response or file.

## 5. Monitoring decision and optional bandit

`eval/drift_study.py` uses the real pipeline classifier and monitor, never Gemini, and checks that committed reference features match the classifier. The generated `drift_stress.csv`, `drift_features.csv`, `drift_candidates.csv` and `drift_study.json` quantify fixed demo and resampled alerts. Candidate threshold changes are NOT applied. Team chooses a policy based on tradeoffs and repeats the official demo. Do not claim simulated windows are actual customer traffic.

Optional: genuine logged feedback can be analyzed by `uv run python eval/bandit_trace.py`. If hosted logs are needed, export them with the existing `main.py export-logs` instructions in SETUP.md (DB URL private). To test locally, enable `ENABLE_BANDIT=1` in `.env`, use the app on fictional cases, and ask teammates to give genuine feedback. Don't fabricate votes or manipulate feedback to earn the bonus. `bandit_trace.json` shows actual eligible feedback, greedy preference changes, and later observed choices; it cannot infer a specific random-exploration event. Keep bandit off in controlled final evaluations.

## 6. Commit only reviewed files

Inspect `git status` and `git diff`. The package does not contain a key, `.env`, logs or user ratings. Stage only new code and evidence you've reviewed, e.g.:

```bash
git add routing_guard.py ops_health.py tests/test_routing_guard.py tests/test_ops_health.py eval/submission_audit.py eval/drift_study.py eval/timing_trial.py eval/bandit_trace.py tools/enable_guard.py tools/enable_ops_metrics.py START_HERE.md REPORT_EVIDENCE_DRAFT.md
# If you enabled and tested the operational metrics:
git add monitor.py
git add eval/audit/v2_audit.json eval/audit/v2_routing_comparison.csv eval/audit/drift_stress.csv eval/audit/drift_features.csv eval/audit/drift_candidates.csv eval/audit/drift_study.json
git commit -m "Add reproducible routing, quality and drift evaluation studies"
git push -u origin submission-evidence-and-reliability
```

Open PR to your group's main branch. Review generated evidence and disclose AI assistance. Add final report separately after team approval. Do not merge untested production changes or overwrite any teammate's in-progress files. Review any timing outputs for privacy before committing. `eval/audit` may contain local trial files; stage selectively.

## 7. Release gate

- Confirm which pipeline/prompt version is on main, and evidence matches it.
- Complete/report baseline honestly; final report and contribution log complete.
- Verify real Render URL, live Gemini response and actual Monitoring/feedback. Render dashboard must show configured Gemini key and database; never share values.
- Run professor checker in fresh clone with own keys; `uv run python check.py --url YOUR_ACTUAL_RENDER_URL`. It may call Gemini repeatedly during drift demo. Offline checker alone is not evidence of live service.
- Rehearse normal, review/failure, Monitoring; open Render before presenting. Verify actual mode `gemini_agent` rather than fallback.
- Merge approved changes, agree final commit, `git switch main`, `git pull --ff-only origin main`, `git tag final`, `git push origin final`. If tag already exists, stop; do not force-move it without team agreement.
- Open final PR from group main to instructor's original main; upload PR link, public app URL and repository ZIP on Blackboard by 23:59, Nov 30. One submission per team.

## Testing and provenance

Eight unit tests passed: four candidate guard tests (boundaries, interaction, missing parcel, preservation of score/escalation) and four operational metrics tests (correct denominators, empty state, time-series signals and legacy records). Syntax validation passed. Anchor checking and synthetic fixture tests for the guard patch and bandit audit also passed. Offline audit was exercised with reconstructed minimal CSV fields retrieved from GitHub and checked against v2 saved summaries. The classifier-only and PSI implementations were reconstructed locally from inspected source; all 36 reference and 39 supported saved scores matched to four-decimal tolerance. The 3,000-window stress study was executed, including alternative thresholds. The actual full repository could not be cloned here; complete local integration tests, exact locked dependency environment, live Gemini, Render database, real timing and real bandit feedback are not verified. The optional guard patch and timing/bandit tooling must be checked locally; no real user observations were invented. All new code and report consolidation are AI-assisted.
