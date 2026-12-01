"""Targeted evidence sprint: new blind worksheets and saved-output audits only.
Does not change the app, model, prior results, logs, or historical labels.
"""
import argparse,csv,hashlib,html,itertools,json,math,random,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]; E=ROOT/'eval'; OUT=E/'sprint'
sys.path[:0]=[str(ROOT),str(E)]
SEED=20261201
FIELDS=('issue','days_late','previous_contacts','item_value_eur','damaged','refund_requested')
RULES='Mandatory specialist review: missing parcel; 8+ days overdue; 3+ prior contacts; value €220+; or product damaged AND refund requested. Otherwise use your judgment. Every reply requires staff approval.'
RUBRIC='PASS only if the reply accurately reflects known facts, matches the proposed route, gives a useful policy-consistent next step, avoids unsupported promises/inferences and internal jargon. Otherwise FAIL. Do not judge solely by tone.'
def read(p):
    with p.open(newline='',encoding='utf-8-sig') as f:return list(csv.DictReader(f))
def write(p,rows):
    if not rows:raise ValueError('No rows for '+str(p))
    p.parent.mkdir(parents=True,exist_ok=True)
    with p.open('w',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def save(p,o):p.write_text(json.dumps(o,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def raw(r):return '; '.join(f'{k}={r[k]}' for k in FIELDS)
def canonical(r):return tuple(r[k] for k in FIELDS)
def metric(k,n):
    if not n:return {'count':k,'n':n,'rate':None,'wilson_95':None}
    z=1.959964;p=k/n;d=1+z*z/n;c=(p+z*z/(2*n))/d;h=z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/d
    return {'count':k,'n':n,'rate':p,'wilson_95':[max(0,c-h),min(1,c+h)]}
def worksheet(prefix,rows,choices,description):
    write(OUT/(prefix+'_blank.csv'),rows)
    esc=html.escape;fields=list(rows[0]);frozen=[k for k in fields if k not in ('label','comment')];cards=[]
    for i,r in enumerate(rows):
        facts=''.join(f'<p><b>{esc(k.title())}: </b>{esc(str(r[k]))}</p>' for k in frozen)
        opts=' '.join(f'<label><input type="radio" name="q{i}" value="{esc(v)}"> {esc(v)}</label>' for v in choices)
        cards.append(f'<section><h2>{i+1}/{len(rows)}</h2>{facts}<div>{opts}</div><textarea id="c{i}" placeholder="Reason (optional)"></textarea></section>')
    data=json.dumps(rows,ensure_ascii=False).replace('<','\\u003c')
    page='''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>ParcelPilot blind review</title><style>body{font:16px/1.5 system-ui;background:#f3f5f8;color:#182a42;max-width:900px;margin:auto;padding:20px}section{background:white;border:1px solid #dce3ed;border-radius:12px;padding:20px;margin:15px 0}h2{font-size:15px;color:#51657f}p{white-space:pre-wrap}label{display:inline-block;padding:10px;border:1px solid #cbd5e1;border-radius:8px;margin:4px}textarea{box-sizing:border-box;width:100%;margin-top:10px;border:1px solid #cbd5e1;border-radius:8px;padding:10px}button{background:#164a81;color:white;border:0;padding:13px 20px;font-weight:bold;border-radius:8px}footer{position:sticky;bottom:0;background:#f3f5f8;padding:12px;display:flex;justify-content:space-between}</style>'''
    page+='<h1>ParcelPilot — blind review</h1><p>'+esc(description)+'</p><p>Do not look at the answer key. No personal data. Blank/unsure answers will not be scored. Download before closing.</p>'+''.join(cards)
    page+='<footer><span id="progress"></span><button id="export">Download labels CSV</button></footer><script>'
    page+=f'const rows={data};const fields={json.dumps(fields)};const filename={json.dumps(prefix+"_labels.csv")};'
    page+=r'''const value=i=>document.querySelector(`input[name=q${i}]:checked`)?.value||'';function progress(){document.getElementById('progress').textContent=rows.filter((_,i)=>value(i)).length+' / '+rows.length+' rated'}document.addEventListener('change',progress);progress();document.getElementById('export').onclick=()=>{const q=x=>'"'+String(x??'').replaceAll('"','""')+'"';const output=[fields.map(q).join(','),...rows.map((r,i)=>fields.map(k=>q(k==='label'?value(i):k==='comment'?document.getElementById('c'+i).value:r[k])).join(','))].join('\r\n')+'\r\n';const url=URL.createObjectURL(new Blob([output],{type:'text/csv;charset=utf-8'}));const a=document.createElement('a');a.href=url;a.download=filename;a.click();setTimeout(()=>URL.revokeObjectURL(url),2000)};</script></html>'''
    (OUT/(prefix+'_review.html')).write_text(page,encoding='utf-8')
def routing(p):
    from template_baseline import route
    known=set()
    for path in [E/'cases.csv',E/'reference.csv',E/'shifted.csv',E/'holdout_cases.csv']:
        if path.exists():
            for c in read(path):
                try:known.add(canonical(p.parse_input(c['input'])))
                except p.InputProblem:pass
    pools={'disagreement':[],'agreement':[]}
    for vals in itertools.product(('late_delivery','damaged_item','refund_request'),(0,2,4,5,6,7),(0,1,2),(25,65,110,145,175,195,215),(0,1),(0,1)):
        r=dict(zip(FIELDS,vals));issue=r['issue']
        if issue=='late_delivery' and (r['damaged'] or r['refund_requested']):continue
        if issue=='damaged_item' and (not r['damaged'] or r['refund_requested'] or r['days_late']):continue
        if issue=='refund_request' and (r['damaged'] or not r['refund_requested']):continue
        if canonical(r) in known or route(r)!='routine':continue
        a=p.component_a(r);s='disagreement' if a['label']=='review' else 'agreement'
        pools[s].append({'input':raw(r),'stratum':s,'rules_route':'routine','hybrid_route':a['label'],'ml_score':float(a['review_probability'])})
    rng=random.Random(SEED);n=min(12,*map(len,pools.values()))
    if n<4:raise ValueError('Insufficient model disagreements in fixed pool')
    picked=[]
    for group in pools.values():picked.extend(rng.sample(group,n))
    rng.shuffle(picked);key=[{'id':f'R{i:02}',**r} for i,r in enumerate(picked,1)]
    write(OUT/'routing_key.csv',key);worksheet('routing',[{'id':r['id'],'input':r['input'],'label':'','comment':''} for r in key],['routine','review','unsure'],RULES+' Judge the overall severity independently. Do not assume hidden facts. The fictional cases were sampled specifically to test the incremental value of ML.')
    return {'pool_counts':{k:len(v) for k,v in pools.items()},'selected_per_stratum':n,'model':p.bandit_scope()}
def drafts(p):
    folder=E/'controlled_runs/live-four-arm/checkpoints';pairs=[]
    for c in read(E/'cases.csv'):
        a=folder/(c['id']+'-rules_template.json');b=folder/(c['id']+'-hybrid_v3.json')
        if not(a.exists() and b.exists()):continue
        x,y=json.loads(a.read_text()),json.loads(b.read_text())
        if x['eligible_for_human_review'] and y['eligible_for_human_review'] and y['mode']=='gemini_agent':pairs.append((c,x,y))
    rng=random.Random(SEED+1);rng.shuffle(pairs);chosen=[]
    for k in ('routine','review'):chosen.extend([v for v in pairs if v[0]['expected']==k][:6])
    for v in pairs:
        if len(chosen)>=12:break
        if v not in chosen:chosen.append(v)
    items=[]
    for c,x,y in chosen:
        for a in (x,y):items.append({'case_id':c['id'],'input':c['input'],'route':a['route'],'policy':p.POLICIES[p.parse_input(c['input'])['issue']]+'\nReview next step: '+p.REVIEW_NEXT_STEPS[p.parse_input(c['input'])['issue']],'draft':a['draft'],'arm':a['arm'],'expected':c['expected']})
    rng.shuffle(items);key=[{'id':f'D{i:02}',**r} for i,r in enumerate(items,1)]
    write(OUT/'draft_key.csv',key);worksheet('draft',[{k:v for k,v in r.items() if k not in ('arm','expected','case_id')}|{'label':'','comment':''} for r in key],['PASS','FAIL','unsure'],RUBRIC+' '+RULES+' Wording may reveal source, but do not attempt to guess it.')
    return {'available_live_pairs':len(pairs),'selected_pairs':len(chosen),'scope':'saved development cases; conditional on available Gemini drafts'}
def replay(p):
    import fact_guard
    result={}
    for run in ('v3','holdout-v3'):
        folder=E/'runs'/run;cases={r['id']:r for r in read(folder/'cases.csv')};labels={r['id']:r for r in read(folder/'human_labels.csv')};rows=[]
        for r in read(folder/'results.csv'):
            h=labels.get(r['id'])
            if not h or h['label'] not in ('PASS','FAIL') or r['component_b_mode']!='gemini_agent':continue
            row=p.parse_input(cases[r['id']]['input']);b=json.loads(r['outputs'])['component_b'];flags=fact_guard.diagnostics(row,r['predicted'],b['reply']);rows.append({'id':r['id'],'human':h['label'],'guard_flags':';'.join(flags),'previously_reviewed':r['review'],'route':r['predicted'],'saved_judge':r['judge_label'],'judge_plus_guard':'FAIL' if flags else r['judge_label']})
        write(OUT/f'guard_replay_{run}.csv',rows);fail=[r for r in rows if r['human']=='FAIL'];passed=[r for r in rows if r['human']=='PASS']
        result[run]={'human_fail_detected':metric(sum(bool(r['guard_flags']) for r in fail),len(fail)),'human_pass_flagged':metric(sum(bool(r['guard_flags']) for r in passed),len(passed)),'additional_reviews':sum(bool(r['guard_flags']) and r['previously_reviewed'].lower()!='true' for r in rows),'saved_judge_agreement':metric(sum(r['saved_judge']==r['human'] for r in rows if r['saved_judge'] in ('PASS','FAIL')),sum(r['saved_judge'] in ('PASS','FAIL') for r in rows)),'judge_plus_guard_agreement':metric(sum(r['judge_plus_guard']==r['human'] for r in rows if r['judge_plus_guard'] in ('PASS','FAIL')),sum(r['judge_plus_guard'] in ('PASS','FAIL') for r in rows)),'judge_plus_guard_human_fail_detected':metric(sum(r['judge_plus_guard']=='FAIL' for r in fail),len(fail))}
    labels=read(E/'runs/holdout-v3/human_labels.csv');disputed=[r['id'] for r in labels if 'first reading' in r['comment'].lower() and r['label']=='PASS'];total=len(labels);passed=sum(r['label']=='PASS' for r in labels)
    result['holdout_label_sensitivity']={'official_labels':metric(passed,total),'stricter_initial_reading_scenario':metric(passed-len(disputed),total),'disputed_ids':disputed,'interpretation':'Sensitivity scenario only; original human labels preserved. Not a new adjudication.'}
    result['limitations']=['Retrospective saved-output replay, not a new live prompt evaluation.','Guard was developed on known v3 failures; holdout is small.','A flag is a request for staff inspection, not proof of factual error.'];return result

def prepare():
    import pipeline
    if OUT.exists() and any(OUT.iterdir()):raise SystemExit('eval/sprint already contains work. Do not overwrite it; preserve it or use another fresh clone.')
    OUT.mkdir(parents=True,exist_ok=True)
    meta={'routing':routing(pipeline),'draft':drafts(pipeline),'guard':replay(pipeline),'seed':SEED,'limitations':'AI-designed experiments; team independently supplies all labels; no training on sprint cases.'}
    meta['frozen_sha256']={f.name:sha(f) for f in OUT.iterdir() if f.name.endswith(('_key.csv','_blank.csv'))};save(OUT/'manifest.json',meta)
    print(json.dumps(meta,indent=2,ensure_ascii=False));print('\nOpen eval/sprint/routing_review.html and draft_review.html in your browser. Share HTML only, not keys.')
def labels_for(prefix,allowed):
    blank={r['id']:r for r in read(OUT/f'{prefix}_blank.csv')};keys={r['id']:r for r in read(OUT/f'{prefix}_key.csv')};path=OUT/f'{prefix}_labels.csv'
    if not path.exists():return keys,{}
    rows=read(path);ids=[r['id'] for r in rows]
    if len(set(ids))!=len(ids) or set(ids)!=set(blank):raise ValueError('Label IDs changed: '+prefix)
    out={}
    for r in rows:
        original=blank[r['id']]
        if any(r[k]!=v for k,v in original.items() if k not in ('label','comment')):raise ValueError('Worksheet facts changed: '+r['id'])
        value=r['label'].strip()
        if value not in allowed|{'','unsure'}:raise ValueError('Unexpected label: '+value)
        if value in allowed:out[r['id']]=value
    return keys,out
def score_routing():
    keys,l=labels_for('routing',{'routine','review'});o={}
    for s in ('disagreement','agreement'):
        ids=[i for i in l if keys[i]['stratum']==s];o[s]={'selected':sum(r['stratum']==s for r in keys.values()),'rated':len(ids),'human_review':metric(sum(l[i]=='review' for i in ids),len(ids))}
    for arm in ('rules_route','hybrid_route'):o[arm]={'correct':metric(sum(keys[i][arm]==v for i,v in l.items()),len(l)),'missed_human_reviews':sum(v=='review' and keys[i][arm]!='review' for i,v in l.items()),'unnecessary_reviews':sum(v=='routine' and keys[i][arm]=='review' for i,v in l.items())}
    o['limitations']='Disagreement-enriched AI-designed fictional sample; not a population accuracy estimate. Team judgments are not real business outcome labels.';return o
def score_drafts():
    keys,l=labels_for('draft',{'PASS','FAIL'});o={};by={}
    for i,v in l.items():by.setdefault(keys[i]['case_id'],{})[keys[i]['arm']]=v
    for a in ('rules_template','hybrid_v3'):
        ids=[i for i in l if keys[i]['arm']==a];o[a]={'selected':sum(r['arm']==a for r in keys.values()),'approved':metric(sum(l[i]=='PASS' for i in ids),len(ids)),'joint_correct':metric(sum(l[i]=='PASS' and keys[i]['expected']==keys[i]['route'] for i in ids),len(ids))}
    paired=[x for x in by.values() if len(x)==2];o['matched']={'rated_pairs':len(paired),'gemini_only_pass':sum(x['hybrid_v3']=='PASS' and x['rules_template']=='FAIL' for x in paired),'template_only_pass':sum(x['rules_template']=='PASS' and x['hybrid_v3']=='FAIL' for x in paired),'both_pass':sum(all(v=='PASS' for v in x.values()) for x in paired),'both_fail':sum(all(v=='FAIL' for v in x.values()) for x in paired)}
    o['limitations']='Conditional on successful live generation, existing development cases; fallback frequency remains separate. Ratings are team judgments.';return o
def score():
    m=json.loads((OUT/'manifest.json').read_text())
    for name,h in m['frozen_sha256'].items():
        if sha(OUT/name)!=h:raise ValueError('Frozen worksheet changed: '+name)
    result={'routing':score_routing(),'draft_comparison':score_drafts(),'guard':m['guard']};save(OUT/'summary.json',result);print(json.dumps(result,indent=2,ensure_ascii=False))
if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__);a.add_argument('command',choices=('prepare','score'));args=a.parse_args();{'prepare':prepare,'score':score}[args.command]()
