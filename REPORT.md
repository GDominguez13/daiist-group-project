# ParcelPilot — Final project report

- **Team:** 1
- **Section:** B
- **App URL**: https://parcelpilot-daiist.onrender.com
- **Audited implementation:** `95b400166f1904f92f30b92dca732c7f1ce6b9ac` (PR #19), plus a CSS-only dark-mode fix for the decision card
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
| Four-arm comparison | 184 evaluations; 19/78 Gemini fallbacks |
| Synthetic mandatory reviews missed | 0/2,637 |
| Real adaptive pilot | 17 live decisions, 16 rated, 15 verified reward updates |
| Deployment verification | Two live drafts, one refusal, 3/3 Postgres rows preserved after reported restart |
| Reproducibility | 88/88 tests and nine offline release stages passed on PR #17 and again on PR #19; PR #17 post-merge CI green |

**Proposed decision:** GO WITH CONDITIONS for an internal, supervised fictional-data prototype; NO-GO for autonomous customer use or real operational deployment without independent validation. On the curated development cases, the deterministic comparator is a strong alternative; incremental AI value and observed labour savings remain unproven. Retain the evaluated v3 fixed-concise configuration, mandatory review floor and legacy PSI; keep candidate modes opt-in. The team must approve this decision and the illustrative thresholds below.

## 1. Business process, baseline and success criteria

A support agent must interpret each parcel issue, determine whether specialist review is needed, consult policy and write a response. ParcelPilot supports late delivery, damaged items, missing parcels and refund requests. Its six inputs are issue type, days late, previous contacts, item value, item damaged and refund requested. These aggregate fields are sufficient for the prototype but do not establish every fact (for example, actual receipt or packaging condition).

The manual baseline is a staff member doing the entire task unaided. We assume four minutes per case, not a measured result. A second baseline uses deterministic routing rules and policy templates; this tests whether a simpler system suffices. The timing protocol is available in [`eval/timing_trial.py`](eval/timing_trial.py), but no human handling-time observations are claimed.

| Proposed acceptance criterion | Historical v3 observation | Interpretation |
|---|---:|---|
| No missed mandatory escalations on development tests | 0/12 | Met on these cases only |
| At least 90% human-approved live drafts | 36/39 | Point target met; Wilson 95% interval 79.7–97.3% |
| Median live response below 5 s | 1.394 s | Met historically; tail latency remains material |
| Mean API cost below €0.01 per supported request | €0.00038755 | Met historically, estimated prices |
| At least comparable human quality and handling time to manual/templates | Unmeasured | Not established; prerequisite to real use |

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

Component A uses regularized NumPy logistic regression, nine numerical features (five scaled/binary features and four issue indicators), trained on 2,400 synthetic rule-labelled records with 4% random label noise. Its score is uncalibrated. The uncertain interval begins at 0.40 and the review threshold is 0.60, so the effective ML escalation cutoff is 0.40. Mandatory conditions are missing parcel, at least eight days late, at least three previous contacts, value at least €220, or damage together with a refund request. The floor cannot be overridden by the classifier.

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

13 of 15 drafts passed (86.7%, Wilson 95% interval 62.1–96.3%), close to the 92.3% in-sample result. The two failures repeat the two known data problems: x06 assumes the packaging was damaged when the data only says the item is not marked as damaged (as in n09), and x09 suggests returning a parcel that may not have arrived (as in n07). Five review drafts were first labelled FAIL because they promise a follow-up reply and tell the customer there is no need to contact us again. The same wording passed in v3 and comes from our own next-step policy, so they were relabelled PASS for consistency; the business should still review that wording. The judge agreed with 14 of 15 labels (kappa 0.63) but missed x06. With only 15 cases this is a small check, not a precise estimate. Median latency was 1.42 s, and the 15 requests cost about €0.006.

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

All 184 checkpoints (46 cases × four arms) are preserved in [`eval/controlled_runs/live-four-arm/`](eval/controlled_runs/live-four-arm/). Case order was randomized and arm order counterbalanced; the two Gemini arms used the same model, fixed concise, three maximum attempts and no transaction budget. These are the same development cases, not a new independent holdout. Results and the separate AI review are in [`eval/audit/live_four_arm/analysis.json`](eval/audit/live_four_arm/analysis.json).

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

A retrospective contingency replay substituted the existing hybrid-template drafts for the nine v3 and ten v4 fallbacks, preserving all staff-review flags. It increased eligible draft coverage to 39/39, with AI-assessed joint success 43/46 and 42/46, respectively. It is not deployed behaviour, new human evidence or measured handling-time savings. Template wording needs independent review before promotion. There is no demonstrated superiority of v4 over v3; keep v4 optional.

## 5. Operations and monitoring

The app has App and Monitoring tabs and uses Render's free web service with its PostgreSQL database. The logger stores aggregate input, numerical features, outputs of both components, versions, elapsed time, token usage, estimated cost, request ID and feedback. Monitoring shows review share, negative ratings among rated requests, confidence, live/fallback/demo/rejected counts, fallback share, warning share, feedback coverage and tail latency. These are operational proxies, not ground-truth accuracy. Since PR #19, the App tab also explains each decision: the decision card shows a plain summary of the case and the reasons why a colleague has to check it, which are the review rules that fired, the routing model score, a Gemini fallback or a draft warning. The three-step strip shows what happened to the case at each step, and Monitoring counts which reasons send cases to a colleague most often. These are display changes only, so routing, prompts, logging and the `/run` API are the same as in the evaluated version. Source: [`app.py`](app.py), [`monitor.py`](monitor.py), [`ops_health.py`](ops_health.py), [`logbook.py`](logbook.py), [`render.yaml`](render.yaml).

The legacy PSI policy uses five bins, a 100-request rolling window and a live minimum of 20 requests. The threshold is max(0.25, 2 × (bins − 1) × (1/n_reference + 1/n_current)). The noise term compensates provisionally for small samples. On the official 24-normal vs 16-shifted fixture, normal max PSI was 0.244 against 0.556; shifted threshold was 0.722 and five features alerted (days late 2.617, previous contacts 11.618, issue 0.747, review score 7.061, confidence 7.446). The offline 16-input test does not imply the live minimum is 16. Review share over 75% on at least 20 requests and negative share over 40% on at least ten rated requests are provisional investigation alerts, not validated production targets.

The 3,000-window study exposed substantial normal-only false alerts under resampling (35.5–44.5% across tested window sizes). A separate candidate joint-window calibration used 81,000 normal calibration windows and 7,500 evaluation windows:

| Window | Normal legacy → candidate | 25% shift legacy → candidate | 50% shift legacy → candidate |
|---|---:|---:|---:|
| 20 | 44.8% → 5.0% | 79.8% → 5.0% | 100% → 57.6% |
| 50 | 42.2% → 6.8% | 94.0% → 61.0% | 100% → 100% |
| 100 | 43.8% → 3.4% | 99.8% → 93.4% | 100% → 100% |

These rates are resampled from small related pools, not measured production error rates. The calibrated policy improves false-alert behaviour but misses moderate shifts at small sample sizes. It remains optional, with legacy fallback when reference/schema/window requirements are not met. The fixed shifted fixture under 20 uses legacy fallback. Keep legacy as an investigation signal for this demo; collect representative traffic and justify alert trade-offs before a real pilot. See [`eval/audit/drift_study.json`](eval/audit/drift_study.json) and [`eval/audit/joint_drift_calibration.csv`](eval/audit/joint_drift_calibration.csv).

### Hosted verification

On 1 December 2026 at 17:04:22 UTC, the hosted `/run` endpoint returned two live Gemini drafts and a correct refusal. The exact three PostgreSQL records matched the responses and required schema, and confirmed the fixed-concise v3 model/prompt with bandit off. At 17:11:38 UTC, the same records were reread unchanged after an operator-reported restart. The restart was not independently observed. This is a three-request smoke test, not a representative availability study. It precedes the PR #17 and PR #19 interface merges; the final hosted revision must be verified separately. Source: [`eval/audit/deployment_evidence.json`](eval/audit/deployment_evidence.json).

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

Illustrative scenario, not measured savings: 300 supported cases/day × 20 days/month = 6,000; €18/hour labour; four minutes manual or escalated handling; 30 seconds routine approval. All drafts still require approval. The manual cost is €7,200/month. Historical v3 review share is 13/39 supported cases (100/day), not 20/46 including seven refusals.

| Configuration / observation | Supported review share | Projected reviews/day | Monthly scenario cost | Saving vs manual |
|---|---:|---:|---:|---:|
| Rules + templates | 12/39 | 92 | €2,838.46 | €4,361.54 |
| ML + templates | 13/39 | 100 | €3,000.00 | €4,200.00 |
| Historical v3 | 13/39 | 100 | €3,002.33 | €4,197.67 |
| New live v3 | 20/39 | 154 | €4,132.62 | €3,067.38 |
| New live v4 | 21/39 | 162 | €4,294.48 | €2,905.52 |

Costs are computed using observed development-set review shares and estimated API costs, assumed handling times and wage. They exclude maintenance, training, implementation, compliance and errors. The new experiment highlights the importance of provider availability to labour cost. At identical routine approval times, historical v3 costs about €164/month more than rules/templates. Its routine check would need to average about 21.81 seconds to match a 30-second conventional check, unless other benefits offset the difference. With historical v3 at 33.3% review and one-minute approval, projected manual savings fall to €3,597.67; at 75% review and three-minute approval, €447.67. See [`eval/audit/business_sensitivity.csv`](eval/audit/business_sensitivity.csv) and [`eval/audit/historical_tradeoffs.json`](eval/audit/historical_tradeoffs.json).

**Proposed go/no-go:** supervised academic prototype GO WITH CONDITIONS; real customer deployment and autonomous use NO-GO until justified. Retain mandatory escalation, human approval, visible fallbacks and fixed v3. Use a simple policy template as the reference competitor. Before real deployment, require independently rated quality and actual operator-time comparisons, capacity for escalation, approved policies/privacy, acceptable tail latency, and representative drift calibration. Suggested pilot controls for team decision: sample 20 live drafts per week, investigate any mandatory missed review or unsafe promise immediately, pause if material safety failures recur or the human failure rate exceeds 15%; investigate the operational alerts rather than treating them as proof of inaccuracy. Confirm these thresholds and the stop/rollback owner with the team before real use.

## 8. Optional reinforcement learning

The optional bandit chooses concise, empathetic or steps-oriented style. Positive/negative app feedback updates a Beta(1,1)-smoothed reward estimate `(positive + 1)/(rated + 2)`; the latest vote per request wins. Only live Gemini drafts in the same model/prompt/routing scope count. Ratings are immediate helpfulness preferences, not independent correctness. The fixed-style default is unchanged. The epsilon-greedy policy explores 10% of decisions and otherwise exploits the highest estimate; if logs fail, it uses concise. Selection probabilities and predecision counts are logged. A balanced pilot optionally samples least-exposed styles until a predefined number of live exposures per style is reached, then resumes epsilon-greedy. Exploration can expose users to worse wording, and selective feedback, reward hacking through politeness, overconfidence and anonymous voting can distort learning. Human review and mandatory routing remain unchanged.

Simulation: 240,000 decisions under four hypothetical environments, three exploration rates and 200 trials of 100 decisions. At epsilon .10, mean reward was 75.66% vs 80.15% fixed concise when concise was optimal, 72.44% vs 50% when empathetic was optimal and 69.97% vs 48.78% when steps was optimal. Simulation is not actual user feedback or evidence that .10 is optimal.

**Actual local team prototype evidence.** The original 11-request session is included in the continuation; do not sum them. Combined: 18 logged requests, 17 live adaptive decisions, 16 rated, 15 reconstructed reward updates, zero snapshot/selection mismatches. Styles selected 13 concise, two empathetic, two steps; strategies 12 exploit, four balanced warm-up, one random exploration. Final rewards:

| Style | Live / rated | Positive ratings | Smoothed score |
|---|---:|---:|---:|
| Concise | 13 / 12 | 7 | .5714 |
| Empathetic | 2 / 2 | 1 | .5000 |
| Steps | 2 / 2 | 1 | .5000 |

The individual trace shows that the greedy preference changed from concise to empathetic before decisions 13 and 14 during warm-up, then returned to concise before decision 15. Decision 17 exploited concise. The audit verifies the reward updates, but no verified change between two exploitation selections is present. The alternative style choices during warm-up are not proof of reward-driven selected-style change. Therefore the full bonus is **not claimed** on current evidence. Tiny, unequal and non-random feedback samples do not establish style superiority or improved correctness. These are team test ratings, not customer traffic. Reconstruct from actual app logs with `eval/bandit_pilot_audit.py`; see [`eval/audit/bandit_pilot_evidence.json`](eval/audit/bandit_pilot_evidence.json) and [`eval/audit/bandit_simulation.csv`](eval/audit/bandit_simulation.csv). Keep the original raw logs private. No simulated votes are added to them.

## 9. Reproducibility, deployment and submission

Follow [`SETUP.md`](SETUP.md), configure your own Gemini key privately, and run from a clean clone:

```bash
uv sync --frozen
uv run python tools/final_release_check.py --full --require-report
uv run python check.py --url https://parcelpilot-daiist.onrender.com
```

The team ran the full rehearsal before merging PR #17: 88 unit tests, official normal/shifted drift demo, actual offline Gradio HTTP integration, synthetic invariant grid, historical v3 audit, deterministic baseline, factual replay, 88,500-window joint calibration and bandit simulation. The saved four-arm experiment and aggregate deployment evidence were also checked. This run used temporary output paths and no live generation or feedback. The `--require-report` gate was not enabled in that run. The [post-merge CI run](https://github.com/GDominguez13/daiist-group-project/actions/runs/46706780557) passed on PR #17. Instructor `main.py`, `check.py`, `env.py`, `logbook.py`, `pyproject.toml` and `uv.lock` match the upstream files byte-for-byte as of the audit.

PR #19 changed only `app.py`, and only how results are shown. On the merged revision `95b4001`, the 88 unit tests and the full offline release rehearsal (`tools/final_release_check.py --full`) passed again. This run was done with AI assistance in offline demo mode, so it made no live Gemini calls and generated no feedback. A later CSS-only fix makes the decision card readable in dark mode. In the same pull request, old report drafts and release guides moved to `docs/archive/`, and eleven one-off scripts that had patched files earlier were removed together with the two tests that only checked those scripts, so the suite now has 86 tests, and all of them pass. The hosted app still has to be checked once Render deploys this revision.

Confirm the latest deployed Render commit in the service dashboard, inspect the App and Monitoring tabs, and test the hosted endpoint with `uv run python tools/verify_live_release.py --url https://parcelpilot-daiist.onrender.com --out eval/audit/final_hosted_smoke.json`. Keep the prior restart proof intact. The verifier checks actual live responses and, when the private external database URL is set, matching records. Do not confuse a saved receipt with a new test or a model version with the deployed Git commit. The course's checker and full release rehearsal should pass from the approved submission revision with the team's own keys. Tag `final` only after review, open the instructor-facing PR, and use `git archive` of the tag for the backup ZIP. Follow the actual professor-approved submission deadline and requirements.

## 10. Contributions and AI disclosure

The actual member contributions, dates and authorship are in [`CONTRIBUTIONS.md`](CONTRIBUTIONS.md). Alejandra supplied the authored evaluation cases, earlier human labels and evaluation work; Emilia supplied prompt/routing/judge improvements, the v3 human labels and the App tab decision explanations (PR #19); Gonzalo integrated app, monitoring, reliability, comparative tooling, release checks and actual feedback/deployment tests with AI assistance. Alexia independently implemented and evaluated a separate review-only prompt v3 variant (PR #6, closed in favor of Emilia's merged v3 to avoid overwriting it), labelling 22 live drafts with AI assistance proposing draft labels that Alexia reviewed and decided. Confirm all remaining team member rows and actual contributions. Reused assignment code: No code from previous individual assignments was reused. The project was developed using the professor's supplied group project template, with original team implementation and disclosed AI assistance.

ChatGPT and Claude assisted with code generation/debugging, synthetic data generation, UI, prompt and judge improvements, analysis tooling, comparative template baseline, drift and bandit simulations, reliability and release checks, and report drafting. ChatGPT separately assessed the 137 controlled-study drafts and assisted with their analysis and contingency replay; these judgments are explicitly AI-generated and are not human labels. The historical team labels and actual app ratings are preserved. No human timing, ratings or feedback were invented. The team must review and own the final metrics, thresholds, policies, business decisions, analysis and disclosure, and confirm any instructor clarification about AI use before submission.

**Evidence navigation:** [`EVIDENCE_INDEX.md`](EVIDENCE_INDEX.md) maps the original course requirements to saved artifacts. Detailed historical studies remain in `eval/audit/`; older report drafts, kept in `docs/archive/`, are provenance, not alternative final submissions.
