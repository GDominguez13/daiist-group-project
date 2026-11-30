"""Append a marked, reviewable evidence section, without replacing team decisions."""
from pathlib import Path
import argparse
ROOT=Path(__file__).resolve().parents[1]
MARKER='## Appendix — Additional policy-template baseline and evidence checks (team review)'
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--apply',action='store_true');args=p.parse_args()
    report=ROOT/'REPORT.md';text=report.read_text(encoding='utf-8');source=(ROOT/'REPORT_BASELINE_ADDENDUM.md').read_text(encoding='utf-8')
    if MARKER in text: raise SystemExit('Appendix already exists; no changes made.')
    if '## 10. AI use disclosure' not in text or '42/46' not in text:raise SystemExit('Unexpected report version. Review and integrate manually; no changes made.')
    body='\n'.join(source.splitlines()[1:]).strip();body='\n'.join('#'+line if line.startswith('## ') else line for line in body.splitlines());appendix='\n\n'+MARKER+'\n\n'+body+'\n'
    if args.apply:
        report.write_text(text.rstrip()+appendix,encoding='utf-8');print('Appendix appended. Team must reconcile the main text and approve before submission.')
    else:print(appendix)
if __name__=='__main__':main()
