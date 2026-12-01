# Optional alternative baseline evidence (no manual study required to run)

This additive kit provides a deterministic policy/template comparator, 5 tests, 46 generated comparator outputs, business sensitivity results and proposed report additions. It does NOT fabricate or substitute for human handling times or human quality labels. The comparator and proposed interpretations are AI-assisted; ask the team to accept or revise the baseline choice. No production files or historical run files are changed.

Install from repo root after downloading ZIP:

```bash
unzip -n ~/Downloads/parcelpilot_baseline_evidence.zip -d .
uv run python eval/template_baseline.py
uv run python -m unittest discover -s tests -p test_template_baseline.py -v
```

The generated files under `eval/audit/` are deterministic except for machine-dependent timing. Included results were computed locally from exact transcribed structured fields and a sanitized version of the rejected unstructured fixture. The command above reruns on actual committed v3 cases. Never interpret local microseconds as human handling time. No external API or credentials needed. Existing v3 results and all logs remain unchanged. Five focused tests passed locally.

`REPORT_BASELINE_ADDENDUM.md` includes proposed changes, alternative comparison, economic sensitivity, known ambiguity and monitoring findings. It is not a replacement for the official report. If desired, `uv run python tools/append_baseline_report.py` previews an appendix; `--apply` appends it with an explicit team-review heading. Reconcile main-text denominators, assumptions and disclosures before finalizing. Do not claim human baseline completion or independent comparator evaluation. The professor's requirement for comparison with the actual business process is best addressed by genuine observations, if feasible; the alternative provides useful additional evidence without requiring synchronized human trials.
