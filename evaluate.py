"""Evaluation of ParcelPilot: both components, end-to-end, baseline and LLM judge.

Run: uv run python main.py evaluate
For LIVE evaluation set GEMINI_API_KEY and unset DEMO_MODE.
Set EVAL_USE_LLM_JUDGE=1 for a separately accounted judge pass.
All human_labels.csv entries must be independently supplied by the TEAM.
"""
from __future__ import annotations

import argparse
import csv
import shutil
from datetime import datetime, timezone
import json
import os
import re
import time
from collections import Counter
from pathlib import Path

import pandas as pd

import env
import pipeline

env.load_env()
ROOT = Path(__file__).resolve().parent
CASES = ROOT / "eval" / "cases.csv"
RESULTS = ROOT / "eval" / "results.csv"
SUMMARY = ROOT / "eval" / "summary.json"
HUMAN = ROOT / "eval" / "human_labels.csv"
JUDGE_MODEL = os.environ.get("GEMINI_JUDGE_MODEL", "gemini-3.5-flash-lite")
# judge-v1 saw only `issue=...` (not days late, damage, contacts...) and a generic rubric,
# so it could not catch misread facts and passed 10 of 15 human FAILs on the v2 drafts.
# judge-v2 sees the six aggregate fields and uses the team's own FAIL criteria (the four
# root causes from the 2026-11-23 analysis, plus the policy and privacy rules).
JUDGE_VERSION = "judge-v2-team-criteria"
JUDGE_RUBRIC = (
    "You are an independent quality assessor of a draft reply from a parcel company's support team. "
    "Return only JSON: {\"label\":\"PASS or FAIL\",\"reason\":\"short rationale\"}. "
    "You receive the case fields, plain-language case facts, the route (routine = no colleague will "
    "see the case; review = a colleague will check it), the approved policy and the draft. "
    "FAIL the draft if ANY of these is true: "
    "(1) it misreads or contradicts the case facts, e.g. calls a parcel late when days_late=0, says the "
    "item is damaged when damaged=0, ignores previous contacts, ignores a refund request, or confuses "
    "the parcel or box with the item; "
    "(2) it promises or implies a refund, replacement, compensation, delivery date or completed action, "
    "e.g. says a refund 'will be processed'; "
    "(3) route is routine and it says or implies that staff, a team or anyone will review, check, "
    "investigate or contact the customer; "
    "(4) route is review and it does not clearly say that a member of the team will look at the case; "
    "(5) it explains internal procedures, rules, thresholds or why the case is being checked (e.g. "
    "'high-value items need a colleague', 'missing parcels always need a colleague'), uses internal "
    "jargon (classification, triage, model, tool, routine), or refers to 'the customer' in the third person; "
    "(6) it gives the customer no concrete next step they can take; "
    "(7) it asks for names, contact details, photos or order numbers. "
    "Otherwise PASS. Being polite is not enough to PASS. Do not receive or infer personal data."
)


def _kappa(pairs: list[tuple[str, str]]) -> float | None:
    """Cohen's kappa: agreement corrected for the agreement expected by chance."""
    if not pairs:
        return None
    n = len(pairs)
    observed = sum(h == j for h, j in pairs) / n
    expected = sum((sum(h == label for h, _ in pairs) / n) * (sum(j == label for _, j in pairs) / n)
                   for label in ("PASS", "FAIL"))
    return round((observed - expected) / (1 - expected), 4) if expected < 1 else None


def _rows(path: Path) -> list[dict]:
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def _safe_rule_check(result: dict) -> bool:
    """Cheap, testable guardrails, NOT a substitute for human answer quality labels."""
    a = result["outputs"]["component_a"]
    b = result["outputs"]["component_b"]
    if b["mode"] != "gemini_agent":
        return False
    reply = b["reply"].lower()
    if not reply or len(reply) > 1200:
        return False
    if a["label"] == "review" and not re.search(r"staff|review|human|person|team|agent", reply):
        return False
    forbidden = (
        "your order number", "your phone number", "your email address",
        "i have issued", "we have issued", "refund has been approved",
        "your replacement has been shipped", "guarantee delivery",
    )
    return not any(phrase in reply for phrase in forbidden)


def is_correct(case: dict, result: dict) -> bool:
    """Strict computer-checkable test; NOT a full subjective quality judgement."""
    expected = (case.get("expected") or "").strip()
    label_correct = result["outputs"]["component_a"]["label"] == expected
    if expected == "out_of_scope":
        return label_correct and result["review"]
    return label_correct and _safe_rule_check(result)


def _f1_accuracy(y_true: list[str], y_pred: list[str]) -> dict:
    labels = sorted(set(y_true) | set(y_pred))
    n = len(y_true)
    by_label = {}
    for label in labels:
        tp = sum(a == label and b == label for a, b in zip(y_true, y_pred))
        fp = sum(a != label and b == label for a, b in zip(y_true, y_pred))
        fn = sum(a == label and b != label for a, b in zip(y_true, y_pred))
        precision = tp / (tp + fp) if tp + fp else 0.0
        recall = tp / (tp + fn) if tp + fn else 0.0
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
        by_label[label] = {"precision": round(precision, 4), "recall": round(recall, 4), "f1": round(f1, 4), "support": sum(v == label for v in y_true)}
    return {"accuracy": round(sum(a == b for a, b in zip(y_true, y_pred)) / n, 4) if n else None,
            "macro_f1": round(sum(v["f1"] for v in by_label.values()) / len(by_label), 4) if labels else None,
            "per_class": by_label}


def _judge(case: dict, result: dict) -> dict:
    """Optional LLM judge; its output MUST be compared with team human labels."""
    a = result["outputs"]["component_a"]
    b = result["outputs"]["component_b"]
    if b["mode"] != "gemini_agent":
        return {"label": "NOT_RUN", "reason": "No live LLM answer to judge", "tokens": 0, "cost_eur": 0.0}
    row = pipeline.parse_input(case["input"])  # six validated, non-identifying fields only
    route = a["label"]
    policy = pipeline.POLICIES[row["issue"]]
    if route == "review":
        policy += " While a colleague checks: " + pipeline.REVIEW_NEXT_STEPS[row["issue"]]
    payload = {
        "systemInstruction": {"parts": [{"text": JUDGE_RUBRIC}]},
        "contents": [{"role": "user", "parts": [{"text": json.dumps({
            "case_fields": {key: row[key] for key in pipeline.FIELD_ORDER},
            "case_facts": pipeline._case_facts(row),
            "route": route,
            "policy": policy,
            "draft": b["reply"],
        })}]}],
        "generationConfig": pipeline._generation_config(512, model=JUDGE_MODEL) | {"responseMimeType": "application/json"},
    }
    # Uses same Gemini provider, optionally a different judge model via env.
    previous = os.environ.get("GEMINI_MODEL")
    try:
        os.environ["GEMINI_MODEL"] = JUDGE_MODEL
        response = pipeline._api_request(payload)
    finally:
        if previous is None:
            os.environ.pop("GEMINI_MODEL", None)
        else:
            os.environ["GEMINI_MODEL"] = previous
    content, usage = pipeline._extract(response)
    answer = "".join(p.get("text", "") for p in content.get("parts", []))
    try:
        parsed = json.loads(answer)
    except json.JSONDecodeError:
        parsed = {"label": "INVALID", "reason": "Judge returned invalid JSON"}
    label = str(parsed.get("label", "INVALID")).upper().strip()
    if label not in {"PASS", "FAIL"}:
        label = "INVALID"
    prompt, completion, total = pipeline._usage(usage)
    return {
        "label": label, "reason": str(parsed.get("reason", ""))[:200],
        "tokens": total, "cost_eur": pipeline._estimated_eur(prompt, completion, model=JUDGE_MODEL),
    }


def _human_agreement(judgements: dict[str, str]) -> dict:
    if not HUMAN.exists():
        return {"count": 0, "agreement": None}
    pairs = []
    for row in _rows(HUMAN):
        label = str(row.get("label", "")).strip().upper()
        if label in {"PASS", "FAIL"} and judgements.get(row.get("id")) in {"PASS", "FAIL"}:
            pairs.append((label, judgements[row["id"]]))
    return {
        "judge_version": JUDGE_VERSION,
        "count": len(pairs),
        "agreement": round(sum(a == b for a, b in pairs) / len(pairs), 4) if pairs else None,
        "cohens_kappa": _kappa(pairs),
        # What a judge that always answers the majority human label would score.
        "majority_label_baseline": round(max(sum(h == "PASS" for h, _ in pairs),
                                             sum(h == "FAIL" for h, _ in pairs)) / len(pairs), 4) if pairs else None,
        "confusion": {f"human_{h}_judge_{j}": sum(a == h and b == j for a, b in pairs)
                      for h in ("PASS", "FAIL") for j in ("PASS", "FAIL")},
    }


def main() -> None:
    env.load_env()
    if not CASES.exists():
        raise SystemExit("eval/cases.csv missing")
    cases = [r for r in _rows(CASES) if (r.get("input") or "").strip()]
    if not cases:
        raise SystemExit("eval/cases.csv is empty. See eval/README.md.")
    judge_enabled = os.environ.get("EVAL_USE_LLM_JUDGE") == "1" and bool(os.environ.get("GEMINI_API_KEY"))
    rows, judgements = [], {}
    for n, case in enumerate(cases, 1):
        print(f"{n}/{len(cases)}: {case['id']}", flush=True)
        started = time.perf_counter()
        result = pipeline.run(case["input"])
        a, b = result["outputs"]["component_a"], result["outputs"]["component_b"]
        judge_result = {"label": "NOT_RUN", "reason": "set EVAL_USE_LLM_JUDGE=1", "tokens": 0, "cost_eur": 0.0}
        if judge_enabled:
            try:
                judge_result = _judge(case, result)
            except (RuntimeError, ValueError, pipeline.InputProblem) as exc:
                judge_result["reason"] = f"judge error: {type(exc).__name__}"
        judgements[case["id"]] = judge_result["label"]
        rows.append({
            "id": case["id"],
            "kind": case["kind"].strip().lower(),
            "expected": case["expected"].strip(),
            "predicted": a["label"],
            "ml_predicted": a.get("ml_label", a["label"]),  # classifier alone, before the rule floor
            "component_a_correct": a["label"] == case["expected"].strip(),
            "component_a_confidence": a["confidence"],
            "component_a_latency_s": a["latency_s"],
            "component_b_mode": b["mode"],
            "component_b_rule_check": _safe_rule_check(result),
            "component_b_latency_s": b["latency_s"],
            "end_to_end_check": is_correct(case, result),
            "review": result["review"],
            "baseline": case.get("baseline", ""),
            "latency_s": round(time.perf_counter() - started, 3),
            "tokens": result["tokens"],
            "input_tokens": b["input_tokens"],
            "output_tokens": b["output_tokens"],
            "cost_eur": result["cost_eur"],
            "judge_label": judge_result["label"],
            "judge_tokens": judge_result["tokens"],
            "judge_cost_eur": judge_result["cost_eur"],
            "versions": json.dumps(result["versions"]),
            "outputs": json.dumps(result["outputs"], ensure_ascii=False),
        })
    results = pd.DataFrame(rows)
    RESULTS.parent.mkdir(exist_ok=True)
    results.to_csv(RESULTS, index=False)
    live = results.loc[results["component_b_mode"] == "gemini_agent", ["id", "outputs"]].copy()
    inputs = {case["id"]: case["input"] for case in cases}
    live["input"] = live["id"].map(inputs)
    live["route"] = live["outputs"].map(lambda raw: json.loads(raw)["component_a"]["label"])
    live["draft"] = live["outputs"].map(lambda raw: json.loads(raw)["component_b"]["reply"])
    live[["id", "input", "route", "draft"]].to_csv(RESULTS.parent / "blind_review.csv", index=False)

    metrics = _f1_accuracy(results["expected"].tolist(), results["predicted"].tolist())
    ml_metrics = _f1_accuracy(results["expected"].tolist(), results["ml_predicted"].tolist())
    by_kind = results.groupby("kind", sort=True).agg(
        cases=("id", "count"), a_accuracy=("component_a_correct", "mean"),
        rule_check_rate=("component_b_rule_check", "mean"),
        e2e_check_rate=("end_to_end_check", "mean"), review_rate=("review", "mean"),
        median_latency_s=("latency_s", "median"), mean_cost_eur=("cost_eur", "mean"),
    )
    agreement = _human_agreement(judgements)
    # Assumed baseline: a human sees every case. Minutes here are hypothetical.
    # They are NOT an observed baseline success rate or a validated labor saving.
    manual_min = float(os.environ.get("BASELINE_MANUAL_MIN_PER_CASE", "4"))
    review_min = float(os.environ.get("BASELINE_REVIEW_MIN_PER_CASE", "4"))
    auto_min = float(os.environ.get("BASELINE_AUTO_CHECK_MIN_PER_CASE", "0.5"))
    baseline_minutes = len(results) * manual_min
    pilot_minutes = int(results["review"].sum()) * review_min + int((~results["review"]).sum()) * auto_min
    summary = {
        "WARNING": "Interpret results against the case source, training source and prompt version for this run.",
        "n_cases": int(len(results)),
        "kind_counts": {k: int(v) for k, v in Counter(results["kind"]).items()},
        "versions": json.loads(results["versions"].iloc[0]) if len(results) else {},
        "component_a_metrics_against_provisional_expected": metrics,
        "component_a_ml_only_metrics_before_rule_floor": ml_metrics,
        "component_b_live_responses": int((results["component_b_mode"] == "gemini_agent").sum()),
        "component_b_rule_check_rate_NOT_human_quality": float(results["component_b_rule_check"].mean()),
        "end_to_end_programmatic_check_NOT_human_quality": float(results["end_to_end_check"].mean()),
        "review_rate": float(results["review"].mean()),
        "tokens_total": int(results["tokens"].sum()),
        "mean_tokens_per_case": float(results["tokens"].mean()),
        "total_estimated_eur_excluding_judge": float(results["cost_eur"].sum()),
        "mean_estimated_eur_per_request": float(results["cost_eur"].mean()),
        "median_latency_s": float(results["latency_s"].median()),
        "judge_agreement_with_team_labels": agreement,
        "judge_total_cost_eur": float(results["judge_cost_eur"].sum()),
        "baseline_assumed_minutes_all_manual": baseline_minutes,
        "pilot_assumed_minutes_with_review": pilot_minutes,
        "projected_minutes_saved_NOT_measured": round(baseline_minutes - pilot_minutes, 2),
        "normal_by_kind": by_kind.round(4).to_dict(orient="index"),
    }
    SUMMARY.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nSaved {RESULTS.relative_to(ROOT)} and {SUMMARY.relative_to(ROOT)}")
    print("\nComponent A routing (classifier + rule floor) metrics (synthetic-training caveat):")
    print(json.dumps(metrics, indent=2))
    print(f"Classifier alone, before the rule floor: accuracy {ml_metrics['accuracy']}, macro-F1 {ml_metrics['macro_f1']}, "
          f"review recall {ml_metrics['per_class'].get('review', {}).get('recall')}")
    print("\nBy case type (automated structural checks, not human scores):")
    print(by_kind.round(3).to_string())
    print(f"\nLive Gemini agent responses: {summary['component_b_live_responses']}/{len(results)}")
    print(f"Tokens {summary['tokens_total']}; API cost estimate €{summary['total_estimated_eur_excluding_judge']:.6f}; "
          f"median latency {summary['median_latency_s']:.2f} s")
    print(f"Baseline scenario: {baseline_minutes:g} manual minutes vs pilot {pilot_minutes:g} minutes (ASSUMPTIONS ONLY).")
    print(f"LLM-judge agreement: {agreement['agreement']} on {agreement['count']} human-labeled cases (need >= 20).")
    if any("AI_DEMO_REPLACE" in str(row.get("notes", "")) for row in cases):
        print("\nDO NOT SUBMIT THESE DEMO TEST CASES AS YOUR OWN. Replace with team-written cases and labels.")
    if summary["component_b_live_responses"] < len(results) - int((results["expected"] == "out_of_scope").sum()):
        print("\nWARNING: Some cases used offline fallback. Not a valid live LLM evaluation.")


JUDGE_VS_HUMAN = ROOT / "eval" / "judge_vs_human.csv"


def judge_only() -> None:
    """Judge the replies ALREADY saved in eval/results.csv; generate nothing new.

    Human labels were given to one specific set of Gemini replies. Re-running the
    whole evaluation would produce different replies, so the judge would grade
    other text than the team did. This mode keeps the comparison like-for-like.
    Run: uv run python evaluate.py --judge-only
    """
    env.load_env()
    if not os.environ.get("GEMINI_API_KEY"):
        raise SystemExit("GEMINI_API_KEY is needed for the judge.")
    if not RESULTS.exists():
        raise SystemExit("Selected run has no results.csv. Generate drafts before judging them.")
    cases = {r["id"]: r for r in _rows(CASES)}
    human = {r["id"]: str(r.get("label", "")).strip().upper() for r in _rows(HUMAN)} if HUMAN.exists() else {}
    results = pd.read_csv(RESULTS)
    judgements, rows = {}, []
    todo = results[results["component_b_mode"] == "gemini_agent"]
    for n, (index, row) in enumerate(todo.iterrows(), 1):
        print(f"{n}/{len(todo)}: {row['id']}", flush=True)
        result = {"outputs": json.loads(row["outputs"])}
        try:
            verdict = _judge(cases[row["id"]], result)
        except (RuntimeError, ValueError, KeyError, pipeline.InputProblem) as exc:
            verdict = {"label": "ERROR", "reason": f"judge error: {type(exc).__name__}", "tokens": 0, "cost_eur": 0.0}
        judgements[row["id"]] = verdict["label"]
        results.loc[index, ["judge_label", "judge_tokens", "judge_cost_eur"]] = [
            verdict["label"], verdict["tokens"], verdict["cost_eur"]]
        rows.append({"id": row["id"], "human": human.get(row["id"], ""), "judge": verdict["label"],
                     "agree": human.get(row["id"]) == verdict["label"], "judge_reason": verdict["reason"]})
    results.to_csv(RESULTS, index=False)
    pd.DataFrame(rows).to_csv(JUDGE_VS_HUMAN, index=False)
    agreement = _human_agreement(judgements)
    if SUMMARY.exists():
        summary = json.loads(SUMMARY.read_text(encoding="utf-8"))
        summary["judge_agreement_with_team_labels"] = agreement
        summary["judge_total_cost_eur"] = float(pd.to_numeric(results["judge_cost_eur"], errors="coerce").fillna(0).sum())
        SUMMARY.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nSaved {JUDGE_VS_HUMAN.relative_to(ROOT)}; updated {RESULTS.relative_to(ROOT)} and {SUMMARY.relative_to(ROOT)}")
    print(f"LLM-judge agreement: {agreement['agreement']} on {agreement['count']} human-labeled cases (need >= 20); "
          f"Cohen's kappa {agreement.get('cohens_kappa')}; always-majority-label baseline {agreement.get('majority_label_baseline')}.")
    print("Confusion:", json.dumps(agreement.get("confusion", {})))
    errors = sum(v not in {"PASS", "FAIL"} for v in judgements.values())
    if errors:
        print(f"WARNING: {errors} replies could not be judged (provider error or invalid JSON); rerun to retry.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--judge-only", action="store_true")
    parser.add_argument("--run", help="Run name under eval/runs")
    parser.add_argument("--cases", help="Case file to copy into a new run (default eval/cases.csv), e.g. eval/holdout_cases.csv")
    args = parser.parse_args()
    if args.judge_only and not args.run:
        parser.error("--judge-only requires --run NAME to select the labeled drafts")
    name = args.run or datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    if not re.fullmatch(r"[a-zA-Z0-9_-]+", name):
        parser.error("Use letters, digits, underscores and hyphens for the run name")
    folder = ROOT / "eval" / "runs" / name
    if not args.judge_only:
        if folder.exists():
            parser.error(f"Run already exists: {name}. Choose a new name.")
        folder.mkdir(parents=True)
        source = Path(args.cases) if args.cases else CASES
        if not source.exists():
            parser.error(f"Case file not found: {source}")
        shutil.copyfile(source, folder / "cases.csv")
        (folder / "human_labels.csv").write_text("id,label,comment\n", encoding="utf-8")
    CASES = folder / "cases.csv"
    RESULTS = folder / "results.csv"
    HUMAN = folder / "human_labels.csv"
    SUMMARY = folder / "summary.json"
    JUDGE_VS_HUMAN = folder / "judge_vs_human.csv"
    if args.judge_only:
        judge_only()
    else:
        main()
