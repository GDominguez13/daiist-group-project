"""Install presentation-only workspace on exact audited app.py. Does not edit REPORT.md."""
from pathlib import Path
import argparse, ast, hashlib, re
ROOT=Path(__file__).resolve().parents[1]
BASE='537bbfd6c168a77f5a0f681bb26c1600bfa2c91f'

def blob(data):return hashlib.sha1(f'blob {len(data)}\0'.encode()+data).hexdigest()

def patch(source):
    start='with gr.Blocks(title=TITLE) as demo:'
    stop='if __name__ == "__main__":'
    if source.count(start)!=1 or source.count(stop)!=1:raise ValueError('App layout anchors differ')
    prefix=source[:source.index(start)];suffix=source[source.index(stop):]
    new='''from support_workspace import build_workspace, WORKSPACE_CSS
CSS += WORKSPACE_CSS

demo = build_workspace(
    title=TITLE, run_form=run_form, on_run=on_run, on_feedback=on_feedback,
    flow_strip=flow_strip, monitor=monitor, logbook=logbook,
    review_reason_counts=review_reason_counts,
    live_enabled=bool(os.environ.get("GEMINI_API_KEY")) and os.environ.get("DEMO_MODE") != "1",
)

'''
    old='gr.themes.Soft(primary_hue="blue",neutral_hue="slate")'
    if suffix.count(old)!=1:raise ValueError('Launch theme anchor differs')
    suffix=suffix.replace(old,'gr.themes.Base(primary_hue="blue",neutral_hue="slate",font=["system-ui","sans-serif"])')
    out=prefix+new+suffix
    ast.parse(out)
    return out

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--apply',action='store_true');a=p.parse_args()
    target=ROOT/'app.py';raw=target.read_bytes()
    if blob(raw)!=BASE:raise SystemExit('app.py differs from audited PR #21. No edits made; reconcile with latest source.')
    out=patch(raw.decode('utf-8'));ast.parse((ROOT/'support_workspace.py').read_text())
    if not a.apply:print('Preview: exact audited source matched; layout and theme only. Add --apply to write.');return
    target.write_text(out,encoding='utf-8');print('Workspace installed. Existing service, model, feedback and monitoring calculations preserved.')
if __name__=='__main__':main()
