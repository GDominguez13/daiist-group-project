"""Operational trade-off analysis; optional explicit small live retry-budget pilot.
No writes to live database or historical eval files. No fake feedback.
"""
import argparse,json,math,os,random,statistics,time
from evidence_sprint import E,OUT,read,save,write,metric,SEED

def offline():
    OUT.mkdir(parents=True,exist_ok=True);data=read(E/'audit/joint_drift_calibration.csv');rows=[]
    # Compare expected error loss only under an explicitly illustrative assumed shift frequency and cost ratio.
    for w in (20,50,100):
        n=next(r for r in data if int(r['window'])==w and float(r['shift_fraction'])==0);f1=float(n['legacy_alert_rate']);f2=float(n['calibrated_alert_rate'])
        for shift in (.25,.5,1.):
            r=next(r for r in data if int(r['window'])==w and float(r['shift_fraction'])==shift);d1=float(r['legacy_alert_rate']);d2=float(r['calibrated_alert_rate'])
            for k in (1,5,10):
                gain=f1-f2;loss=d1-d2;break_even=gain/(gain+k*loss) if gain>=0 and loss>=0 and gain+k*loss else None
                for prevalence in (.05,.10,.25):
                    legacy=(1-prevalence)*f1+prevalence*k*(1-d1);cal=(1-prevalence)*f2+prevalence*k*(1-d2)
                    rows.append(dict(window=w,shift_fraction=shift,miss_cost_relative_to_false_alarm=k,shift_window_frequency_assumed=prevalence,legacy_false_alert=f1,calibrated_false_alert=f2,legacy_detection=d1,calibrated_detection=d2,break_even_shift_window_frequency=break_even,legacy_expected_loss=legacy,calibrated_expected_loss=cal,lower_assumed_loss='legacy' if legacy<cal else 'calibrated' if cal<legacy else 'tie'))
    write(OUT/'drift_decision_sensitivity.csv',rows)
    results={};folder=E/'controlled_runs/live-four-arm/checkpoints'
    for arm in ('hybrid_v3','hybrid_v4'):
        a=[json.loads(p.read_text()) for p in folder.glob('*-'+arm+'.json')];a=[r for r in a if r['expected']!='out_of_scope'];live=[r for r in a if r['mode']=='gemini_agent'];t=[r['latency_s'] for r in a]
        results[arm]={'supported':len(a),'live':len(live),'fallbacks':len(a)-len(live),'median_elapsed_s':statistics.median(t),'max_elapsed_s':max(t),'observed_cost_eur':sum(r['observed_cost_eur'] for r in a),'historical_live_replies_by_time_budget':{str(b):{'arrived_within':sum(r['latency_s']<=b for r in live),'would_have_exceeded':sum(r['latency_s']>b for r in live),'all_supported':len(a)} for b in (5,10,12,15,20)}}
    results['drift_example_25pct_shift_miss_cost_5x']=[r for r in rows if r['shift_fraction']==.25 and r['miss_cost_relative_to_false_alarm']==5 and r['shift_window_frequency_assumed']==.1]
    results['limitations']=['Historical latency screening, not actual deadline-policy replay or proof of a hard cap.','Resampling estimates are not production rates; shift frequency and error cost are assumptions.','Do not change monitoring threshold or retry budget based solely on these scenarios.'];save(OUT/'ops_offline_summary.json',results);print(json.dumps(results,indent=2))

def live():
    import env
    env.load_env();os.environ.update(DEMO_MODE='0',ENABLE_BANDIT='0',ENABLE_FACT_GUARD='0',ENABLE_POST_DRAFT_GUARD='0',GEMINI_MODEL='gemini-3.5-flash-lite',GEMINI_MAX_ATTEMPTS='3')
    if not os.environ.get('GEMINI_API_KEY'):raise SystemExit('Configure GEMINI_API_KEY privately first.')
    import pipeline
    OUT.mkdir(parents=True,exist_ok=True);path=OUT/'budget_live.csv';cases={r['id']:r for r in read(E/'holdout_cases.csv')};ids=['x02','x06','x09','x10','x11','x14'];random.Random(SEED+3).shuffle(ids)
    rows=read(path) if path.exists() else [];done={(r['case_id'],int(r['budget_s'])) for r in rows}
    for i,cid in enumerate(ids):
        for b in ((0,12) if i%2==0 else (12,0)):
            if (cid,b) in done:continue
            os.environ['GEMINI_TRANSACTION_BUDGET_S']=str(b);start=time.monotonic();rec=pipeline.run(cases[cid]['input']);elapsed=time.monotonic()-start;a,reply=rec['outputs']['component_a'],rec['outputs']['component_b']
            rows.append({'case_id':cid,'budget_s':b,'route':a['label'],'expected_route':cases[cid]['expected'],'mode':reply['mode'],'elapsed_s':round(elapsed,4),'review':rec['review'],'tokens':rec['tokens'],'cost_eur':rec['cost_eur'],'version':rec['versions']['component_b'],'observed_responses':reply.get('observed_provider_responses',0)});write(path,rows);print(f'{cid}, budget {b}: {reply["mode"]}, {elapsed:.2f} s',flush=True)
    result={}
    for b in (0,12):
        group=[r for r in rows if int(r['budget_s'])==b];t=[float(r['elapsed_s']) for r in group];result[str(b)]={'n':len(group),'live':metric(sum(r['mode']=='gemini_agent' for r in group),len(group)),'median_s':statistics.median(t),'max_s':max(t),'over_12s':sum(x>12 for x in t),'fallbacks':sum(r['mode']!='gemini_agent' for r in group),'estimated_api_eur':sum(float(r['cost_eur']) for r in group)}
    result['limitations']='Only six fixed holdout cases, 12 supported requests, alternating order; temporal/provider randomness remains. Cooperative deadline, not hard SLA. No human reply-quality labels collected in this pilot.';save(OUT/'budget_live_summary.json',result);print(json.dumps(result,indent=2))
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('command',choices=('offline','live'));a=p.parse_args();{'offline':offline,'live':live}[a.command]()
