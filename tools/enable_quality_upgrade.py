"""Anchor-checked integration against the post-PR12 pipeline. Preview is default."""
from pathlib import Path
import argparse, ast, difflib
ROOT=Path(__file__).resolve().parents[1]

def one(source,old,new):
    n=source.count(old)
    if n!=1:raise SystemExit(f'Expected exactly one anchor, found {n}: {old[:120]!r}. No writes.')
    return source.replace(old,new,1)

def block(source,begin,end,replacement):
    if source.count(begin)!=1 or source.count(end)!=1:raise SystemExit(f'Unexpected function layout at {begin!r}. No writes.')
    i=source.index(begin);j=source.index(end,i+len(begin))
    return source[:i]+replacement+'\n\n'+source[j:]

def pipeline_patch(s):
    if 'import provider_safety' in s:raise SystemExit('Upgrade already applied or unexpected existing changes. No writes.')
    s=one(s,'import numpy as np\n','import numpy as np\nimport fact_guard\nimport provider_safety\n')
    s=one(s,'def bandit_scope() -> dict:\n', 'def active_prompt_version() -> str:\n    return fact_guard.CANDIDATE_PROMPT if fact_guard.enabled() else PROMPT_VERSION\n\n\ndef bandit_scope() -> dict:\n')
    # Use the same dynamic prompt version in the bandit scope AND actual log records.
    old='f"{os.environ.get(\'GEMINI_MODEL\', GEMINI_MODEL)}/{PROMPT_VERSION}"'
    if s.count(old)!=2:raise SystemExit('Unexpected prompt-version anchors. No writes.')
    s=s.replace(old,'f"{os.environ.get(\'GEMINI_MODEL\', GEMINI_MODEL)}/{active_prompt_version()}"')
    s=one(s,'"versions": dict(VERSIONS), "review": True','"versions": bandit_scope(), "review": True')
    s=one(s,'with urllib.request.urlopen(request, timeout=35) as response:', 'with urllib.request.urlopen(request, timeout=provider_safety.remaining_timeout(35)) as response:')
    old='time.sleep(_backoff_seconds(attempt))'
    if s.count(old)!=2:raise SystemExit('Unexpected retry anchors. No writes.')
    s=s.replace(old,'provider_safety.retry_wait(_backoff_seconds(attempt))')
    s=block(s,'def _extract(response: dict) -> tuple[dict, dict]:','def _usage(metadata: dict) -> tuple[int, int, int]:','def _extract(response: dict) -> tuple[dict, dict]:\n    return provider_safety.extract(response)')
    s=block(s,'def _usage(metadata: dict) -> tuple[int, int, int]:','def _estimated_eur(','def _usage(metadata: dict) -> tuple[int, int, int]:\n    return provider_safety.usage(metadata)')
    anchor='def component_b(row: dict, a: dict, variant: str = "concise") -> dict:'
    s=one(s,anchor,anchor+'\n    """Account for observed provider responses even if the second call fails."""\n    return provider_safety.call(_component_b_impl, row, a, variant)\n\n\ndef _component_b_impl(row: dict, a: dict, variant: str = "concise") -> dict:')
    s=one(s,'facts = " ".join(_case_facts(row))','facts = " ".join(fact_guard.safe_facts(row) if fact_guard.enabled() else _case_facts(row))')
    s=one(s,'    tool = {\n        "functionDeclarations"', '    if fact_guard.enabled():\n        system += fact_guard.EXTRA_INSTRUCTIONS\n    tool = {\n        "functionDeclarations"')
    s=one(s,'    first_content, first_usage = _extract(first)','    provider_safety.observe(first)\n    first_content, first_usage = _extract(first)')
    s=one(s,'    second_content, second_usage = _extract(second)','    provider_safety.observe(second)\n    second_content, second_usage = _extract(second)')
    s=one(s,'reply = " ".join(p.get("text", "") for p in second_content.get("parts", [])).strip()', 'reply = " ".join(p.get("text", "") for p in second_content.get("parts", []) if not p.get("thought")).strip()')
    s=one(s,'    input1, output1, total1 = _usage(first_usage)','    factual_flags = fact_guard.diagnostics(row, a["label"], reply) if fact_guard.enabled() else []\n    input1, output1, total1 = _usage(first_usage)')
    s=one(s,'"quality_flags": _quality_flags(reply, a),','"quality_flags": sorted(set(_quality_flags(reply, a) + factual_flags)),\n        **({"fact_guard": fact_guard.VERSION, "factual_flags": factual_flags} if fact_guard.enabled() else {}),')
    s=one(s,'        b["error_type"] = type(exc).__name__  # never record API key or provider response\n        b["error_message"] = str(exc)[:180]  # only locally constructed safe errors','        b.update(provider_safety.failure_fields(exc, _estimated_eur))')
    ast.parse(s)
    return s

def env_patch(s):
    if any(k in s for k in ('ENABLE_FACT_GUARD=','GEMINI_TRANSACTION_BUDGET_S=','DRIFT_POLICY=')):raise SystemExit('New settings already present. No writes.')
    return s.rstrip()+'\nENABLE_FACT_GUARD=       # (optional) 1 = candidate v4 prompt and factual warnings; v3 is default\nGEMINI_TRANSACTION_BUDGET_S= # (optional) cooperative total retry budget; 0/unset = original retry policy\nDRIFT_POLICY=            # (optional) joint-psi-bootstrap-v1 = candidate; unset = legacy PSI\n'

def monitor_patch(s):
    s=one(s,'from ops_health import extend_summary, extend_quality\n','from ops_health import extend_summary, extend_quality\nimport joint_drift\n')
    s=one(s,'def drift(reference: pd.DataFrame, current: pd.DataFrame) -> pd.DataFrame:\n    rows = []','def drift(reference: pd.DataFrame, current: pd.DataFrame) -> pd.DataFrame:\n    multiplier, policy = joint_drift.lookup_multiplier(reference, current, floor=PSI_ALERT, noise_multiple=NOISE_MULTIPLE, bins=PSI_BINS)\n    rows = []')
    s=one(s,'threshold = max(PSI_ALERT, NOISE_MULTIPLE * psi_noise(n_ref, n_live))','threshold = multiplier * max(PSI_ALERT, NOISE_MULTIPLE * psi_noise(n_ref, n_live))')
    s=one(s,'"threshold": round(threshold, 3),\n                     "alert":','"threshold": round(threshold, 3), "policy": policy,\n                     "alert":')
    s=one(s,'columns=["feature", "psi", "threshold", "alert"]','columns=["feature", "psi", "threshold", "alert", "policy"]')
    # Review-share alert must not be disabled by an absent drift reference.
    s=one(s,'        if float(window["review"].mean()) > REVIEW_RATE_ALERT:\n            fired.append(f"Staff-review rate {window[\'review\'].mean():.0%} exceeds {REVIEW_RATE_ALERT:.0%}.")','    if len(window) >= MIN_WINDOW and float(window["review"].mean()) > REVIEW_RATE_ALERT:\n        fired.append(f"Staff-review rate {window[\'review\'].mean():.0%} exceeds {REVIEW_RATE_ALERT:.0%}.")')
    ast.parse(s);return s

def app_patch(s):
    s=one(s,'    if reference is None:\n        alert = "### Reference unavailable\\nGenerate and commit the reference features using the setup guide."\n    elif fired:', '    if reference is None:\n        alert = "### Reference unavailable\\nGenerate and commit the reference features using the setup guide."\n        if fired:\n            alert += "\\n\\n**Other operational alerts**\\n" + "\\n".join(f"- {message}" for message in fired)\n    elif fired:')
    s=one(s,'Population Stability Index (PSI) compares recent request features with the saved reference. An alert is a signal to investigate, not proof of model failure.', 'Population Stability Index (PSI) compares recent request features with the saved reference. The policy column identifies legacy or calibrated thresholds and fallback. An alert is a signal to investigate, not proof of model failure.')
    ast.parse(s);return s

def workflow_patch(s):
    return one(s,'      - run: uv run python main.py drift-demo\n','      - run: uv run python main.py drift-demo\n      - run: uv run python tools/check_app_http.py\n')

def contribution_patch(s):
    if '| Gonzalo | GDominguez13 |' in s:raise SystemExit('Contribution member already recorded. Review manually; no writes.')
    s=one(s,'| | | |\n| | | |\n| | | |','| Gonzalo | GDominguez13 | Application integration and UI, reproducibility, monitoring and release QA (AI-assisted development) |\n| | | |\n| | | |')
    return s.rstrip()+"\n| 2026-11-30 | Gonzalo | Integrated and published AI-assisted application and monitoring UI improvements (PRs #7 and #8). |\n| 2026-11-30 | Gonzalo | Integrated and ran the comparative v2/v3 audit, drift stress study and operational reliability improvements (PR #10); verified the official normal/shifted drift demo. |\n| 2026-11-30 | Gonzalo | Integrated and ran the deterministic template comparator and financial sensitivity analysis (PR #11); preserved the historical v3 human labels. |\n| 2026-12-01 | Gonzalo | Integrated AI-assisted scoped bandit observability, 240,000-decision simulation, synthetic routing invariants and automated verification (PR #12); ran all 36 offline tests and release checks successfully. |\n"

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--apply',action='store_true');a=p.parse_args()
    transformations={'pipeline.py':pipeline_patch,'monitor.py':monitor_patch,'app.py':app_patch,'.env.example':env_patch,'.github/workflows/offline-tests.yml':workflow_patch,'CONTRIBUTIONS.md':contribution_patch}
    files={name:((ROOT/name).read_text(),fn) for name,fn in transformations.items()}
    new={name:fn(old) for name,(old,fn) in files.items()}
    for name,value in new.items():
        if a.apply:(ROOT/name).write_text(value)
        else:print(''.join(difflib.unified_diff(files[name][0].splitlines(True),value.splitlines(True),fromfile=name,tofile=name)))
    print('Applied quality candidate, provider accounting and optional joint drift policy.' if a.apply else 'Preview only; use --apply to install.')
if __name__=='__main__':main()
