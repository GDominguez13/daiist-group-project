"""Optional integration of the candidate guard into the shared pipeline.
Run ONLY after team approves policy and prompt-v3 merge is resolved.
Default is preview; --apply changes exactly the inspected run() anchors.
"""
import argparse, ast, difflib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]

def patch(source):
    start=source.index('def run(raw_input: str) -> dict:')
    head,tail=source[:start],source[start:]
    old='    a = component_a(row)\n    variant = choose_prompt_variant()'
    new='    from routing_guard import apply_guard\n    a = apply_guard(row, component_a(row))\n    variant = choose_prompt_variant()'
    version_old='"prompt_variant": variant, "bandit": "epsilon-greedy-v1"'
    version_new='"routing_policy": a["routing_policy"], "prompt_variant": variant, "bandit": "epsilon-greedy-v1"'
    if tail.count(old)!=1 or tail.count(version_old)!=1:
        raise ValueError('Expected run() anchors not found exactly once; no change made. Review pipeline.py manually.')
    patched=head+tail.replace(old,new,1).replace(version_old,version_new,1)
    ast.parse(patched)
    return patched

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--apply',action='store_true');args=p.parse_args()
    path=ROOT/'pipeline.py';old=path.read_text(encoding='utf-8');new=patch(old)
    print(''.join(difflib.unified_diff(old.splitlines(True),new.splitlines(True),fromfile='pipeline.py (before)',tofile='pipeline.py (candidate)')))
    if args.apply:
        path.write_text(new,encoding='utf-8');print('Applied. Run unit tests, official checker and a NEW live evaluation. Do not reuse previous Gemini drafts as hybrid evidence.')
    else:print('Preview only. No changes written.')
if __name__=='__main__':main()
