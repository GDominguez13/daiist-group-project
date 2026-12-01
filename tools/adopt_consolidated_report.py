"""Adopt the reviewed consolidation only after team approval. Exact blob guard.
Never invent team metadata, deployment verification, or code reuse attribution.
"""
from pathlib import Path
import argparse,hashlib,sys
ROOT=Path(__file__).resolve().parents[1]
BASE='5118c923b8fb0399f1ff318437ca0d6fdcd65a8d'
def git_blob(data):return hashlib.sha1(f'blob {len(data)}\0'.encode()+data).hexdigest()
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--apply',action='store_true');p.add_argument('--team');p.add_argument('--section');p.add_argument('--url');a=p.parse_args()
    report=ROOT/'REPORT.md';source=ROOT/'REPORT_REVIEWED.md';original=report.read_bytes();text=source.read_text(encoding='utf-8')
    if git_blob(original)!=BASE:raise SystemExit('Official report changed from inspected version. Stop and reconcile manually; no changes made.')
    for value,placeholder in [(a.team,'[Blackboard team name]'),(a.section,'[section]'),(a.url,'[actual verified Render URL]')]:
        if value:
            if '\n' in value or '\r' in value:raise SystemExit('Metadata must be single-line')
            if placeholder.startswith('[actual') and not value.startswith('https://'):raise SystemExit('Use the actual verified HTTPS app URL')
            text=text.replace(placeholder,value,1)
    if a.apply:
        report.write_text(text,encoding='utf-8');print('Consolidated REPORT.md adopted. Confirm remaining placeholders, code reuse, team decisions and actual deployment before final submission.')
    else:print(text)
if __name__=='__main__':main()
