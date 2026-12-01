# ParcelPilot | Release evidence map

**Product:** [Public Render application](https://parcelpilot-daiist.onrender.com) · [Setup](SETUP.md) · [Official report](REPORT.md) · [Contributions](CONTRIBUTIONS.md)

**Evaluated release configuration:** v3 policy prompt, fixed concise, tabular ML + mandatory review floor, legacy PSI. All drafts require staff approval. Optional v4 and post-draft factual checks, joint-window calibration and adaptive style remain separately identified candidates; they are not the fixed-style historical evaluation. Fictional data only.

## Grading navigation

| Course requirement | Primary evidence | Interpretation |
|---|---|---|
| Business decision and baseline (15%) | [Report](REPORT.md), [template comparator](eval/audit/template_baseline_summary.json), [sensitivity](eval/audit/business_sensitivity.csv), [incremental economics](eval/audit/historical_tradeoffs.json) | Manual handling and template comparisons. Staff time measured on 10 paired cases by two people ([timing](eval/audit/timing_paired.csv)): 77.0 s manual vs 88.7 s assisted, so no time saving is shown; the euro scenario is recomputed with these times in REPORT §7. |
| Connected components (30%) | [Pipeline](pipeline.py), [safety rule floor](routing_guard.py), [app](app.py) | Route from tabular ML and mandatory rules is passed to the Gemini tool-using agent. No sending or transactions. |
| Evaluation (20%) | [V3 results](eval/runs/v3/summary.json), [human labels](eval/runs/v3/human_labels.csv), [judge agreement](eval/runs/v3/judge_vs_human.csv), [four-arm operational analysis](eval/audit/live_four_arm/analysis.json) | Historical 36/39 human approval and 42/46 joint success; newer 137 AI assessments are separate. A small held-out check (15 new cases, 13/15 human PASS) is in [`eval/runs/holdout-v3`](eval/runs/holdout-v3), labelled by two people independently (agreement 14/15, Cohen's kappa 0.76). |
| Operations (15%) | [Hosted proof](eval/audit/deployment_evidence.json), [drift stress](eval/audit/drift_study.json), [joint-window calibration](eval/audit/joint_drift_calibration.csv), [monitoring](monitor.py), [CI](https://github.com/GDominguez13/daiist-group-project/actions) | Actual live endpoint and Postgres persistence evidence; resampling is not measured production drift. |
| Optional RL (+10%) | [Verified adaptive trace](eval/sprint/bandit_final_attempt.json), [simulation](eval/audit/bandit_simulation.csv), [policy](bandit_policy.py) | 34 live decisions, 31 ratings, 30 verified reward updates, zero mismatches; exploitation changed from concise to steps. Bonus subject to instructor assessment. |
| Presentation (20%) | Public App and Monitoring tabs | Live normal case, review/refusal and monitoring. Actual team presentation and questions not established by code. |

## Evidence hierarchy

1. **Official report:** `REPORT.md` is the one authoritative interpretation. Older `REPORT_*` drafts and addenda are kept in [`docs/archive/`](docs/archive/) for provenance, not as alternative final reports.
2. **Saved human evaluation:** `eval/runs/v2/`, `eval/runs/v3/` and `eval/runs/holdout-v3/`; labels apply to those exact drafts. The staff timing trial is in `eval/audit/timing_*.csv`. Top-level evaluation results retain earlier v1 evidence.
3. **Controlled experiment:** `eval/controlled_runs/live-four-arm/` includes the 184 checkpoints, exact manifest, review worksheet and unblinding key. `eval/audit/live_four_arm/ai_review.csv` contains the separate AI assessor's ratings. The replay uses already generated templates and does not change deployed fallback behaviour.
4. **Operations and feedback:** only aggregate public evidence under `eval/audit/`; raw application logs, database URLs, keys and private receipts stay out of Git.
5. **Synthetic studies:** routing invariants, drift stress/calibration and bandit simulation test assumptions and implementation, not real customer behaviour.

## Reproduction

```bash
uv sync --frozen
uv run python tools/final_release_check.py --full --require-report
```

The rehearsal replays saved evidence, performs offline HTTP and drift checks, and writes temporary outputs. It does not re-generate historical Gemini drafts, send feedback or establish new hosted availability. The hosted app is checked separately with `tools/verify_live_release.py` (latest result: [`eval/audit/final_hosted_smoke.json`](eval/audit/final_hosted_smoke.json)).


## Additional comparative evaluation sprint

- [Consolidated findings](eval/sprint/FINDINGS.md)
- [Human comparative results](eval/sprint/summary.json)
- [Human-labelled classifier](eval/sprint/train_candidate_summary.json)
- [Training and failure audit](eval/sprint/closeout_audit.json)
- [Operational analysis](eval/sprint/ops_offline_summary.json)
- [Reproduction instructions](SPRINT_README.md)

The original evaluated configuration is retained. The candidate
classifier and optional factual safeguard are experimental.
Local verification passed 110 tests and nine offline release stages.

- [Additional actual-log adaptive trace](eval/sprint/bandit_final_attempt.json): verified feedback-driven exploitation transition; no claim of quality improvement.

- [Blind final-reply quality](eval/audit/timing_quality_summary.json) and [human ratings](eval/audit/timing_blind_review.csv).
