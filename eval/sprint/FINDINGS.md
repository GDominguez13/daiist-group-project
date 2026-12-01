# Additional comparative evaluation and improvement sprint

## Scope and reproducibility

This supplementary study investigates whether the original synthetic-trained classifier and Gemini drafting pipeline add value over deterministic routing and templates. It also examines human-labelled training, an opt-in post-draft factual safeguard, and monitoring trade-offs. The original deployed configuration is retained; the candidate classifier and safeguard are not claimed to be deployed. AI assistance was used to design the experiments, implement tools and draft this analysis; the recorded labels were supplied by team reviewers. Cases are fictional, not real customer records. The team should verify this disclosure and identify actual individual contributions before submission.

Reproduction: `uv run python tools/evidence_sprint.py score`, `uv run python tools/train_candidate_sprint.py score`, `uv run python tools/ops_sprint.py offline`. The closeout audit can be reproduced with `uv run python tools/parcelpilot_closeout_audit.py`. The original frozen worksheets, hidden keys, human labels, manifests, per-case results and JSON summaries are retained in `eval/sprint/`. Do not regenerate the worksheets after collecting labels.

## Incremental value of routing ML

The new diagnostic set contains 24 AI-designed fictional cases, sampled equally from agreement and disagreement strata in a pool of non-mandatory cases (12 of 57 disagreement and 12 of 215 agreement candidates). All 24 human judgments were routine. The original rules-only comparator agreed with 24/24 labels (100%; Wilson 95% interval 86.2–100%), while the original hybrid agreed with 12/24 (50%; 31.4–68.6%). The 12 discordant comparisons all favored rules (exact paired McNemar p = 0.000488). This intentionally disagreement-enriched sample is not a population accuracy estimate; the absence of positive labels prevents estimation of review recall on this set. The test demonstrates unnecessary escalation on these cases, not a production false-positive rate.

### Human-labelled classifier candidate

The training set consists of 60 separate AI-designed fictional inputs with human labels (18 review, 42 routine). The candidate uses the same feature representation, logistic regression optimization and 0.4 effective decision cutoff as the original classifier. The deterministic mandatory rule floor remains unchanged. Results below concern supported routing cases only, not the full refusal or end-to-end task.

| Routing configuration | Diagnostic (24) | Development (39) | Holdout (15) |
|---|---:|---:|---:|
| Rules only | 24/24 | 39/39 | 15/15 |
| Original synthetic ML | 12/24 | 33/39 | 9/15 |
| Original synthetic hybrid | 12/24 | 38/39 | 15/15 |
| Human-labelled ML | 24/24 | 31/39 | 10/15 |
| Human-labelled hybrid | 24/24 | 39/39 | 15/15 |

The candidate hybrid removes 13 unnecessary reviews across these three selected sets while preserving 18/18 expected mandatory reviews through the rule floor. However, raw candidate ML detects only 5/18 expected reviews across development and holdout (original raw ML: 7/18). Rules alone match the candidate hybrid throughout. The new training audit identifies 17/20 mandatory cases labelled review and 3/20 labelled routine, versus 1/40 optional cases labelled review. Conflicts M14 (three previous contacts), M29 (missing parcel) and M47 (value exactly EUR 220) remain in the original human labels; these are policy conflicts, not proven reviewer mistakes. The original labels and results are preserved. No causal claim that human rather than synthetic supervision produced the improvement is warranted: dataset size, sampling and labels changed together. Neither candidate is validated on real customer outcomes. The candidate should not replace the deployed classifier without independent evaluation, full pipeline re-evaluation and monitoring-reference updates.

Evidence: `eval/sprint/summary.json`, `train_candidate_summary.json`, `train_labels.csv`, `train_key.csv`, `closeout_audit.json` and `train_candidate_*.csv` (within `eval/sprint/`).

## Blinded draft comparison

Twelve matched cases were selected from 30 available successful saved v3 generations; two drafts per case were presented without source identifiers, in randomized order. The deterministic rules/template configuration was approved on 10/12 (83.3%; Wilson 95% interval 55.2–95.3%) and the hybrid/Gemini configuration on 8/12 (66.7%; 39.1–86.2%). Both passed in seven pairs, only the template passed in three, only Gemini passed in one, and neither passed in one. The 16.7 percentage point observed template advantage is inconclusive (exact paired McNemar p = 0.625). This is a whole-configuration comparison, conditional on successful live generation, on existing development cases. It cannot establish a causal or general quality advantage. No reviewer comments were supplied, so individual rejection reasons remain unconfirmed. Provider fallbacks must be counted separately, not silently excluded from an overall business claim.

## Optional factual safeguard

`ENABLE_POST_DRAFT_GUARD=1` enables narrow post-generation diagnostics without modifying the v3 Gemini prompt or adding a provider request. The component version identifies the safeguard; flags request human inspection rather than correct or approve a reply. The default remains unchanged. Retrospective replay on the existing v3 and holdout drafts flags 5/5 previously rejected replies and 0/49 previously approved replies, with four additional review requests across the two sets. Combining the historical judge with the flag improves agreement from 35/39 to 38/39 on v3 and 14/15 to 15/15 on holdout. The checks were developed using known failures, so these results are optimistic and do not establish independent performance.

On the new blind comparison, the same diagnostics flag none of the four rejected Gemini drafts and none of the eight approved Gemini drafts. They also flag none of the 12 templates (two rejected). Thus a lack of warning is not evidence that a draft is acceptable. The candidate is a supplementary factual check, not a general quality judge. The original holdout labels yield 13/15 approved; a stricter alternative reading of five disputed labels yields 8/15. This is a sensitivity scenario, not a new adjudication.

Local regression result: 110/110 unit tests passed (including four new guard integration tests); event-loop resource warnings were emitted but did not fail the suite. The official drift demonstration also passed: normal 24 inputs quiet (maximum PSI 0.244, threshold 0.556); shifted 16 inputs alerted (maximum PSI 11.618, threshold 0.722). These tests do not establish fresh live Gemini performance or current Render deployment status.

## Provider availability and monitoring trade-offs

The existing controlled comparison yielded 30/39 successful v3 live generations and 29/39 v4 live generations (19/78 fallbacks combined). All 30 successful v3 generations in that run arrived within 12 seconds; 28/29 v4 successful generations did. This is historical latency screening, not actual enforcement of a hard deadline. The observed total estimated API costs in those arms were EUR 0.0120136 and EUR 0.0141035 respectively. Do not combine these run-specific latency measurements with other live runs without identifying the cohort.

A sensitivity analysis of previously saved drift resampling results assumed a 25% shift, 10% shifted windows and a missed-shift cost five times a false alert. Relative expected losses were:

| Window | Legacy PSI | Calibrated joint PSI |
|---|---:|---:|
| 20 | 0.5042 | 0.5200 |
| 50 | 0.4098 | 0.2562 |
| 100 | 0.3952 | 0.0636 |

At 100 observations, the calibrated candidate reduced scenario loss by about 83.9%, but legacy PSI performed slightly better at 20 observations. The rates are resampling estimates, not production event rates; frequency and costs are assumptions. Retain the current monitoring default pending independent validation; investigate sample-size-dependent alerts in subsequent work.

## Business recommendation and remaining evidence

The supervised AI prototype is suitable for continued controlled evaluation, not autonomous or real operational deployment. Neither the original classifier nor the human-labelled candidate demonstrates incremental routing value over rules on the tested sets. Gemini's incremental quality advantage is likewise unproven, and fallback frequency introduces an additional operational cost. Deterministic rules and templates remain the preferred provisional operational baseline on current evidence, subject to further representative handling-time and quality validation. Human approval remains mandatory, with deterministic escalation as a safety floor. Do not activate candidate flags or substitute the candidate training file in the release solely based on these results.

The counterbalanced timing study is complete: two participants, ten matched fictional cases, mean manual handling 77.0 s versus 88.7 s assisted, and medians 63.0 versus 70.8 s. The assisted workflow was faster in four of ten pairs; all ten assisted generations were live. Excluding the documented interrupted n21 observation gives 82.2 versus 74.9 s. The full sample is primary; the exclusion is sensitivity only. At assumed 6,000 cases/month and EUR 18/hour, the report projects about EUR 353 additional monthly cost for assistance including estimated API cost, not observed commercial losses. See [the main report](../../REPORT.md) and [paired observations](../audit/timing_paired.csv). The third human reviewer rated all 20 final replies with workflow hidden: manual 10/10 PASS, assisted 10/10 PASS; see [quality summary](../audit/timing_quality_summary.json). The study does not establish time savings or generalize to real agents. A separate actual-log adaptive continuation is documented in [the main report](../../REPORT.md) and [the new audit](bandit_final_attempt.json).
