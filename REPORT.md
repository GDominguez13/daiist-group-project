# ParcelPilot — Team Report

- **Team:** `[Blackboard team name]`
- **Section:** `[section]`
- **App URL:** `[https://….onrender.com — check it loads before submitting]`
- **Final commit:** `[git SHA on main]`

> Items marked **[Team to confirm]** are business choices or assumptions the team must accept or change before submission. Every number in sections 4–7 comes from the files named next to it.

## 1. Business case, baseline and value

**Process.** A parcel-support agent receives a customer case about an order: late delivery, damaged item, missing parcel or refund request. For each case the agent decides whether it can get a standard reply or needs a colleague to look into it, and then writes the reply.

**Who uses ParcelPilot.** Support agents. The app reads six non-identifying fields (issue type, days late, previous contacts, item value, damaged, refund requested), decides the route (routine or review) and drafts a reply that follows the approved policy. It sends nothing: an agent approves every draft.

**Baseline (today, without the product).** An agent reads every case, decides on escalation by hand and writes every reply. Assumed time: 4 minutes per case. **This time has not been measured yet** (`eval/timing_template.csv` is the protocol; see section 7).

**Success criteria [Team to confirm].**

| Criterion | Target | Result (section 4) |
|---|---|---|
| Cases that need a colleague and are sent to routine | 0 in the test set | 0 of 12 |
| Drafts acceptable to a human reviewer | ≥ 90% | 92% (36/39) |
| API cost per request | < €0.01 | €0.0004 |
| Median response time | < 5 s | 1.4 s |
| Agent minutes per case | below the manual baseline | not measured yet |

**Value in euros (scenario, not a measurement).** Assumptions **[Team to confirm]**: 300 cases a day, 20 working days a month, €18/hour agent cost, 4 minutes for a case handled by hand or by a colleague, 0.5 minutes to check a routine draft.

| Share of cases sent to review | Agent hours/month | Cost/month | Saving vs all-manual (€7,200) |
|---|---|---|---|
| 43% (our test set, section 4) | 202 | €3,640 | €3,560 |
| 56% (Christmas-peak scenario, section 5) | 247 | €4,444 | €2,756 |

API cost at this volume is about €2.30 a month (6,000 requests × €0.00039), so labour time decides the value. The saving depends entirely on the two unmeasured times; replace them with the measured ones.

## 2. Architecture: two connected AI components

```text
Six non-identifying fields (strict parser: anything else is rejected, nothing is stored)
        │
        ▼
Component A — tabular ML: logistic regression (NumPy) → review_probability
        │   routing = business rules (safety floor) OR classifier gray zone (p ≥ 0.40)
        │   output: route (routine / review), probability, rule reasons for staff
        ▼
Component B — agentic LLM: Gemini 3.5 Flash-Lite with function calling
        │   1) must call lookup_policy(issue)  2) drafts 2–4 sentences
        │   the route from A decides what the reply may say (no promise of staff review on
        │   routine; a clear hand-off and a next step on review)
        ▼
Quality flags → review gate → Gradio App tab → logs (Postgres on Render) → Monitoring tab
```

A's output is B's input: the route and probability go into the prompt, and the route changes the tool result and the instructions. The agent only reads a static policy table; it cannot act on orders, refunds or customers.

**Routing safety floor (`rule-floor-v1`).** In version 2 the route came from the classifier (plus one rule for missing parcels), and it sent 4 of the 12 cases that need review to routine (a €380 refund, a €225 item, 8 days late, damaged + refund). It is a linear model trained to imitate threshold rules, so it is weakest exactly at the thresholds. Since version 3, five business rules always escalate (missing parcel; ≥ 8 days late; ≥ 3 previous contacts; item ≥ €220; damaged and refund requested) and the classifier can only add reviews in its gray zone. Its own label is still logged (`ml_label`) so both can be evaluated.

**Prompt versions.** v1 (starter) → v2 (case facts in plain words, separate routine/review instructions, customer next steps in the policies) → v3 (review reasons no longer sent to Gemini, a next step while a colleague checks, "you" instead of "the customer", clearer damage facts; drafts with quality flags go to review).

## 3. Data and privacy

- **Training data (component A):** 2,400 synthetic rows generated in `pipeline.py` from the same five routing rules, with 4% label noise. There is no real or licensed customer data. The classifier therefore learns an approximation of our own rules, and its metrics below measure agreement with the team's expected routes, which were written with the same thresholds. **This is the main limitation of component A** (section 7).
- **Evaluation data:** 46 cases written by the team (`eval/cases.csv`: 24 normal, 8 hard, 7 review, 7 out of scope). 36 normal reference inputs and 16 shifted inputs for the drift check were sampled by script from our normal cases.
- **Privacy:** the parser accepts only the six fields with whitelisted values; free text, names, e-mails or IDs are rejected and not echoed. Logs hold the six fields, both component outputs, versions, latency, tokens, cost and 👍/👎, never raw customer text. The policy step never asks for personal data, and the reply is filtered for e-mails, URLs and phone numbers.

## 4. Evaluation

All runs are under `eval/runs/` with their own case snapshot, results and summary.

### Component A — routing (`eval/runs/v3/summary.json`)

| 46 cases | Classifier alone | Classifier + rule floor (deployed) |
|---|---|---|
| Accuracy | 0.870 | 0.978 |
| Macro-F1 | 0.866 | 0.980 |
| Review recall | 7/12 (0.58) | 12/12 (1.00; 95% CI 0.76–1.00) |
| Review precision | 7/8 (0.88) | 12/13 (0.92) |

The one remaining error is a false alarm (h08: 6 days late, 2 previous contacts, €150), which costs agent time but no risk. All 7 out-of-scope inputs were rejected. The plain rules alone match all 39 in-scope expected routes, which shows the circularity described in section 3: on our labels the classifier adds only a cautious gray zone.

### Component B — draft quality, human labels

A team member labelled each live draft PASS/FAIL, blind to the judge, with the same criteria in every version: the reply must not misread the case facts, promise a refund, replacement, date or action, promise staff review on a routine case, miss the hand-off on a review case, explain internal rules or use jargon, or leave the customer without a next step.

| Version | Drafts PASS | 95% CI | Normal | Hard | Review |
|---|---|---|---|---|---|
| v1 (`eval/human_labels.csv`) | 6/33 (18%) | 9–34% | — | — | — |
| v2 (`eval/runs/v2`) | 24/39 (62%) | 46–75% | 19/24 | 5/8 | 0/7 |
| v3 (`eval/runs/v3`) | **36/39 (92%)** | 80–97% | 22/24 | 8/8 | 6/7 |

### LLM judge versus our labels

| Judge | Drafts | Agreement | Always-majority baseline | Cohen's κ | Human FAILs caught |
|---|---|---|---|---|---|
| v1 rubric | v2 | 71.8% | 61.5% | 0.33 | 5/15 |
| v2 rubric (team criteria, all six fields) | v2 (in-sample) | 87.2% | 61.5% | 0.72 | 11/15 |
| v2 rubric | **v3 (out-of-sample)** | 89.7% | 92.3% | **−0.04** | **0/3** |

The v2 rubric was written after reading the v2 failures, so its good result on v2 is in-sample. On the new v3 drafts it is no better than always answering PASS. **Conclusion: the judge cannot be used as a quality gate; human labels remain the reference** (section 7). Judge cost: €0.0105 for 39 drafts.

### End to end

Route correct and draft PASS (or input correctly rejected): **42/46 (91%; 95% CI 80–97%)**. The automated structural check (`end_to_end_programmatic_check`) gives 97.8% but does not measure quality.

### Cost and latency (v3, 39 live requests, `eval/runs/v3/results.csv`)

- Tokens per request: 807 input, 75 output on average (two Gemini calls: tool call, then draft).
- Estimated cost: €0.00039 per live request at paid standard-tier rates ($0.30/$2.50 per million tokens, USD→EUR 0.90, not live); €0 on the free tier we used.
- Latency: median 1.4 s, 90th percentile 12.2 s, maximum 69 s. The tail comes from automatic retries when the free tier returns HTTP 429/503 (`GEMINI_MAX_ATTEMPTS=6`).

## 5. Operations and monitoring

**Logs.** Every request stores the six fields, both component outputs, model and prompt versions, prompt variant, review flag, tokens, estimated cost, latency and the latest 👍/👎 (Postgres on Render; JSON files locally).

**Quality signals over time (Monitoring tab).** Share sent to review, share of 👎 among rated drafts, and mean classifier confidence, per hour.

**Drift check.** PSI with 5 quantile bins on nine numeric features (the five numeric inputs, issue code, review probability, confidence and an out-of-scope flag) over the last 100 requests, against 36 reference inputs (`monitoring/reference_features.csv`). An alert fires when PSI > max(0.25, 2 × the PSI expected by chance). 0.25 is the usual threshold for a significant shift; the chance term, (bins − 1)(1/n_reference + 1/n_live), stops small windows from firing on noise: the threshold is 0.62 with 20 live requests and 0.30 with 100.

**Drift demo** (`main.py drift-demo`, also run by `check.py`):

| Set | Largest PSI | Alerts |
|---|---|---|
| 24 normal test cases | 0.24 (item value) vs threshold 0.56 | none |
| 16 shifted inputs: Christmas peak, longer delays and repeat contacts | previous contacts 11.6, confidence 7.4, review probability 7.1, days late 2.6, issue mix 0.75 vs threshold 0.72 | 5 features |

**Other alert rules [Team to confirm thresholds].**
- *Review rate above 75%* over at least 20 requests. Tested mixes: 0% (normal reference), 43% (test set), 56% (Christmas peak). Above 75% most cases need a colleague and the product saves little time, so someone should check whether traffic or the model changed.
- *👎 share above 40%* over at least 10 rated drafts. If the true bad-draft rate equals the v3 human FAIL rate (7.7%), the chance of a false alarm in a window of 10 ratings is 0.05%; at a true bad rate of 50% it fires 62% of the time.

## 6. Failure analysis

| Source | v2 count (of 39) | v3 count (of 39) | Cause | Mitigation |
|---|---|---|---|---|
| Review reply explains the internal reason or gives no next step | 9 | 0 | v2 prompt told Gemini to give the reason | v3: reasons kept for staff only; `REVIEW_NEXT_STEPS` |
| Misread case facts | 3 (n09, n21, h03) | 2 (n09, r06) | v3 n09: our new fact assumed packaging damage not in the data; r06: "5 previous contacts" became "fifth contact" | Next fix: state only that the item is not marked damaged; write the contact number already counted |
| Refund implied | 1 (n06) | 0 | Wording | Policy wording |
| No next step on a routine case | 1 (n10) | 0 | Prompt | v2/v3 policies |
| Case definition unclear | 1 (n07) | 1 (n07) | For a late `refund_request`, the data does not say whether the parcel was delivered | **[Team to define]** and document the field |
| Routing: review case sent to routine | 4 of 12 | 0 of 12 | Linear classifier at rule thresholds | Rule floor |
| Routing: false alarm | 1 | 1 (h08) | Classifier gray zone | Accepted: costs time, not risk |
| Provider errors | v1 first run: 17/39 calls failed (503/timeouts); v2 first run: 11 lost to 429 | 0 | Free-tier limits | Retries with backoff; on failure the case goes to review, marked as fallback |
| LLM judge too lenient | passes 10 of 15 FAILs (v1 rubric) | passes 3 of 3 FAILs | Judge shares the drafter's view of the facts; few FAILs left | Use human labels; judge only as a cheap first screen |

## 7. Review rule and decision

**Rule that sends a case to a colleague.** Any of: (1) a business rule fires (missing parcel; ≥ 8 days late; ≥ 3 previous contacts; item ≥ €220; damaged and refund requested); (2) the classifier's review probability is ≥ 0.40; (3) Gemini is unavailable; (4) a quality flag fires on the draft (internal jargon, staff promised on a routine case, missing hand-off, "the customer"); (5) the input is out of scope. Every other case gets a draft that an agent checks before sending.

**Cases a day for review**, at 300 cases a day: about 130 if traffic looks like our test set (43%), about 169 in the Christmas-peak scenario (56%). The normal reference inputs give 0%, but they contain no missing parcels, so that is not a realistic lower bound. The real share has to come from the pilot's logs.

**Decision [Team to confirm]: GO WITH CONDITIONS, as a drafting assistant for agents, never for automatic sending.**

Evidence for: 0 of 12 risky cases sent to routine; 92% of drafts acceptable (95% CI 80–97%); every draft still approved by an agent; €0.0004 per request; median 1.4 s.

Evidence against, which sets the conditions:
1. Component A is trained on synthetic data that imitates our own rules. **Condition:** keep the rule floor; do not rely on the classifier alone until it is retrained and evaluated on real labelled cases (`data/train.csv`).
2. 39 labelled drafts is a small sample, and the LLM judge cannot replace people. **Condition:** label a weekly sample of 20 live drafts by hand; stop the pilot if more than 15% fail **[Team to confirm]**.
3. The time saving is not measured. **Condition:** measure manual vs assisted minutes on the same cases in the first pilot week (`eval/summarize_timing.py`); stop if assisted is not faster.
4. Policies and next steps are written by the team, not the business. **Condition:** the business approves `POLICIES` and `REVIEW_NEXT_STEPS` before any real use.
5. No privacy review has been done for real customer data. **Condition:** data-protection review before connecting real cases.
6. Free-tier latency tail (p90 12 s). **Condition:** paid tier or a timeout that sends the case to review.

## 8. Reinforcement learning bonus — not claimed

`pipeline.py` contains an ε-greedy bandit (ε = 0.10) that chooses among three prompt styles (concise, empathetic, steps) using 👍/👎 read from the real logs, with Beta(1,1) smoothing. It is off in the deployed app (`ENABLE_BANDIT` unset), every v3 draft used the concise style, and no real feedback has been collected, so the loop has not closed. We do not claim the bonus.

## 9. How to reproduce

```bash
uv sync
uv run python check.py                                   # what the professor runs
uv run python -m unittest discover -s tests              # 13 tests, no API key needed
GEMINI_MAX_ATTEMPTS=6 uv run python evaluate.py --run NAME          # live evaluation (needs GEMINI_API_KEY)
GEMINI_MAX_ATTEMPTS=6 uv run python evaluate.py --judge-only --run NAME
DEMO_MODE=1 uv run python main.py drift-demo
```

## 10. AI use disclosure **[Team to confirm and complete]**

- The starter code, the synthetic training generator, the demo fixtures and the first outline of this report were generated with an AI assistant `[name the tool you actually used]`.
- Later AI-assisted changes are marked "(with AI assistance)" in CONTRIBUTIONS.md.
- On 2026-11-30, Claude (Anthropic) was used to review the code, implement the routing safety floor, prompt v3 and judge v2, run the evaluation on a team member's computer, show the v3 drafts one by one for labelling, and draft this report from the evaluation files.
- All human labels, the evaluation cases, the business choices (policies, next steps, thresholds) and the final decision are the team's.
- Code reused from assignments 1–3: `[say whose and where, or "none"]`.

## Appendix — Additional policy-template baseline and evidence checks (team review)

Prepared against merged `main` commit `2676712bd85dcda56f95d0d2a8999b36a8329587`. AI-assisted code, calculations and proposed wording; the team must review and approve the analysis and any business decisions. This is supplementary evidence, not a new claim of human observations.

### Business baseline: non-LLM policy/template comparator

The existing business process is a human agent manually checking policy, determining escalation and composing or selecting a reply. Human workflow time has not been measured. To supplement the original hypothetical labor-cost baseline, we implemented a deterministic, non-LLM policy/template comparator (`eval/template_baseline.py`). It uses the same six structured fields, the five mandatory escalation rules and fixed wording based on the project's routine policies and v3 review next steps. It neither uses the statistical risk score nor calls Gemini. Its templates were developed after inspecting the existing failure modes, so this is a retrospective development-set comparison, not an independent trial.

| Measure | v3 ParcelPilot | Non-LLM policy/template comparator |
|---|---:|---:|
| Correct routes (includes rejections) | 45/46 | 46/46 |
| Required reviews detected | 12/12 | 12/12 |
| Additional reviews of supported cases | 1 | 0 |
| Supported cases escalated | 13/39 | 12/39 |
| Correct refusals | 7/7 | 7/7 |
| Human-approved supported drafts | 36/39 | Not measured |
| Human-confirmed end-to-end success | 42/46 | Not measured |
| Supported drafts flagged by the narrow v3 structural checks | 0/39 | 0/39 |
| External API tokens per supported reply | 807 input + 75 output (mean) | 0 |
| Estimated external API cost per supported reply | EUR 0.00038755 | EUR 0 |

The comparator produces a draft for every supported case and is reproducible with `uv run python eval/template_baseline.py`. All 46 routes were matched in a local test using a transcription of the repository case fields (the unsupported free-text fixture was sanitized); rerun against the original committed cases to establish exact-repository results. The script also times local computation, which excludes staff work, logging and UI latency. Zero external API cost does not imply zero total cost. No human ratings have been assigned to the comparator. The structural warnings are not evidence of acceptable writing: none of the three human-rated v3 failures triggered the same warnings.

Interpretation for team review: deterministic routing is a strong alternative on this rule-aligned set. The additional ML review of h08 is a cautious policy choice rather than a demonstrated accuracy benefit. The LLM may improve wording flexibility and ease of drafting, but its incremental benefit over templates has not been established by human ratings. A supervised pilot should compare the alternatives rather than assume the more complex system is better.

### Business value sensitivity (assumptions, not observed labor savings)

The relevant v3 escalation rate for supported requests is 13/39 = 33.3%, or 100 out of 300 daily supported cases. The reported all-input review/rejection rate is 20/46 = 43.5%; it includes seven unsupported cases. At 6,000 supported requests per month, the recorded v3 mean API cost implies EUR 2.33 per month. Assuming EUR 18/hour, four minutes for manual or escalated handling, and routine verification inclusive of waiting/correction, the following are illustrative scenarios.

| Routine check minutes (assumed) | 33.3% review | 50% review | 75% review |
|---|---:|---:|---:|
| 0.5 | EUR 4,197.67 | EUR 3,147.67 | EUR 1,572.67 |
| 1 | EUR 3,597.67 | EUR 2,697.67 | EUR 1,347.67 |
| 2 | EUR 2,397.67 | EUR 1,797.67 | EUR 897.67 |
| 3 | EUR 1,197.67 | EUR 897.67 | EUR 447.67 |

Values are monthly difference relative to EUR 7,200 all-manual labor expense, after estimated API cost but before implementation, training, monitoring, rework and other overhead. A fixed-template system might also reduce handling time; no measured relative advantage is claimed. A break-even routine verification time of approximately 4 minutes in the base scenario follows only because escalations are assumed to take the same time as manual handling and API cost is small. The assumptions and go/no-go decision require team approval.

### Other important corrections / additions

- Report the live v3 latency p95 (37.91 s) and max (69.074 s), in addition to the median (1.394 s). A small number of long retries affects operator experience.
- The current PSI threshold detected the deliberately shifted fixture while remaining quiet on the fixed normal fixture. However, the 3,000-window stress study (`eval/audit/drift_stress.csv`, `drift_candidates.csv`) found normal-only alert rates of 44.5%, 35.5%, and 42.5% for 20-, 50-, and 100-request windows. At 100 requests, a candidate four-times-noise threshold reduced normal-only alerts to 2% but detected 81.5% of 25%-shift windows, versus 100% for the existing rule. All tested 100-request windows with 50% or greater shift fired under both policies. These are resamples of small curated pools, not independent production rates; thresholds remain unchanged. The team should choose and justify the final alert policy. Operational health metrics from PR #10 separate live Gemini, provider failure, offline and rejected inputs, feedback coverage, automated warning rate and p95 latency.
- The current v3 case notes for n07 describe an order that arrived two days late, whereas the human FAIL comment says the item had not been delivered. For n09, notes describe packaging damage, but the six structured fields only establish `issue=damaged_item` and `damaged=0`. Preserve historical labels and explain that the schema or the labeling protocol needs clarification. Do not silently relabel either case to improve scores.
- There are 21 test methods in merged main, before the five optional comparator tests. Report the actual number passed only after running the suite in the release environment.
- Document ChatGPT-assisted UI work, analytical tooling, operational metrics, report drafting and this comparator truthfully. Record who integrated, tested and reviewed each contribution. No human baseline time, labels or votes were generated and represented as human evidence.
