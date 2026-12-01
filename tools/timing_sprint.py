"""Three-way, counterbalanced timing study. Real human measurements only.
Six cases per participant; three participants (A, B, C), two cases per arm each.
Run locally with the existing .env; no deployment change, no fabricated logs.
"""
import argparse,csv,json,math,os,random,statistics,time
from evidence_sprint import ROOT,E,OUT,RULES,RUBRIC,SEED,read,write,save,worksheet,labels_for,metric,sha
IDS=('n01','n09','n07','h08','r02','r05');ARMS=('manual','templates','gemini');PEOPLE=('A','B','C')
FIELDS=('participant','case_id','arm','elapsed_seconds','generation_seconds','generation_mode','api_cost_eur','final_route','final_reply','version')
def plan(person):return [(cid,ARMS[(i+PEOPLE.index(person))%3]) for i,cid in enumerate(IDS)]
def launch(person,port):
    import env
    env.load_env();os.environ.update(DEMO_MODE='0',ENABLE_BANDIT='0',ENABLE_FACT_GUARD='0',ENABLE_POST_DRAFT_GUARD='0',GEMINI_TRANSACTION_BUDGET_S='0',GEMINI_MAX_ATTEMPTS='3',GEMINI_MODEL='gemini-3.5-flash-lite')
    if not os.environ.get('GEMINI_API_KEY'):raise SystemExit('Set GEMINI_API_KEY in your private .env first. No offline substitution.')
    import pipeline as p,gradio as gr
    from template_baseline import predict
    if not p.bandit_scope()['component_b'].endswith('/gemini-tools-policy-v3'):raise SystemExit('Unexpected prompt version')
    cases={r['id']:r for r in read(E/'cases.csv')};OUT.mkdir(parents=True,exist_ok=True);path=OUT/f'timing_{person}.csv';saved=read(path) if path.exists() else []
    pending=[x for x in plan(person) if x[0] not in {r['case_id'] for r in saved}];random.Random(SEED+PEOPLE.index(person)).shuffle(pending);active={}
    def start():
        if active or not pending:return [gr.update()]*6+['Finish the active case first.' if active else 'All cases saved.']
        cid,arm=pending[0];c=cases[cid];r=p.parse_input(c['input']);t=time.monotonic();mode='manual';draft='';route=None;cost=0.;version='manual'
        if arm=='templates':route,draft=predict(c['input']);mode='rules_template';version='policy-template-v1'
        if arm=='gemini':
            record=p.run(c['input']);a,b=record['outputs']['component_a'],record['outputs']['component_b'];route='review' if record['review'] else a['label'];draft=b['reply'];mode=b['mode'];cost=record['cost_eur'];version=json.dumps(record['versions'],sort_keys=True)
        generation=time.monotonic()-t if arm!='manual' else 0.
        active.update(case_id=cid,arm=arm,start=t,generation_seconds=generation,generation_mode=mode,api_cost_eur=cost,version=version)
        policy=p.POLICIES[r['issue']]+'\n\nReview next step: '+p.REVIEW_NEXT_STEPS[r['issue']]
        return f'### {arm.upper()} — case {len(saved)+1}/6',c['input'],policy,route,draft,f'Source: {mode}. Check all facts and edit the reply as needed. Timer is running.',''
    def finish(route,reply):
        if not active:return 'Start a case first.'
        if route not in ('routine','review') or not reply.strip():return 'Select final route and enter your final checked reply.'
        elapsed=time.monotonic()-active['start'];row={k:v for k,v in active.items() if k!='start'}|{'participant':person,'elapsed_seconds':round(elapsed,3),'generation_seconds':round(active['generation_seconds'],3),'final_route':route,'final_reply':reply.strip()}
        saved.append({k:row[k] for k in FIELDS});write(path,saved);pending.pop(0);active.clear()
        return f'Saved {len(saved)}/6 observations. {elapsed:.1f} seconds. Click Start next case when ready.'
    with gr.Blocks(title='ParcelPilot timing study') as demo:
        gr.Markdown(f'# ParcelPilot timing study — Participant {person}\nHandle six fictional cases using three workflows. Do not view original expected labels, notes or saved drafts. Complete each task normally, checking facts and policy. Take breaks between cases only.\n\n{RULES}')
        start_btn=gr.Button('Start next case',variant='primary');title=gr.Markdown();facts=gr.Textbox(label='Case facts',interactive=False);policy=gr.Textbox(label='Policy',interactive=False,lines=5);route=gr.Radio(['routine','review'],label='Final route');draft=gr.Textbox(label='Final checked reply — edit or write here',lines=6);source=gr.Markdown();finish_btn=gr.Button('Save final checked reply / stop timer',variant='primary');status=gr.Markdown(f'{len(saved)}/6 saved')
        start_btn.click(start,outputs=[title,facts,policy,route,draft,source,status],queue=True,concurrency_id='timing',concurrency_limit=1);finish_btn.click(finish,inputs=[route,draft],outputs=status,queue=True,concurrency_id='timing',concurrency_limit=1)
    demo.launch(server_name='127.0.0.1',server_port=port,inbrowser=True)
def summarize():
    cases={r['id']:r for r in read(E/'cases.csv')};rows=[];OUT.mkdir(parents=True,exist_ok=True)
    for person in PEOPLE:
        path=OUT/f'timing_{person}.csv'
        if not path.exists():continue
        expected=dict(plan(person));seen=set()
        for x in read(path):
            cid=x['case_id'];a=x['arm'];e=float(x['elapsed_seconds']);g=float(x['generation_seconds']);cost=float(x['api_cost_eur'])
            if cid in seen or expected.get(cid)!=a or x['participant']!=person or not all(math.isfinite(z) for z in (e,g,cost)) or e<=0 or g<0 or g>e or cost<0 or x['final_route'] not in ('routine','review') or not x['final_reply'].strip():raise ValueError('Invalid timing row: '+cid)
            if x['generation_mode'] not in {'manual':{'manual'},'templates':{'rules_template'},'gemini':{'gemini_agent','api_error_fallback','offline_demo'}}[a]:raise ValueError('Unexpected mode')
            seen.add(cid);rows.append(x)
    by={};o={}
    for r in rows:by.setdefault(r['case_id'],{})[r['arm']]=r
    complete=[v for v in by.values() if set(v)==set(ARMS)]
    for a in ARMS:
        group=[x[a] for x in complete];t=[float(r['elapsed_seconds']) for r in group];cost=[float(r['api_cost_eur']) for r in group]
        o[a]={'all_observations':sum(r['arm']==a for r in rows),'complete_matched_cases':len(t),'mean_seconds':statistics.mean(t) if t else None,'median_seconds':statistics.median(t) if t else None,'correct_final_routes':metric(sum(r['final_route']==cases[r['case_id']]['expected'] for r in group),len(t)),'mean_api_eur':statistics.mean(cost) if cost else None,'live_gemini':sum(r['generation_mode']=='gemini_agent' for r in group),'non_live_gemini':sum(a=='gemini' and r['generation_mode']!='gemini_agent' for r in group)}
        if t:o[a]['illustrative_cost_per_case_eur_at_18_per_hour']=statistics.mean(t)*18/3600+statistics.mean(cost)
    o['complete_cases']=len(complete);o['paired_mean_seconds_saved_vs_manual']={a:statistics.mean(float(x['manual']['elapsed_seconds'])-float(x[a]['elapsed_seconds']) for x in complete) if complete else None for a in ('templates','gemini')}
    o['limitations']='Three people, six preselected development cases. Elapsed time includes provider waiting but not real specialist resolution; no claim of production labor savings. Assess final reply quality independently.'
    if len(complete)==len(IDS) and not (OUT/'timing_quality_key.csv').exists():
        import pipeline as p
        items=[]
        for x in rows:
            c=cases[x['case_id']];items.append({'case_id':x['case_id'],'input':c['input'],'route':x['final_route'],'policy':p.POLICIES[p.parse_input(c['input'])['issue']]+'\nReview next step: '+p.REVIEW_NEXT_STEPS[p.parse_input(c['input'])['issue']],'draft':x['final_reply'],'arm':x['arm']})
        random.Random(SEED+2).shuffle(items);key=[{'id':f'T{i:02}',**r} for i,r in enumerate(items,1)];sheet=[{k:v for k,v in r.items() if k not in ('arm','case_id')}|{'label':'','comment':''} for r in key]
        write(OUT/'timing_quality_key.csv',key);worksheet('timing_quality',sheet,['PASS','FAIL','unsure'],RUBRIC+' '+RULES);save(OUT/'timing_quality_manifest.json',{k:sha(OUT/k) for k in ('timing_quality_key.csv','timing_quality_blank.csv')})
    if (OUT/'timing_quality_key.csv').exists():
        m=json.loads((OUT/'timing_quality_manifest.json').read_text());assert all(sha(OUT/k)==v for k,v in m.items()),'Timing review key changed'
        keys,l=labels_for('timing_quality',{'PASS','FAIL'});o['final_reply_quality']={a:metric(sum(v=='PASS' and keys[i]['arm']==a for i,v in l.items()),sum(keys[i]['arm']==a for i in l)) for a in ARMS}
    save(OUT/'timing_summary.json',o);print(json.dumps(o,indent=2,ensure_ascii=False))
if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('participant',choices=(*PEOPLE,'score'));parser.add_argument('--port',type=int,default=7867);a=parser.parse_args();summarize() if a.participant=='score' else launch(a.participant,a.port)
