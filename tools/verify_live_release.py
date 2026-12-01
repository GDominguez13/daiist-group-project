"""Verify live hosted responses and, when configured, matching Postgres rows.

Uses only read-only SQL. Never prints IDs, connection strings or raw records.
A private receipt allows a subsequent persistence check after an operator restart.
Requires explicit HTTPS URL; no automatic restart or feedback generation.
"""
from __future__ import annotations
import argparse, hashlib, json, os, sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
RECEIPT=ROOT/'logs'/'release-verification-private.json'
OUT=ROOT/'eval'/'audit'/'deployment_evidence.json'


def now():return datetime.now(timezone.utc).isoformat()
def save(path, data):
    path.parent.mkdir(parents=True,exist_ok=True)
    temp=path.with_suffix('.tmp');temp.write_text(json.dumps(data,indent=2)+'\n',encoding='utf-8');temp.replace(path)


def validate_url(url):
    u=urlparse(url)
    if u.scheme!='https' or not u.hostname or u.username or u.password or u.query or u.fragment or u.path not in ('','/'):
        raise ValueError('Provide the public HTTPS service root URL, without credentials or a query')
    return url.rstrip('/')


def verify_records(expected, records, validate):
    """Check only the exact hosted request IDs, not unrelated old traffic."""
    if len(records)!=len(expected) or len({r.get('id') for r in records})!=len(expected):
        raise ValueError('Missing or duplicate matching database rows')
    byid={r['id']:r for r in records}; versions=set()
    for e in expected:
        r=byid.get(e['request_id'])
        if r is None or validate(r):raise ValueError('Missing or invalid request log')
        a=r['outputs']['component_a'];b=r['outputs']['component_b']
        if a['label']!=e['route']:raise ValueError('Logged route differs from hosted response')
        if e['route']=='out_of_scope':
            if b['mode']!='not_called' or not r['review'] or r['tokens']!=0 or 'unstructured anonymous' in str(r):raise ValueError('Invalid refusal log')
        else:
            if b['mode']!='gemini_agent' or b.get('observed_provider_responses')!=2:raise ValueError('Live agent trace incomplete')
            v=r['versions'];versions.add((v['component_a'],v['component_b'],v.get('bandit','unknown')))
            if e['route']=='review' and not r['review']:raise ValueError('Mandatory review not retained')
    return {'matching_rows':len(records),'valid_required_fields':True,'live_agent_versions':[list(v) for v in sorted(versions)]}


def row_digest(records):
    return hashlib.sha256(json.dumps(sorted(records,key=lambda r:r['id']),sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()).hexdigest()


def db_rows(url, ids):
    import psycopg
    with psycopg.connect(url,connect_timeout=10,options='-c default_transaction_read_only=on') as conn:
        return [r[0] for r in conn.execute('SELECT record FROM requests WHERE id = ANY(%s)',(list(ids),))]


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--url',required=True);p.add_argument('--after-restart',action='store_true',help='Use only after an operator restarted/redeployed the app.');p.add_argument('--out',type=Path,default=OUT);a=p.parse_args()
    import env
    env.load_env()
    url=validate_url(a.url);external=os.environ.get('LOGS_DATABASE_URL','').strip()
    from check_app_http import check_endpoint
    import logbook
    try:
        if a.after_restart:
            if not external:raise ValueError('External DB URL required')
            receipt=json.loads(RECEIPT.read_text());prior=receipt['evidence'];expected=receipt['expected']
            if prior['url']!=url or not prior.get('postgres',{}).get('verified'):raise ValueError('Prior matching database verification required')
            records=db_rows(external,[r['request_id'] for r in expected]);detail=verify_records(expected,records,logbook.validate)
            if detail!=prior['postgres']['detail'] or row_digest(records)!=receipt['row_digest']:raise ValueError('Stored evidence changed')
            out=dict(prior,persistence={'verified_matching_rows_reread':True,'operator_reported_restart':True,'checked_at':now(),'matching_rows':detail['matching_rows'],'limitation':'The script verifies the same rows still exist; the actual restart is operator-attested, not independently observed.'})
        else:
            expected=check_endpoint(url,live=True)
            out={'url':url,'checked_at':now(),'http':{'verified':True,'live_supported':2,'correct_rejections':1},'postgres':{'verified':False,'reason':'External DB URL not configured'},'persistence':{'verified_matching_rows_reread':False}}
            if external:
                records=db_rows(external,[r['request_id'] for r in expected]);detail=verify_records(expected,records,logbook.validate)
                out['postgres']={'verified':True,'detail':detail}
                save(RECEIPT,{'evidence':out,'expected':expected,'row_digest':row_digest(records)})
            else:
                # Never leave an old receipt looking like it belongs to a newer check.
                RECEIPT.unlink(missing_ok=True)
        save(a.out,out);print(json.dumps(out,indent=2))
    except Exception as exc:
        print(f'LIVE VERIFICATION NOT COMPLETED ({type(exc).__name__}). Check HTTPS service, live Gemini credentials and private LOGS_DATABASE_URL. No new success evidence written.',file=sys.stderr)
        return 1
    return 0
if __name__=='__main__':raise SystemExit(main())
