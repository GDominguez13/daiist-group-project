"""Final presentation-only cleanup, guarded against unexpected workspace edits."""
from pathlib import Path
import argparse, ast, hashlib
ROOT=Path(__file__).resolve().parents[1]
BASE='b998793283fbdcce9deb9c8572756ede111cd7d7'
def blob(raw):return hashlib.sha1(f'blob {len(raw)}\0'.encode()+raw).hexdigest()

def patch(s):
    def rep(a,b):
        nonlocal s
        if s.count(a)!=1:raise ValueError('Unexpected workspace anchor: '+a[:120])
        s=s.replace(a,b,1)
    rep('''ISSUE_CHOICES = [("Delivery is late", "late_delivery"), ("Item arrived damaged", "damaged_item"),
                 ("Parcel is missing", "missing_parcel"), ("Refund requested", "refund_request")]''','''ISSUE_CHOICES = [("Late delivery", "late_delivery"), ("Damaged item", "damaged_item"),
                 ("Missing parcel", "missing_parcel"), ("Refund request", "refund_request")]''')
    rep('OUTSIDE_CHOICE = ("Outside parcel support — demo", "other")','OUTSIDE_CHOICE = ("Outside parcel support", "other")')
    rep('''Support agent workspace · Decide the next step and prepare a customer reply.</p></div><span class="pp-hero-tag">FICTIONAL DATA ONLY · STAFF APPROVAL''','''Case assessment &amp; reply drafting</p></div><span class="pp-hero-tag">Staff approval required''')
    rep('            gr.Markdown("Enter case details to get a handling recommendation and a policy-based draft. Review before replying.")\n','')
    rep('''                    gr.Markdown("## Case details\\nEnter non-identifying facts from the enquiry and order. Use fictional data only.")
                    with gr.Accordion("Load an example case (optional)",open=False):
                        scenario=gr.Dropdown(choices=[("Manual entry / clear fields",MANUAL)]+[(v[0],k) for k,v in SCENARIOS.items()],value=MANUAL,label="Example preset",interactive=True,filterable=False)
                        message=gr.HTML("")
                    issue=gr.Dropdown(choices=ISSUE_CHOICES,value=None,label="What is the issue?",interactive=True)''','''                    gr.Markdown("## New case")
                    issue=gr.Radio(choices=ISSUE_CHOICES,value=None,label="Issue category",show_label=True,container=True,interactive=True,elem_id="pp-issue")''')
    rep('days=gr.Number(label="Days past expected delivery",value=0,minimum=0,maximum=60,precision=0,info="0 if not overdue")','days=gr.Number(label="Days overdue",value=0,minimum=0,maximum=60,precision=0,info="0 if on time",container=True,show_label=True,elem_classes=["pp-field"])')
    rep('contacts=gr.Number(label="Previous contacts",value=0,minimum=0,maximum=10,precision=0,info="Before this enquiry")','contacts=gr.Number(label="Prior contacts",value=0,minimum=0,maximum=10,precision=0,info="Before this case",container=True,show_label=True,elem_classes=["pp-field"])')
    rep('value=gr.Number(label="Item value (€)",value=None,minimum=0,maximum=2000,precision=2)','value=gr.Number(label="Item value (€)",value=None,minimum=0,maximum=2000,precision=2,placeholder="Enter amount",container=True,show_label=True,elem_classes=["pp-field"])')
    rep('damaged=gr.Checkbox(label="Product itself damaged")','damaged=gr.Checkbox(label="Product damaged",container=True,elem_classes=["pp-check"])')
    rep('refund=gr.Checkbox(label="Customer requested a refund")','refund=gr.Checkbox(label="Refund requested",container=True,elem_classes=["pp-check"])')
    rep('run=gr.Button("Assess case & prepare reply",variant="primary",elem_id="pp-run",scale=4)','run=gr.Button("Assess & draft reply",variant="primary",elem_id="pp-run",scale=4)')
    rep('reset=gr.Button("Clear",scale=1)','reset=gr.Button("Reset",scale=1,elem_id="pp-reset")')
    rep('                    flow=gr.HTML(flow_strip())','''                    gr.Markdown("Use fictional, non-identifying case facts only.",elem_classes=["pp-footnote"])
                    with gr.Accordion("Sample cases",open=False,elem_id="pp-samples"):
                        scenario=gr.Radio(choices=[("Manual entry",MANUAL),("Delivery delay","delay"),("Missing parcel","missing"),("Damaged item","damage"),("High-value refund","refund"),("Outside parcel support","outside")],value=MANUAL,label="Case presets",container=False,show_label=False,interactive=True,elem_id="pp-preset")
                        message=gr.State("")
                    # Preserve the ninth run_form output without rendering the old instructional strip.
                    flow=gr.State("")''')
    rep('Enter the case details and assess it. The recommended handling and draft will appear here.','Select the issue category and complete the case details.')
    rep('## Recommendation & reply\\nCheck the handling decision, then review the draft.','## Recommendation & reply')
    rep('reply=gr.Textbox(label="Draft for the customer",placeholder="The suggested reply appears after assessment.",lines=6,interactive=False,buttons=["copy"],elem_id="pp-reply")','reply=gr.Textbox(label="Suggested reply",placeholder="Your draft will appear here.",lines=6,interactive=False,buttons=["copy"],elem_id="pp-reply",container=True,show_label=True)')
    rep('''                    gr.HTML('<div class="pp-next"><p><b>Before replying:</b> verify the facts and policy. If review is required, ask a specialist. Nothing is sent or transferred by ParcelPilot.</p></div>')''','''                    gr.Markdown("Check facts and policy before copying. Do not send unverified or fallback text. ParcelPilot does not send replies or transfer cases.",elem_classes=["pp-footnote"])''')
    rep('### Draft feedback\\nRate helpfulness, not approval to send.','### Draft feedback')
    rep('up=gr.Button("Helpful",size="sm",interactive=False)','up=gr.Button("Helpful",size="sm",interactive=False,elem_classes=["pp-vote"])')
    rep('down=gr.Button("Needs improvement",size="sm",interactive=False)','down=gr.Button("Needs improvement",size="sm",interactive=False,elem_classes=["pp-vote"])')
    rep('Case facts edited. Assess again before rating.','Assess the case before rating.')
    rep('feedback=gr.Markdown("Generate a live draft before rating it.")','feedback=gr.Markdown("Rate usefulness after reviewing a live draft.",elem_classes=["pp-footnote"])')
    rep('Technical details · model output and warnings','Assessment details')
    rep('## Operations dashboard\\nFor the support lead: monitor workload, provider reliability and changes in incoming cases. All traffic includes demos/tests; no customer accuracy claim.','## Operations dashboard\\nWorkload, generation reliability and changes in case mix. Includes test traffic.')
    rep('Why supported cases need specialist review','Specialist review reasons')
    rep('Technical monitoring · original alert rules and quality signals','Monitoring details')
    rep('Experimental learning · feedback by reply style','Reply-style performance')
    rep('        gr.Markdown("ParcelPilot · Academic prototype · Fictional case data · No sending, refunds or account actions",elem_id="pp-footer")\n','')
    s+='''\nWORKSPACE_CSS += r"""
/* Compact, native controls. Radio inputs remain keyboard accessible. */
.pp-hero{padding:15px 20px;margin-bottom:4px;}
.pp-hero-tag{font-size:12px;letter-spacing:0;border-color:#58758b;color:#e5f1fb;text-transform:none;}
.pp-panel{padding:22px!important;gap:14px!important;border-radius:12px!important;}
.pp-panel h2{font-size:20px!important;margin-bottom:2px!important;}
#pp-issue,#pp-reply,.pp-field,.pp-check{border:0!important;box-shadow:none!important;padding:0!important;background:transparent!important;}
#pp-issue .wrap{display:grid!important;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px;}
#pp-issue label:has(input[type="radio"]){display:flex;align-items:center;gap:8px;min-height:44px;padding:10px 12px;border:1px solid var(--border-color-primary);border-radius:8px;background:var(--background-fill-primary);cursor:pointer;margin:0!important;}
#pp-issue label:has(input[type="radio"]:checked){border-color:#3b75b8;background:var(--background-fill-secondary);box-shadow:inset 0 0 0 1px #3b75b8;}
#pp-issue label:has(input[type="radio"]:focus-visible){outline:2px solid #3b75b8;outline-offset:2px;}
#pp-issue label:has(input:disabled){cursor:default;}
#pp-issue label span{font-size:13px!important;font-weight:600!important;}
#pp-preset .wrap{display:flex;flex-wrap:wrap;gap:6px;}
#pp-preset label:has(input[type="radio"]){padding:6px 9px;border:1px solid var(--border-color-primary);border-radius:6px;background:var(--background-fill-primary);}
#pp-preset label span{font-size:12px!important;font-weight:450!important;}
#pp-samples{margin-top:0!important;}
.pp-field input[type="number"],#pp-reply textarea{border:1px solid var(--border-color-primary)!important;border-radius:7px!important;background:var(--background-fill-primary)!important;box-shadow:none!important;}
.pp-field input[type="number"]{min-height:40px;padding:9px 10px!important;}
#pp-reply textarea{min-height:150px;padding:13px!important;line-height:1.55!important;}
.pp-check{min-height:32px;}
.pp-footnote,.pp-footnote p{font-size:12px!important;line-height:1.45!important;color:var(--body-text-color-subdued)!important;margin:0!important;}
#pp-run,#pp-reset{min-height:44px;border-radius:7px;box-shadow:none!important;}
#pp-reset,.pp-vote{border:1px solid var(--border-color-primary)!important;background:var(--background-fill-primary)!important;box-shadow:none!important;}
.pp-vote:disabled{opacity:.55;}
.pp-await{padding:16px;}
.pp-await strong{font-size:19px;}
.pp-toolbar h2{margin-bottom:3px!important;}
@media(max-width:720px){.pp-panel{padding:14px!important;gap:11px!important;}}
@media(max-width:420px){#pp-issue .wrap{grid-template-columns:1fr;}}
"""\n'''
    ast.parse(s)
    return s

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--apply',action='store_true');a=p.parse_args()
    target=ROOT/'support_workspace.py';raw=target.read_bytes()
    if blob(raw)!=BASE:raise SystemExit('Workspace differs from the exact previous refinement. No changes written.')
    out=patch(raw.decode('utf-8'))
    if a.apply:target.write_text(out,encoding='utf-8');print('Compact category selection and simplified workspace installed.')
    else:print('Source matched. Add --apply to install.')
if __name__=='__main__':main()
