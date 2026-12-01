"""Refine the previously installed workspace; guard exact source, never touch backend or report."""
from pathlib import Path
import argparse, ast, hashlib
ROOT=Path(__file__).resolve().parents[1]
BASE='584567ed37bf6f1641fe00305cfae20688b50ef5'
def blob(b):return hashlib.sha1(f'blob {len(b)}\0'.encode()+b).hexdigest()
def patch(s):
    def rep(a,b):
        nonlocal s
        if s.count(a)!=1:raise ValueError('Unexpected workspace anchor: '+a[:100])
        s=s.replace(a,b,1)
    rep('import pandas as pd','import pandas as pd\nfrom workspace_trends import trend_data')
    rep('Load a fictional message or enter the six case facts. Generate a recommended handling decision and a policy-based draft.','Enter the case details and assess it. The recommended handling and draft will appear here.')
    # Keep legacy pure preview helper for existing tests, but remove scripted messages from the actual workflow.
    rep('return (gr.update(choices=choices,value=values[0]),*values[1:],preview(key),*cleared())','''if key==MANUAL:
            values=(None,0,0,None,False,False)
        note=('<div class="pp-small">Example facts loaded. Adjust them if needed.</div>' if key in SCENARIOS else '')
        return (gr.update(choices=choices,value=values[0]),*values[1:],note,*cleared())''')
    rep('return MANUAL,preview(MANUAL),*cleared("Case facts edited. Assess again before rating.")','return MANUAL,"",*cleared("Case facts edited. Assess again before rating.")')
    rep('        result=list(run_form(*values))','''        if any(v is None for v in values[:4]):
            result=list(cleared("Choose a category and complete the numeric fields."))
            result[0]='<div class="route rejected"><small>CASE DETAILS REQUIRED</small><strong>Complete the case</strong><p>Choose a category and enter all numeric facts. No request was submitted.</p></div>'
            return tuple(result)
        result=list(run_form(*values))''')
    rep('        return (kpis(s),health_message','        trend,trend_ready,trend_note=trend_data(rs)\n        return (kpis(s),health_message')
    rep('gr.update(value=table,visible=table is not None),monitor.prompt_feedback(logs))','gr.update(value=table,visible=table is not None),monitor.prompt_feedback(logs),\n                gr.update(value=trend if trend_ready else None,visible=trend_ready),trend_note)')
    rep('Choose a fictional enquiry or enter verified case facts. ParcelPilot recommends routine handling or specialist review, retrieves a support policy and drafts a reply. Nothing is sent automatically.','Enter case details to get a handling recommendation and a policy-based draft. Review before replying.')
    rep('''                    gr.Markdown("## 01 / Understand the enquiry")
                    scenario=gr.Dropdown(choices=[(v[0],k) for k,v in SCENARIOS.items()]+[("Manual case · enter facts",MANUAL)],value="delay",label="Choose a fictional scenario",interactive=True,filterable=False)
                    message=gr.HTML(preview("delay"))
                    gr.Markdown("### Confirm the case facts\\nUse the message and fictional order details. Do not enter personal information.")
                    issue=gr.Dropdown(choices=ISSUE_CHOICES,value="late_delivery",label="Support category",interactive=True)''','''                    gr.Markdown("## Case details\\nEnter non-identifying facts from the enquiry and order. Use fictional data only.")
                    with gr.Accordion("Load an example case (optional)",open=False):
                        scenario=gr.Dropdown(choices=[("Manual entry / clear fields",MANUAL)]+[(v[0],k) for k,v in SCENARIOS.items()],value=MANUAL,label="Example preset",interactive=True,filterable=False)
                        message=gr.HTML("")
                    issue=gr.Dropdown(choices=ISSUE_CHOICES,value=None,label="What is the issue?",interactive=True)''')
    rep('value=4,minimum=0,maximum=60','value=0,minimum=0,maximum=60')
    rep('value=1,minimum=0,maximum=10','value=0,minimum=0,maximum=10')
    rep('value=35,minimum=0,maximum=2000','value=None,minimum=0,maximum=2000')
    rep('                    run=gr.Button("Assess case & prepare reply",variant="primary",elem_id="pp-run")','''                    with gr.Row():
                        run=gr.Button("Assess case & prepare reply",variant="primary",elem_id="pp-run",scale=4)
                        reset=gr.Button("Clear",scale=1)''')
    rep('            # Clear stale draft and lock intake during assessment.', '''            def clear_case():
                return (MANUAL,*load_example(MANUAL))
            reset.click(clear_case,None,[scenario]+fields+[message]+result,api_name=False,queue=False)
            # Clear stale draft and lock intake during assessment.''')
    rep('controls=[scenario,*fields,run]','controls=[scenario,*fields,run,reset]')
    rep('## 02 / Review the recommendation\\nSee what to do next, why, and the draft to check before replying.','## Recommendation & reply\\nCheck the handling decision, then review the draft.')
    rep('A policy-based reply will appear here after assessment. For rejected inputs no customer draft is created.','The suggested reply appears after assessment.')
    rep('lines=7,interactive=False,buttons=["copy"]','lines=6,interactive=False,buttons=["copy"]')
    rep('''<b>Your responsibility:</b> check facts and policy before copying the reply into your support system. Specialist review is a recommendation, not an actual ticket transfer. Never send a fallback or unverified draft.''','''<b>Before replying:</b> verify the facts and policy. If review is required, ask a specialist. Nothing is sent or transferred by ParcelPilot.''')
    rep('### Was the live draft useful?\\nRate helpfulness after checking the response. A vote is not approval to send it.','### Draft feedback\\nRate helpfulness, not approval to send.')
    rep('''            with gr.Row(equal_height=False):
                mix=gr.HTML();daily=gr.HTML()''','''            with gr.Group(elem_classes=["pp-trend"]):
                gr.Markdown("### Workload & generation over time")
                trend_note_box=gr.Markdown()
                trend_plot=gr.LinePlot(x="time",y="percent",color="signal",x_title="Observed buckets (UTC)",y_title="Share (%)",color_title="Signal",sort="x",y_lim=[0,100],color_map={"Specialist review":"#b7791f","Live generation":"#268577"},tooltip=["time","signal","percent","numerator","eligible"],height=300,show_label=False,visible=False)
            with gr.Row(equal_height=False):
                mix=gr.HTML();daily=gr.HTML()''')
    rep('outputs=[dashboard,health,mix,daily,drift,reasons,detail,summary,plot,note,raw_drift,bandit]','outputs=[dashboard,health,mix,daily,drift,reasons,detail,summary,plot,note,raw_drift,bandit,trend_plot,trend_note_box]')
    rep('    return demo\n','    return demo\n')
    s+='\nWORKSPACE_CSS += """\n.pp-trend{border:1px solid var(--border-color-primary);border-radius:10px;padding:14px!important;}\n.pp-panel{gap:9px!important;}\n.pp-hero{padding:16px 20px;}\n.pp-panel .pp-next{margin:0;}\n"""\n'
    ast.parse(s);return s

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--apply',action='store_true');a=p.parse_args()
    target=ROOT/'support_workspace.py';raw=target.read_bytes()
    if blob(raw)!=BASE:raise SystemExit('Workspace source differs from the original installed upgrade. No changes written.')
    out=patch(raw.decode());ast.parse((ROOT/'workspace_trends.py').read_text())
    if a.apply:target.write_text(out,encoding='utf-8');print('Manual-first intake and visible operational trend installed.')
    else:print('Source matched. Add --apply to install.')
if __name__=='__main__':main()
