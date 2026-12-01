"""Read-only closeout checks for ParcelPilot sprint; writes one new aggregate JSON.
Run from repository root with uv run python ~/Downloads/parcelpilot_closeout_audit.py.
No API requests, no training or changes to labels/model. Keep all evidence unchanged.
"""
import collections, csv, hashlib, json, math, sys
from pathlib import Path
ROOT = Path.cwd()
OUT = ROOT / 'eval' / 'sprint'
sys.path.insert(0, str(ROOT))
import pipeline
import fact_guard


def load(name):
    path = OUT / name
    with path.open(newline='', encoding='utf-8-sig') as f:
        rows = list(csv.DictReader(f))
    ids = [r['id'] for r in rows]
    if len(set(ids)) != len(ids):
        raise ValueError(f'Duplicate ids in {name}')
    return {r['id']: r for r in rows}


def matched(prefix, fields):
    keys, labels = load(prefix+'_key.csv'), load(prefix+'_labels.csv')
    if set(keys) != set(labels):
        raise ValueError(f'{prefix}: ids differ')
    for i, l in labels.items():
        if any(l[f] != keys[i][f] for f in fields):
            raise ValueError(f'{prefix}: changed frozen fields in {i}')
    return keys, labels


def exact_p(a, b):
    n = a+b
    return min(1., 2*sum(math.comb(n,k) for k in range(min(a,b)+1))/2**n) if n else 1.


def main():
    # Verify original frozen keys/blank files before further calculations.
    for manifest, field in [('manifest.json', 'frozen_sha256'), ('train_manifest.json', None)]:
        p = OUT/manifest
        if p.is_file():
            m = json.loads(p.read_text()); hashes = m[field] if field else m
            for name, expected in hashes.items():
                if hashlib.sha256((OUT/name).read_bytes()).hexdigest() != expected:
                    raise ValueError(f'Frozen worksheet changed: {name}')
    k,l = matched('draft', ('input','route','policy','draft'))
    by = collections.defaultdict(dict); results=[]
    for i,r in l.items():
        a=k[i]; label=r['label'].strip()
        if label not in ('PASS','FAIL'): continue
        flags=fact_guard.diagnostics(pipeline.parse_input(r['input']),r['route'],r['draft'])
        by[a['case_id']][a['arm']]=label
        results.append({'id':i,'case_id':a['case_id'],'arm':a['arm'],'human_label':label,'guard_flags':flags})
    guard={}
    for arm in ('rules_template','hybrid_v3'):
        rows=[r for r in results if r['arm']==arm]
        guard[arm]={'failed':sum(r['human_label']=='FAIL' for r in rows),'failed_flagged':sum(r['human_label']=='FAIL' and bool(r['guard_flags']) for r in rows),'passed':sum(r['human_label']=='PASS' for r in rows),'passed_flagged':sum(r['human_label']=='PASS' and bool(r['guard_flags']) for r in rows)}
    pairs=[r for r in by.values() if set(r)=={'hybrid_v3','rules_template'}]
    t=sum(r['rules_template']=='PASS' and r['hybrid_v3']=='FAIL' for r in pairs)
    g=sum(r['rules_template']=='FAIL' and r['hybrid_v3']=='PASS' for r in pairs)
    rk,rl=matched('routing',('input',)); disagree=[i for i in rk if rk[i]['rules_route']!=rk[i]['hybrid_route'] and rl[i]['label'] in ('routine','review')]
    rules_win=sum(rl[i]['label']==rk[i]['rules_route'] for i in disagree); hybrid_win=sum(rl[i]['label']==rk[i]['hybrid_route'] for i in disagree)
    result={'draft_guard_replay':guard,'draft_rows':results,'paired_draft_test':{'rated_pairs':len(pairs),'template_only_pass':t,'gemini_only_pass':g,'exact_two_sided_mcnemar_p':exact_p(t,g)},'routing_disagreements':{'rules_correct':rules_win,'hybrid_correct':hybrid_win,'exact_two_sided_mcnemar_p':exact_p(rules_win,hybrid_win)},'nonempty_draft_comments':sum(bool(r['comment'].strip()) for r in l.values()),'limitations':['Retrospective checks of saved outputs; not fresh live performance. No causal inference or population generalization from enriched samples.','A guard flag requests inspection; no flag is not an approval. P-values are descriptive of these paired samples, not production significance.','Training label conflicts must be adjudicated by humans; no label is edited by this tool.']}
    if (OUT/'train_key.csv').exists() and (OUT/'train_labels.csv').exists():
        tk,tl=matched('train',('input',)); counts=collections.Counter(); conflicts=[]
        for i,krow in tk.items():
            row=pipeline.parse_input(krow['input']); label=tl[i]['label'].strip()
            mandatory=bool(pipeline._rule_hits(row))
            counts[(('mandatory' if mandatory else 'optional'),label)]+=1
            if mandatory and label=='routine': conflicts.append({'id':i,'input':krow['input'],'label':label,'mandatory_reasons':pipeline._rule_hits(row)})
        result['training_audit']={'counts':{f'{k[0]}__{k[1] or "blank"}':v for k,v in sorted(counts.items())},'mandatory_cases_labelled_routine':conflicts,'mandatory_unsure_or_blank':sum(v for (s,l),v in counts.items() if s=='mandatory' and l not in ('routine','review'))}
    else:
        result['training_audit']={'status':'Training labels/key unavailable; no verification performed.'}
    path=OUT/'closeout_audit.json'
    if path.exists(): raise SystemExit(f'{path} already exists. Preserve it or rename it before re-running.')
    path.write_text(json.dumps(result,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
    print(json.dumps({k:v for k,v in result.items() if k!='draft_rows'},indent=2,ensure_ascii=False));print('Saved:',path)

if __name__=='__main__': main()
