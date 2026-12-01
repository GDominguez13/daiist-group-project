# ParcelPilot — Final project report

- **Team:** 1
- **Section:** B
- **App URL**: https://parcelpilot-daiist.onrender.com
- **Audited implementation:** merged evaluation sprint (PR #33); local offline rehearsal passed on 1 December 2026. The submission revision is identified by the team-approved `final` tag.
- **Submission revision:** `final`

## Executive summary

ParcelPilot is a supervised drafting workspace for parcel-support agents. It chains a tabular logistic-regression classifier and mandatory review rules with a Gemini agent that retrieves fictional support policies and drafts a response. Staff approve every draft; the prototype sends nothing and performs no refunds or account actions.

| Decision evidence | Result |
|---|---:|
| Historical v3 routing accuracy / macro-F1 | 45/46 (97.8%) / 0.9804 |
| Required review recall | 12/12 |
| Historical v3 human draft approval | 36/39 (92.3%) |
| Held-out human draft approval (15 new cases) | 13/15 (86.7%) |
| Human-confirmed end-to-end success | 42/46 (91.3%) |
| Historical median live latency / mean estimated API cost | 1.394 s / €0.00038755 |
| Measured staff time per case, manual vs assisted (10 paired cases, 2 people) | 77.0 s vs 88.7 s (median 63.0 vs 70.8 s); no time saving shown |
| Four-arm comparison | 184 evaluations; 19/78 Gemini fallbacks |
| Synthetic mandatory reviews missed | 0/2,637 |
| Real adaptive pilot | 34 live decisions, 31 rated, 30 verified reward updates; verified concise-to-steps exploitation transition |
| Deployment verification | Two live drafts, one refusal, 3/3 Postgres rows preserved after reported restart |
| Reproducibility | 110/110 tests and nine offline release stages passed locally after the additional evaluation sprint |

**Decision:** GO WITH CONDITIONS for an internal, supervised drafting assistant on fictional data, and NO-GO for sending replies automatically or for real customer use without independent validation. The conditions are that we keep the mandatory review rules, human approval of every draft and visible fallbacks, and that we keep the evaluated v3 configuration with the bandit and the candidate modes off. On our development cases the rules-and-templates comparator is as accurate as the AI system, so the extra value of the AI and the labour savings are not proven yet, and they are the first things we would measure in a real pilot.

## 1. Business process, baseline and success criteria

A support agent must interpret each parcel issue, determine whether specialist review is needed, consult policy and write a response. ParcelPilot supports late delivery, damaged items, missing parcels and refund requests. Its six inputs are issue type, days late, previous contacts, item value, item damaged and refund requested. These aggregate fields are sufficient for the prototype but do not establish every fact (for example, actual receipt or packaging condition).

The manual baseline is a staff member doing the entire task without the app: reading the case, choosing the route with the review rules and writing the reply, helped only by a sheet of reply templates. Before building the app we assumed four minutes per case; we have since measured it (below). A second baseline uses deterministic routing rules and policy templates; this tests whether a simpler system suffices. We still use an LLM for the reply because the Gemini agent may offer more flexible wording from retrieved policy text. Both templates and prompts require maintenance and validation after policy changes; any maintenance advantage is a hypothesis, not a measured result. Our results do not show that the Gemini replies are better than the templates (§4.4), and this is one of the reasons the decision is GO WITH CONDITIONS.

**Measured staff time.** Two team members (Alejandra and Emilia) handled the same 10 fictional cases with [`eval/timing_trial.py`](eval/timing_trial.py): each person did five cases manually and five with the app, with the workflows swapped between the two people, so every case was timed once each way. The script times from the moment the case is shown until the final route and reply are typed, including the Gemini call in the assisted cases. All ten Gemini drafts were live.

| | Manual (with templates) | Assisted (ParcelPilot) |
|---|---:|---:|
| Mean time per case | 77.0 s | 88.7 s |
| Median time per case | 63.0 s | 70.8 s |
| Mean without case n21 | 82.2 s | 74.9 s |
| Correct final route | 10/10 | 10/10 |
| Blind final-reply quality | 10/10 PASS | 10/10 PASS |

The assisted workflow was faster in only 4 of the 10 pairs. Assisted case n21 (212.9 s) is inflated because the participant asked questions about the procedure while the timer was running; without it the assisted mean is 7 seconds lower than the manual one, which is within the noise of 10 cases. In several assisted cases the participant rewrote the AI draft with her own template instead of editing it, which removes most of the possible saving. On this sample, **ParcelPilot does not make staff faster than a person with good templates**. The four-minute assumption was also far too high: with templates, manual handling took about one minute. Limitations: two people, ten cases, both participants already knew the cases, and one third team member rated the final replies with workflow hidden. The third human reviewer (Gonzalo) rated all 20 final replies with workflow identities hidden: manual 10/10 PASS, assisted 10/10 PASS (exact paired McNemar p = 1). This small study does not establish equivalent quality. See [`eval/audit/timing_quality_summary.json`](eval/audit/timing_quality_summary.json). Data: [`eval/audit/timing_A.csv`](eval/audit/timing_A.csv), [`eval/audit/timing_B.csv`](eval/audit/timing_B.csv), [`eval/audit/timing_paired.csv`](eval/audit/timing_paired.csv).

| Proposed acceptance criterion | Historical v3 observation | Interpretation |
|---|---:|---|
| No missed mandatory escalations on development tests | 0/12 | Met on these cases only |
| At least 90% human-approved live drafts | 36/39 | Point target met; Wilson 95% interval 79.7–97.3% |
| Median live response below 5 s | 1.394 s | Met historically; tail latency remains material |
| Mean API cost below €0.01 per supported request | €0.00038755 | Met historically, estimated prices |
| Handling time no worse than manual with templates | 88.7 s assisted vs 77.0 s manual (10 paired cases) | Not met on this small sample; blind final-reply approval: manual 10/10, assisted 10/10 |

The chosen task is intentionally limited to drafting and triage. No automatic sending, order lookup, refund approval or promises of completed actions are allowed. All policy wording is fictional; actual business policies require owner approval.

## 2. Connected AI architecture

```text
Six anonymous fields → strict schema guard
                         ↓
A · Tabular logistic regression → score and ML route
                         ↓ mandatory rule floor
B · Gemini function calling → lookup_policy → draft
                         ↓ quality and provider checks
                  Staff approval / escalation
                         ↓
        Request + feedback logs (PostgreSQL on Render)
                         ↓
        Monitoring: quality proxies, latency, cost, PSI
                         ↓ optional
             Feedback → next style selection
```

Component A uses regularized NumPy logistic regression, nine numerical features (five scaled/binary features and four issue indicators), trained on 2,400 synthetic rule-labelled records with 4% random label noise. Its score is uncalibrated. The uncertain interval begins at 0.40 and the review threshold is 0.60, so the effective ML escalation cutoff is 0.40. Mandatory conditions are missing parcel, at least eight days late, at least three previous contacts, value at least €220, or damage together with a refund request. The floor cannot be overridden by the classifier. The model is deliberately named `synthetic-logreg-v1-NOT-VALIDATED`, and the name is shown in the app and stored in every log, because it was trained only on synthetic rule-labelled data and has not been validated on real cases; this is why the mandatory rules, not the model, are the safety floor. If a team-labelled training file is added, the pipeline switches to the name `team-labeled-tabular-logreg-v1`.

Component B receives A's handling decision, uses Gemini function calling to retrieve an approved static policy, and generates routine or handoff wording. Internal review reasons stay with staff. Non-live responses, automated quality warnings and mandatory reviews require specialist handling. Unsupported input is refused without calling Gemini. All other drafts require approval. [`pipeline.py`](pipeline.py), [`routing_guard.py`](routing_guard.py), [`provider_safety.py`](provider_safety.py) and [`app.py`](app.py) implement this flow. The evaluated default is `synthetic-logreg-v1-NOT-VALIDATED+rule-floor-v1` with `gemini-3.5-flash-lite/gemini-tools-policy-v3`, concise style and bandit off.

## 3. Data and privacy

The team's 46 cases comprise 24 normal, 8 hard, 7 review and 7 unsupported cases; expected labels are 27 routine, 12 review and 7 out of scope. The 36 reference and 16 shifted inputs are distinct from the evaluation inputs by normalized text comparison. All three sets contain unique inputs, but they share scenario families and are not independently sampled customer traffic. The model was trained on synthetic rules rather than real outcomes. The same development cases informed routing and prompt changes.

Only fictional, non-identifying structured inputs are permitted. Strict validation refuses unsupported text without logging its raw content. Output sanitization removes recognized contact details. Request IDs are generated by the logger. PR #13 anonymized a name-like malformed fixture in five case sheets without changing historical outputs or labels; it did not rewrite Git history. Do not input actual names, addresses, order numbers, emails or customer messages. The prototype is not an authenticated customer-facing system. See [`data/README.md`](data/README.md), [`eval/cases.csv`](eval/cases.csv), [`eval/reference.csv`](eval/reference.csv), [`eval/shifted.csv`](eval/shifted.csv), and [`eval/audit/rejected_fixture_migration.json`](eval/audit/rejected_fixture_migration.json).

## 4. Evaluation

### 4.1 Historical component and joint performance

Human labels refer to the exact saved drafts, not future generations from the same model. Sources: [`eval/runs/v2/`](eval/runs/v2/), [`eval/runs/v3/`](eval/runs/v3/), [`eval/audit/v3_audit.json`](eval/audit/v3_audit.json), [`eval/audit/historical_tradeoffs.json`](eval/audit/historical_tradeoffs.json).

| Metric | v2 | v3 |
|---|---:|---:|
| Routing accuracy (46 cases) | 41/46 (89.1%) | 45/46 (97.8%) |
| Macro-F1 | 0.891 | 0.980 |
| Required review recall | 8/12 | 12/12 |
| Required review precision | 8/9 | 12/13 |
| Human-approved supported replies | 24/39 | 36/39 |
| Automated combined checks | 41/46 | 45/46 |
| Human-confirmed joint success | 28/46 | 42/46 |
| Supported cases escalated | 9/39 | 13/39 |
| Correct refusals | 7/7 | 7/7 |

Joint success requires correct routing and a human-approved reply, or correct refusal. It is not the automatic structural score. On matched v2/v3 supported IDs, 24 PASS remained PASS, 12 FAIL became PASS and three FAIL remained FAIL. Initial v1 had 6/33 human PASS; the denominator differs because of provider failures. Different team members rated v2 and v3, so rater differences and development-set reuse limit conclusions. Preliminary AI comments were reportedly shown for some drafts; judge verdicts were hidden until labels were complete. This is not a fully independent blinded evaluation.

The raw v3 classifier alone achieved 40/46 correct, macro-F1 0.866 and 7/12 review recall. The mandatory rules improve this to 45/46 and 12/12; one additional review remains (h08). The rules-only comparator achieves 46/46 on this rule-aligned set. The classifier's incremental benefit is unproven; the safety floor is the important demonstrated protection. Its intended role is different from the rules: each rule looks at one factor, while the model weighs all the factors together. In the synthetic grid it sent 35 of the 243 cases where no rule fires to a colleague, and h08 (six days late, two previous contacts, €150) is one example of a case with several moderate risk factors and no rule. Whether these extra reviews are right cannot be checked without real labelled cases, so the next step is to retrain the model on cases that people label by looking at the whole case, instead of on labels produced by the rules. The synthetic boundary grid covers 2,880 combinations: all 2,637 mandatory cases escalated, 35/243 optional cases also escalated, 13/13 malformed cases refused, no label-consistency violations or adjacent score decreases. This is an invariant test, not independent prediction accuracy.

### 4.1b Held-out check

After the v3 evaluation, we ran 15 new cases ([`eval/holdout_cases.csv`](eval/holdout_cases.csv), run [`eval/runs/holdout-v3`](eval/runs/holdout-v3)) that had not been used to change the prompt. An AI assistant proposed the cases around the edges of the review rules (for example €219.99 and €220, seven and nine days late, two and three previous contacts), and Emilia reviewed them and labelled all 15 drafts blind with the same criteria as v3. Routing was correct in 15 of 15 cases, while the classifier alone sent none of the six cases that need a colleague to review, which supports keeping the rules as a safety floor.

13 of 15 drafts passed (86.7%; with only 15 cases, the Wilson 95% interval, which quantifies sampling uncertainty under binomial assumptions, not population generalizability, is 62.1–96.3%), close to the 92.3% in-sample result. The two failures repeat the two known data problems: x06 assumes the packaging was damaged when the data only says the item is not marked as damaged (as in n09), and x09 suggests returning a parcel that may not have arrived (as in n07). Five review drafts were first labelled FAIL because they promise a follow-up reply and tell the customer there is no need to contact us again. The same wording passed in v3 and comes from our own next-step policy, so they were relabelled PASS for consistency; under that stricter first reading the result would be 8/15, and the business should still review that wording. The judge agreed with 14 of 15 labels (kappa 0.63) but missed x06. **Second human rater.** Alejandra then labelled the same 15 drafts independently with the same criteria, without seeing Emilia's labels or the judge's verdicts (an AI assistant showed the drafts one by one; she decided every label): 12 PASS / 3 FAIL ([`eval/runs/holdout-v3/human_labels_alejandra.csv`](eval/runs/holdout-v3/human_labels_alejandra.csv)). The two raters agreed on 14 of 15 drafts (93.3%, Cohen's kappa 0.76). Both failed x06 and x09. The only disagreement is x14 (damaged item plus refund request): Alejandra failed it because the reply ignores the refund request, the same problem as h03 in v2. She also passed all five review drafts with "we will reply to this message" on her first reading, treating it as a reasonable next step, which supports the relabelling above. With only 15 cases this is a small check, not a precise estimate. Median latency was 1.42 s, and the 15 requests cost about €0.006.

### 4.2 LLM judge versus team labels

| Judge/rubric and saved drafts | Agreement | Human FAILs detected | Cohen's κ |
|---|---:|---:|---:|
| Original rubric, v2 | 28/39 (71.8%) | 5/15 | 0.33 |
| Revised rubric, same v2 drafts | 34/39 (87.2%) | 11/15 | 0.719 |
| Revised rubric, v3 drafts | 35/39 (89.7%) | 0/3 | −0.04 |

The revised judge receives all six facts and the team's policy criteria. Its revised v2 result is in-sample; the v3 result is worse than always-PASS (36/39, 92.3%). Neither the structural checks nor the judge caught the three historical v3 human FAILs. Human approval remains essential. Source: [`eval/runs/v3/judge_vs_human.csv`](eval/runs/v3/judge_vs_human.csv) and the corresponding v2 runs.

### 4.3 Tokens, estimated euros and latency

Historical v3 supported live requests (39/39): mean 807.38 input and 75.36 output tokens, estimated €0.0151144 total excluding the judge, €0.00038755 per live request; including refusals, €0.00032857 per all 46 requests. Judge cost was separately €0.0104742. The recorded model-specific paid-tier estimates use $0.30/$2.50 per million input/output tokens and illustrative USD/EUR 0.90, not invoices or current FX verification. Median live latency 1.394 s, p95 37.910 s (interpolated), maximum 69.074 s; all-case median 1.337 s. Six of 39 live calls exceeded five seconds and four exceeded twenty. The median alone understates operator waiting risk.

### 4.4 Four-arm controlled operational comparison

We ran the same 46 cases through four versions of the system (the four "arms"): rules + templates, ML + templates, ML + Gemini v3 and ML + Gemini v4. All 184 results (46 cases × four arms) are saved in [`eval/controlled_runs/live-four-arm/`](eval/controlled_runs/live-four-arm/). Case order was randomized and arm order counterbalanced; the two Gemini arms used the same model, fixed concise, three maximum attempts and no transaction budget. These are the same development cases, not a new independent holdout. Results and the separate AI review are in [`eval/audit/live_four_arm/analysis.json`](eval/audit/live_four_arm/analysis.json).

| Metric | Rules + templates | ML + templates | ML + Gemini v3 | ML + Gemini v4 |
|---|---:|---:|---:|---:|
| Correct routes / 46 | 46 | 45 | 45 | 45 |
| Eligible drafts / 39 supported | 39 | 39 | 30 | 29 |
| Provider fallbacks | 0 | 0 | 9 | 10 |
| Supported final reviews / 39 | 12 | 13 | 20 | 21 |
| Median supported latency (s) | .000486 | .000733 | 1.667 | 1.852 |
| p95 supported latency (s, nearest rank) | .000702 | .002152 | 11.183 | 15.639 |
| Observed total tokens | 0 | 0 | 27,541 | 35,390 |
| Observed total API cost (€) | 0 | 0 | .0120136 | .0141035 |
| Separate AI PASS / available drafts | 39/39 | 39/39 | 28/30 | 26/29 |
| AI-assessed joint success / 46 | 46 | 45 | 34 | 32 |

All arms detected 12/12 mandatory reviews and rejected seven unsupported cases. The deterministic arms have identical wording on 38/39 supported cases. The 137 available drafts were assessed by ChatGPT against the team's existing criteria, knowing configuration identities and previous failures. No new human labels exist in the worksheet. These AI ratings are unblinded and uncalibrated; they do not prove perfect template quality or replace the historical human ratings. On 26 paired live/live drafts, 23 both passed the separate AI assessment, one favoured v3, one favoured v4 and one failed both.

Across 78 supported Gemini transactions, 19 ended in fallback (24.4%). Seven of those had partial provider usage: 3,335 observed tokens and €0.0011499 estimated cost. Missing responses may still incur charges; the metadata does not establish root cause. The fallback accounting improvement preserves this observed usage. The currently deployed system returns a marked local fallback and requires staff review rather than silently treating it as success.

After the runs, we replayed them with the template draft in place of each Gemini fallback (nine in v3 and ten in v4), keeping all staff-review flags. It increased eligible draft coverage to 39/39, with AI-assessed joint success 43/46 and 42/46, respectively. It is not deployed behaviour, new human evidence or measured handling-time savings. Template wording needs independent review before promotion. There is no demonstrated superiority of v4 over v3; keep v4 optional.


### Additional human evaluation and improvement sprint

See [detailed findings](eval/sprint/FINDINGS.md) for the frozen worksheets,
human labels, candidate model evaluation and reproducible analysis.

- Rules alone agreed with 24/24 new diagnostic routing labels, compared
  with 12/24 for the original synthetic hybrid.
- A candidate trained on 60 human-labelled fictional cases eliminated
  13 unnecessary reviews across three selected test sets while preserving
  mandatory escalation through the rule floor.
- Rules alone matched the new hybrid on every tested routing case.
- Templates received 10/12 human approvals versus 8/12 for Gemini.
  The paired difference was inconclusive (exact McNemar p = 0.625).
- The factual safeguard detected all five previously known failures but
  none of the four Gemini drafts rejected in the additional evaluation.
- Three training labels conflicted with mandatory business policy.
  The original labels were preserved.
- All 110 unit tests and nine offline release stages passed.

These results do not establish incremental AI value over conventional
software. The experimental classifier and post-draft safeguard remain
undeployed candidates. The evaluated v3 configuration is unchanged.

AI assistance was used to design the supplementary experiments,
implement the analysis tools and draft the findings. Human reviewers
supplied the recorded judgments. No ratings or timings were invented.


## 5. Operations and monitoring

The app has App and Monitoring tabs and uses Render's free web service with its PostgreSQL database. The logger stores aggregate input, numerical features, outputs of both components, versions, elapsed time, token usage, estimated cost, request ID and feedback. Monitoring shows review share, negative ratings among rated requests, confidence, live/fallback/demo/rejected counts, fallback share, warning share, feedback coverage and tail latency. These are operational proxies, not ground-truth accuracy. Since PR #19, the App tab also explains each decision: the decision card shows a plain summary of the case and the reasons why a colleague has to check it, which are the review rules that fired, the routing model score, a Gemini fallback or a draft warning. The three-step strip shows what happened to the case at each step, and Monitoring counts which reasons send cases to a colleague most often. These are display changes only, so routing, prompts, logging and the `/run` API are the same as in the evaluated version. Source: [`app.py`](app.py), [`monitor.py`](monitor.py), [`ops_health.py`](ops_health.py), [`logbook.py`](logbook.py), [`render.yaml`](render.yaml).

The legacy PSI policy uses five bins, a 100-request rolling window and a live minimum of 20 requests. The threshold is max(0.25, 2 × (bins − 1) × (1/n_reference + 1/n_current)). The 0.25 floor is the usual industry cut-off for a significant change in a distribution. The second term, (bins − 1) × (1/n_reference + 1/n_current), is approximately the PSI that random sampling alone produces with samples this small, so multiplying it by 2 means we only alert when the change is at least twice what chance would give. On the official fixture this separates the two sets cleanly: no normal feature goes above 0.244, against a threshold of 0.556, and the alerting shifted features range from 0.747 to 11.618, against 0.722. On the official 24-normal vs 16-shifted fixture, normal max PSI was 0.244 against 0.556; shifted threshold was 0.722 and five features alerted (days late 2.617, previous contacts 11.618, issue 0.747, review score 7.061, confidence 7.446). The offline 16-input test does not imply the live minimum is 16. The other two alerts use thresholds set from our own data. Our normal review share is 13/39 (33%), so with 20 requests the chance of going above 75% by chance is 0.003%, and even at the highest share we observed (20/39, 51%) it is 0.8%. The human FAIL rate on v3 is 3/39 (8%), so the chance of 5 or more 👎 out of 10 ratings by chance is 0.05%, and 0.6% at the 13% FAIL rate of the held-out set. If either alert fires, something has changed. The PSI alert is different: the deployed legacy policy gives false alarms on normal data, as shown below, so it is a signal to investigate, not a reason to stop the service.

The 3,000-window study exposed substantial normal-only false alerts under resampling (35.5–44.5% across tested window sizes). We also calibrated a candidate replacement policy that sets the PSI thresholds for all features together ("joint-window" calibration), using 81,000 windows of normal data to calibrate it and 7,500 windows to test it:

| Window | Normal legacy → candidate | 25% shift legacy → candidate | 50% shift legacy → candidate |
|---|---:|---:|---:|
| 20 | 44.8% → 5.0% | 79.8% → 5.0% | 100% → 57.6% |
| 50 | 42.2% → 6.8% | 94.0% → 61.0% | 100% → 100% |
| 100 | 43.8% → 3.4% | 99.8% → 93.4% | 100% → 100% |

These rates are resampled from small related pools, not measured production error rates. The calibrated policy improves false-alert behaviour but misses moderate shifts at small sample sizes. It remains optional, with legacy fallback when reference/schema/window requirements are not met. The fixed shifted fixture under 20 uses legacy fallback. We keep the legacy policy deployed on purpose. With our small traffic the alert works on windows of about 20 requests, and there the candidate policy detects a 25% shift in only 5.0% of windows, no better than chance, while the legacy policy detects it in 79.8%. We prefer false alarms, which cost a few minutes of investigation, to missing a real change, so legacy stays as an investigation signal; collect representative traffic and justify alert trade-offs before a real pilot. See [`eval/audit/drift_study.json`](eval/audit/drift_study.json) and [`eval/audit/joint_drift_calibration.csv`](eval/audit/joint_drift_calibration.csv).

### Hosted verification

On 1 December 2026 at 17:04:22 UTC, the hosted `/run` endpoint returned two live Gemini drafts and a correct refusal. The exact three PostgreSQL records matched the responses and required schema, and confirmed the fixed-concise v3 model/prompt with bandit off. At 17:11:38 UTC, the same records were reread unchanged after an operator-reported restart. The restart was not independently observed. This is a three-request smoke test, not a representative availability study. A second smoke test at 17:56 UTC ([`eval/audit/final_hosted_smoke.json`](eval/audit/final_hosted_smoke.json)) again returned two live drafts and a refusal with three matching PostgreSQL rows, and after the PR #19 interface merge the course checker (`check.py --url`) also passed against the hosted app. Source: [`eval/audit/deployment_evidence.json`](eval/audit/deployment_evidence.json).

## 6. Failure analysis and engineering response

| Observed issue | Response and residual risk |
|---|---|
| Four v2 missed escalations; h08 extra review | Mandatory floor fixes missed cases; extra review costs time. No independent proof of ML advantage. |
| Seven designated review v2 drafts failed; six v3 review drafts passed | Prompt separates staff reasons from customer next steps. Different raters and same cases limit inference. |
| Historical v3 n07, n09, r06 failed | Delivery receipt ambiguous; packaging vs item damage not established; five previous contacts misread as fifth contact. Preserve original labels. |
| Candidate factual guard retrospectively catches 3/3 v3 FAILs and 0/36 PASSes | Post-hoc design; two additional routine escalations. New v4 still had factual/completeness failures. |
| New v3 n09/r01; new v4 n03/n07/n09 | Unsupported packaging, omitted refund, inferred receipt, incomplete refund path, unsupported item damage. V4 flagged n09 only; n07 rubric judgment borderline. |
| Provider failure and long latency tail | Retries, transparent fallback, retained partial usage, optional cooperative retry budget. No hard wall-clock guarantee. |
| Judge missed all historical v3 FAILs | Never use it to release drafts automatically. |

The policy-template baseline is materially competitive. Improving the prompt or adding more guard rules after observing errors does not establish independent quality. Before real use, improve field semantics with business approval, evaluate independently authored cases and investigate availability, latency, moderation and handling-time effects. No change to historical labels or default v3 prompt is proposed here.

## 7. Business value and decision

**Original assumption (before measuring).** Illustrative scenario: 300 supported cases/day × 20 days/month = 6,000; €18/hour labour; four minutes manual or escalated handling; 30 seconds routine approval. All drafts still require approval. The manual cost is €7,200/month. Historical v3 review share is 13/39 supported cases (100/day), not 20/46 including seven refusals.

| Configuration / observation | Supported review share | Projected reviews/day | Monthly scenario cost | Saving vs manual |
|---|---:|---:|---:|---:|
| Rules + templates | 12/39 | 92 | €2,838.46 | €4,361.54 |
| ML + templates | 13/39 | 100 | €3,000.00 | €4,200.00 |
| Historical v3 | 13/39 | 100 | €3,002.33 | €4,197.67 |
| New live v3 | 20/39 | 154 | €4,132.62 | €3,067.38 |
| New live v4 | 21/39 | 162 | €4,294.48 | €2,905.52 |

Costs are computed using observed development-set review shares and estimated API costs, assumed handling times and wage. They exclude maintenance, training, implementation, compliance and errors. The new live runs send more cases to review (20/39 and 21/39) mainly because Gemini failed 9 and 10 times on the free tier, and every failure is sent to a colleague, which shows how much provider availability affects labour cost. At identical routine approval times, historical v3 costs about €164/month more than rules/templates. Its routine check would need to average about 21.81 seconds to match a 30-second conventional check, unless other benefits offset the difference. With historical v3 at 33.3% review and one-minute approval, projected manual savings fall to €3,597.67; at 75% review and three-minute approval, €447.67. See [`eval/audit/business_sensitivity.csv`](eval/audit/business_sensitivity.csv) and [`eval/audit/historical_tradeoffs.json`](eval/audit/historical_tradeoffs.json).

**Same scenario with the measured times.** The table above relies on the four-minute assumption and on a 30-second routine approval, and our timing trial does not support either. With the measured mean times, 6,000 cases a month cost €2,310.90 of staff time manually (77.0 s per case) and €2,661.90 with ParcelPilot (88.7 s), plus €2.33 of estimated API cost: about **€353 a month more** with the app. Without the inflated case n21 the app saves about €214 a month (82.2 s vs 74.9 s per case); with the medians it costs about €237 more. So the measured value of the app in staff time is between a small loss and a small saving, close to zero, and far below the €4,000+ a month suggested by the assumptions. The money case for ParcelPilot therefore rests on the other benefits — every mandatory review was caught (12/12, and 0 of 2,637 in the synthetic grid) and a first draft is available when generation succeeds (provider failures require staff handling) — not on speed, which is another reason the decision is GO WITH CONDITIONS and not GO.

**Go/no-go:** GO WITH CONDITIONS for a supervised academic prototype, and NO-GO for autonomous use or real customer deployment. We keep mandatory escalation, human approval, visible fallbacks and the fixed v3 prompt, and we use the simple policy template as the reference competitor. Before a real deployment we require independently rated quality, a larger operator-time comparison with real agents that shows a saving (our 10-case trial does not), capacity for the escalations, approved policies and privacy, an acceptable latency tail and drift thresholds calibrated on real traffic. During a pilot we would sample 20 live drafts per week, investigate any missed mandatory review or unsafe promise immediately, and pause the pilot if safety failures repeat or the human FAIL rate goes above 15%. The operational alerts are signals to investigate, not proof that the drafts are wrong.

## 8. Optional reinforcement learning

We built an ε-greedy bandit that chooses between three answer styles (concise, empathetic and step-by-step) and learns from the 👍/👎 that agents give in the app. The reward is the smoothed share of positive ratings, (positive + 1)/(rated + 2), and it only counts live Gemini drafts from the same model, prompt and routing version. The bandit explores 10% of the time, so some agents see a worse style, and the reward can be distorted, for example by rewarding polite wording instead of correct wording or because only some people give feedback. Human review and the mandatory rules do not change. In a simulation of 240,000 decisions, ε = 0.10 learned a better style when the default was not the best one (72.44% against 50% reward for a fixed style), but a simulation is not real feedback.

With real ratings from our own team, the bandit made 17 live decisions, 16 of them rated, and the audit reconstructed 15 reward updates with no mismatches. However, the preference only changed during the warm-up and then went back to concise, so we never saw the app change its behaviour because of real feedback. This initial session did not establish the bonus. The bandit is off by default, and the evidence is in [`eval/audit/bandit_pilot_evidence.json`](eval/audit/bandit_pilot_evidence.json) and [`eval/audit/bandit_simulation.csv`](eval/audit/bandit_simulation.csv).

**Additional actual-log demonstration.** In a local team session, the read-only audit reconstructed 34 live adaptive decisions, 31 rated requests and 30 verified reward updates, with zero selection mismatches. The audit observed one feedback-driven exploitation transition: for example, decision 26 exploited concise and decision 33 exploited steps after changed feedback in the same model/prompt scope. The new decision used 29 prior eligible ratings. See [`eval/sprint/bandit_final_attempt.json`](eval/sprint/bandit_final_attempt.json). This session may overlap the earlier pilot, so counts must not be added. Team feedback on fictional cases is not independent customer evidence or proof of quality improvement. Warm-up and simulated rewards do not count as real transitions. The demo must show the actual style/feedback loop and the team must confirm the authenticity of votes. Default evaluated configuration remains fixed v3, bandit off. The trace supports the closed-loop bonus requirement, subject to instructor assessment.

## 9. Reproducibility, deployment and submission

Anyone can run the project from a clean clone by following [`SETUP.md`](SETUP.md) with their own Gemini key:

```bash
uv sync --frozen
uv run python tools/final_release_check.py --full --require-report
uv run python check.py --url https://parcelpilot-daiist.onrender.com
```

Before merging PR #17, the team ran the full offline rehearsal: the unit tests, the official drift demo, a local HTTP test of `/run`, the synthetic routing grid, the historical v3 audit, the deterministic baseline, the factual replay, the joint drift calibration and the bandit simulation. It used temporary folders and made no live calls, and the [post-merge CI run](https://github.com/GDominguez13/daiist-group-project/actions/runs/46706780557) passed. The instructor files (`main.py`, `check.py`, `env.py`, `logbook.py`, `pyproject.toml` and `uv.lock`) are unchanged.

After that, PR #19 changed only how the app shows results, and the next pull request fixed the dark-mode colours, moved old drafts and release guides to `docs/archive/`, and removed eleven one-off scripts together with the two tests that only checked them. At that earlier stage, 86 unit tests and the full rehearsal passed. After the interface changes and comparative sprint, 110/110 unit tests and all nine offline release stages passed locally. The [post-merge CI for PR #33](https://github.com/GDominguez13/daiist-group-project/actions/runs/46747555934) also passed the unit, drift, local HTTP and routing-invariant checks. These are offline checks, not a new hosted verification. On 1 December 2026 the course checker (`check.py --url`) also passed against the hosted app, which already showed the new interface. Live checks against the database can be repeated with `tools/verify_live_release.py`.

## 10. Contributions and AI disclosure

The actual member contributions, dates and authorship are in [`CONTRIBUTIONS.md`](CONTRIBUTIONS.md). Alejandra supplied the authored evaluation cases, the v1 and v2 human labels and evaluation work, the second independent labelling of the held-out set and participant A of the staff timing trial; Emilia supplied prompt/routing/judge improvements, the v3 and held-out human labels, participant B of the staff timing trial and the App tab decision explanations (PR #19); Gonzalo integrated app, monitoring, reliability, comparative tooling, release checks and actual feedback/deployment tests with AI assistance. Alexia independently implemented and evaluated a separate review-only prompt v3 variant (PR #6, closed in favor of Emilia's merged v3 to avoid overwriting it), labelling 22 live drafts with AI assistance proposing draft labels that Alexia reviewed and decided. Reused assignment code: No code from previous individual assignments was reused. The project was developed using the professor's supplied group project template, with original team implementation and disclosed AI assistance.

ChatGPT and Claude assisted with code generation/debugging, synthetic data generation, UI, prompt and judge improvements, analysis tooling, comparative template baseline, drift and bandit simulations, reliability and release checks, and report drafting. ChatGPT separately assessed the 137 controlled-study drafts and assisted with their analysis and contingency replay; these judgments are explicitly AI-generated and are not human labels. The historical team labels and actual app ratings are preserved. No human timing, ratings or feedback were invented. The metrics, thresholds, policies, business decisions and analysis are the team's own decisions.

**Evidence navigation:** [`EVIDENCE_INDEX.md`](EVIDENCE_INDEX.md) maps the original course requirements to saved artifacts. Detailed historical studies remain in `eval/audit/`; older report drafts, kept in `docs/archive/`, are provenance, not alternative final submissions.
