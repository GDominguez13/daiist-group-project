"""Guarded, opt-in post-draft safeguard for the exact audited pipeline.
Default preview; --apply changes two files. No prompt, routing thresholds,
provider retries, logging contract or historical evidence changes.
"""
import argparse, difflib, hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
EXPECTED={'pipeline.py':'33b4e5223681cff9d9a4aa3cb3c2575374332085','.env.example':'a8738a492b69d8e9f6d99aa04b86a51ac5297d2d'}
def blob(data):return hashlib.sha1(f'blob {len(data)}\0'.encode()+data).hexdigest()
def once(text,before,after):
    if text.count(before)!=1:raise ValueError('Expected exactly one matching line: '+before)
    return text.replace(before,after,1)
def patch_pipeline(s):
    s=once(s,'def active_prompt_version() -> str:\n    return fact_guard.CANDIDATE_PROMPT if fact_guard.enabled() else PROMPT_VERSION', '''def post_draft_guard_enabled() -> bool:
    """Independent opt-in factual verification; preserves the v3 prompt."""
    return os.environ.get("ENABLE_POST_DRAFT_GUARD", "0") == "1"


def active_prompt_version() -> str:
    if fact_guard.enabled():
        return fact_guard.CANDIDATE_PROMPT
    if post_draft_guard_enabled():
        # Component-B version includes the safeguard so feedback never mixes
        # this candidate with the historical unguarded v3 configuration.
        return PROMPT_VERSION + "+" + fact_guard.VERSION
    return PROMPT_VERSION''')
    s=once(s,'    factual_flags = fact_guard.diagnostics(row, a["label"], reply) if fact_guard.enabled() else []','    guard_active = fact_guard.enabled() or post_draft_guard_enabled()\n    factual_flags = fact_guard.diagnostics(row, a["label"], reply) if guard_active else []')
    s=once(s,'**({"fact_guard": fact_guard.VERSION, "factual_flags": factual_flags} if fact_guard.enabled() else {}),','**({"fact_guard": fact_guard.VERSION, "factual_flags": factual_flags,\n            "fact_guard_mode": "prompt_and_postcheck" if fact_guard.enabled() else "postcheck_only"} if guard_active else {}),')
    return s
def patch_env(s):
    return once(s,'ENABLE_FACT_GUARD=       # (optional) 1 = candidate v4 prompt and factual warnings; v3 is default','ENABLE_FACT_GUARD=       # (optional) 1 = candidate v4 prompt and factual warnings; v3 is default\nENABLE_POST_DRAFT_GUARD= # (optional) 1 = v3 prompt with factual warnings only; default off; evaluate before enabling')
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--apply',action='store_true');a=p.parse_args();changed={}
    for name,h in EXPECTED.items():
        path=ROOT/name;data=path.read_bytes()
        if blob(data)!=h:raise SystemExit(f'STOP: {name} has changed since audit. Do not overwrite it. Expected Git blob {h}, got {blob(data)}.')
        old=data.decode();new=patch_pipeline(old) if name=='pipeline.py' else patch_env(old)
        changed[path]=new
        print(''.join(difflib.unified_diff(old.splitlines(True),new.splitlines(True),fromfile='a/'+name,tofile='b/'+name)))
    if a.apply:
        for path,new in changed.items():path.write_bytes(new.encode())
        print('Applied opt-in guard-only candidate. Default remains historical v3. Do not enable on Render before testing and team approval.')
    else:print('Preview only. Use --apply to write the two files.')
if __name__=='__main__':main()
