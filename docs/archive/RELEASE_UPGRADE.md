# ParcelPilot — release hardening / RL observability

Prepared against merged main `66e37e64f6896d0029407593aeb16face574720a` (PRs #9, #10, #11 merged). This is an additive ZIP and an anchor-checked patch; no historical eval files or production prompt text changed. The professor's manual checker is unchanged. No real feedback, ratings, timing or deployment success has been invented.

## Install in the existing repository

Stop the app first (Ctrl+C). Run `git status`, preserve any local edits, then:

```bash
git switch main
git pull --ff-only origin main
git switch -c release-hardening
unzip -n ~/Downloads/parcelpilot_release_hardening.zip -d .
uv run python tools/enable_bandit_observability.py --apply
uv run python tools/run_release_checks.py
```

The patch verifies unique source anchors and Python syntax before writing four files. To preview, omit `--apply`. Stop on any unexpected anchor or error; do not force a patch onto a changed branch. `run_release_checks.py` uses temporary logs, turns off external calls/bandit, reruns the suite, official drift demonstration, existing v3 audit and template benchmark, and writes the new synthetic routing grid result `eval/audit/routing_invariants.json`. It does not replace previous v3 or baseline evidence. The simulation CSV is precomputed and reproducible with `uv run python eval/bandit_simulation.py` (runtime depends on machine). The new optional key-free GitHub workflow does not modify the professor's manual verification workflow; GitHub may require workflow approval/enablement.

## What changes

- `bandit_policy.py`: exact model/prompt/routing version scope; genuine live replies only; Beta(1,1) smoothing, explicit exploration/exploitation, selection probability, scores/counts, decision timestamp. If logs are unavailable, fixed concise fallback. Bandit off preserves fixed concise and the existing evaluated v3 record shape.
- `pipeline.py` (patched): records full selection snapshot when bandit is enabled; no v3 prompt or ML route changes.
- `monitor.py` (patched): uses the same scoped reward calculation, shows greedy style and current eligible ratings.
- `app.py` (patched): style/strategy details, invalidate previous assessment on input edits, feedback only for live replies, separate hidden /run outputs so API requests do not overwrite browser assessment state. Existing required output count is retained. Browser concurrency/race behavior still needs actual app testing.
- `tests/test_smoke.py` (patched): align the existing bandit test with current-version records and keep the off-contract test deterministic.
- `tests/test_bandit_policy.py`: 10 additional unit tests. Total expected after patch: 36 test methods (26 existing + 10 new).
- `eval/routing_invariants.py`: 2,880 synthetic boundary combinations and 13 malformed inputs, plus score monotonicity diagnostics. This is a property/invariant test, not a held-out human-labelled evaluation.
- `eval/bandit_simulation.py` and `eval/audit/bandit_simulation.csv`: 240,000 adaptive decisions in explicitly simulated scenarios; no user logs read/written.
- `eval/bandit_evidence.py`: compares actual predecision feedback with stored decision snapshots. Does not export raw IDs or draft text; outputs evidence only if observed changes exist.
- `REPORT_RELEASE_DRAFT.md`: proposed coherent replacement for REPORT.md; review and reconcile team decisions, actual results and metadata before copying. The existing official report is not silently overwritten.

## Local QA performed by ChatGPT

10 pure policy/audit tests passed. Exact patch anchors checked against connector-fetched current source (including the existing smoke-test fixture). A reconstructed classifier and Gradio integration fixture were used for patch/import and scoped-reward tests; Gradio 6.5.1 available locally, not the repository's locked 6.31.0. With the reconstructed classifier, 2,637/2,637 mandatory cases escalated, 35/243 optional cases were additionally escalated, 13/13 malformed cases rejected and zero observed adjacent score decreases. The full repository could not be cloned here (DNS blocked), and actual locked-version app integration, hosted Gemini and PostgreSQL are not independently verified. Run the exact-repo release checks before merging. Do not equate simulation or fixture results with live user feedback.

## Genuine bonus demonstration (one person can do this)

After offline checks, start a separate local session with actual API credentials in `.env`, using a new local log folder (not existing logs, not production database):

```bash
LOG_DIR="$PWD/logs/bandit-demo" ENABLE_BANDIT=1 DEMO_MODE=0 GEMINI_MAX_ATTEMPTS=6 PORT=7865 uv run python app.py
```

Open http://127.0.0.1:7865, try realistic fictional scenarios, rate only genuinely helpful/unhelpful live replies after reading them. The Technical details accordion shows the selected style, explore/exploit and preference; Monitoring shows counts/rewards. A negative vote is not required, and no preference change is guaranteed. Never vote dishonestly to force a transition. Stop the app; in the SAME log folder run:

```bash
LOG_DIR="$PWD/logs/bandit-demo" uv run python eval/bandit_evidence.py
```

This produces `eval/audit/bandit_v2_real_evidence.json` only from actual local records. The bonus can be claimed only when genuine feedback changes the policy and subsequent behavior is observed; no fake or simulation votes. Review the derived file before committing it, never commit logs or secrets. To collect hosted evidence instead, use actual Render app environment and export logs as documented in SETUP.md; do not mix the isolated local experiment with hosted logs.

## Publish after tests pass

`git status` should show the new package files, modified pipeline.py/monitor.py/app.py/tests/test_smoke.py, and generated routing_invariants.json. Stage only intended files:

```bash
git add bandit_policy.py app.py monitor.py pipeline.py tests/test_smoke.py tests/test_bandit_policy.py eval/bandit_evidence.py eval/bandit_simulation.py eval/routing_invariants.py eval/audit/bandit_simulation.csv eval/audit/routing_invariants.json tools/enable_bandit_observability.py tools/run_release_checks.py .github/workflows/offline-tests.yml RELEASE_UPGRADE.md REPORT_RELEASE_DRAFT.md
git diff --cached --stat
git commit -m "Instrument feedback learning and add release safety verification"
git push -u origin release-hardening
```

Create PR to team main. Keep #6 unmerged unless its author identifies non-overlapping necessary work. Do not activate the old separate routing guard. Once team approves the consolidated report, replace the official REPORT.md in a reviewed commit; update actual team metadata, AI disclosure and CONTRIBUTIONS.md. Run full `uv run python check.py --url ACTUAL_RENDER_URL` with real credentials and verify Postgres durability. Tag only the team-approved final commit. Never force-move an existing tag. The new deadline has not been independently verified; follow the professor's actual revised instructions.
