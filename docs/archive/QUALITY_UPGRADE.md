# ParcelPilot — factual quality, provider reliability and calibrated monitoring

Prepared against merged main `171c3082dd17ae4f236d158aabc9381302f95d2d` (PR #12). The previously verified 36 tests and GitHub Actions success are real. This new package is AI-assisted implementation and proposed analysis, **not an independently validated v4 release**. V3, bandit off and legacy PSI remain the defaults. No human labels, feedback, or observed human handling times were fabricated.

## Install on your Mac

Stop the app first. Check `git status`; preserve unexpected local changes. If clean:

```bash
git switch main
git pull --ff-only origin main
git switch -c factual-quality-and-reliability
unzip -n ~/Downloads/parcelpilot_quality_upgrade.zip -d .
uv run python tools/enable_quality_upgrade.py --apply
uv run python tools/sanitize_rejected_fixture.py --apply
uv run python tools/run_quality_checks.py
```

The first installer checks exact anchors and syntax before writing the existing code files, the additional CI workflow and contribution log. Preview without `--apply`. The privacy migration separately changes only the rejected free-text `o07` in five case sheets to anonymous text; it checks the row category/expected refusal, preserves all other rows, writes before/after hashes and leaves all historical result and human-label files untouched. It does not erase the old git history. The name-like fixture is not established to be a real person. Do not force-rewrite repository history; if genuine PII is discovered, coordinate with the repository owner.

The quality runner repeats all existing offline checks, the Python retrospective replay, recalibrates the joint PSI manifest from actual data, runs the candidate fixed-fixture drift check and starts/stops a real local Gradio process to verify its four-output `/run` API and isolated JSONL log contract. It does not call Gemini or fabricate feedback. **Expected unit tests: 59** (36 existing + 16 new pure tests + 7 installed-pipeline tests); do not claim passing until the combined run succeeds. The existing official checker and `main.py`, `check.py`, `env.py`, Render configuration remain unchanged. The extra CI workflow now includes the HTTP smoke test.

## What the upgrade does

- `fact_guard.py` and pipeline integration: candidate v4 prompt grounds receipt status, product vs packaging, previous/current contacts and refund eligibility. Staff-facing diagnostics flag narrow contradictions/ambiguities. The existing gate reviews warnings rather than automatically approving or rewriting a response. Default v3 prompt remains unchanged; dynamic versioning separates v3/v4 bandit feedback. `ENABLE_FACT_GUARD=1` opts in only for experiments; don't deploy as the validated configuration before a new live evaluation. `eval/fact_guard_audit.py` replays the warnings on exact saved v2/v3 outputs without changing them. Connector-side equivalent replay over actual 78 replies: v2 3/15 human FAILs and 0/24 PASSes flagged; v3 3/3 FAILs and 0/36 PASSes flagged. It is post-hoc, not a held-out result. Two v3 routine cases would add review; the third was already in review. The Python script rechecks this from the installed repo.
- `provider_safety.py` and integration: observed response usage survives subsequent failures, missing usage remains unknown; malformed/truncated responses fail closed; raw error messages are not retained; thought-marked text is excluded from the customer draft. Example mock first call 50 input + 12 output = 62 observed tokens, then second call fails; fallback retains 62, not zero. Missing responses may still incur charges. `GEMINI_TRANSACTION_BUDGET_S=20` optionally shares a cooperative retry budget across both calls and limits the next socket timeout and retry backoff. It is not a guaranteed wall-clock deadline, and default 0/unset preserves the prior retry policy. This patch changes failure handling even in v3, so prior evaluation figures describe historical successful replies and not newly measured availability.
- `joint_drift.py`, `eval/calibrate_joint_drift.py`, `monitoring/joint_thresholds.json`: 81,000 normal calibration windows, 7,500 evaluation windows from separate random streams on the same small curated pools. Joint max normalized PSI thresholds are calibrated for each integer window size 20–100. At 100: normal-only alerts 43.8% → 3.4%; 25%-shift alerts 99.8% → 93.4%; 50%-shift alerts 100% under both. At 20: moderate shift sensitivity drops considerably (25%-shift 79.8% → 5.0%). This is not a universal improvement. The manifest checks reference signature and threshold settings, feature completeness, support population and exact window length. `DRIFT_POLICY=joint-psi-bootstrap-v1` is an explicit opt-in; incomplete/unmatched windows fall back to legacy and display that fact. Review-rate alerts no longer require a drift reference to exist. The supplied table is generated from a reconstructed classifier whose 36 stored reference scores match exactly, and the runner rebuilds it with the actual installed code.
- `tools/check_app_http.py`: local key-free real HTTP smoke test, isolated temporary logs, no generated feedback. `--live` intentionally makes two supported Gemini requests using configured credentials; `--url https://actual-service.onrender.com` tests the hosted endpoint with two supported cases and a rejection. A hosted response is not proof of durable PostgreSQL persistence. Default invocation uses offline mode, not live API. Test runner removes its isolated local log folder.
- `eval/compare_quality_runs.py`: compares saved v3 against a separately run fixed-style candidate v4, generates paired operational metrics and a randomly blinded worksheet with empty human-label cells. No labels fabricated, no claim of causal or independent quality improvement; saved v3 and new v4 are not contemporaneous.
- `REPORT_QUALITY_DRAFT.md`: proposed consolidated report, updated for verified PR #12 and new candidate evidence. Official `REPORT.md` is NOT automatically replaced. Review decisions, deployment, actual team details, code reuse and disclosures before adoption. `CONTRIBUTIONS.md` adds verified integration and testing work from PRs #7–12 and preserves other members' entries. Remaining team members must confirm actual contributions.

## Local QA and limitations

16 standalone unit tests passed (6 factual diagnostics, 7 provider/accounting/budget tests, 3 calibration tests). The explicit privacy migration passed a CRLF fixture check. All patch anchors checked against connector-fetched actual source. The HTTP harness passed a real local Gradio fixture (not the production app). The seven installed-pipeline tests, full 59-test suite and actual app check must run in your clone. Direct git clone/DNS remains unavailable in this environment; GitHub writes previously returned 403. No new live Gemini outputs, real feedback, production Render availability or PostgreSQL persistence independently verified. Existing API calls and model/prompt versions remain under the user's configured service.

## Optional live evaluation AFTER offline checks

Use the actual key in private `.env`, not in a command or committed file. If you have time, create a new live run; do not overwrite v3. This is a new candidate on the same development cases, not an independent holdout. Bandit off and original retry budget isolate the prompt candidate. Disable any LLM judge at generation stage so no new judge verdict is mistaken for a human label.

```bash
ENABLE_FACT_GUARD=1 ENABLE_BANDIT=0 DEMO_MODE=0 GEMINI_TRANSACTION_BUDGET_S=0 GEMINI_MAX_ATTEMPTS=6 EVAL_USE_LLM_JUDGE=0 uv run python evaluate.py --run v4-candidate
uv run python eval/compare_quality_runs.py --run v4-candidate
```

If provider errors prevent live responses, report actual coverage and don't claim an improvement. The paired comparison outputs `eval/runs/v4-candidate/paired_comparison/`; review `blind_pairs.csv` before unblinding. Actual team labels still needed for a new human-quality claim. The professor's written requirement uses team cases and labels; any AI assistance must be accurately disclosed. Real-feedback bonus remains dependent on genuine app ratings and actual preference changes, not simulated votes.

## Publish after verification

First send the output of `git status` and the quality runner. No need to install additional packages or edit code manually. Do not merge overlapping PR #6. Preserve `.env` and all logs as private; never commit them. Do not enable the two candidates globally until team approves the operating trade-offs and evaluates the changed configuration. The report draft and team release details still require approval; follow the professor's actual revised deadline.
