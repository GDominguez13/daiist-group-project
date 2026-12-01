# Contributions

*Fill this in as you go, not on the last day. It is checked against the commits and against the peer assessment. A first name and a GitHub username are enough: this repo is public.*

## Members

| First name | GitHub username | Main areas |
|---|---|---|
| Alejandra | alegova210 | Evaluation cases, human labels, drift reference/shifted data, Gemini retries, LLM-judge analysis |
| Emilia | emiliagranjam (also egranjaieu2022) | Draft failure analysis, prompts v2 and v3, quality flags, routing safety floor, LLM judge v2, v3 and held-out evaluation, app decision explanations |
| Gonzalo | GDominguez13 | Application integration and UI, reproducibility, monitoring and release QA (AI-assisted development) |
| Alexia | alexiachm | Independent prompt v3 variant (PR #6), its live evaluation, 22 human labels and judge comparison, part of report |
| Adolfo | adolfogutierrezd | Took part in the team's decisions and discussions |
| Shamil | shamilmukh | Took part in the team's decisions and discussions |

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
| 2026-11-30 | Emilia | Routing safety floor: business rules always escalate, because the classifier alone sent 4 of 12 review cases to routine (with AI assistance) |
| 2026-11-30 | Emilia | Prompt v3: no internal reasons in the reply, a next step while a colleague checks; flagged drafts go to review (with AI assistance) |
| 2026-11-30 | Emilia | LLM judge v2: sees all case fields, uses the team's criteria, reports Cohen's kappa (with AI assistance) |
| 2026-11-30 | Emilia | Live evaluation v3: 39/39 live replies, labelled blind: 36 PASS / 3 FAIL (v2: 24/15). An AI assistant showed the cases; Emilia decided every label; judge verdicts hidden until done |
| 2026-11-30 | Emilia | Judge v2 vs the v3 labels: kappa -0.04, 0 of 3 FAILs caught, so human labels stay the reference |
| 2026-11-30 | Gonzalo | Integrated and published application and monitoring UI improvements (PRs #7 and #8, with AI assistance). |
| 2026-11-30 | Gonzalo | Integrated and ran the comparative v2/v3 audit, drift stress study and operational reliability improvements (PR #10); verified the official normal/shifted drift demo. |
| 2026-11-30 | Gonzalo | Integrated and ran the deterministic template comparator and financial sensitivity analysis (PR #11); preserved the historical v3 human labels. |
| 2026-12-01 | Gonzalo | Integrated bandit monitoring, a 240,000-decision simulation, synthetic routing invariants and automated verification (PR #12, with AI assistance); ran all 36 offline tests and release checks. |
| 2026-12-01 | Gonzalo | Integrated factual safeguards, provider failure accounting, joint drift calibration, anonymization and HTTP checks (PR #13, with AI assistance); verified all 59 tests and local HTTP logging. |
| 2026-12-01 | Gonzalo | Integrated and ran the four-arm controlled study (PR #14), 184 evaluations and 68 tests; reproduced the separate ChatGPT assessment and contingency replay without adding human labels. |
| 2026-12-01 | Gonzalo | Integrated release verification and immediate feedback updates (PR #15); ran all 76 tests and the local HTTP check, and collected ten genuine ratings across eleven live adaptive requests. |
| 2026-12-01 | Gonzalo | Verified the public Render endpoint, two live Gemini responses, one refusal and three matching PostgreSQL records, then reread the same records after a reported service restart (PR #16). |
| 2026-11-29 | Alexia | Wrote an independent prompt v3 in pipeline.py (PR #6): the model gets no internal review reason and a customer next step instead; reasons kept for staff. Added 3 quality flags and 2 unit tests (with AI assistance) |
| 2026-11-29 | Alexia | Live evaluation of that variant (39 live replies, €0.014, median 1.28 s) and labelled 22 replies PASS/FAIL: 19 PASS / 3 FAIL, all 7 review cases PASS. The first 7 were decided one by one while an AI assistant explained the criteria, then the other 15 were also decided with AI checking |
| 2026-11-29 | Alexia | Ran the original LLM judge on these labels: agreement 50% (11 of 22); it passes all 3 human FAILs and fails 8 human PASSes, which supports using human labels as the reference |
| 2026-12-01 | Gonzalo | Integrated the final interface and balanced adaptive pilot (PR #17), verified all 88 tests and completed the strict release rehearsal with AI assistance. |
| 2026-12-01 | Emilia | App tab shows why each case goes to a colleague; Monitoring counts the reasons (PR #19, with AI assistance) |
| 2026-12-01 | Emilia | Moved old report drafts to docs/archive/ and removed one-off patch scripts (with AI assistance) |
| 2026-12-01 | Emilia | Held-out test: reviewed 15 new AI-proposed cases and labelled all drafts blind, 13/15 PASS (with AI assistance) |
| 2026-12-01 | Alejandra | Manual baseline timing trial, participant A (`eval/timing_trial.py`): 10 fictional cases, 5 manual (with a shared reply-template sheet) and 5 assisted with the live app; 10/10 correct routes. Assisted case n21 (212.9 s) is inflated because questions about the procedure were asked while the timer ran. An AI assistant explained the procedure and wrote the template sheet; it did not choose routes or write any reply |
| 2026-12-01 | Emilia | Manual baseline timing trial, participant B: the same 10 cases with the workflows swapped (counterbalanced); 10/10 correct routes |
| 2026-12-01 | Alejandra, Emilia | Paired result on 10 cases (`eval/audit/timing_paired.csv`): mean 77.0 s manual vs 88.7 s assisted (median 63.0 vs 70.8 s); assisted was faster in 4 of 10 cases; without n21, 82.2 vs 74.9 s. No time saving is shown on this small sample. Gonzalo then rated the reply quality blind (`eval/audit/timing_blind_review.csv`) |
| 2026-12-01 | Alejandra | REPORT.md: replaced the four-minute assumption with the measured timing trial in §1 and the summary, and recomputed the §7 money scenario with the measured times (about €353/month more with the app on the mean, roughly zero saving overall) (with AI assistance) |
| 2026-12-01 | Alejandra | REPORT.md §2: explained why the classifier is named synthetic-logreg-v1-NOT-VALIDATED (with AI assistance) |
| 2026-12-01 | Alejandra | Held-out second rater: labelled the 15 held-out drafts blind to Emilia's labels and the judge (12 PASS / 3 FAIL); inter-rater agreement 14/15, Cohen's kappa 0.76, only disagreement x14; added to REPORT §4.1b. An AI assistant showed the drafts one by one; every label was decided by Alejandra |
| 2026-12-01 | Alejandra | REPORT.md §5: justified the PSI threshold (0.25 floor and 2x sampling-noise term) and why the legacy PSI policy stays deployed instead of the calibrated candidate (with AI assistance) |
| 2026-12-01 | Alejandra | Fixed outdated statements in EVIDENCE_INDEX.md (measured staff time, held-out second rater, RL bonus not claimed, removed internal to-do notes) and updated the REPORT §10 contribution summary (with AI assistance) |
| 2026-12-01 | Gonzalo | Integrated and ran the comparative evidence sprint (PR #33, with AI assistance): 24 routing and 24 draft judgments supplied by team reviewers, 60 human-labelled fictional training cases, candidate and failure audit, optional factual safeguard, 110 unit tests and full offline release rehearsal. |
| 2026-12-01 | Gonzalo | Third blind rater in the timing test: rated all 20 saved final replies himself without knowing the workflow (10/10 PASS in both); the worksheet and scoring were AI-assisted. |
