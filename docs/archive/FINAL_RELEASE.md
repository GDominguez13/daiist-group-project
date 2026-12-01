# ParcelPilot | Final release rehearsal

**Audited base:** `0a8fd1e3eeef2daa95b15ace68e5b8102ab079ec` (PR #16). [Post-merge CI](https://github.com/GDominguez13/daiist-group-project/actions/runs/46700806307) passed. The verified public app is https://parcelpilot-daiist.onrender.com. The previous 76 tests and local HTTP integration passed on the actual clone. The aggregate database proof records three matching requests retrieved following an operator-reported restart. This package preserves that evidence; it does not claim a new deployment or new real feedback.

## 1 | Apply the guarded polish

```bash
git status --short
git switch main
git pull --ff-only origin main
git switch -c final-release-candidate
unzip -n ~/Downloads/parcelpilot_final_release.zip -d .
uv run python tools/enable_final_polish.py --apply
uv run python tools/final_release_check.py --full
```

The installer checks the exact Git blobs of six existing files before writing any; refuses changed files; parses patched Python. The UI becomes a compact navy/blue workspace with source visibility and three-stage processing explanation, while keeping App, Monitoring, six controls, request logging, review and feedback callbacks and four-output `/run` API. It does not change classifier, Gemini prompt, mandatory review, fallback, reference or default drift policy. The balanced pilot is off unless explicitly enabled. Twelve new fixture tests are included (expected 88 total), plus a non-mutating release rehearsal. Actual visual browser testing and full locked-version integration remain necessary on the clone; 30 isolated tests (12 new + 18 existing) passed in the assistant environment, and all 184 uploaded experiment checkpoints and 137 review records reproduced exactly. Do not treat those fixture tests as real user ratings.

## 2 | Run the predeclared adaptive pilot (separate from default release)

The original genuine session had 11 live concise selections and ten ratings, with no selected-style change. Because all selections exploited the same style, it offered no evidence about the other two. Preserve the same existing local log directory to include the first experiment as prior observations. The new optional `epsilon-greedy-v3-balanced-exposure` policy initially samples uniformly from the least-exposed live styles until each has at least two eligible live replies, then returns to the existing 10% epsilon-greedy policy and Beta(1,1) reward estimates. Failed generations do not satisfy the exposure target. All new choices have an explicit policy version, strategy, exposure target and propensity. No voting is automated; no reward is simulated. This exploration is justified by low traffic and uncertainty about alternatives, not by an assumption that they are better. Staff still approve all drafts.

Use a **predeclared block of 12 new anonymous cases** (do not stop early or extend it merely to obtain a preferred outcome). Choose cases representative of the four supported issues, including routine and review cases. Read each live reply, rate genuinely helpful or unhelpful, and leave an uncertain vote blank. Keep the server running in one terminal and open the local app in your browser:

```bash
DEMO_MODE=0 ENABLE_FACT_GUARD=0 ENABLE_BANDIT=1 BANDIT_MIN_LIVE_PER_STYLE=2 GEMINI_MAX_ATTEMPTS=6 LOG_DIR=logs/rl-release-session PORT=7865 uv run python app.py
```

The earlier original audit remains immutable. The new audit can bridge exploration decisions to later exploitation; it compares real prior feedback and selections, verifies the selection probability, excludes non-live replies and does not count warm-up choices as proof of adaptation. Stop the server after the block; run:

```bash
LOG_DIR=logs/rl-release-session uv run python eval/bandit_pilot_audit.py
```

Inspect `eval/audit/bandit_pilot_evidence.json`. If there is a verified preference change with exploitation observed before and after, genuine feedback and zero mismatches, the trace supports the closed-loop bonus requirement. If no qualifying change occurs, report it honestly. This is a local team test, not independent customer data or evidence of improved business quality. The new audit includes the first session; do not add the two totals. Keep the default public service fixed v3 and bandit off for the main evaluated configuration. A live bonus demo can explicitly enable the optional policy if approved and reverified; never change settings during the main benchmark.

## 3 | Adopt the official report, not another draft

The finalizer now builds from the exact latest consolidated draft and confirmed deployment proof, integrates original and optional pilot evidence, inserts a concise executive summary, removes outdated deployment warnings and retains all experimental limitations. It still requires the actual Blackboard team name, section, reused assignment code and approval. Fill all genuine member rows in CONTRIBUTIONS.md (remove only unused blank rows); add actual new pilot/release work once performed. Do not invent another person's contribution. Review the report and confirm the team accepts the policies, assumptions, thresholds, decision and AI disclosure. Then:

```bash
uv run python tools/finalize_report.py --apply --url https://parcelpilot-daiist.onrender.com --feedback-context "local team prototype test"
uv run python tools/final_release_check.py --full --require-report
```

The exact-source guard refuses a previously modified REPORT.md; reconcile rather than overwriting team edits. The report's 76-test result and PR16 CI refer to the prior verified release. After the new actual run, record the new test count and latest CI link in the official report. `--require-report` rejects missing report metadata or blank contribution rows. The historical report and draft remain intact until the explicit `APPROVE` confirmation. No change to prior human ratings or raw logs.

## 4 | Publish, reverify, submit

Review `git status --short`; stage only the intended code, report, documentation, contributions and aggregate pilot evidence after checking the contents. Never commit `.env`, `logs/`, private database receipts, or the offline-study-check directory. Merge only after automated tests pass. Confirm Render deployed the actual final candidate. The existing `tools/verify_live_release.py` can check the public endpoint and matching DB rows again. **Keep the previously committed restart proof**: run the new smoke verification with `--out eval/audit/final_hosted_smoke.json` rather than overwriting `deployment_evidence.json`; if a new restart is actually performed, use the same `--out ... --after-restart`. These additional checks make genuine requests, not votes. If the hosted app is down, diagnose the service, do not falsify proof.

Final verification in a fresh clone (private credentials copied locally, never shared): `uv sync --frozen`, `uv run python tools/final_release_check.py --require-report`, `uv run python check.py --url https://parcelpilot-daiist.onrender.com`. Ensure the Render final revision is the tested one. Confirm actual revised deadline/approval with the professor. Before creating `final`, verify that no submitted tag exists, and do not move an existing one without permission.

```bash
git switch main
git pull --ff-only origin main
git status --short
git tag final
git push origin final
git archive --format=zip --output="$HOME/Downloads/ParcelPilot-final.zip" final
```

Open final PR to `ami232/daiist-group-project` (not to your own fork), then submit the upstream PR URL, actual public app URL and archive via Blackboard. Review the live demo and team questions. The original course instructions govern submission. No grade guarantee, and no fabricated human observations.
