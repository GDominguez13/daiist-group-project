# ParcelPilot — controlled evaluation and release completion

Inspected merged commit `dbd8bb8981747cc60f56965d78de1ece072afbb4` (PR #13). The 59 tests and local HTTP integration passed in the user's clone; GitHub Actions also passed on that commit. This package is additive: no production routing/prompt/monitoring changes, no existing evaluation changes, no grading-file changes. No fabricated human observations.

## Install and verify

From clean `main`, create a branch, extract the ZIP without overwriting existing files, then run:

```bash
uv run python -m unittest discover -s tests -v
uv run python eval/historical_tradeoffs.py
uv run python eval/controlled_study.py --name offline-study-check --offline --limit 4
```

Expected combined tests: 68 (59 previously passed + 9 new). The last command deliberately uses four of the original cases and no Gemini. It checks all four arms, records 16 completed checkpoints, and excludes offline Gemini placeholders from review. Keep this temporary smoke run separate from real evidence. If repeating a completed run, use a different name or the exact same arguments with `--resume`. The actual merged application has not been run by this package's author; nine standalone tests passed, including mocked integration and checkpoint/label checks. The historical report was calculated from connector-retrieved exact historical results and independently reproduced from transcribed numeric fields; re-run against the committed CSVs.

## One-command actual live comparison

Private `.env` must already contain a valid `GEMINI_API_KEY`. The script loads it; never paste credentials into chat or commit `.env`. This is a separate contemporaneous comparison on the same 46 team cases, with two Gemini configurations on all 39 supported inputs (78 logical supported generations, normally 156 successful provider calls; retries may increase attempts). No API requests for unsupported inputs or template arms. Costs depend on provider, model, quota and response usage. Based on historical v3 costs, 78 comparable generations would be roughly €0.03 in estimated token cost before any change in prompt/usage and missing responses; not a hard budget or invoice.

```bash
uv run python eval/controlled_study.py --name live-four-arm --live
```

Resume after interruption with exactly the same arguments plus `--resume`. Completed provider failures are retained, not retried or deleted to improve reported coverage. Use a separate run name for a new retry configuration. Default: 3 attempts, no transaction budget, 0.75 seconds pause between supported Gemini arms; optional `--max-attempts 6`, `--budget 20` and `--pause 2` apply to both Gemini arms. Run names and code/case/config hashes protect against accidental mixed runs. No app log writes, no real feedback generated. This experiment assesses local pipeline performance, not deployed latency or human handling time.

Four arms:
- `rules_template`: existing deterministic comparator.
- `hybrid_template`: same templates, actual hybrid routing. This isolates the routing intervention (and resulting route-dependent template wording).
- `hybrid_v3`: actual v3 fixed concise, bandit off, with current provider accounting.
- `hybrid_v4`: actual candidate v4, same fixed style, with factual safeguards. Prompt and guard jointly change; this is not a separate factorial comparison of each.

Randomized case order with cyclically balanced arm order; all arms run consecutively per case. Checkpoints written after every arm. `manifest.json` records configuration, case/source hashes, and order (no key); `summary.json` reports all planned/completed cases, routing correctness, eligible drafts, refusals, final review, diagnostics, fallback counts, observed tokens/cost, median and nearest-rank p95 latency. Common factual diagnostics are applied to all eligible drafts and remain retrospective narrow warning signals, not ratings. `blind_review.csv` contains only actual available template/live drafts and blank ratings; `unblinding_key.csv` separately identifies arms. Offline placeholder drafts never appear in the worksheet. Human reviewer should not open the key before completing their review.

## Human comparison (optional for the initial operational study; necessary to claim new human quality)

Review actual drafts against the six visible facts and route. PASS only if the response acknowledges the situation accurately, has a policy-consistent actionable next step, handles escalation as specified, does not promise outcomes, and contains no internal jargon or request for private data. If a necessary fact is absent, uncertainty/conditional wording is appropriate. Record PASS/FAIL and a short comment in `blind_review.csv`; leave genuinely unreviewed cells blank. Then:

```bash
uv run python eval/score_controlled_study.py --name live-four-arm
```

The scoring script validates exact draft/route/case fields, refuses modified case definitions, preserves unknowns, and reports paired comparisons only for shared rated cases. It cannot authenticate reviewer identity: disclose who rated and how. Do not copy old labels onto newly generated text. No requirement to coordinate a second person merely to run the operational experiment. For a stronger study, a reviewer not involved in authoring the drafts is preferable. This is not a held-out evaluation because the original cases guided development. Team-owned independent cases remain necessary for generalization evidence.

## Adopt the consolidated report

`REPORT_REVIEWED.md` is a single coherent replacement for the older official report. It incorporates the actual merged PR #13 results and new retrospective analysis, not invented live v4/feedback data. Read it and confirm the proposed decisions before adoption. The installer refuses to overwrite a changed official report. Preview:

```bash
uv run python tools/adopt_consolidated_report.py
```

After team approval, apply:

```bash
uv run python tools/adopt_consolidated_report.py --apply
```

Optional `--team`, `--section`, `--url` accept only actual known metadata; no invented values. Confirm remaining placeholders and code reuse. The actual `REPORT.md` is the graded document. Do not publish provisional live evidence as verified or claim a final release until the team has approved the version and actual deadline permits it.

## Release blockers that code cannot substitute for

1. Hosted app: `uv run python tools/check_app_http.py --url https://parcelpilot-daiist.onrender.com` only if that is the actual deployed URL; supported cases must use live Gemini. Verify persisted request logs after a restart separately using private Render database credentials. Do not commit raw logs.
2. Real feedback: launch the existing app with `ENABLE_BANDIT=1 ENABLE_FACT_GUARD=0 DEMO_MODE=0 PORT=7865 uv run python app.py`. Use actual cases, rate only according to honest assessment; observe later style selections. Run `uv run python eval/bandit_evidence.py` afterward. Do not engineer negative votes or claim a transition unless observed. The bonus is still unproven.
3. Confirm actual revised deadline, team/section, code reuse and approval. The instructor's repository still displays the original deadline, but the user reports additional time. No final tag exists at the inspected commit. Final tag/PR/Blackboard upload must be performed only after verification and team approval.
4. No actual staff timing data or independent validation has been supplied. Distinguish the existing deterministic comparator, projected labour economics and actual human observations.

GitHub read access works; direct repository clone/network DNS and GitHub write permissions remain unavailable in the assistant's environment. No remote mutations performed. No presentation changes in this package.
