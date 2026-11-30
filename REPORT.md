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
