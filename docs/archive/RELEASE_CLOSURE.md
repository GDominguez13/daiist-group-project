# ParcelPilot — release closure and real evidence

Audited main: `bd7a70ab710fcbc8570c5bb8dc33e525e300c62b` (PR #14). The post-merge GitHub Actions run 46658712950 passed. Existing 68 tests, 184 live-study checkpoints, original human labels, and provider/accounting evidence remain untouched. This package is AI-assisted and is not new live evidence.

## Why this rather than more features?

The original course requirements are in README.md. The project already chains two components and has extensive retrospective evidence. Missing: genuine feedback-driven adaptation, hosted live Gemini and Postgres proof, a single adopted REPORT.md with team-approved decisions, actual release metadata, and the final tag/PR/archive. The classifier imitates synthetic policy labels and has not demonstrated incremental value over rules. The latest study has 19/78 Gemini fallbacks, only 26 paired live/live cases, and no new human labels. V4 is not clearly superior. Keep the evaluated default v3, fixed concise, legacy drift. The optional bandit demo uses genuine ratings and is distinct from the fixed-style evaluation. Do not remove the two AI components or relax mandatory review to improve apparent metrics.

## 1. Install and verify

On a clean working tree, update main and create a branch. Download the ZIP to Downloads:

```bash
git switch main
git pull --ff-only origin main
git switch -c release-closure-and-live-proof
unzip -n ~/Downloads/parcelpilot_release_closure.zip -d .
uv run python tools/enable_release_closure.py --apply
uv run python -m unittest discover -s tests -v
uv run python tools/check_app_http.py
```

The installer checks exact Git blob hashes and patch anchors; it refuses changed files, does not overwrite REPORT.md, and leaves pipeline.py, monitoring policy, log schema, official checker and historical evidence unchanged. Expected 76 unit test methods (68 prior + 8 new); only 8 standalone fixture tests ran in the assistant environment. Confirm the full suite and the actual Gradio feedback callback locally. The UI now checks the request exists and was a live Gemini draft, and shows the actual reward snapshot and preferred style after rating. It does not generate votes or force a preference change. Updates use separate log reads, so concurrent feedback may also affect the observed snapshot. This is still an anonymous academic demo, not an authenticated user-voting system. The older report-adoption command is redirected to the latest report finalizer. README, evaluation index, optional external database setting and verified contribution entries for PRs #13–14 are updated.

## 2. Hosted verification (actual URL)

Find the service's **actual public URL** in Render; the intended name is `https://parcelpilot-daiist.onrender.com`, but the URL has not been independently verified and Render can append a suffix. Run the professor's checker from a clean clone with private credentials, then use the stricter live check from the patched clone (or the approved new release):

```bash
uv run python check.py --url https://YOUR-ACTUAL-SERVICE.onrender.com
uv run python tools/verify_live_release.py --url https://YOUR-ACTUAL-SERVICE.onrender.com
```

The extra check requires two supported live Gemini responses and one correct rejection on the real `/run` endpoint. It creates legitimate anonymous test requests, never votes. The official checker alone can accept a fallback, so the extra check matters. If you have the Render external Postgres URL, privately put it in `.env` as `LOGS_DATABASE_URL=...` (see SETUP.md); never paste it into chat or Git. With it configured, the extra check uses read-only SQL and verifies the exact three hosted request records, their required fields and actual live agent versions. It saves aggregate `eval/audit/deployment_evidence.json` and a private receipt under ignored `logs/`. Without that URL it explicitly marks DB verification unavailable. A failed check is not proof of an outage's root cause; no new success receipt is written. Do not claim a green HTTP response proves persistence. If authorized by the service owner, restart/redeploy through Render, then run:

```bash
uv run python tools/verify_live_release.py --url https://YOUR-ACTUAL-SERVICE.onrender.com --after-restart
```

This rereads the same records and compares their digest. The restart itself is operator-attested, not automatically observed. Do not restart just before a required live demo. If access is unavailable, state that limitation rather than claim success.

## 3. Genuine reinforcement learning

A real feedback session is necessary to claim the bonus. Use actual anonymous test cases and assess draft helpfulness yourself; a teammate or actual user is also fine. The simulator is not feedback, and the script never generates votes. Start an isolated local session with the existing private key:

```bash
DEMO_MODE=0 ENABLE_FACT_GUARD=0 ENABLE_BANDIT=1 LOG_DIR=logs/rl-release-session PORT=7865 uv run python app.py
```

Open http://127.0.0.1:7865. Assess varied valid routine/review examples. Read each live draft, and click 👍 only if genuinely helpful or 👎 if genuinely not. Don't rate fallbacks; do not choose a rating to force a desired preference or repeatedly regenerate solely to obtain a transition. The feedback message shows the current policy and scores. The next live assessment displays the selected style, strategy and preference. Repeat as naturally warranted. Open Monitoring to see the same version-specific scores. If there is no preference change, report that honestly; the professor requires observed change for the bonus. Do not claim customer traffic when it was a team test. Stop with Ctrl+C and run:

```bash
LOG_DIR=logs/rl-release-session uv run python eval/bandit_evidence.py
```

The output must show real live decisions and genuine rated requests. A qualifying change with both earlier and later exploitation observed and snapshots matching the logs is strongest evidence. If the hosted app collects real feedback instead, use the course's private log export workflow and run the audit on an isolated export only; avoid mixing duplicate local and hosted data. The aggregate JSON is safe to inspect for inclusion; never commit raw logs or .env.

## 4. Finish the official report

`REPORT_LIVE_EVIDENCE.md` is the latest consolidated draft, not `REPORT_REVIEWED.md`. The previous installer targeted the older draft and used a header the course checker didn't recognize. The new installer guards both exact report blobs, uses the latest source, fixes the `App URL` header, updates the actual successful CI link, and optionally incorporates actual deployment and feedback evidence. It requires real team/section/URL/code reuse details and explicit team approval. It does not invent missing contributions, user ratings, measured staff time, deployment, or decisions. It does not edit any historical labels.

```bash
uv run python tools/finalize_report.py
# AFTER the team approves the latest report, actual metadata and decision:
uv run python tools/finalize_report.py --apply
```

The second command prompts for real details. Review the report, including actual configuration, team-owned analysis, AI disclosures, remaining contribution rows, and any unverified claims. The report's historical test counts are not evidence of these new tests passing; add the actual result if appropriate. Leave v4, calibrated PSI and bandit off for the fixed-style benchmark unless separately approved and evaluated. Confirm the revised deadline with the professor; the written README still says Nov 30, but the team has reported extra time. Do not claim approval of an extension or AI policy that has not been granted.

## 5. Final release (only after approval and verification)

Review `git status --short`, stage only intended source files and aggregate evidence, never `.env` or `logs/`. Merge the release branch after checks. Confirm a fresh clone runs with your own keys. Confirm the actual public URL and report. Check no `final` tag exists before creating it; don't move a submitted tag without authorization. On approved main:

```bash
git switch main
git pull --ff-only origin main
git tag final
git push origin final
git archive --format=zip --output="$HOME/Downloads/ParcelPilot-final.zip" final
```

Open the PR from the team's fork main to `ami232/daiist-group-project:main` and submit the PR, app URL and archive through Blackboard as required. Do not sync the fork blindly or merge superseded PR #6. All project decisions and new human labels must be genuine team work as required by the course, with AI help accurately disclosed. No grade guarantee.
