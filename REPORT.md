# ParcelPilot: final project report

- **Team:** 1
- **Section:** B
- **App URL**: https://parcelpilot-daiist.onrender.com
- **Audited implementation:** the code after the evaluation sprint (PR #33), with the offline rehearsal passed on 1 December 2026.
- **Submission revision:** `final`

## Executive summary

ParcelPilot is a supervised drafting workspace for parcel-support agents. A tabular classifier and a set of mandatory review rules decide whether a case goes to a colleague, and a Gemini agent looks up the fictional support policy and drafts the reply. Staff approve every draft, and the app sends nothing and makes no refunds.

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
| Reproducibility | 110/110 tests and nine offline release stages passed |

**Decision:** GO WITH CONDITIONS for an internal, supervised drafting assistant on fictional data, and NO-GO for sending replies automatically or for real customer use. The conditions are the mandatory review rules, human approval of every draft, visible fallbacks and the evaluated v3 configuration with the bandit off. On our cases, rules and templates are as accurate as the AI system and the app did not make staff faster, so the value of the AI is not proven yet, and it is the first thing we would measure in a real pilot.

## 1. Business process, baseline and success criteria

A support agent has to understand each parcel issue, decide whether a specialist needs to review it, check the policy and write a reply. ParcelPilot covers late deliveries, damaged items, missing parcels and refund requests, with six inputs: issue type, days late, previous contacts, item value, item damaged and refund requested. These fields are enough for a prototype, but they do not tell us every fact, for example whether the parcel was really received.

The manual baseline is a staff member doing the whole task with only a sheet of reply templates. A second baseline uses fixed routing rules and policy templates, which tests whether a simpler system is enough. We still use an LLM because Gemini can adapt the wording to each case from the policy it looks up. However, templates and prompts both need checking when a policy changes, and our results do not show that the Gemini replies are better than the templates (§4.4).

Before building the app we assumed four minutes per case, so we measured it. Alejandra and Emilia handled the same 10 fictional cases with [`eval/timing_trial.py`](eval/timing_trial.py), each doing five by hand and five with the app, with the workflows swapped, so every case was timed once each way, including the Gemini call.

| | Manual (with templates) | Assisted (ParcelPilot) |
|---|---:|---:|
| Mean time per case | 77.0 s | 88.7 s |
| Median time per case | 63.0 s | 70.8 s |
| Mean without case n21 | 82.2 s | 74.9 s |
| Correct final route | 10/10 | 10/10 |
| Blind final-reply quality (rated by Gonzalo) | 10/10 PASS | 10/10 PASS |

The app was faster in only 4 of the 10 pairs. Case n21 (212.9 s, assisted) took longer because the participant asked questions while the timer was running, and without it the app is 7 seconds faster, which is within the noise of 10 cases. In several assisted cases the participant rewrote the draft with her own template instead of editing it. Therefore, on this sample ParcelPilot does not make staff faster than a person with good templates, and the four-minute assumption was far too high. The limitations are two people, ten cases that both already knew, and a 10/10 quality tie that is too small to show equal quality (McNemar p = 1). Data: [`timing_paired.csv`](eval/audit/timing_paired.csv), [`timing_quality_summary.json`](eval/audit/timing_quality_summary.json).

| Proposed acceptance criterion | Historical v3 observation | Interpretation |
|---|---:|---|
| No missed mandatory escalations on development tests | 0/12 | Met on these cases only |
| At least 90% human-approved live drafts | 36/39 | Point target met; Wilson 95% interval 79.7–97.3% |
| Median live response below 5 s | 1.394 s | Met; the slowest responses are still long |
| Mean API cost below €0.01 per supported request | €0.00038755 | Met, with estimated prices |
| Handling time no worse than manual with templates | 88.7 s assisted vs 77.0 s manual | Not met on this small sample |

The task is limited on purpose to drafting and triage. The app does not send messages, approve refunds or promise completed actions, and all policies are fictional.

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

Component A is a NumPy logistic regression with nine features, trained on 2,400 synthetic records labelled by the rules with 4% label noise. It escalates from a score of 0.40. The mandatory rules always send a case to review when the parcel is missing, it is at least eight days late, there are at least three previous contacts, the item is worth at least €220, or it is damaged and a refund is requested, and the classifier cannot override them. The model is named `synthetic-logreg-v1-NOT-VALIDATED` on purpose, in the app and in every log, because it has never been validated on real cases, which is why the rules and not the model are the safety floor.

Component B receives A's decision, calls `lookup_policy` through Gemini function calling and writes a routine reply or a handoff reply. Internal review reasons stay with staff. Fallbacks, quality warnings and mandatory reviews go to a specialist, and unsupported input is refused without calling Gemini. The flow is in [`pipeline.py`](pipeline.py), [`routing_guard.py`](routing_guard.py), [`provider_safety.py`](provider_safety.py) and [`app.py`](app.py), and the evaluated default is `gemini-3.5-flash-lite` with prompt `gemini-tools-policy-v3`.

## 3. Data and privacy

The team wrote 46 cases (24 normal, 8 hard, 7 review and 7 unsupported), plus 36 reference and 16 shifted inputs that do not repeat the evaluation inputs, although they share scenario families. The same development cases were used to improve the routing and the prompt, which is why we added a held-out set (§4.1b). Only fictional, structured inputs are allowed: free text is refused without logging it, contact details are removed from outputs and the logger creates the request IDs. See [`data/README.md`](data/README.md) and [`eval/cases.csv`](eval/cases.csv).

## 4. Evaluation

### 4.1 Components and the whole product

Human labels apply to the exact saved drafts. Sources: [`eval/runs/v2/`](eval/runs/v2/), [`eval/runs/v3/`](eval/runs/v3/) and [`eval/audit/v3_audit.json`](eval/audit/v3_audit.json).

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

Joint success means correct routing and a human-approved reply, or a correct refusal. The first version had 6/33 human PASS. Different team members rated v2 and v3 on the same cases, so the improvement is partly in-sample.

The classifier alone got 40/46 correct and caught 7/12 reviews, and with the rules this rises to 45/46 and 12/12. The rules alone get 46/46, since these labels follow the rules, so the extra benefit of the classifier is not proven. Its job is different: each rule looks at one factor, while the model weighs all of them together. For example, h08 (six days late, two previous contacts, €150) fires no rule but the model sends it to review, and in the synthetic grid it did this for 35 of the 243 cases where no rule fires. We cannot check these extra reviews without real labelled cases, so the next step is to retrain the model on cases labelled by people. In the grid of 2,880 combinations, all 2,637 mandatory cases were escalated and 13/13 malformed cases were refused.

### 4.1b Held-out check

We ran 15 new cases that had not been used to change the prompt ([`eval/runs/holdout-v3`](eval/runs/holdout-v3)). An AI assistant proposed them around the edges of the rules (for example €219.99 and €220), and Emilia reviewed them and labelled the drafts blind. Routing was correct in 15/15, while the classifier alone sent none of the six cases that needed review, which supports keeping the rules as the safety floor.

13 of 15 drafts passed (86.7%, Wilson 95% interval 62.1–96.3%, wide because there are only 15 cases). The two failures repeat known problems: x06 assumes damaged packaging, and x09 suggests returning a parcel that may not have arrived. Five review drafts were first labelled FAIL for promising a follow-up reply, but the same wording passed in v3 and comes from our own policy, so they were relabelled PASS. Under the stricter first reading the result would be 8/15. Alejandra then labelled the same drafts independently, without seeing Emilia's labels: 12 PASS and 3 FAIL, an agreement of 14/15 (Cohen's kappa 0.76). The only disagreement was x14, which ignores a refund request, and she also passed the five follow-up drafts on her first reading.

### 4.2 LLM judge versus team labels

| Judge/rubric and saved drafts | Agreement | Human FAILs detected | Cohen's κ |
|---|---:|---:|---:|
| Original rubric, v2 | 28/39 (71.8%) | 5/15 | 0.33 |
| Revised rubric, same v2 drafts | 34/39 (87.2%) | 11/15 | 0.719 |
| Revised rubric, v3 drafts | 35/39 (89.7%) | 0/3 | −0.04 |
| Revised rubric, held-out drafts | 14/15 | 1/2 | 0.63 |

The revised judge sees all six facts and our criteria, but it caught none of the three v3 FAILs, so human approval stays necessary and the judge is never used to release drafts.

### 4.3 Tokens, euros and seconds

A v3 live request used on average 807 input and 75 output tokens and cost about €0.00039, using paid-tier prices of $0.30/$2.50 per million tokens and USD/EUR 0.90. The median latency was 1.394 s, but p95 was 37.9 s and the maximum 69.1 s, so an operator sometimes waits a long time.

### 4.4 Four-arm comparison

We ran the same 46 cases through four versions of the system (the four "arms"), with randomized order. Results are in [`eval/audit/live_four_arm/analysis.json`](eval/audit/live_four_arm/analysis.json).

| Metric | Rules + templates | ML + templates | ML + Gemini v3 | ML + Gemini v4 |
|---|---:|---:|---:|---:|
| Correct routes / 46 | 46 | 45 | 45 | 45 |
| Eligible drafts / 39 supported | 39 | 39 | 30 | 29 |
| Provider fallbacks | 0 | 0 | 9 | 10 |
| Supported final reviews / 39 | 12 | 13 | 20 | 21 |
| Median supported latency (s) | .000486 | .000733 | 1.667 | 1.852 |
| p95 supported latency (s, nearest rank) | .000702 | .002152 | 11.183 | 15.639 |
| Observed total API cost (€) | 0 | 0 | .0120136 | .0141035 |
| Separate AI PASS / available drafts | 39/39 | 39/39 | 28/30 | 26/29 |
| AI-assessed joint success / 46 | 46 | 45 | 34 | 32 |

All arms caught 12/12 mandatory reviews. Gemini failed in 19 of 78 requests (24.4%) on the free tier, and every failure goes to a colleague, which explains the higher review share. ChatGPT rated the drafts knowing which arm produced them, so these ratings are not blind and do not replace human labels. Replacing each fallback with the template draft would give 39/39 drafts, but that is not how the app works today. v4 is not better than v3, so it stays optional.

### 4.5 Additional evaluation sprint

In an extra study ([findings](eval/sprint/FINDINGS.md)), the rules alone matched 24/24 new human routing labels, against 12/24 for the original hybrid. A model trained on 60 human-labelled cases removed 13 unnecessary reviews, but the rules alone still matched it. In a blind comparison, templates got 10/12 human approvals and Gemini 8/12 (McNemar p = 0.625, inconclusive). These results do not show that the AI adds value over conventional software, so the new classifier and safeguard stay undeployed.

## 5. Operations and monitoring

The app runs on Render's free plan with PostgreSQL. Each request logs the input summary, features, both components' outputs, versions, time, tokens, cost, request ID and the 👍/👎. The Monitoring tab shows review share, negative ratings, confidence, fallback and warning shares and slowest response times over time, and counts which reasons send cases to a colleague. The App tab explains each decision with the rules that fired, the model score, a fallback or a draft warning.

The drift check compares recent inputs with the reference set using PSI, with five bins, a window of the last 100 requests and a minimum of 20. The threshold is max(0.25, 2 × (bins − 1) × (1/n_reference + 1/n_current)). The 0.25 floor is the usual cut-off for a significant change, and the second term is about twice the PSI that random sampling alone produces with samples this small. In the drift demo no normal feature goes above 0.244 (threshold 0.556), while five shifted features alert, from 0.747 to 11.618 (threshold 0.722).

The other two alerts use our own data. Our normal review share is 13/39 (33%), so the chance of going above 75% in 20 requests by chance is 0.003%, and 0.8% even at the worst share we saw (51%). The human FAIL rate on v3 is 8%, so the chance of 5 or more 👎 out of 10 by chance is 0.05%, and 0.6% at the held-out rate of 13%. Therefore, if either alert fires, something has changed.

The PSI alert is weaker. When we resampled normal data, it gave false alarms in 35.5–44.5% of windows. A calibrated candidate cuts this to about 5%, but at windows of 20 it detects a 25% shift in only 5.0% of cases, against 79.8% for the current policy:

| Window | Normal legacy → candidate | 25% shift legacy → candidate | 50% shift legacy → candidate |
|---|---:|---:|---:|
| 20 | 44.8% → 5.0% | 79.8% → 5.0% | 100% → 57.6% |
| 50 | 42.2% → 6.8% | 94.0% → 61.0% | 100% → 100% |
| 100 | 43.8% → 3.4% | 99.8% → 93.4% | 100% → 100% |

With our small traffic we prefer false alarms, which cost a few minutes of checking, to missing a real change. This is why we keep the current policy and treat a PSI alert as a signal to investigate, not a reason to stop the service. See [`eval/audit/drift_study.json`](eval/audit/drift_study.json).

On 1 December 2026 the hosted `/run` endpoint returned two live drafts and a correct refusal, and the three PostgreSQL rows matched and were still there after a reported restart. A second test at 17:56 UTC gave the same result, and `check.py --url` passed against the hosted app ([`final_hosted_smoke.json`](eval/audit/final_hosted_smoke.json)).

## 6. Failure analysis

| Observed issue | Response and remaining risk |
|---|---|
| Four v2 missed escalations; h08 extra review | Rule floor fixes the misses; extra reviews cost time |
| v2 review drafts explained internal reasons | Prompt v3 separates staff reasons from customer next steps |
| v3 n07, n09 and r06 failed | Receipt unclear, packaging vs item damage, five contacts misread; labels kept |
| Gemini failures and slow responses | Retries and visible fallback to staff; no hard time limit |
| Judge missed all v3 FAILs | Never used to release drafts |

The template baseline is a serious competitor, and fixing the prompt after seeing errors does not prove independent quality.

## 7. Business value and decision

**Original assumption.** With 6,000 cases a month, €18/hour, four minutes per manual or escalated case and 30 seconds to approve a routine draft, manual handling would cost €7,200 a month:

| Configuration / observation | Supported review share | Projected reviews/day | Monthly scenario cost | Saving vs manual |
|---|---:|---:|---:|---:|
| Rules + templates | 12/39 | 92 | €2,838.46 | €4,361.54 |
| ML + templates | 13/39 | 100 | €3,000.00 | €4,200.00 |
| Historical v3 | 13/39 | 100 | €3,002.33 | €4,197.67 |
| New live v3 | 20/39 | 154 | €4,132.62 | €3,067.38 |
| New live v4 | 21/39 | 162 | €4,294.48 | €2,905.52 |

The review rule sends about 100 cases a day to a colleague with historical v3 (13/39), and about 154 with the new live runs, mainly because every Gemini failure goes to review. Even with these assumptions, v3 costs about €164 a month more than rules and templates.

**With the measured times.** Our timing test supports neither the four minutes nor the 30 seconds. With the measured means, 6,000 cases cost €2,310.90 a month by hand and €2,661.90 with the app, plus €2.33 of API cost, so about **€353 a month more** with the app. Without case n21 the app saves about €214, and with the medians it costs about €237 more. So the measured value in staff time is close to zero, far below the €4,000 a month the assumptions suggested. Therefore, the business case does not rest on speed but on safety: every mandatory review was caught (12/12, and 0 missed out of 2,637 in the grid) and staff get a first draft when Gemini works.

**Go/no-go:** GO WITH CONDITIONS for a supervised prototype, and NO-GO for autonomous use or real customers. We keep the mandatory rules, human approval, visible fallbacks and the v3 prompt, with templates as the competitor to beat. Before a real deployment we would need independently rated quality, a larger time test with real agents that shows a saving, enough staff for the escalations, approved policies, shorter slow responses and drift thresholds calibrated on real traffic. In a pilot we would check 20 live drafts a week and pause if safety failures repeat or the human FAIL rate goes above 15%.

## 8. Optional reinforcement learning

We built an ε-greedy bandit that chooses between three answer styles (concise, empathetic and step-by-step) and learns from the 👍/👎 in the app. The reward is the smoothed share of positive ratings, (positive + 1)/(rated + 2), counted only for live Gemini drafts from the same model, prompt and routing version, and it arrives when an agent rates a draft. It could also reward polite wording instead of correct wording, and only some people give feedback, so it can be distorted. The bandit explores 10% of the time, which means some agents see a worse style, but human review and the mandatory rules never change. A simulation of 240,000 decisions was used to warm it up and test it (72.44% against 50% reward for a fixed style), and this part is simulated.

The real part comes from the app's logs. In a first session, 17 live decisions (16 rated) gave 15 verified reward updates, but the preference went back to concise after the warm-up, so the app did not change behaviour. In a later session the audit reconstructed 34 live decisions, 31 ratings and 30 reward updates with no mismatches, and one real change: decision 26 used the concise style and, after the feedback changed, decision 33 used the step-by-step style ([`bandit_final_attempt.json`](eval/sprint/bandit_final_attempt.json)). The two sessions may overlap, so the counts must not be added. The ratings came from team members on fictional cases, which creates a risk of feedback loops and is not customer evidence, and the bandit stays off by default. We think this trace meets the bonus requirement, but this is for the instructor to assess.

## 9. Reproducibility, deployment and submission

Anyone can run the project from a clean clone with [`SETUP.md`](SETUP.md) and their own Gemini key:

```bash
uv sync --frozen
uv run python tools/final_release_check.py --full --require-report
uv run python check.py --url https://parcelpilot-daiist.onrender.com
```

All 110 unit tests and the nine offline release stages pass, and the [CI for PR #33](https://github.com/GDominguez13/daiist-group-project/actions/runs/46747555934) passed. The instructor files (`main.py`, `check.py`, `env.py`, `logbook.py`, `pyproject.toml` and `uv.lock`) are unchanged.

## 10. Contributions and AI disclosure

Members and who did what are in [`CONTRIBUTIONS.md`](CONTRIBUTIONS.md). No code from previous individual assignments was reused, and the project was built on the professor's template. ChatGPT and Claude helped with code, synthetic data, the UI, analysis tools, simulations and drafting the report, and ChatGPT's ratings in §4.4 are marked as AI-generated. No human labels, timings or ratings were invented, and the metrics, thresholds, policies, decisions and analysis are the team's own. [`EVIDENCE_INDEX.md`](EVIDENCE_INDEX.md) maps each requirement to the saved evidence.
