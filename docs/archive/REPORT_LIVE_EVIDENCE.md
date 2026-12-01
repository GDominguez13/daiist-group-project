# ParcelPilot — Team report

- **Team:** [Blackboard team name]
- **Section:** [section]
- **Public app:** [actual verified Render URL]
- **Release:** `final` (tag after approval and verification)

> Team review required before submission. This consolidated analysis uses the team’s saved v2/v3 evaluations and merged main `dbd8bb8981747cc60f56965d78de1ece072afbb4` (PR #13). All 59 tests and the local HTTP/logging test passed after PR #13; GitHub Actions passed on the merged commit. Subsequently all 68 tests passed locally after adding the controlled-study tooling, and all 184 planned evaluations in the separate live four-arm run completed. The proposed default remains v3, fixed concise, legacy drift, bandit off. Historical human-rated results and newly generated experimental drafts are kept separate. Candidate features are explicitly distinguished from validated human-rated results. Team details, deployment, code reuse and decisions require confirmation.

## 1. Business process and decision

ParcelPilot supports parcel-service staff who need to classify a customer case, consult a policy, and draft a response. The input is six anonymous structured fields: issue, days late, previous contacts, item value, damage flag and refund request. The product proposes a route and wording; staff approve every draft and handle escalations. It does not retrieve real orders, send messages, grant refunds or perform transactions. Policies are fictional and require business approval before a real pilot.

The existing workflow is human handling of each request: reading facts, determining escalation, consulting policy and writing or selecting a response. Actual operator handling time has not been measured. A deterministic policy/template comparator additionally tests whether conventional software could provide similar support. The timing protocol (`eval/timing_trial.py`) is available but is not evidence of completed observations.

Proposed acceptance criteria for team approval: no missed mandatory escalations on the development tests and synthetic invariant grid; at least 90% human-approved live drafts on the evaluated configuration; median live latency below five seconds and estimated API cost below €0.01; observed handling time and independently rated final quality at least comparable to the existing manual or template workflow before real deployment. The final time/quality comparison with the manual workflow is not established.

## 2. Architecture

```text
Six aggregate input fields → strict validation
        ↓
A · NumPy logistic regression → score and ML route
        ↓ mandatory policy floor (ML can add, never remove required reviews)
B · Gemini function calling → lookup_policy → customer-facing draft
        ↓ quality flags and provider-mode check
Staff approval / escalation → Gradio App → request + feedback logs
                                      ↓
                         Monitoring (quality, cost, PSI, alerts)
                                      ↓ optional
                      Feedback → style selection on next request
```

A uses nine numerical features (five scaled/binary inputs and four issue indicators), is fitted with regularized gradient descent, and returns an **uncalibrated score**, not a probability of customer harm. It was trained on 2,400 synthetic rule-labelled records with 4% random label noise. No real customer training file exists in the inspected repository. The mandatory rules are missing parcel, at least eight days late, at least three prior contacts, value at least €220, or damage together with a refund request. A score at or above 0.40 can add a review. B receives A's route and score and follows a static policy lookup via Gemini function calling; its instructions differ between routine and review cases. Internal escalation reasons are for staff only. Provider errors, offline responses, unsupported inputs and automated warnings require review. The schema guard prevents unsupported inputs from reaching Gemini.

## 3. Data, privacy and limitations

The team authored 46 evaluation cases: 24 normal, 8 hard, 7 explicitly designated review, and 7 unsupported; expected labels are 27 routine, 12 review and 7 out of scope. The 36 reference and 16 shifted cases were sampled from scenario families in the normal cases. They are small, related development pools, not independent samples of customer traffic. No real or licensed customer data is used. Strict schema, non-echoing refusals and reply sanitization reduce exposure; do not input real identifiers or customer messages. PR #13 replaced a name-like malformed-input fixture with anonymous free text in five case sheets (`eval/audit/rejected_fixture_migration.json` records hashes). Historical results and human labels were not changed; Git history was not rewritten. The name-like example was not established to refer to a real person. The two ambiguous cases n07 and n09 are discussed in section 6.

The route labels encode the same business rules used to train the classifier, and the same development cases guided prompt and guard improvements. Results are retrospective and cannot establish generalization. Human labels were supplied by team members, not AI; different people rated v2 and v3, so the improvement may also reflect rater differences. The v3 contribution log records the labelling process; the branch author reported that preliminary AI comments had been shown on some drafts, although the judge verdicts were hidden until labels were complete. This limits the strength of the blindness claim.

## 4. Evaluation: final evaluated configuration (v3, fixed concise, bandit off)

Sources: `eval/runs/v3/{cases.csv,results.csv,human_labels.csv,summary.json}`, `eval/runs/v2/`, `eval/audit/v3_audit.json`, `eval/audit/template_baseline_summary.json`. Historical results are not overwritten or transferred to newly generated drafts.

| Metric | v2 | v3 |
|---|---:|---:|
| Correct routing (including unsupported) | 41/46 (89.1%) | 45/46 (97.8%) |
| Macro F1 | 0.891 | 0.980 |
| Required review recall | 8/12 (66.7%) | 12/12 (100%) |
| Required review precision | 8/9 | 12/13 |
| Human-approved supported replies | 24/39 (61.5%) | 36/39 (92.3%) |
| Automated combined checks | 41/46 | 45/46 |
| Human-confirmed joint success | 28/46 (60.9%) | 42/46 (91.3%) |
| Supported escalation rate | 9/39 (23.1%) | 13/39 (33.3%) |
| Unsupported cases correctly rejected | 7/7 | 7/7 |

Joint success requires both correct route and a human PASS on the exact live reply, or a correct refusal. It is not the automatic structural check. On matched v2/v3 supported IDs, 24 PASS remained PASS, 12 FAIL became PASS, and 3 FAIL remained FAIL. Initial v1 had 6/33 human PASS; the denominator differs due to provider failures. The v3 36/39 descriptive Wilson interval is approximately 80–97%; this is not a population-confidence claim for a curated sample.

**Stratified retrospective analysis** (`eval/audit/historical_tradeoffs.json`; generated from the saved cases, results and human labels). The improvement was not confined to one issue type:

| Issue | v2 approved | v3 approved |
|---|---:|---:|
| Late delivery | 13/18 | 18/18 |
| Damaged item | 5/10 | 9/10 |
| Refund request | 6/8 | 7/8 |
| Missing parcel | 0/3 | 2/3 |

Across matched IDs, correct routing improved for four and regressed for none; human-rated approval improved for twelve and regressed for none; joint success improved for fourteen and regressed for none. These are descriptive changes on the same development cases with different raters, not a causal estimate or an independent validation. The missing-parcel sample is especially small.

**Component A and deterministic alternatives.** The v3 raw ML label (without any mandatory floor) had 40/46 correct, 7/12 review recall and macro F1 .866. The hybrid improved to 45/46 and 12/12; one additional review remains (h08). The policy-only route matches 46/46 on this rule-aligned set. The classifier's incremental benefit is not demonstrated; it can provide a cautious gray zone. Test genuinely independently authored situations and measure error costs before expanding its role.

| Non-LLM policy/template comparator | Result |
|---|---:|
| Routing | 46/46 |
| Required escalations | 12/12 |
| Supported drafts generated | 39 |
| External API cost and tokens | 0 |
| Local parse/routing/draft compute, median / p95 | 4.333 / 4.666 microseconds (4,600 iterations, recorded local run) |
| Human quality and operator handling time | Not measured |

The post-hoc comparator was developed with knowledge of the same failure modes. Zero external API cost does not imply zero total cost. Its local computational latency excludes UI, logging, approval and operator time; it cannot be compared to human handling time. Both the comparator and v3 have zero narrow structural warnings on the supported cases, even though three v3 drafts failed human review. Human ratings of comparator drafts would be necessary to claim relative quality. The project still delivers the requested two-component architecture.

**Component B / judge.** The revised rubric uses all six inputs and the team's criteria. Comparison on identical v2 saved drafts: original judge agreement 28/39 (71.8%), detected 5/15 human FAILs; revised judge 34/39 (87.2%), detected 11/15, kappa .719. On v3 it agreed on 35/39 (89.7%) but detected **0/3** FAILs and performed worse than always-PASS (36/39 = 92.3%, kappa −.04). It cannot replace human review. The revised rubric was developed after inspecting v2 errors; its v2 assessment is in-sample. v3 is a different set of drafts on the same cases, not independent customer data.

**Cost and latency.** 39/39 supported v3 cases generated live responses; average tokens 807 input and 75 output. Total estimated API cost €0.0151144 excluding judge; €0.00038755 per supported live reply, €0.00032857 per all 46 inputs including refusals. Estimated judge expense €0.0104742 separately. Recorded pricing assumptions: USD 0.30/million input and 2.50/million output, USD-to-EUR multiplier 0.90; estimated paid-tier cost, not a billing invoice or a live FX quote. v3 live median 1.394s, p90 12.239s, p95 37.910s and max 69.074s. Retries and free-tier provider limits contribute to long tails; monitor fallbacks rather than miscount them as live responses. All 39 live v3 replies came from the fixed concise configuration, not the optional bandit.

**Latency service-level analysis.** v3 mean live latency was 6.657 s, much greater than its 1.394 s median. Six of 39 exceeded 5 s; four exceeded 20 s; two exceeded 60 s. The five slowest requests accounted for 203.501 of the total 259.635 response seconds (78.4%). v2 mean was 5.271 s and five of 39 exceeded 5 s. These historical figures do not predict the new optional retry budget’s live impact. Monitor the fraction of cases meeting the latency target, coverage of live drafts, and tail latency together; stopping earlier trades waiting time against fallback workload.

### Controlled four-arm study — completed live operational experiment

Source: `eval/controlled_runs/live-four-arm/` (manifest SHA-256 `95f36eda9e90ad9e749ddc821a60de91e9adf8e0ed07fd1c29c3fdf9a2b284c2`); `eval/audit/live_four_arm/analysis.json`. All 184 planned checkpoints (46 cases × four arms) are present. The two Gemini arms used gemini-3.5-flash-lite, fixed concise style, bandit off, three maximum attempts, no transaction budget and a 0.75 s pause between supported generations. Case order was randomized and arm order counterbalanced within cases. All arms used the same development cases. Timing is local pipeline execution, not deployed latency or human handling time. The 68-test suite passed on the student's actual clone.

| Metric | Rules + templates | Hybrid + templates | Hybrid + v3 | Hybrid + v4 |
|---|---:|---:|---:|---:|
| Correct routes / 46 | 46 | 45 | 45 | 45 |
| Supported eligible drafts / 39 | 39 | 39 | 30 | 29 |
| Provider fallbacks | 0 | 0 | 9 | 10 |
| Supported final reviews / 39 | 12 | 13 | 20 | 21 |
| Median supported latency (s) | .000486 | .000733 | 1.666615 | 1.852033 |
| Nearest-rank p95 supported latency (s) | .000702 | .002152 | 11.182957 | 15.639255 |
| Total observed tokens | 0 | 0 | 27,541 | 35,390 |
| Total observed API cost (€) | 0 | 0 | .0120136 | .0141035 |
| Common factual warnings on available drafts | 0 | 0 | 0 | 1 |
| Separate AI PASS / available drafts | 39/39 | 39/39 | 28/30 | 26/29 |
| Separate AI-rated joint success / 46 | 46/46 | 45/46 | 34/46 | 32/46 |

All arms refused seven unsupported cases and missed zero mandatory escalations. The conventional rule and hybrid template arms shared identical wording on 38/39 supported cases; the one different route was h08. The comparison therefore provides no evidence of an incremental routing benefit on this rule-aligned set. For the Gemini arms, 26 cases succeeded in both, four only in v3, three only in v4 and six in neither. Across the 19 fallback transactions, 12 had no observed provider response, and seven had one response with metadata, consuming 3,335 observed tokens (€0.0011499) despite not producing an eligible draft. Checkpoints do not retain enough error information to identify the precise causes; zero observed responses does not establish zero billed tokens. This is actual evidence for retaining partial accounting and fail-closed routing, not proof that one prompt causes outages.

**Separate AI qualitative review (not team labels).** ChatGPT inspected the 137 available drafts against the team's existing rubric and six visible inputs, with configuration identities and historical failures known. All 137 assessments and rationales are saved in `eval/audit/live_four_arm/ai_review.csv`; every input and draft is hashed. The original worksheet is left unchanged, with zero human labels in the supplied run. The review is unblinded, uncalibrated and not a substitute for human validation or the course's required labels. The historical human-rated v3 result of 36/39 remains valid for those exact historical drafts only. The AI review passes a concrete policy-consistent next step without requiring every optional phrase, but rejects factual contradictions, omitted explicit refund requests and missing a meaningful refund path. The historical policy permits routine return instructions on zero-delay refund cases without confirming delivery; this remains a limitation. Review templates give a handoff and concrete interim action but could more clearly specify the reply channel. The v4 n07 assessment is sensitive to rubric strictness: checking tracking is actionable, but the AI assessor judged the missing conditional refund/return path materially incomplete. Do not equate 39/39 template AI PASS with independently verified perfect quality.

| Configuration / case | AI assessment and reason |
|---|---|
| v3 n09 | FAIL: unsupported assertion of packaging damage and intact contents |
| v3 r01 | FAIL: omits the explicit refund request |
| v4 n03 | FAIL: asserts receipt when it is unknown |
| v4 n07 | FAIL: no conditional refund/return path beyond checking tracking (borderline rubric decision) |
| v4 n09 | FAIL: states item damage although damaged=0; guard correctly escalates |

The matched subset of 26 live/live cases has 23 PASS/PASS, one v3 PASS/v4 FAIL (n03), one v3 FAIL/v4 PASS (r01) and one FAIL/FAIL (n09). No superiority is established. The candidate diagnostics caught one of three v4 AI FAILs and none of two v3 AI FAILs. This is new evidence of residual factual risk even after the retrospective guard improvement. r06 failed at the provider stage in both arms, so the historical contact-count error has not been revalidated on a new live draft. Keep v3 as default rather than promoting v4 based on post-hoc diagnostics. The original team rubric and its human labels remain authoritative.

**Conservative contingency replay.** Substitute the existing hybrid-template draft only for provider fallbacks, using the same case and route; do not reduce the original final staff-review flag, alter any successful Gemini draft, or claim a new live call. Both arms then have 39 candidate drafts on replay. The v3 replay has 37/39 AI PASS and 43/46 AI-rated joint success; v4 has 36/39 and 42/46. Reviews remain 20/39 and 21/39, respectively. This is a counterfactual composition of previously generated text, not deployed behaviour, new human evidence or a demonstrated improvement in labour time. The current pipeline already gives a local policy fallback; this replay tests whether the more case-specific comparator could be a useful replacement, not whether the application previously returned nothing. Require independently reviewed fallback text and integration testing before implementing it in production. Reproduce the aggregation and replay with `uv run python eval/analyze_live_evidence.py`; it validates original manifest and worksheet hashes and writes separate audit results without changing the checkpoints or human worksheet.

## 5. Monitoring, reliability and drift

Each request logs anonymous request ID/time, aggregate inputs, features, both outputs, model and prompt versions, route, latency, tokens and cost; feedback records attach to the same ID. Local files are git-ignored; Render is configured for Postgres persistence. Actual hosted service, keys and persistence still require verification. The Monitoring tab reports review share, negative ratings among rated requests, mean uncalibrated confidence, live/fallback/demo/rejected counts, fallback share among attempts, warning share among live replies, feedback coverage and p95 latency. These are operational proxies, not verified accuracy.

The current PSI rule uses five bins, a 100-request rolling window and a live minimum of 20 requests; feature threshold is max(0.25, 2 × (bins − 1) × (1/n_ref + 1/n_current)). A fixed 24-normal vs 16-shifted fixture gives no normal alert and shifted alerts on days late (2.617), previous contacts (11.618), issue mix (.747), risk score (7.061) and confidence (7.446), with .722 threshold at 16 cases. The offline fixture comparison does not imply a live 16-case alert (minimum live window is 20).

The 3,000-window bootstrap study (`eval/drift_study.py`) is based on the 24 normal and 16 deliberately shifted cases, seed 20261130. It exposed false alerts under ordinary resampling:

| Window | Normal-only alerts, current | 25% shifted alerts, current | 50% shifted alerts, current |
|---|---:|---:|---:|
| 20 | 44.5% | 86% | 100% |
| 50 | 35.5% | 93% | 100% |
| 100 | 42.5% | 100% | 100% |

At 100 requests a four-times-noise candidate reduced normal-only alerts to 2% but reduced 25%-shift sensitivity to 81.5%; 50%-shift windows still all alerted. At 20 requests the same candidate is still noisy (34% normal-only). These are correlated resamples of a small scenario pool, not production false-alarm probabilities. The current implementation is unchanged pending team decision: retain it as an investigation signal during a small demonstration, or validate a more conservative policy with independent data. Review share >75% over at least 20 requests and negative share >40% over at least ten rated requests are provisional alerts, not evidence that the underlying quality is known. Investigate traffic mix, model versions and provider availability; use representative reference data before any pilot. Do not take automatic business action on an alert.

**Verified release-hardening evidence (PR #12).** The team ran all 36 unit tests successfully, including `eval/routing_invariants.py`: 2,880 synthetic combinations, all 2,637 mandatory reviews detected, 35 additional reviews among 243 optional cases, zero label consistency violations, all 13 malformed inputs rejected, and zero adjacent score decreases on the tested grid. GitHub Actions passed on the merged commit. These are designed invariant checks, not independent prediction quality.

**Candidate joint-window calibration (off by default).** Rather than assuming that nine separate PSI tests provide a known window-wide false-alert rate, we calibrated the maximum normalized PSI over correlated features using 1,000 normal bootstrap windows at each integer size 20–100 (81,000 calibration windows). Separate random draws evaluated 500 windows per mixture and size (7,500 test windows). The calibration and test pools are the same 24 normal and 16 shifted curated examples; they are not independent production data.

| Window | Normal legacy → candidate | 25% shift legacy → candidate | 50% shift legacy → candidate |
|---|---:|---:|---:|
| 20 | 44.8% → 5.0% | 79.8% → 5.0% | 100% → 57.6% |
| 50 | 42.2% → 6.8% | 94.0% → 61.0% | 100% → 100% |
| 100 | 43.8% → 3.4% | 99.8% → 93.4% | 100% → 100% |

The experiment supports considering the calibrated candidate for complete 100-request windows, but exposes weak moderate-shift sensitivity at small samples. The calibration and evaluation were reproduced on the actual repository after PR #13; see `eval/audit/joint_drift_calibration.csv`. The candidate fixed-fixture demo used the legacy fallback on the 16-input shifted set because calibration starts at 20. The legacy policy stays default. Candidate mode reverts to legacy if reference signature, window size, complete feature schema or population do not match. These are simulated alert rates, not a production guarantee.

## 6. Failure analysis and next steps

- Four v2 missed escalations (h02/h03/h05/h07) are resolved by the rule floor. h08 remains an extra review. Keep the floor.
- Seven designated review v2 drafts failed; six of seven v3 review drafts passed. The v3 prompt keeps internal criteria out of the reply and gives next steps while staff check.
- n07: the case notes say the order arrived two days late, but the FAIL comment says it had not arrived. n09: notes describe damaged packaging, but the structured fields do not establish this. Preserve the original FAIL labels; clarify delivery status and damage semantics before a future evaluation. r06: five previous contacts were described as the fifth contact. A future prompt should use the literal prior count. Do not change the evaluated v3 prompt and reuse the old ratings.
- Provider failures require transparent fallback and human review. p95 reveals a substantial long-tail risk even though median is low. Retries are not free in elapsed time.
- All three human v3 FAILs escaped the structural checks and judge. Automated quality signals cannot guarantee factuality; maintain human approval.
- Deterministic templates may be equally or more suitable for structured cases. Measure quality and handling time against both manual and template workflows before investing further.

**Candidate v4 factual checks (not a new human evaluation).** In a retrospective review of all 78 live v2/v3 replies, candidate factual rules flagged 3/15 v2 human FAILs and 3/3 v3 FAILs; 0/24 and 0/36 human PASSes were flagged. The candidate rules were designed after seeing the failures. They flag ambiguous unconditional return instructions (n07), unsupported damage detail (n09), incorrect current contact ordinal (r06) and narrowly worded possible refund promises (v2 n06). In v3 two of the flagged cases were routine and would add reviews; r06 was already escalated. The old draft quality checks caught none of the three v3 human FAILs. Flagging does not repair a reply or prove independent quality. The candidate prompt `gemini-tools-policy-v4-fact-guard` explicitly distinguishes the missing facts, preserves human approval and routes warnings to staff. It is disabled by default. The new live controlled study below gives operational and separate AI-review evidence, but no new human labels; do not switch on that basis.

**Provider robustness.** The merged reliability patch retains token usage from observed provider responses when a later call fails, omits raw error messages, rejects malformed or truncated candidate outputs and excludes thought-marked parts from customer text. Missing usage may still be billed: these are estimates, not invoices. An optional cooperative transaction budget limits subsequent HTTP attempts and backoff; socket timeouts do not guarantee a strict total wall-clock deadline. The team’s local `/run` HTTP check passed, with three distinct correctly logged requests and no feedback generated (`tools/check_app_http.py`). Both the normal and shifted drift fixtures also behaved as required. Hosted deployment and PostgreSQL persistence remain separately unverified.

## 7. Business value and go/no-go

Scenario assumptions (team approval needed): 300 supported cases/day, 20 workdays/month, €18/hour, 4 minutes manual or escalated handling. At 6,000 requests the manual scenario is €7,200/month and the estimated v3 external API cost is €2.33/month. A supported escalation share of 13/39 gives 100 daily escalations; the 20/46 = 43.5% all-input flag includes seven rejected inputs, not 20 supported escalations. Neither is representative of real traffic; all cases still receive an approval check. `eval/audit/business_sensitivity.csv` contains 36 scenarios.

| Assumed routine verification time | Monthly difference at 33.3% review | At 50% review | At 75% review |
|---|---:|---:|---:|
| 0.5 min | €4,197.67 | €3,147.67 | €1,572.67 |
| 1 min | €3,597.67 | €2,697.67 | €1,347.67 |
| 2 min | €2,397.67 | €1,797.67 | €897.67 |
| 3 min | €1,197.67 | €897.67 | €447.67 |

Assisted time includes waiting/correction under these assumptions. Costs exclude implementation, compliance, training, maintenance, supervision and error costs. No observed labour savings or causal superiority over conventional templates is claimed. Break-even check time is just below four minutes in this scenario, conditional on review taking the same time as manual and negligible API costs. Actual staffing effects require real observations.

**Incremental value versus conventional templates.** Using the same illustrative assumptions and 30 seconds to verify either routine draft, the rule/template comparator costs €2,838.46/month while v3 costs €3,002.33/month (including estimated API cost). The €163.86 difference is driven chiefly by v3’s additional escalation: 13/39 versus 12/39 supported cases. At this volume and equal escalated handling time, v3’s routine verification must average about 21.81 seconds to match a 30-second template check, unless avoided mistakes or other benefits offset the difference. These figures are sensitivity scenarios, not observed staff time or a measured disadvantage. `eval/historical_tradeoffs.py` reproduces the comparison. The four-arm study was subsequently executed; see section 4. Under the same financial assumptions but the newly observed review shares (including provider failures), monthly scenario costs are €2,838.46 (rules/template), €3,000.00 (hybrid/template), €4,132.62 (hybrid/v3), and €4,294.48 (hybrid/v4). The v3 and v4 arms imply about 154 and 162 specialist reviews per 300 supported requests, respectively, compared with about 92 for rules/templates. Actual availability is variable; these are workload scenarios, not measured staffing costs. The conservative contingency replay preserves every staff-review decision and therefore claims no labour saving.

Proposed team decision: **GO WITH CONDITIONS for a supervised internal fictional-data prototype; NO-GO for autonomous customer use or real policies until validated.** Keep human approval, mandatory rules and explicit fallbacks. For this release retain fixed v3 and legacy monitoring, leave the unvalidated v4 candidate disabled, and consider template contingency only after independent review. The 19 provider fallbacks in the four-arm experiment prevent a claim of operational readiness for unsupervised use. Require business-approved policies, privacy review, independent case definitions and labels, manual/template/assisted time and quality comparison, acceptable tail latency and representative drift thresholds. During a real pilot, investigate alerts and pause on material errors or instability. Team must choose actual target thresholds, review capacity and rollback procedure before production.

## 8. Optional reinforcement learning — simulation and real evidence must stay separate

The existing bandit chooses concise, empathetic or steps-oriented style with epsilon-greedy selection (ε=.10), Beta(1,1) smoothing of positive votes, and latest vote per request. Feedback is an immediate preference proxy; it may reward politeness rather than correctness and is selective (not all users vote). Exploration can expose users to a less helpful style. Neither the routing floor nor human approval changes.

The merged `epsilon-greedy-v2-scoped` upgrade restricts rewards to live replies from the same model, prompt and routing version; fixed-style feedback can warm-start the same configuration. It logs the exact selection snapshot (scores/counts, selected and greedy style, exploration/exploitation, selection probability and decision time). If logs cannot be read, it defaults to concise. The dashboard shares the reward computation. `eval/bandit_evidence.py` checks recorded snapshots against actual prior ratings and reports observed preference changes followed by exploitation without exporting raw request identifiers or drafts.

**Simulation only** (`eval/audit/bandit_simulation.csv`): four hypothetical reward scenarios × three epsilon values × 200 trials × 100 requests = 240,000 adaptive decisions. At ε=.10 the mean simulated reward was 75.66% versus 80.15% fixed concise when concise was best; 72.44% versus 50.00% when empathetic was best; and 69.97% versus 48.78% when steps was best. Equal rewards give identical paired outcomes by construction. Exploration trades near-term reward against learning; .10 is a reasonable candidate, not optimized from user data. No simulation votes were inserted into app logs.

**Real-data bonus status:** NOT CLAIMED until genuine app ratings and observed subsequent decisions demonstrate the loop. If the team collects actual feedback, run `uv run python eval/bandit_evidence.py`; report observed eligible feedback, preference changes, selection snapshots, sample size, bias and whether adaptation was actually visible. If no qualifying transition occurs, do not claim one. Keep bandit off for the v3 fixed-style comparative benchmark. No simulated reward constitutes user feedback.

## 9. Reproducibility and release

Run `uv sync --frozen`, `DEMO_MODE=0 ENABLE_BANDIT=0 uv run python -m unittest discover -s tests -v`, `DEMO_MODE=1 ENABLE_BANDIT=0 uv run python main.py drift-demo`, `uv run python eval/submission_audit.py --run v3`, and `uv run python eval/template_baseline.py`. For the merged release upgrade, also run `uv run python eval/routing_invariants.py` and `uv run python eval/bandit_simulation.py`. Use `uv run python check.py --url ACTUAL_PUBLIC_URL` with actual Gemini credentials and verify its hosted response is live; do not change the professor's checker. Run `uv run python tools/run_quality_checks.py` to reproduce the merged quality upgrade, keeping candidate modes disabled by default. Test from a fresh clone with private environment variables. Verify durable Postgres logging and real feedback through the public app. The observed latest GitHub Actions run succeeded at `https://github.com/GDominguez13/daiist-group-project/actions/runs/46545220320`; the public app and final tag were not independently verified. Run `uv run python eval/analyze_live_evidence.py` to reproduce the new live-run audit without another Gemini call. Record actual test counts and final tag. Use `git archive` of the approved `final` tag for the backup, not a directory containing secrets or logs. Submit the team PR, public app URL and backup ZIP through the prescribed course channel.

## 10. AI use and contributions

ChatGPT and Claude were used to generate/debug portions of the original implementation, synthetic-data generator, UI, prompts, model/judge analysis and operational tooling. ChatGPT additionally assisted with PRs #7/#8 interface improvements, PR #10 comparative routing and drift stress tooling, operational metrics and timing/bandit audit scripts, PR #11 deterministic comparator, business sensitivity and report additions, and the merged release-hardening code, simulation, invariant tests, report consolidation and presentation draft; further ChatGPT-assisted candidate factual checks, provider accounting, joint-window calibration, HTTP smoke test and associated analytical tooling. Claude-assisted prompt/routing/judge v3 work and labels are recorded in CONTRIBUTIONS.md. Historical case authorship, human labels and real measurements remain attributed to the actual team members. The team must confirm all decisions and wording, disclose the professor's AI clarification accurately, and add each member's real contributions. [Confirm any reused assignment code and its author, or explicitly state none.] ChatGPT also assisted with the stratified historical analysis, incremental template comparison, controlled-study tooling, separate qualitative AI review of all 137 available drafts, contingency replay, and this report consolidation. The AI assessor inspected the configuration identities and previous failures, so the new review is not blinded or independent. The team ran the experiment locally; the original blind worksheet remains blank. The AI ratings are in a distinct file and are not represented as the team’s own labels. No human timing, ratings or feedback have been invented. This report is not final until team approval and deployment verification.
