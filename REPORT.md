# ParcelPilot: final project report

- **Team:** 1
- **Section:** B
- **App URL**: https://parcelpilot-daiist.onrender.com
- **Audited implementation:** the code after the evaluation sprint (PR #33). The local offline rehearsal passed on 1 December 2026, and the submitted version is the one with the `final` tag.
- **Submission revision:** `final`

## Executive summary

ParcelPilot is a supervised drafting workspace for parcel-support agents. It connects a tabular logistic-regression classifier and a set of mandatory review rules with a Gemini agent, which looks up fictional support policies and drafts a reply. Staff approve every draft, and the prototype sends nothing and makes no refunds or account changes.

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
| Real adaptive pilot | 34 live decisions, 31 rated, 30 verified reward updates; one verified change from concise to steps |
| Deployment verification | Two live drafts, one refusal, 3/3 Postgres rows kept after a reported restart |
| Reproducibility | 110/110 tests and nine offline release stages passed locally after the evaluation sprint |

**Decision:** GO WITH CONDITIONS for an internal, supervised drafting assistant on fictional data, and NO-GO for sending replies automatically or for real customer use without independent validation. The conditions are that we keep the mandatory review rules, human approval of every draft and visible fallbacks, and that we keep the evaluated v3 configuration with the bandit and the candidate modes off. On our development cases the rules-and-templates comparator is as accurate as the AI system, and in our timing test the app did not make staff faster, so the extra value of the AI and the labour savings are not proven yet. They are the first things we would measure in a real pilot.

## 1. Business process, baseline and success criteria

A support agent has to understand each parcel issue, decide whether a specialist needs to review it, check the policy and write a reply. ParcelPilot supports late deliveries, damaged items, missing parcels and refund requests. Its six inputs are issue type, days late, previous contacts, item value, item damaged and refund requested. These fields are enough for the prototype, but they do not tell us every fact, for example whether the parcel was really received or whether the packaging was damaged.

The manual baseline is a staff member doing the whole task without the app: reading the case, choosing the route with the review rules and writing the reply, with only a sheet of reply templates to help. Before building the app we assumed four minutes per case, and we have since measured it (below). A second baseline uses fixed routing rules and policy templates, which tests whether a simpler system is enough. We still use an LLM for the reply because the Gemini agent can adapt the wording to the case from the policy text it looks up. However, both templates and prompts need maintenance and checking when a policy changes, so any maintenance advantage is a hypothesis and not a measured result. Our results do not show that the Gemini replies are better than the templates (§4.4), and this is one of the reasons the decision is GO WITH CONDITIONS.

**Measured staff time.** Two team members, Alejandra and Emilia, handled the same 10 fictional cases with [`eval/timing_trial.py`](eval/timing_trial.py). Each person did five cases by hand and five with the app, with the workflows swapped between the two people, so every case was timed once each way. The script times from the moment the case is shown until the final route and reply are typed, which includes the Gemini call in the assisted cases. All ten Gemini drafts were live.

| | Manual (with templates) | Assisted (ParcelPilot) |
|---|---:|---:|
| Mean time per case | 77.0 s | 88.7 s |
| Median time per case | 63.0 s | 70.8 s |
| Mean without case n21 | 82.2 s | 74.9 s |
| Correct final route | 10/10 | 10/10 |
| Blind final-reply quality | 10/10 PASS | 10/10 PASS |

The assisted workflow was faster in only 4 of the 10 pairs. Assisted case n21 (212.9 s) took longer because the participant asked questions about the procedure while the timer was running. Without it, the assisted mean is 7 seconds lower than the manual one, which is within the noise of 10 cases. In several assisted cases the participant rewrote the AI draft with her own template instead of editing it, which removes most of the possible saving. On this sample, ParcelPilot does not make staff faster than a person with good templates. The four-minute assumption was also far too high, since with templates manual handling took about one minute. A third team member, Gonzalo, rated all 20 final replies without knowing which workflow produced them, and both workflows got 10/10 PASS (exact paired McNemar p = 1). The limitations are that it is two people and ten cases, both participants already knew the cases, and a 10/10 tie on such a small sample does not show that the quality is the same. Sources: [`eval/audit/timing_quality_summary.json`](eval/audit/timing_quality_summary.json), [`eval/audit/timing_A.csv`](eval/audit/timing_A.csv), [`eval/audit/timing_B.csv`](eval/audit/timing_B.csv) and [`eval/audit/timing_paired.csv`](eval/audit/timing_paired.csv).

| Proposed acceptance criterion | Historical v3 observation | Interpretation |
|---|---:|---|
| No missed mandatory escalations on development tests | 0/12 | Met on these cases only |
| At least 90% human-approved live drafts | 36/39 | Point target met; Wilson 95% interval 79.7–97.3% |
| Median live response below 5 s | 1.394 s | Met historically; the slowest responses are still long |
| Mean API cost below €0.01 per supported request | €0.00038755 | Met historically, with estimated prices |
| Handling time no worse than manual with templates | 88.7 s assisted vs 77.0 s manual (10 paired cases) | Not met on this small sample; blind final-reply approval was 10/10 in both workflows |

The task is limited on purpose to drafting and triage. The app does not send messages, look up orders, approve refunds or promise that an action has been completed. All policy wording is fictional, and real business policies would need the owner's approval.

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

Component A is a regularized NumPy logistic regression with nine numerical features (five scaled or binary features and four issue indicators), trained on 2,400 synthetic records labelled by the rules with 4% random label noise. Its score is not calibrated. The uncertain range starts at 0.40 and the review threshold is 0.60, so in practice the model escalates from 0.40. The mandatory conditions are a missing parcel, at least eight days late, at least three previous contacts, a value of at least €220, or damage together with a refund request, and the classifier cannot override them. The model is named `synthetic-logreg-v1-NOT-VALIDATED` on purpose, and this name is shown in the app and stored in every log, because it was trained only on synthetic data labelled by the rules and has not been validated on real cases. This is why the mandatory rules, and not the model, are the safety floor. If a team-labelled training file is added, the pipeline switches to the name `team-labeled-tabular-logreg-v1`.

Component B receives A's handling decision, uses Gemini function calling to look up an approved static policy, and writes routine or handoff wording. Internal review reasons stay with staff. Non-live responses, automatic quality warnings and mandatory reviews go to a specialist, unsupported input is refused without calling Gemini, and every other draft needs approval. [`pipeline.py`](pipeline.py), [`routing_guard.py`](routing_guard.py), [`provider_safety.py`](provider_safety.py) and [`app.py`](app.py) implement this flow. The evaluated default is `synthetic-logreg-v1-NOT-VALIDATED+rule-floor-v1` with `gemini-3.5-flash-lite/gemini-tools-policy-v3`, concise style and the bandit off.

## 3. Data and privacy

The team's 46 cases are 24 normal, 8 hard, 7 review and 7 unsupported cases, and their expected labels are 27 routine, 12 review and 7 out of scope. The 36 reference and 16 shifted inputs are different from the evaluation inputs when the text is compared after normalization. All three sets contain unique inputs, but they share scenario families and are not an independent sample of customer traffic. The model was trained on synthetic rules rather than real outcomes, and the same development cases were used to change the routing and the prompt.

Only fictional, non-identifying structured inputs are allowed. Strict validation refuses unsupported text without logging its raw content, output sanitization removes recognized contact details, and the logger generates the request IDs. PR #13 anonymized a name-like malformed fixture in five case sheets without changing historical outputs or labels, and it did not rewrite the Git history. Users must not enter real names, addresses, order numbers, emails or customer messages, since the prototype is not an authenticated customer-facing system. See [`data/README.md`](data/README.md), [`eval/cases.csv`](eval/cases.csv), [`eval/reference.csv`](eval/reference.csv), [`eval/shifted.csv`](eval/shifted.csv) and [`eval/audit/rejected_fixture_migration.json`](eval/audit/rejected_fixture_migration.json).

## 4. Evaluation

### 4.1 Historical component and joint performance

Human labels refer to the exact saved drafts, not to future drafts from the same model. Sources: [`eval/runs/v2/`](eval/runs/v2/), [`eval/runs/v3/`](eval/runs/v3/), [`eval/audit/v3_audit.json`](eval/audit/v3_audit.json) and [`eval/audit/historical_tradeoffs.json`](eval/audit/historical_tradeoffs.json).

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

Joint success means correct routing and a human-approved reply, or a correct refusal, and it is not the same as the automatic structural score. On the supported IDs that appear in both v2 and v3, 24 PASS stayed PASS, 12 FAIL became PASS and three FAIL stayed FAIL. The first version, v1, had 6/33 human PASS, and the denominator is different because of provider failures. Different team members rated v2 and v3, so differences between raters and the reuse of the development set limit what we can conclude. Some drafts were reportedly shown with preliminary AI comments, although the judge's verdicts were hidden until the labels were complete, so this is not a fully independent blind evaluation.

The raw v3 classifier alone got 40/46 correct, with macro-F1 0.866 and 7/12 review recall. The mandatory rules raise this to 45/46 and 12/12, and one extra review remains (h08). The rules-only comparator gets 46/46 on this set, which follows the rules by design. Therefore, the extra benefit of the classifier is not proven, and the protection we have actually shown is the safety floor. The classifier has a different job from the rules: each rule looks at one factor, while the model weighs all the factors together. In the synthetic grid it sent 35 of the 243 cases where no rule fires to a colleague. For example, h08 (six days late, two previous contacts, €150) has several moderate risk factors and no rule fires. We cannot check whether these extra reviews are right without real labelled cases, so the next step is to retrain the model on cases that people label by looking at the whole case, instead of on labels produced by the rules. The synthetic boundary grid covers 2,880 combinations: all 2,637 mandatory cases were escalated, 35/243 optional cases were also escalated, 13/13 malformed cases were refused, and there were no label-consistency violations or score decreases between neighbouring cases. This is a test of the rules being respected, not of independent prediction accuracy.

### 4.1b Held-out check

After the v3 evaluation, we ran 15 new cases ([`eval/holdout_cases.csv`](eval/holdout_cases.csv), run [`eval/runs/holdout-v3`](eval/runs/holdout-v3)) that had not been used to change the prompt. An AI assistant proposed the cases around the edges of the review rules (for example €219.99 and €220, seven and nine days late, two and three previous contacts), and Emilia reviewed them and labelled all 15 drafts blind with the same criteria as v3. Routing was correct in 15 of 15 cases, while the classifier alone sent none of the six cases that needed a colleague to review, which supports keeping the rules as a safety floor.

13 of 15 drafts passed (86.7%), close to the 92.3% in-sample result. With only 15 cases the Wilson 95% interval, which is the range where the real pass rate probably lies, is wide (62.1–96.3%). The two failures repeat the two known data problems: x06 assumes the packaging was damaged when the data only says the item is not marked as damaged (as in n09), and x09 suggests returning a parcel that may not have arrived (as in n07). Five review drafts were first labelled FAIL because they promise a follow-up reply and tell the customer there is no need to contact us again. The same wording passed in v3 and comes from our own next-step policy, so they were relabelled PASS for consistency. Under that stricter first reading the result would be 8/15, and the business should still review that wording. The judge agreed with 14 of 15 labels (kappa 0.63) but missed x06.

Alejandra then labelled the same 15 drafts as a second human rater, with the same criteria and without seeing Emilia's labels or the judge's verdicts. An AI assistant showed her the drafts one by one, and she decided every label: 12 PASS and 3 FAIL ([`eval/runs/holdout-v3/human_labels_alejandra.csv`](eval/runs/holdout-v3/human_labels_alejandra.csv)). The two raters agreed on 14 of 15 drafts (93.3%, Cohen's kappa 0.76), and both failed x06 and x09. The only disagreement is x14 (damaged item plus refund request), which Alejandra failed because the reply ignores the refund request, the same problem as h03 in v2. She also passed all five review drafts with "we will reply to this message" on her first reading, since she saw it as a reasonable next step, which supports the relabelling above. With only 15 cases this is a small check and not a precise estimate. Median latency was 1.42 s, and the 15 requests cost about €0.006.

### 4.2 LLM judge versus team labels

| Judge/rubric and saved drafts | Agreement | Human FAILs detected | Cohen's κ |
|---|---:|---:|---:|
| Original rubric, v2 | 28/39 (71.8%) | 5/15 | 0.33 |
| Revised rubric, same v2 drafts | 34/39 (87.2%) | 11/15 | 0.719 |
| Revised rubric, v3 drafts | 35/39 (89.7%) | 0/3 | −0.04 |

The revised judge receives all six facts and the team's policy criteria. Its revised v2 result is in-sample, and its v3 result is worse than always answering PASS (36/39, 92.3%). Neither the structural checks nor the judge caught the three historical v3 human FAILs, so human approval is still necessary. Source: [`eval/runs/v3/judge_vs_human.csv`](eval/runs/v3/judge_vs_human.csv) and the corresponding v2 runs.

### 4.3 Tokens, estimated euros and latency

The 39 historical v3 supported live requests used on average 807.38 input and 75.36 output tokens, with an estimated €0.0151144 in total excluding the judge, which is €0.00038755 per live request, or €0.00032857 per request across all 46 including refusals. The judge cost a separate €0.0104742. These estimates use the model's paid-tier prices of $0.30/$2.50 per million input/output tokens and an illustrative USD/EUR rate of 0.90, so they are not invoices or checked exchange rates. Median live latency was 1.394 s, p95 37.910 s (interpolated) and the maximum 69.074 s, and the median across all cases was 1.337 s. Six of the 39 live calls took more than five seconds and four took more than twenty, so the median alone hides how long an operator can sometimes wait.

### 4.4 Four-arm controlled operational comparison

We ran the same 46 cases through four versions of the system (the four "arms"): rules + templates, ML + templates, ML + Gemini v3 and ML + Gemini v4. All 184 results (46 cases × four arms) are saved in [`eval/controlled_runs/live-four-arm/`](eval/controlled_runs/live-four-arm/). The case order was randomized and the arm order counterbalanced, and the two Gemini arms used the same model, the concise style, a maximum of three attempts and no time budget. These are the same development cases, not a new independent holdout. The results and the separate AI review are in [`eval/audit/live_four_arm/analysis.json`](eval/audit/live_four_arm/analysis.json).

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

All arms caught 12/12 mandatory reviews and rejected the seven unsupported cases, and the two arms without Gemini have identical wording on 38/39 supported cases. ChatGPT assessed the 137 available drafts against the team's criteria, but it knew which configuration produced each draft and the previous failures, and no new human labels were added. These AI ratings are not blind or calibrated, so they do not prove that the templates are perfect and they do not replace the historical human ratings. On the 26 cases where both Gemini arms produced a live draft, 23 passed in both, one favoured v3, one favoured v4 and one failed in both.

Across the 78 supported Gemini requests, 19 ended in a fallback (24.4%). Seven of those still used some tokens: 3,335 tokens and an estimated €0.0011499. Requests without a response may still be charged, and the metadata does not tell us the root cause. The app now keeps this partial usage in its cost accounting. When Gemini fails, the deployed system returns a marked local fallback and sends the case to staff review, instead of treating it as a success.

After the runs, we replayed them with the template draft in place of each Gemini fallback (nine in v3 and ten in v4), keeping all staff-review flags. This raised draft coverage to 39/39, with AI-assessed joint success of 43/46 and 42/46. However, this is not how the deployed app behaves, it is not new human evidence and it does not measure time savings, and the template wording would need an independent review before being used. v4 is not shown to be better than v3, so v4 stays optional.

### 4.5 Additional human evaluation and improvement sprint

After the main evaluation we ran a smaller extra study, with frozen worksheets, human labels, a candidate model and a reproducible analysis ([detailed findings](eval/sprint/FINDINGS.md)). On routing, the rules alone agreed with 24/24 new diagnostic routing labels, against 12/24 for the original synthetic hybrid. A candidate model trained on 60 human-labelled fictional cases removed 13 unnecessary reviews across three selected test sets while the rule floor kept every mandatory escalation, but the rules alone matched this new hybrid on every tested routing case. On drafting, the templates received 10/12 human approvals against 8/12 for Gemini, and the paired difference was inconclusive (exact McNemar p = 0.625). The factual safeguard detected all five failures we already knew about, but none of the four Gemini drafts rejected in this study. Three training labels conflicted with the mandatory business policy, and we kept the original labels. All 110 unit tests and nine offline release stages passed.

These results do not show that the AI adds value over conventional software. The experimental classifier and the post-draft safeguard remain undeployed candidates, and the evaluated v3 configuration is unchanged. AI assistance was used to design these extra experiments, build the analysis tools and draft the findings, while human reviewers gave all the recorded judgments, and no ratings or timings were invented.

## 5. Operations and monitoring

The app has App and Monitoring tabs and runs on Render's free web service with its PostgreSQL database. The logger stores the aggregate input, numerical features, outputs of both components, versions, elapsed time, token usage, estimated cost, request ID and feedback. Monitoring shows the review share, negative ratings among rated requests, confidence, live/fallback/demo/rejected counts, fallback share, warning share, feedback coverage and slowest response times. These are operational signals, not ground-truth accuracy. Since PR #19, the App tab also explains each decision. The decision card shows a plain summary of the case and the reasons why a colleague has to check it, which can be the review rules that fired, the routing model score, a Gemini fallback or a draft warning. The three-step strip shows what happened to the case at each step, and Monitoring counts which reasons send cases to a colleague most often. These are display changes only, so routing, prompts, logging and the `/run` API are the same as in the evaluated version. Source: [`app.py`](app.py), [`monitor.py`](monitor.py), [`ops_health.py`](ops_health.py), [`logbook.py`](logbook.py) and [`render.yaml`](render.yaml).

The legacy PSI policy uses five bins, a 100-request rolling window and a live minimum of 20 requests. The threshold is max(0.25, 2 × (bins − 1) × (1/n_reference + 1/n_current)). The 0.25 floor is the usual industry cut-off for a significant change in a distribution. The second term, (bins − 1) × (1/n_reference + 1/n_current), is roughly the PSI that random sampling alone produces with samples this small, so multiplying it by 2 means we only alert when the change is at least twice what chance would give. On the official fixture of 24 normal and 16 shifted inputs this separates the two sets clearly. No normal feature goes above 0.244, against a threshold of 0.556, while on the shifted inputs the threshold is 0.722 and five features alert, from 0.747 to 11.618 (days late 2.617, previous contacts 11.618, issue 0.747, review score 7.061, confidence 7.446). The offline test uses 16 inputs, but this does not mean the live minimum is 16.

The other two alerts use thresholds set from our own data. Our normal review share is 13/39 (33%), so with 20 requests the chance of going above 75% by chance is 0.003%, and even at the highest share we observed (20/39, 51%) it is 0.8%. The human FAIL rate on v3 is 3/39 (8%), so the chance of 5 or more 👎 out of 10 ratings by chance is 0.05%, and 0.6% at the 13% FAIL rate of the held-out set. Therefore, if either alert fires, something has changed. The PSI alert is different, because the deployed legacy policy gives false alarms on normal data, as shown below, so it is a signal to investigate and not a reason to stop the service.

The 3,000-window study showed many false alerts on normal data when we resampled it (35.5–44.5% across the window sizes we tested). We also calibrated a candidate replacement policy that sets the PSI thresholds for all features together ("joint-window" calibration), using 81,000 windows of normal data to calibrate it and 7,500 windows to test it:

| Window | Normal legacy → candidate | 25% shift legacy → candidate | 50% shift legacy → candidate |
|---|---:|---:|---:|
| 20 | 44.8% → 5.0% | 79.8% → 5.0% | 100% → 57.6% |
| 50 | 42.2% → 6.8% | 94.0% → 61.0% | 100% → 100% |
| 100 | 43.8% → 3.4% | 99.8% → 93.4% | 100% → 100% |

These rates are resampled from small related pools, so they are not measured production error rates. The calibrated policy gives far fewer false alerts, but it misses moderate shifts with small samples. It remains optional, and the app falls back to the legacy policy when the reference, schema or window requirements are not met, which is the case for the fixed shifted fixture under 20 inputs. We keep the legacy policy deployed on purpose. With our small traffic the alert works on windows of about 20 requests, and there the candidate policy detects a 25% shift in only 5.0% of windows, no better than chance, while the legacy policy detects it in 79.8%. We prefer false alarms, which cost a few minutes of investigation, to missing a real change, so legacy stays as an investigation signal. Before a real pilot we would collect representative traffic and justify this trade-off again. See [`eval/audit/drift_study.json`](eval/audit/drift_study.json) and [`eval/audit/joint_drift_calibration.csv`](eval/audit/joint_drift_calibration.csv).

### Hosted verification

On 1 December 2026 at 17:04:22 UTC, the hosted `/run` endpoint returned two live Gemini drafts and a correct refusal. The three PostgreSQL records matched the responses and the required schema, and they confirmed the concise v3 model and prompt with the bandit off. At 17:11:38 UTC the same records were read again, unchanged, after a restart reported by the operator, although we did not observe the restart independently. This is a three-request smoke test, not a study of availability. A second smoke test at 17:56 UTC ([`eval/audit/final_hosted_smoke.json`](eval/audit/final_hosted_smoke.json)) again returned two live drafts and a refusal with three matching PostgreSQL rows, and after the PR #19 interface merge the course checker (`check.py --url`) also passed against the hosted app. Source: [`eval/audit/deployment_evidence.json`](eval/audit/deployment_evidence.json).

## 6. Failure analysis and engineering response

| Observed issue | Response and remaining risk |
|---|---|
| Four v2 missed escalations; h08 extra review | The mandatory floor fixes the missed cases, but the extra review costs time. No independent proof of an ML advantage. |
| Seven designated review v2 drafts failed; six v3 review drafts passed | The prompt separates staff reasons from customer next steps. Different raters and the same cases limit what we can conclude. |
| Historical v3 n07, n09 and r06 failed | Delivery receipt unclear; packaging vs item damage not known; five previous contacts misread as a fifth contact. Original labels kept. |
| Candidate factual guard catches 3/3 v3 FAILs and 0/36 PASSes after the fact | Designed after seeing the errors; two extra routine escalations. The new v4 still had factual and completeness failures. |
| New v3 n09/r01; new v4 n03/n07/n09 | Unsupported packaging, omitted refund, assumed receipt, incomplete refund path, unsupported item damage. v4 flagged n09 only; the n07 judgment is borderline. |
| Provider failures and slow responses | Retries, visible fallback, partial usage kept, optional retry budget. No hard time limit. |
| Judge missed all historical v3 FAILs | Never use it to release drafts automatically. |

The policy-template baseline is a serious competitor. Improving the prompt or adding guard rules after seeing errors does not prove independent quality. Before real use, the business should approve the meaning of each field, and we would evaluate cases written independently and investigate availability, latency, moderation and handling time. We do not propose any change to the historical labels or the default v3 prompt.

## 7. Business value and decision

**Original assumption (before measuring).** This illustrative scenario assumes 300 supported cases a day × 20 days a month = 6,000 cases, €18/hour of labour, four minutes for a manual or escalated case and 30 seconds to approve a routine draft. All drafts still need approval. The manual cost is €7,200/month. The historical v3 review share is 13/39 supported cases (100 a day), not 20/46 including the seven refusals.

| Configuration / observation | Supported review share | Projected reviews/day | Monthly scenario cost | Saving vs manual |
|---|---:|---:|---:|---:|
| Rules + templates | 12/39 | 92 | €2,838.46 | €4,361.54 |
| ML + templates | 13/39 | 100 | €3,000.00 | €4,200.00 |
| Historical v3 | 13/39 | 100 | €3,002.33 | €4,197.67 |
| New live v3 | 20/39 | 154 | €4,132.62 | €3,067.38 |
| New live v4 | 21/39 | 162 | €4,294.48 | €2,905.52 |

These costs use the review shares observed on the development set, estimated API costs, and assumed handling times and wage. They leave out maintenance, training, implementation, compliance and errors. The new live runs send more cases to review (20/39 and 21/39) mainly because Gemini failed 9 and 10 times on the free tier, and every failure goes to a colleague, which shows how much provider availability affects labour cost. With the same routine approval time, historical v3 costs about €164/month more than rules and templates, so its routine check would need to take about 21.81 seconds on average to match a 30-second check of a template, unless other benefits make up the difference. With historical v3 at 33.3% review and one-minute approval, the projected saving falls to €3,597.67, and at 75% review and three-minute approval it falls to €447.67. See [`eval/audit/business_sensitivity.csv`](eval/audit/business_sensitivity.csv) and [`eval/audit/historical_tradeoffs.json`](eval/audit/historical_tradeoffs.json).

**Same scenario with the measured times.** The table above relies on the four-minute assumption and on a 30-second routine approval, and our timing test supports neither. With the measured mean times, 6,000 cases a month cost €2,310.90 of staff time by hand (77.0 s per case) and €2,661.90 with ParcelPilot (88.7 s), plus €2.33 of estimated API cost, which is about **€353 a month more** with the app. Without the interrupted case n21 the app saves about €214 a month (82.2 s vs 74.9 s per case), and with the medians it costs about €237 more. So the measured value of the app in staff time is somewhere between a small loss and a small saving, close to zero, and far below the €4,000 or more a month that the assumptions suggested. Therefore, the business case for ParcelPilot does not rest on speed. It rests on the other benefits, which are that every mandatory review was caught (12/12, and 0 missed out of 2,637 in the synthetic grid) and that staff get a first draft whenever generation succeeds, while provider failures still need staff handling. This is another reason the decision is GO WITH CONDITIONS and not GO.

**Go/no-go:** GO WITH CONDITIONS for a supervised academic prototype, and NO-GO for autonomous use or real customer deployment. We keep mandatory escalation, human approval, visible fallbacks and the fixed v3 prompt, and we use the simple policy template as the reference competitor. Before a real deployment we require independently rated quality, a larger time comparison with real agents that shows a saving (our 10-case test does not), capacity for the escalations, approved policies and privacy, acceptable slowest response times and drift thresholds calibrated on real traffic. During a pilot we would sample 20 live drafts per week, investigate any missed mandatory review or unsafe promise immediately, and pause the pilot if safety failures repeat or the human FAIL rate goes above 15%. The operational alerts are signals to investigate, not proof that the drafts are wrong.

## 8. Optional reinforcement learning

We built an ε-greedy bandit that chooses between three answer styles (concise, empathetic and step-by-step) and learns from the 👍/👎 that agents give in the app. The reward is the smoothed share of positive ratings, (positive + 1)/(rated + 2), and it only counts live Gemini drafts from the same model, prompt and routing version. The bandit explores 10% of the time, so some agents see a worse style, and the reward can be distorted, for example if polite wording gets rewarded instead of correct wording, or because only some people give feedback. Human review and the mandatory rules do not change. In a simulation of 240,000 decisions, ε = 0.10 learned a better style when the default was not the best one (72.44% against 50% reward for a fixed style), but a simulation is not real feedback.

In our first session with real ratings from our own team, the bandit made 17 live decisions, 16 of them rated, and the audit reconstructed 15 reward updates with no mismatches. However, the preference only changed during the warm-up and then went back to concise, so in that session we did not see the app change its behaviour because of real feedback. The evidence is in [`eval/audit/bandit_pilot_evidence.json`](eval/audit/bandit_pilot_evidence.json) and [`eval/audit/bandit_simulation.csv`](eval/audit/bandit_simulation.csv).

In a later local team session, the read-only audit reconstructed 34 live adaptive decisions, 31 rated requests and 30 verified reward updates, with no selection mismatches. This time the audit observed one change caused by feedback: decision 26 exploited the concise style and, after the feedback changed, decision 33 exploited the step-by-step style in the same model and prompt scope, using 29 earlier eligible ratings. See [`eval/sprint/bandit_final_attempt.json`](eval/sprint/bandit_final_attempt.json). This session may overlap with the first one, so the counts must not be added together. The ratings were given by team members on fictional cases, so they are not independent customer evidence or proof that quality improved, and warm-up and simulated rewards do not count as real changes. The bandit stays off by default, and the evaluated configuration remains the fixed v3. We think this trace meets the closed-loop requirement for the bonus, but this is for the instructor to assess.

## 9. Reproducibility, deployment and submission

Anyone can run the project from a clean clone by following [`SETUP.md`](SETUP.md) with their own Gemini key:

```bash
uv sync --frozen
uv run python tools/final_release_check.py --full --require-report
uv run python check.py --url https://parcelpilot-daiist.onrender.com
```

Before merging PR #17, the team ran the full offline rehearsal: the unit tests, the official drift demo, a local HTTP test of `/run`, the synthetic routing grid, the historical v3 audit, the template baseline, the factual replay, the joint drift calibration and the bandit simulation. It used temporary folders and made no live calls, and the [post-merge CI run](https://github.com/GDominguez13/daiist-group-project/actions/runs/46706780557) passed. The instructor files (`main.py`, `check.py`, `env.py`, `logbook.py`, `pyproject.toml` and `uv.lock`) are unchanged.

After that, PR #19 changed only how the app shows results, and the next pull request fixed the dark-mode colours, moved old drafts and release guides to `docs/archive/`, and removed eleven one-off scripts together with the two tests that only checked them. At that stage, 86 unit tests and the full rehearsal passed. After the interface changes and the evaluation sprint, 110/110 unit tests and all nine offline release stages passed locally, and the [post-merge CI for PR #33](https://github.com/GDominguez13/daiist-group-project/actions/runs/46747555934) also passed the unit, drift, local HTTP and routing-invariant checks. These are offline checks, not a new hosted verification. On 1 December 2026 the course checker (`check.py --url`) also passed against the hosted app, which already showed the new interface. The live checks against the database can be repeated with `tools/verify_live_release.py`.

## 10. Contributions and AI disclosure

The member contributions, dates and authorship are in [`CONTRIBUTIONS.md`](CONTRIBUTIONS.md). Alejandra wrote the evaluation cases, gave the v1 and v2 human labels and did evaluation work, labelled the held-out set a second time independently and was participant A in the staff timing test. Emilia made the prompt, routing and judge improvements, gave the v3 and held-out human labels, was participant B in the timing test and added the decision explanations in the App tab (PR #19). Gonzalo integrated the app, monitoring, reliability, comparison tools, release checks and the real feedback and deployment tests, with AI assistance, and rated the timing-test replies blind. Alexia implemented and evaluated her own review-only prompt v3 (PR #6, closed in favour of Emilia's merged v3 to avoid overwriting it) and labelled 22 live drafts, with an AI assistant proposing draft labels that she reviewed and decided. No code from previous individual assignments was reused. The project was built on the professor's group project template, with the team's own implementation and the AI assistance disclosed here.

ChatGPT and Claude helped with code generation and debugging, synthetic data generation, the UI, prompt and judge improvements, analysis tools, the template baseline, drift and bandit simulations, reliability and release checks, and drafting the report. ChatGPT also assessed the 137 drafts of the four-arm study and helped with their analysis and the template replay, and these judgments are marked as AI-generated, not human labels. The historical team labels and real app ratings are kept as they were, and no human timings, ratings or feedback were invented. The metrics, thresholds, policies, business decisions and analysis are the team's own decisions.

**Evidence navigation:** [`EVIDENCE_INDEX.md`](EVIDENCE_INDEX.md) maps the course requirements to the saved evidence. The detailed historical studies are in `eval/audit/`, and the older report drafts in `docs/archive/` are kept for provenance, not as alternative submissions.
