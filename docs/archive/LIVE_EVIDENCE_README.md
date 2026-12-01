# Live four-arm evidence: integration notes

This package analyzes the uploaded complete run `eval/controlled_runs/live-four-arm/` from the student's Mac. It contains no production patch and no new provider calls. No human labels, feedback, or measured labour times were created. The assessment in `eval/audit/live_four_arm/ai_review.csv` is ChatGPT's unblinded qualitative review, explicitly separate from the human worksheet. The review criteria and ambiguities are documented in the consolidated report. Do not transfer these labels to `blind_review.csv` or claim they are human observations.

From the existing `controlled-evaluation` branch, download the ZIP and run:

```bash
unzip -n ~/Downloads/parcelpilot_live_analysis.zip -d .
uv run python eval/analyze_live_evidence.py
git status --short
```

The script checks all 184 checkpoints against the exact manifest, cross-checks the 137 blind IDs, verifies input and draft hashes for the AI ratings, computes the paired results and replays template substitutions without removing review requirements. It leaves the original experiment and human worksheet untouched. The ZIP already includes its verified JSON and CSV outputs. Keep the offline smoke run separate; it is not live evidence. Do not retry or overwrite completed failures. Seven failed transactions have observed partial token usage; root causes cannot be reconstructed from these checkpoint fields.

`REPORT_LIVE_EVIDENCE.md` is an updated full consolidation based on `REPORT_REVIEWED.md`. After team approval, update the existing draft and apply the existing guarded installer:

```bash
cp REPORT_LIVE_EVIDENCE.md REPORT_REVIEWED.md
uv run python tools/adopt_consolidated_report.py --apply
```

The official report installer checks that the original report was not changed by another teammate. Remaining placeholders (team, section, actual verified URL, reuse attribution) need actual facts. Preserve the original live run and its checkpoint files. Do not commit .env or private logs. No new human observations or actual feedback are in this archive; no claim to the reinforcement-learning bonus is warranted. The instructor's written team-ownership requirements still apply; review and approve the analysis rather than misrepresent it as independently written or human-rated. Follow the actual agreed submission deadline.

Recommended: keep fixed v3, legacy drift, bandit off for the evaluated default; do not enable v4 without new human quality evidence. Template contingency is a replay, not an implemented production replacement. The 68-test suite was verified in the student's terminal output; this analysis script was executed on the supplied data and the integrity checks tested against altered copies. Public deployment and database persistence have not been independently verified.
