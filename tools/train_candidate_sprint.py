"""Optional human-labelled fictional training candidate, never deployed automatically.
Run evidence_sprint.py prepare first. Use different reviewers for train and test if possible.
"""
import argparse,itertools,json,random
import numpy as np
from evidence_sprint import E,OUT,ROOT,FIELDS,RULES,SEED,canonical,raw,read,write,save,worksheet,labels_for,metric,sha
def prepare():
    import pipeline as p
    from template_baseline import route
    if not (OUT/'manifest.json').exists():raise SystemExit('Run evidence_sprint.py prepare first.')
    if (OUT/'train_key.csv').exists():raise SystemExit('Training worksheet already exists. Do not overwrite it.')
    known=set()
    for path in [E/'cases.csv',E/'reference.csv',E/'shifted.csv',E/'holdout_cases.csv',OUT/'routing_key.csv']:
        if path.exists():
            for c in read(path):
                try:known.add(canonical(p.parse_input(c['input'])))
                except p.InputProblem:pass
    pools={s:[] for s in ('mandatory','optional_high','optional_low')}
    # New fictional inputs; sample categories are not labels. Use prices/delays different from the diagnostic grid.
    for vals in itertools.product(p.ISSUES,(0,1,3,5,6,7,8,11,16),(0,1,2,3,4),(32,82,125,155,185,210,220,280,480),(0,1),(0,1)):
        r=dict(zip(FIELDS,vals));issue=r['issue']
        if issue in ('late_delivery','missing_parcel') and (r['damaged'] or r['refund_requested']):continue
        if issue=='damaged_item' and (not r['damaged'] or r['days_late']):continue
        if issue=='refund_request' and (r['damaged'] or not r['refund_requested']):continue
        if canonical(r) in known:continue
        a=p.component_a(r);s='mandatory' if route(r)=='review' else 'optional_high' if a['label']=='review' else 'optional_low';pools[s].append(r)
    rng=random.Random(SEED+7);n=min(20,*map(len,pools.values()));assert n>=14,'Insufficient train pool'
    key=[]
    for s,rows in pools.items():key.extend({'input':raw(r),'stratum':s} for r in rng.sample(rows,n))
    rng.shuffle(key);key=[{'id':f'M{i:02}',**r} for i,r in enumerate(key,1)];write(OUT/'train_key.csv',key)
    worksheet('train',[{'id':r['id'],'input':r['input'],'label':'','comment':''} for r in key],['routine','review','unsure'],RULES+' Provide genuine independent human labels; these fictional inputs are for training only and will not be used to measure performance. Avoid guessing missing facts.')
    save(OUT/'train_manifest.json',{'train_key.csv':sha(OUT/'train_key.csv'),'train_blank.csv':sha(OUT/'train_blank.csv'),'routing_key.csv':sha(OUT/'routing_key.csv'),'routing_blank.csv':sha(OUT/'routing_blank.csv')});print(f'Created {len(key)} fictional training cases. Open eval/sprint/train_review.html; export train_labels.csv into eval/sprint.')
def score():
    import pipeline as p
    from template_baseline import route
    m=json.loads((OUT/'train_manifest.json').read_text());assert all(sha(OUT/f)==v for f,v in m.items()),'Frozen worksheet changed'
    keys,l=labels_for('train',{'routine','review'});testkey,test=labels_for('routing',{'routine','review'})
    if len(l)<40 or len(set(l.values()))!=2:raise SystemExit('Need at least 40 genuine train labels covering both classes, not fabricated labels.')
    if len(test)<12:raise SystemExit('Need at least 12 independently rated diagnostic cases before comparing candidates.')
    rows=[p.parse_input(keys[i]['input'])|{'requires_review':int(v=='review')} for i,v in l.items()]
    assert not {canonical(r) for r in rows}&{canonical(p.parse_input(v['input'])) for v in testkey.values()},'Training/test overlap'
    x=np.stack([p._feature_array(r) for r in rows]);y=np.array([r['requires_review'] for r in rows],dtype=float);w,b=np.zeros(x.shape[1]),0.
    # Exact same regularization, optimizer and cutoff as the original model. No tuning on test labels.
    for _ in range(1400):
        prob=1/(1+np.exp(-np.clip(x@w+b,-30,30)));w-=.17*(x.T@(prob-y)/len(x)+.005*w);b-=.17*float(np.mean(prob-y))
    def predict(r):
        score=float(1/(1+np.exp(-np.clip(p._feature_array(r)@w+b,-30,30))));ml='review' if score>=.4 else 'routine';return ml,'review' if route(r)=='review' or ml=='review' else 'routine',score
    def compare(cases):
        res=[]
        for id,inp,expected in cases:
            r=p.parse_input(inp);a=p.component_a(r);ml,h,sc=predict(r);res.append({'id':id,'expected':expected,'rules':route(r),'synthetic_ml':a['ml_label'],'synthetic_hybrid':a['label'],'human_labelled_ml':ml,'human_labelled_hybrid':h,'candidate_score':sc})
        return res,{arm:{'accuracy':metric(sum(r[arm]==r['expected'] for r in res),len(res)),'review_recall':metric(sum(r[arm]=='review' for r in res if r['expected']=='review'),sum(r['expected']=='review' for r in res)),'unnecessary_reviews':sum(r['expected']=='routine' and r[arm]=='review' for r in res)} for arm in ('rules','synthetic_ml','synthetic_hybrid','human_labelled_ml','human_labelled_hybrid')}
    out={'training_count':len(rows),'training_review_count':int(y.sum()),'training_source':'AI-designed fictional inputs independently labelled by humans; no real customer outcomes.','test_sets':{},'limitations':'Small, selectively sampled diagnostic test; development and holdout expectations remain policy-aligned. No calibration or production generalization claims. Do not copy candidate into data/train.csv before independent validation and full re-evaluation.'}
    for name,cases in [('diagnostic',[(i,testkey[i]['input'],v) for i,v in test.items()]),('development',[(c['id'],c['input'],c['expected']) for c in read(E/'cases.csv') if c['expected'] in ('routine','review')]),('holdout',[(c['id'],c['input'],c['expected']) for c in read(E/'holdout_cases.csv')])]:
        details,metrics=compare(cases);write(OUT/f'train_candidate_{name}.csv',details);out['test_sets'][name]=metrics
    write(OUT/'candidate_train.csv',rows);save(OUT/'train_candidate_summary.json',out);print(json.dumps(out,indent=2,ensure_ascii=False))
if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('command',choices=('prepare','score'));a=parser.parse_args();{'prepare':prepare,'score':score}[a.command]()
