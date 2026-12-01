# ParcelPilot — evidence-based report for team review

**Status:** AI-assisted consolidation of repository evidence, with additional retrospective experiments. Review and approve the proposed decisions, fill the few open items, and verify the scripts against the actual repository before replacing `REPORT.md`. This is not a declaration that all submission requirements have been completed.

- **Team:** [Blackboard group]
- **Section:** [section]
- **App URL:** [actual verified Render URL]
- **Final commit/tag:** [final commit SHA or final tag]
- **Final configuration:** [prompt v2 or v3; existing or hybrid routing; monitoring threshold; bandit on/off]

## 1. Business process and decision

ParcelPilot is a decision-support tool for parcel-related customer service in e-commerce. A support employee enters six anonymous structured attributes (issue type, days late, previous contacts, item value, damage flag and refund request flag). The product recommends a handling route and drafts a reply using a fictional policy knowledge base. It does not retrieve real orders, send messages, grant refunds or make financial decisions. Staff retain responsibility for approving or correcting the response.

The manual baseline is a support employee who reads the same facts, consults the same policy, determines the handling route and writes a reply. This is different from the rules-only routing baseline in section 4, which compares only the routing component. The product should reduce handling effort without increasing inappropriate customer promises or missed escalations.

**Proposed success conditions for team approval:** mandatory review cases must never be treated as routine on a newly authored independent policy-boundary test; the assisted workflow must not reduce independently rated reply quality compared with manual work; staff review and approval remain compulsory; elapsed handling time must improve without excluding API waits or correction time; monitoring must detect deliberate shifts while avoiding frequent false alerts. Numerical pilot targets, acceptable escalation capacity and the cost of errors should be agreed by the team before using the system. The current evidence does not establish these conditions on live customer traffic.

### Value scenario (illustrative, not measured)

Assume 300 supported cases per day, 20 workdays per month, EUR 18/hour, 4 minutes for manual or escalated handling, and 0.5 minutes for checking a routine draft. At 6,000 requests per month, the manual scenario is 400 hours or EUR 7,200. With the candidate hybrid's retrospective review share (13/39), the assisted time scenario is 166.7 hours or EUR 3,000, plus about EUR 2.14 estimated API cost using the v2 live mean. The resulting potential difference is approximately EUR 4,198/month before integration, monitoring, maintenance and error costs. These are assumptions, not an observed saving, and the evaluation sample intentionally overrepresents difficult cases. Actual staffing capacity must be calculated from observed workload and review frequency.

**Baseline timing:** [Insert real paired timing results from `eval/audit/timing_paired.csv` and independently assessed final-reply quality if collected. If not collected, state explicitly that baseline time and quality remain unmeasured; do not report the scenario as observed savings.]

## 2. Architecture and data flow

```
Anonymous structured case -> strict schema validation
  -> Component A: tabular logistic regression (risk score + route)
  -> Component B: Gemini agent (route + facts -> lookup_policy tool -> draft)
  -> human decision / approval -> request log + feedback -> monitoring
```

The trained logistic model is implemented in NumPy using gradient descent with regularization. It consumes scaled numeric values and one-hot encoded issue types. The model is fitted at runtime from 2,400 generated examples with rule-derived labels and 4% random label noise (unless an independent `data/train.csv` is provided; none was present in the inspected snapshot). It does not estimate a calibrated probability of customer harm. The evaluation cases were authored by the team, but their expected routes reflect the same business rules; this limits the extent to which results demonstrate generalization.

The Gemini component receives the tabular classification and case facts, calls `lookup_policy` and uses its result to generate a customer-facing draft. The tool is restricted to a small in-repository dictionary; it cannot transact or contact customers. Missing keys and API errors trigger prominently labeled local fallback replies and staff review. Unsupported inputs are rejected before the agent is called. The deployed architecture remains two connected AI components; a candidate hybrid guard would retain both while enforcing mandatory policy constraints.

**Reuse from assignments 1–3:** [Name the actual reused code and its author, or explicitly state none was reused.]

## 3. Evaluation design

The team recorded 46 cases: 24 normal, 8 hard, 7 explicitly designated review, and 7 unsupported. Across kinds, 27 are expected routine, 12 expected review, and 7 out of scope. The 36 reference and 16 shifted cases were derived from the team's normal-case scenarios; no exact normal case input strings overlap the reference, but this is not an independent population. The v1 and v2 live runs are preserved, with separate human labels. The v3 branch is separate until its author completes and the team approves it.

We evaluate routing against expected labels, drafting against human judgments, the judge against human labels, and combined success only when both the route and draft are correct (or an unsupported input is correctly refused). Automated checks are distinct from human quality. Case-level results must be tied to the exact prompt/routing configuration and never moved between versions.

## 4. Evaluation results — v2 (merged baseline)

Source: `eval/runs/v2/{cases.csv,results.csv,human_labels.csv,summary.json}`. The offline audit in `eval/submission_audit.py` reproduces derived metrics without additional API calls.

| Metric | v2 result | Interpretation |
|---|---:|---|
| Classification accuracy | 41/46 (89.13%) | Includes schema rejections |
| Macro F1 | 0.8914 | All three classes |
| Review precision / recall / F1 | 88.89% / 66.67% / 0.7619 | Four of 12 expected reviews missed |
| Difficult-case accuracy | 3/8 (37.5%) | Boundary cases expose weaknesses |
| Unsupported rejection | 7/7 | Schema guard, not ML achievement |
| Live Gemini replies | 39/39 supported cases | Recorded v2 run |
| Human-approved live replies | 24/39 (61.54%) | 15 failures |
| Automated combined checks | 41/46 (89.13%) | Not human quality |
| Human-confirmed combined success | 28/46 (60.87%) | 21 correctly routed + approved drafts, 7 correct refusals |
| LLM judge agreement | 28/39 (71.79%) | 10/15 human FAILs incorrectly approved |
| Judge FAIL recall | 5/15 (33.33%) | Inadequate as sole quality measure |
| Existing automatic quality flags | 0/15 human failures flagged | From saved v2 component outputs; not a claim about v3 |
| Mean input / output tokens, live | 726.31 / 71.13 | Per supported live reply, including tool calls |
| Mean estimated API cost, live | EUR 0.00035614 | Excludes judge |
| Mean estimated API cost, all cases | EUR 0.00030195 | Includes 7 zero-token refusals |
| Total estimated cost (39 live) | EUR 0.0138896 | Excludes judge |
| Judge estimated cost | EUR 0.0070787 | Separate evaluation expense |
| Median / p95 / max live seconds | 1.373 / 27.559 / 67.284 | Tail latency matters; median over all 46 is 1.33 s |
| Review share, supported | 9/39 (23.08%) | 16/46 includes 7 refusals; different denominators |

The Wilson 95% interval for 24/39 human passes is approximately 45.9–75.1%; it is a descriptive uncertainty illustration only, not a population confidence claim for this curated sample. Token costs are estimates from stored runs, not invoices. The inspected v2 implementation defaults for `gemini-3.5-flash-lite` are USD 0.30/million input and USD 2.50/million output tokens with an illustrative USD-to-EUR multiplier 0.90; stored v2 costs are consistent with these rates. Confirm actual run settings and dated billing assumptions before submission.

### Prompt iteration

The contribution log reports v1 human quality 6/33 (18.2%), v2 24/39 (61.5%). v1 had 33/39 supported live replies; v2 had 39/39. The denominators differ because of provider errors. In v2, all seven designated review cases failed human draft assessment. A proposed v3 changes the review prompt, removes internal escalation reasons from the customer-facing model input, and adds customer next-step guidance. At the inspected PR #6 snapshot, 22/39 live v3 replies had been labeled: 19 PASS and 3 FAIL, including 7/7 designated review cases passing. On the same 22 IDs, v2 passed 11 and v3 passed 19. The v3 judge agreed on only 11/22 and approved all three human failures. These figures are partial and must be updated after the author completes the PR; do not present them as merged performance or a complete comparison.

### Routing alternatives (retrospective, no new Gemini calls)

The business policy embedded in the training generator states: missing parcel, at least eight days late, at least three prior contacts, item value EUR 220+, or both damage and refund. The current model enforces only missing parcel as a mandatory rule. We compare inherited schema rejection + existing route, explicit rule-only routing, and the hybrid (existing route OR mandatory rule). All are evaluated on the same 46 development cases; rules use the already-known test policy and therefore the comparison cannot establish external generalization.

| Routing alternative | Correct | Macro F1 | Missed review | Unnecessary review | Supported reviews |
|---|---:|---:|---:|---:|---:|
| Current ML + missing-parcel guard | 41/46 | .891 | 4 | 1 | 9/39 |
| Candidate hybrid | 45/46 | .980 | 0 | 1 | 13/39 |
| Rules only | 46/46 | 1.000 | 0 | 0 | 12/39 |

The four missed reviews are h02 (high-value refund), h03 (damage plus refund), h05 (EUR 225), h07 (eight-day delay). h08 is unnecessarily escalated. The hybrid fixes the four missed reviews while preserving h08's escalation. With illustrative loss weights of 10 for a missed review and 1 for an unnecessary review, the error costs are 41, 1, and 0 units respectively. A score threshold of 0.15 (retaining forced missing-parcel escalation) also recalls all 12 review cases but sends seven routine cases to review, versus one under the hybrid. This demonstrates that simply lowering the threshold can impose additional staff workload.

Rules alone beat ML on this rule-aligned development set. The incremental value of ML has not been demonstrated; independent, realistic cases with ambiguous risks and independent human routing are necessary to test whether the model adds value. A hybrid can preserve the assignment's two-component architecture while ensuring mandatory rules cannot be missed. `routing_guard.py` is a candidate implementation, **not enabled merely by adding the file**. If the team enables it after coordinating PR #6, perform a new live end-to-end run and obtain new human labels. Do not copy previous human grades onto new drafts. If it is not enabled, report only the current system as deployed.

## 5. Monitoring and operational reliability

The app records anonymous request ID and time, aggregate fields, model scores, both outputs, model/prompt versions, latency, token costs, route and user feedback. Local logs use JSONL; Render is configured for PostgreSQL so records survive restarts (actual deployment and persistence must be verified). The structured schema rejects free text, and the model reply sanitizer removes common contact-detail patterns; this reduces risk but is not a complete guarantee against PII generated by a model. Only fictional examples are permitted.

Quality plots track review share, negative ratings among rated requests, and mean classifier confidence. The latter is not calibrated confidence in correctness. Drift uses population stability index (PSI), with five reference bins, a minimum 20 requests and a 100-request rolling window. The existing threshold is `max(0.25, 2 × (bins − 1) × (1/n_ref + 1/n_current))`. Other alerts use >75% review share or >40% negative ratings (at least ten ratings). These are provisional operational rules. The optional operational metrics upgrade (`ops_health.py`, enabled by `tools/enable_ops_metrics.py`) distinguishes live replies from provider fallback, local demonstration and schema rejections, adds correctly denominated fallback and warning rates over time, feedback coverage and p95 latency. **Confirm whether this upgrade is integrated and verified in the final app.** It does not change alert thresholds; warning rate is a proxy, not verified quality.

**Fixed drift demo:** offline reproduction using the inspected source and existing fixtures gave no alert on all 24 normal cases and alerts on 16 shifted cases; days late PSI 2.617, previous contacts 11.618, issue code .747, review probability 7.061, confidence 7.446 (threshold .722 for that 16-case comparison). The live dashboard's 20-request minimum means the 16-case direct comparison is not by itself a live alert demonstration.

**Stress test:** `eval/drift_study.py` generates 200 windows for each size (20, 50, 100) and shifted fraction (0%, 25%, 50%, 75%, 100%), seed 20261130. The current threshold fired on 44.5%, 35.5%, 42.5% of normal-only resamples, respectively, and 86%, 93%, 100% of windows with 25% shift. Every window with 50% or more shifted cases alerted. On 100-request windows, increasing the noise multiple from 2 to 3 or 4 reduced normal-only alerts to 11% or 2%, while 25%-shift detection fell to 98% or 81.5%; all 50%-shift windows still alerted. At 20 requests, even more conservative thresholds remained noisy. These results came from a locally reconstructed inspected classifier/monitor implementation checked against all 75 saved supported/reference scores; rerun the supplied script in the actual repo to verify them. The 24 and 16 base inputs are small, correlated scenario pools; resamples are not independent production observations. No threshold was silently changed.

**Team decision required:** [Select the current or a new candidate threshold and minimum sample size; justify the acceptable trade-off, re-run the instructor's fixed drift demo, and state what a human operator does when an alert fires. If retained, acknowledge false alarms and use manual investigation instead of automatic action.] For a future pilot, acquire more representative reference and independent normal/shifted windows, isolate API failure signals, inspect feature-level alerts, and recalibrate before relying on alerts.

## 6. Failure analysis and mitigations

| Failure | Evidence | Candidate mitigation |
|---|---|---|
| Mandatory escalation missed | h02/h03/h05/h07, v2 | Policy guard + separate independent validation |
| Excess review | h08 | Evaluate incremental ML value and cost of human escalation |
| Internal routing reasons and missing next steps | all 7 designated review v2 drafts | v3 prompt, human review of exact generated drafts |
| Refund promise | n06 v2; n22/n23 v3 partial | Prohibit guaranteed outcomes; audit against human labels |
| Incorrect case facts | n09, n21 v2 | Explicit negative facts and human verification |
| Late parcel told to initiate return | n07 v2 | Clarify workflow/policy for undelivered item |
| Provider instability | v1 failures, v2 retry tail to 67 s | Retries/fallback; monitor tail latency, availability and cost |
| Judge overapproval | 10 of 15 v2 human failures approved | Do not use judge to replace human approval |
| Drift alerts on normal-only resamples | 35.5–44.5% with existing policy | Threshold study, more representative reference data |

## 7. Go/no-go and expected review workload

**Proposed conclusion for team approval:** no-go for unsupervised or real customer-facing autonomous operation. Conditional go only for a small supervised internal prototype/pilot using fictional or otherwise approved non-identifying data; staff must verify route and response and actual business policies must be confirmed. The current 61.5% human draft pass and 66.7% review recall do not support autonomy. The candidate guard improves retrospective routing but does not prove complete pipeline performance; the LLM must be re-evaluated in any changed configuration. At 300 supported cases/day, the observed v2 review share would extrapolate to about 69 escalations/day, versus 100 under the hybrid retrospective routes. These are scenario estimates, not measured production demand. All cases still receive a human approval/check; an escalation entails additional attention. Require independent human judgments on new cases, an acceptable quality/time trade-off and a rollback procedure before broader use.

## 8. Reinforcement learning (optional bonus)

The optional noncontextual epsilon-greedy bandit selects concise, empathetic or steps-oriented prompt styles. Its reward is genuine positive or negative user feedback; latest feedback per live request wins. The exploitation score is `(positive votes + 1)/(rated votes + 2)`. Exploration probability is 0.10; this avoids committing immediately to the apparent best style, but can expose users to worse styles. Votes may favor politeness rather than correctness and are subject to selection bias; missing ratings provide no reward. Feedback from earlier prompt versions can influence current preference under the existing implementation.

`eval/bandit_trace.py` reconstructs before/after scores and subsequent observed style choices from actual logged events. It does not synthesize votes and cannot establish causal attribution of a random exploratory or concurrent request. **[If claiming bonus: insert genuine log trace, explain reward change and observed subsequent request, clearly separate any simulation from real logs. Otherwise state that bonus learning was not demonstrated.]** Keep bandit off for the final comparative evaluation unless specifically testing it, to avoid confounding prompt comparisons.

## 9. Reproducibility and presentation

Run `uv sync --frozen`, configure `.env` privately with the approved Gemini key, and start `uv run python app.py`. Run `uv run python -m unittest discover -s tests -v`, `DEMO_MODE=1 uv run python main.py drift-demo`, `uv run python eval/submission_audit.py --run v2` and `uv run python eval/drift_study.py`. For the final live config, run a separate `uv run python evaluate.py --run <unique-name>`, label its exact `blind_review.csv`, then run `uv run python evaluate.py --judge-only --run <unique-name>`; update the report from that run. Use the professor's `uv run python check.py` with actual keys and `--url <actual URL>` for the hosted endpoint. Deployment must use Render's configured free service and database. Verify the app works from a fresh clone and logs feedback on the actual hosted app. Include the real URL, final tag and PR in the submission.

## 10. AI use and contributions

AI assistance was used to generate/debug portions of the original implementation, prompts and UI (as recorded in `CONTRIBUTIONS.md`), and to implement the additional candidate routing guard, offline evaluation/monitoring studies, timing and bandit audit tooling, operational metrics, and consolidate saved results in this draft. No human labels, timing observations, genuine user votes, deployment status or contribution authorship were fabricated. Team members must confirm decisions, interpretation, tests and actual work, and disclose the instructor's clarification accurately if relevant. [Confirm precise AI use and any reused assignment code; update `CONTRIBUTIONS.md` with actual names/usernames and contributions, not guesses.]
