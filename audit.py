"""Check a battle report internally and optionally compare observed client fields."""
import argparse
import json
import math
from collections import Counter
from pathlib import Path

from adapter import check_result
from experiments import parse

FIELDS = ('damage','taken','healed','kills','skillDamage','itemDamage','shieldTaken','itemHealing')


def inspect_report(report):
    check_result(report, report['config'])
    seats=report['telemetry']['seats']
    panel=report['scoreboard']
    rows={r['seat']:r for r in panel['rows'] if r['kind']=='roster'}
    t=report['telemetry']
    can_sum=bool(t.get('counterLog')) and not t.get('truncated') and 'events' in t
    deltas=Counter()
    for ev in t.get('events',[]):
        if 'delta' in ev:
            deltas[ev['seat'],ev['kind']]+=ev['delta']
    diff=[]
    rounded=0
    for r in seats:
        i=r['seat']
        for k in FIELDS:
            v=rows.get(i,{}).get(k)
            if v is None or not math.isclose(v,r[k],abs_tol=1e-5,rel_tol=1e-10):
                if v==math.floor(r[k]+.5):
                    rounded+=1
                else:
                    diff.append(dict(seat=i,field=k,panel=v,observed=r[k]))
            if can_sum and not math.isclose(deltas[i,k],r[k],abs_tol=1e-5,rel_tol=1e-10):
                diff.append(dict(seat=i,field=k,deltas=deltas[i,k],observed=r[k]))
    return dict(build=report['build'],outcome=report['outcome'],ticks=report['ticks'],
                seats=len(seats),panel_source=panel['source'],panel_fields=len(seats)*len(FIELDS),
                rounded=rounded,counter_deltas_checked=can_sum,mismatches=diff,
                trace_samples=len(report['trace']),trace_truncated=report['traceTruncated'],
                events_omitted=t['eventsOmitted'],client_observation=None)


def compare_client(report, observation):
    """Only compare fields explicitly supplied. A match does not prove engine parity."""
    if set(observation)-{'stage','build','wave','outcome','seconds','deaths','seats'}:
        raise ValueError('Unsupported observation field')
    for k in ('stage','wave','build'):
        expected=report['build'] if k=='build' else report['config'][k]
        if type(observation.get(k)) is not int or observation[k]!=expected:
            raise ValueError('Mismatched or missing '+k)
    rows={r['seat']:r for r in report['scoreboard']['rows'] if r['kind']=='roster'}
    checked=[]
    def compare(key,a,b,seat=None):
        if key=='outcome':
            if b not in ('win','loss'):
                raise ValueError('Expected a settled client outcome')
        elif type(b) not in (int,float) or not math.isfinite(b) or b<0:
            raise ValueError('Expected a finite nonnegative observation')
        row=dict(field=key,simulated=a,observed=b,match=a==b)
        if seat is not None:
            row['seat']=seat
        if key!='outcome' and a is not None:
            row['simulation_minus_observation']=a-b
        checked.append(row)
    for k in ('outcome','seconds','deaths'):
        if k in observation:
            compare(k,report[k],observation[k])
    seen=set()
    for row in observation.get('seats',[]):
        i=row.get('seat')
        if type(i) is not int or i in seen or i not in rows or set(row)-{'seat','id',*FIELDS}:
            raise ValueError('Invalid or duplicate seat')
        seen.add(i)
        if row.get('id')!=report['config']['team'][i-1]['id']:
            raise ValueError('Different unit or missing ID in observed seat')
        for k in FIELDS:
            if k in row:
                compare(k,rows[i].get(k),row[k],i)
    if not checked:
        raise ValueError('Provide at least one measured client field')
    return dict(checked=len(checked),exact_matches=sum(x['match'] for x in checked),fields=checked)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('report',type=Path,nargs='?',default=Path(__file__).parent/'data/battle.json')
    p.add_argument('--observed',type=Path,help='Optional independently measured client JSON')
    args=p.parse_args()
    data=parse(args.report.read_text(encoding='utf-8'))
    report=data.get('result',data)
    audit=inspect_report(report)
    if args.observed:
        audit['client_observation']=compare_client(report,parse(args.observed.read_text(encoding='utf-8')))
    print(json.dumps(audit,indent=2,allow_nan=False))
    return int(bool(audit['mismatches']))


if __name__=='__main__':
    raise SystemExit(main())
