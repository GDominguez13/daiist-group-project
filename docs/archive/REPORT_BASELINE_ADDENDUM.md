# Proposed additions to REPORT.md — team review required

Prepared against merged `main` commit `2676712bd85dcda56f95d0d2a8999b36a8329587`. AI-assisted code, calculations and proposed wording; the team must review and approve the analysis and any business decisions. This is supplementary evidence, not a new claim of human observations.

## Business baseline: non-LLM policy/template comparator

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

## Business value sensitivity (assumptions, not observed labor savings)

The relevant v3 escalation rate for supported requests is 13/39 = 33.3%, or 100 out of 300 daily supported cases. The reported all-input review/rejection rate is 20/46 = 43.5%; it includes seven unsupported cases. At 6,000 supported requests per month, the recorded v3 mean API cost implies EUR 2.33 per month. Assuming EUR 18/hour, four minutes for manual or escalated handling, and routine verification inclusive of waiting/correction, the following are illustrative scenarios.

| Routine check minutes (assumed) | 33.3% review | 50% review | 75% review |
|---|---:|---:|---:|
| 0.5 | EUR 4,197.67 | EUR 3,147.67 | EUR 1,572.67 |
| 1 | EUR 3,597.67 | EUR 2,697.67 | EUR 1,347.67 |
| 2 | EUR 2,397.67 | EUR 1,797.67 | EUR 897.67 |
| 3 | EUR 1,197.67 | EUR 897.67 | EUR 447.67 |

Values are monthly difference relative to EUR 7,200 all-manual labor expense, after estimated API cost but before implementation, training, monitoring, rework and other overhead. A fixed-template system might also reduce handling time; no measured relative advantage is claimed. A break-even routine verification time of approximately 4 minutes in the base scenario follows only because escalations are assumed to take the same time as manual handling and API cost is small. The assumptions and go/no-go decision require team approval.

## Other important corrections / additions

- Report the live v3 latency p95 (37.91 s) and max (69.074 s), in addition to the median (1.394 s). A small number of long retries affects operator experience.
- The current PSI threshold detected the deliberately shifted fixture while remaining quiet on the fixed normal fixture. However, the 3,000-window stress study (`eval/audit/drift_stress.csv`, `drift_candidates.csv`) found normal-only alert rates of 44.5%, 35.5%, and 42.5% for 20-, 50-, and 100-request windows. At 100 requests, a candidate four-times-noise threshold reduced normal-only alerts to 2% but detected 81.5% of 25%-shift windows, versus 100% for the existing rule. All tested 100-request windows with 50% or greater shift fired under both policies. These are resamples of small curated pools, not independent production rates; thresholds remain unchanged. The team should choose and justify the final alert policy. Operational health metrics from PR #10 separate live Gemini, provider failure, offline and rejected inputs, feedback coverage, automated warning rate and p95 latency.
- The current v3 case notes for n07 describe an order that arrived two days late, whereas the human FAIL comment says the item had not been delivered. For n09, notes describe packaging damage, but the six structured fields only establish `issue=damaged_item` and `damaged=0`. Preserve historical labels and explain that the schema or the labeling protocol needs clarification. Do not silently relabel either case to improve scores.
- There are 21 test methods in merged main, before the five optional comparator tests. Report the actual number passed only after running the suite in the release environment.
- Document ChatGPT-assisted UI work, analytical tooling, operational metrics, report drafting and this comparator truthfully. Record who integrated, tested and reviewed each contribution. No human baseline time, labels or votes were generated and represented as human evidence.
