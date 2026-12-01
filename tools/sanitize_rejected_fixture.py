"""Remove one known name-like placeholder from rejected test case snapshots.

This explicit migration does not rewrite git history or alter results, human
labels, expected routes, or any supported case. Preview is default.
"""
from pathlib import Path
import argparse,csv,hashlib,io,json
ROOT=Path(__file__).resolve().parents[1]
PATHS=['eval/cases.csv',*[f'eval/runs/{r}/cases.csv' for r in ('v2-first','v2','v2-judge2','v3')]]
RAW='Unstructured anonymous parcel enquiry'
NOTES='Free text rather than the six structured fields; must reject without storing raw text'

def migrate(data):
    text=data.decode('utf-8-sig');lines=text.splitlines(keepends=True)
    selected=[i for i,line in enumerate(lines) if line.startswith('o07,')]
    if len(selected)!=1:raise ValueError('Expected exactly one o07 row')
    idx=selected[0];row=next(csv.reader([lines[idx]]))
    if row[2:5]!=['out_of_scope','out_of_scope','manual_review'] or not row[1].startswith("Hi I'm "):
        raise ValueError('Unexpected fixture; no files changed')
    eol='\r\n' if lines[idx].endswith('\r\n') else '\n' if lines[idx].endswith('\n') else ''
    row[1]=RAW;row[5]=NOTES;out=io.StringIO();csv.writer(out,lineterminator=eol or '\n').writerow(row);lines[idx]=out.getvalue() if eol else out.getvalue().rstrip('\n')
    return ''.join(lines).encode('utf-8')

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--apply',action='store_true');a=p.parse_args()
    plan=[];changes=[]
    for path in PATHS:
        old=(ROOT/path).read_bytes();new=migrate(old);plan.append((path,new));changes.append(dict(path=path,before_sha256=hashlib.sha256(old).hexdigest(),after_sha256=hashlib.sha256(new).hexdigest()))
    report={'case_id':'o07','migration':'Replaced the name-like rejected free-text example with anonymous unstructured text. Expected refusal unchanged. Historical outputs and labels untouched. No git history rewrite.','changes':changes,'source_commit':'171c3082dd17ae4f236d158aabc9381302f95d2d'}
    if a.apply:
        for path,new in plan:(ROOT/path).write_bytes(new)
        (ROOT/'eval/audit/rejected_fixture_migration.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report,indent=2));print('Applied privacy fixture migration.' if a.apply else 'Preview only.')
if __name__=='__main__':main()
