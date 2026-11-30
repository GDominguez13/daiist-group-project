"""Anchor-checked upgrade of current ParcelPilot. Preview by default.
No change to the v3 prompts, routing, grading contracts or existing logs.
"""
from pathlib import Path
import argparse, difflib, ast
ROOT=Path(__file__).resolve().parents[1]

def replace(text,old,new,path):
    if text.count(old)!=1: raise ValueError(f'{path}: expected exactly one matching anchor: {old[:80]!r}')
    return text.replace(old,new,1)

def changes(root):
    paths=['pipeline.py','monitor.py','app.py','tests/test_smoke.py']
    before={p:(root/p).read_text(encoding='utf-8') for p in paths}
    after=dict(before)
    p='pipeline.py'; s=before[p]
    start=s.index('def choose_prompt_variant() -> str:'); end=s.index('\nGEMINI_MODEL =',start)
    old=s[start:end]
    if 'rng = random.SystemRandom()' not in old or 'logbook.load()' not in old or 'epsilon-greedy-v2-scoped' in s:raise ValueError('pipeline.py: unexpected prior bandit implementation')
    new='''def bandit_scope() -> dict:
    return {"component_a": f"{MODEL_VERSION}+{ROUTING_VERSION}",
            "component_b": f"{os.environ.get('GEMINI_MODEL', GEMINI_MODEL)}/{PROMPT_VERSION}"}


def choose_prompt_decision() -> dict:
    from bandit_policy import select
    enabled = os.environ.get("ENABLE_BANDIT", "0") == "1"
    records, source = [], "disabled"
    if enabled:
        try:
            import logbook
            records = logbook.load().to_dict(orient="records")
            source = "logs"
        except Exception:
            source = "unavailable"
    return select(records, bandit_scope(), enabled=enabled,
                  epsilon=BANDIT_EPSILON, rng=random.SystemRandom(), source=source)


def choose_prompt_variant() -> str:
    """Compatibility helper; the pipeline records the full decision instead."""
    return choose_prompt_decision()["selected"]
'''
    s=s[:start]+new+s[end:]
    s=replace(s,'    variant = choose_prompt_variant()\n','    decision = choose_prompt_decision()\n    variant = decision["selected"]\n',p)
    s=replace(s,'"prompt_variant": variant, "bandit": "epsilon-greedy-v1" if os.environ.get("ENABLE_BANDIT") == "1" else "off"},','"prompt_variant": variant, "bandit": decision["policy_version"]},\n        **({"bandit_decision": decision} if decision["policy_version"] != "off" else {}),',p)
    after[p]=s
    p='monitor.py';s=before[p];start=s.index('def prompt_feedback(logs: pd.DataFrame) -> pd.DataFrame:')
    if 'smoothed_bandit_reward' not in s[start:]:raise ValueError('monitor.py: unexpected prompt_feedback')
    s=s[:start]+'''def prompt_feedback(logs: pd.DataFrame) -> pd.DataFrame:
    """Exactly the same version scope and reward calculation as selection."""
    from bandit_policy import summarize, VARIANTS
    import pipeline
    counts, greedy = summarize(logs.to_dict(orient="records"), pipeline.bandit_scope())
    return pd.DataFrame([{
        "prompt_variant": v, "live_requests": counts[v]["live"],
        "rated_requests": counts[v]["rated"],
        "thumbs_up_share": (round(counts[v]["positive"] / counts[v]["rated"], 3)
                            if counts[v]["rated"] else float("nan")),
        "smoothed_bandit_reward": round(counts[v]["score"], 3),
        "greedy_preference": v == greedy,
    } for v in VARIANTS])
''';after[p]=s
    p='app.py';s=before[p]
    s=replace(s,'    flags = b.get("quality_flags", [])\n','''    policy = record.get("bandit_decision", {})
    if policy.get("policy_version") not in (None, "off"):
        status += (f"\\n\\n**Adaptive style:** {policy['selected']} ({policy['strategy']}); "
                   f"current preference: {policy['greedy']}. "
                   f"Eligible ratings: {sum(c['rated'] for c in policy['counts'].values())}; "
                   f"feedback source: {policy['source']}.")
    flags = b.get("quality_flags", [])
''',p)
    s=replace(s,'    return decision,reply,metrics,raw,a,status,rid,"Rate the latest draft after checking it."','''    eligible = mode == "gemini_agent"
    feedback_text = "Rate the latest live draft after checking it." if eligible else "Feedback disabled for non-live replies."
    return decision,reply,metrics,raw,a,status,rid if eligible else "",feedback_text''',p)
    # Input events (not programmatic updates) invalidate the previous draft and rating ID.
    s=replace(s,'        run_button.click(run_form,inputs,[decision,reply,metrics,assessed,out_a,status,rid,feedback],api_name=False)','''        def clear_assessment():
            return EMPTY,"","","",None,"","","Assess the edited case before rating."
        for field in inputs:
            field.input(clear_assessment, inputs=None, outputs=[decision,reply,metrics,assessed,out_a,status,rid,feedback],api_name=False)
        run_button.click(run_form,inputs,[decision,reply,metrics,assessed,out_a,status,rid,feedback],api_name=False)''',p)
    # API uses separate hidden outputs, keeping browser assessment / ID unaffected.
    s=replace(s,'        api_button.click(on_run,api_input,[out_a,reply,status,rid],api_name="run")','''        api_route=gr.JSON(visible=False)
        api_reply=gr.Textbox(visible=False)
        api_status=gr.Markdown(visible=False)
        api_id=gr.Textbox(visible=False)
        api_button.click(on_run,api_input,[api_route,api_reply,api_status,api_id],api_name="run")''',p)
    s=replace(s,'            gr.Markdown("Ratings may be biased; a reward score alone does not establish improved quality.")','''            gr.Markdown("Reward scores use live replies from the current model, prompt and routing version only. The greedy preference is the highest smoothed score; 10% of enabled selections explore. Ratings may be biased and do not establish correctness.")''',p)
    after[p]=s
    p='tests/test_smoke.py';s=before[p]
    s=replace(s,'"versions": {"prompt_variant": "concise"},','"versions": {**pipeline.bandit_scope(), "prompt_variant": "concise"},',p)
    s=replace(s,'with patch.dict(os.environ, {"DEMO_MODE": "1"}):\n            record = pipeline.run(pipeline.EXAMPLE)','with patch.dict(os.environ, {"DEMO_MODE": "1", "ENABLE_BANDIT": "0"}):\n            record = pipeline.run(pipeline.EXAMPLE)',p)
    after[p]=s
    for p,s in after.items():ast.parse(s,filename=p)
    return before,after

def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--apply',action='store_true');args=parser.parse_args()
    before,after=changes(ROOT)
    if not args.apply:
        for p in before: print(''.join(difflib.unified_diff(before[p].splitlines(True),after[p].splitlines(True),fromfile=p,tofile=p)))
        print('Preview only. Use --apply to write all four files.')
    else:
        for p in before:(ROOT/p).write_text(after[p],encoding='utf-8')
        print('Applied bandit telemetry, scoped rewards, UI feedback protections and compatibility test update.')
if __name__=='__main__':main()
