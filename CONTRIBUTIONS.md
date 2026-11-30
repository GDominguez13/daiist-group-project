# Contributions

*Fill this in as you go, not on the last day. It is checked against the commits and against the peer assessment. A first name and a GitHub username are enough: this repo is public.*

## Members

| First name | GitHub username | Main areas |
|---|---|---|
| Alejandra | alegova210 | Evaluation cases, human labels, drift reference/shifted data, Gemini retries, LLM-judge analysis |
| Emilia | emiliagranjam | Failure analysis of the drafts, prompt v2 and v3, quality flags, routing safety floor, LLM judge v2, v3 evaluation and labels |
| | | |
| | | |
| | | |

## Log

*One line per piece of work: the date, who did it (more than one name is fine), and what. Code done in pair programming counts for both, even if only one of you committed it.*

| Date | Who | What |
|---|---|---|
| 2026-11-19 | Alejandra | Wrote 46 evaluation cases in eval/cases.csv (24 normal, 8 hard, 7 review, 7 out_of_scope) replacing the demo cases |
| 2026-11-19 | Alejandra | First live evaluation with Gemini; found 17/39 provider failures (HTTP 503 and timeouts) |
| 2026-11-19 | Alejandra | Added retries with backoff for transient Gemini errors in pipeline.py, plus 3 unit tests (with AI assistance) |
| 2026-11-21 | Alejandra | Second live evaluation: 33/39 live replies; classifier misses all value/delay/damage+refund boundaries in hard cases |
| 2026-11-21 | Alejandra | New eval/reference.csv (36 normal inputs) and eval/shifted.csv (Christmas-peak scenario), both sampled by script from our normal cases; drift demo quiet on normal, fires on shifted |
| 2026-11-21 | Alejandra | Labelled 33 live Gemini replies PASS/FAIL in eval/human_labels.csv (6 PASS, 27 FAIL) |
| 2026-11-21 | Alejandra | Added `evaluate.py --judge-only` to judge the already-labelled replies; judge agreement 50% (too lenient: passes 14 of 22 human FAILs) |
| 2026-11-23 | Emilia | Grouped the 27 FAIL human labels into 4 root causes: staff review promised in routine cases, no next step for the customer, internal jargon, misread facts (delay, previous contacts, wrong review reason) |
| 2026-11-23 | Emilia | Rewrote the drafting prompt (v2) in pipeline.py: plain-language case facts, review reasons that match the routing rule, separate instructions for routine vs review, customer next steps in the policies (with AI assistance) |
| 2026-11-23 | Emilia | Added `quality_flags` to component B (internal_jargon, staff_promise_in_routine, missing_handoff); on the old replies they catch 13 of 27 human FAILs with 0 false alarms |
| 2026-11-28 | Alejandra | Live evaluation of prompt v2 (eval/runs/v2): 39/39 live Gemini replies after raising GEMINI_MAX_ATTEMPTS to 6; the first attempt (eval/runs/v2-first) lost 11 replies to HTTP 429 rate limits |
| 2026-11-28 | Alejandra | Labelled all 39 v2 replies blind, with the same 4 root-cause criteria as v1: 24 PASS / 15 FAIL (v1: 6 PASS / 27 FAIL). Routine cases improve a lot; all 7 review cases FAIL (explain the internal reason, no next step for the customer). Cases were shown one by one by an AI assistant; every label was decided by Alejandra |
| 2026-11-28 | Alejandra | Ran the LLM judge on the v2 labels: agreement 71.8% (v1: 50%); still too lenient, passes 10 of 15 human FAILs |
| 2026-11-30 | Emilia | Code review with an AI assistant: on the 39 in-scope cases the classifier alone matched the expected route in 34, the plain routing rule in 39; the classifier sent 4 of the 12 review cases to routine (380 EUR refund, 225 EUR item, 8 days late, damaged + refund). The LLM judge only received the `issue` field |
| 2026-11-30 | Emilia | Routing safety floor (rule-floor-v1) in pipeline.py: the business rules always escalate and the classifier can only add reviews; the classifier's own label is still logged as `ml_label` (with AI assistance) |
| 2026-11-30 | Emilia | Prompt v3 in pipeline.py: review reasons are no longer sent to Gemini (staff only), a next step for the customer while a colleague checks (`REVIEW_NEXT_STEPS`), 'you' instead of 'the customer', clearer damage facts; drafts with quality flags now go to review; 3 new unit tests (with AI assistance) |
| 2026-11-30 | Emilia | LLM judge v2 in evaluate.py: receives the six case fields and the team's FAIL criteria, reports Cohen's kappa and the majority-label baseline (with AI assistance). On the v2 drafts (eval/runs/v2-judge2): agreement 87.2%, kappa 0.72 (judge v1: 71.8%, kappa 0.33). In-sample: the rubric was written after seeing the v2 failures |
| 2026-11-30 | Emilia | Live evaluation of prompt v3 (eval/runs/v3): 39/39 live Gemini replies; review cases routed to review 12/12 (classifier alone 7/12); review rate 43% (v2: 35%); median latency 1.34 s; estimated 0.015 EUR for 46 cases |
| 2026-11-30 | Emilia | Labelled all 39 v3 replies blind, with the same criteria as v2: 36 PASS / 3 FAIL (v2: 24 / 15); review cases 6/7 PASS (v2: 0/7). FAILs: n09 (a prompt v3 fact assumed packaging damage not in the data), r06 (5 previous contacts called the 'fifth' contact), n07 (unclear whether a late refund_request parcel was delivered: case definition to settle). Cases were shown one by one by an AI assistant; every label was decided by Emilia. Before labelling, the assistant had shown some v3 drafts with preliminary comments; the judge had already been run on v3, but its verdicts were not viewed until the labels were complete |
| 2026-11-30 | Emilia | Judge v2 against the v3 labels: agreement 89.7%, below the always-PASS baseline (92.3%), kappa -0.04, 0 of 3 human FAILs caught. The judge is not reliable as a quality gate; human labels remain the reference |
