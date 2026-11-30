"""Preview/apply additive monitoring metrics to existing monitor.py.
Does not touch thresholds, pipeline.py, API calls or historical data.
"""
import argparse,ast,difflib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]

def patch(source):
    replacements=[('import pandas as pd\n','import pandas as pd\nfrom ops_health import extend_summary, extend_quality\n'),
    ('    return signals.reset_index(names="time").melt("time", var_name="signal", value_name="value").dropna()','    base = signals.reset_index(names="time").melt("time", var_name="signal", value_name="value").dropna()\n    return extend_quality(logs, base, freq)'),
    ('        return pd.DataFrame({"metric": ["requests", "feedback"], "value": ["0", "0"]})','        return extend_summary(logs, pd.DataFrame({"metric": ["requests", "feedback"], "value": ["0", "0"]}))'),
    ('    return pd.DataFrame({"metric": list(stats), "value": [str(x) for x in stats.values()]})','    return extend_summary(logs, pd.DataFrame({"metric": list(stats), "value": [str(x) for x in stats.values()]}))')]
    for old,new in replacements:
        if source.count(old)!=1:raise ValueError('Expected monitor.py anchor missing or duplicated; no changes made. Review manually.')
        source=source.replace(old,new,1)
    ast.parse(source);return source

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--apply',action='store_true');args=p.parse_args()
    path=ROOT/'monitor.py';old=path.read_text(encoding='utf-8');new=patch(old)
    print(''.join(difflib.unified_diff(old.splitlines(True),new.splitlines(True),fromfile='monitor.py (before)',tofile='monitor.py (candidate)')))
    if args.apply:path.write_text(new,encoding='utf-8');print('Applied. Run unit tests and open Monitoring with real logs.')
    else:print('Preview only. No changes written.')
if __name__=='__main__':main()
