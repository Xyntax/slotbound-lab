"""Query frozen offline test observations. All data are relative to this file."""
from pathlib import Path
from collections import Counter
from functools import lru_cache
import json

ROOT = Path(__file__).resolve().parent / 'data'


@lru_cache(None)
def dataset(name):
    return json.loads((ROOT / (name+'.json')).read_text(encoding='utf-8'))


def read_waves(wave=None, window='longest', detail='rows'):
    if wave is not None and (type(wave) is not int or wave not in (93, 995, 999, 1001)):
        raise ValueError('Recorded non-boss waves are 93, 995, 999, 1001')
    if window not in (450, 1200, 'longest') or isinstance(window, float):
        raise ValueError('Choose 450, 1200 or longest')
    choices = {}
    for name in ('mob_tests','mob_extended'):
        data = dataset(name)
        if (data['stage'],data['build']) != (6,27012123):
            raise ValueError('Stage or build mismatch')
        if window != 'longest' and data['limit'] != window:
            continue
        for r in data['runs']:
            if wave is not None and wave != r['wave']:
                continue
            key = r['wave'], r['seed'], r['lineup']
            if key in choices and choices[key]['limit'] >= data['limit']:
                raise ValueError('Duplicate or misordered observation')
            choices[key] = dict(r,limit=data['limit'])
    groups, rows = {}, []
    for (w, seed, team), r in sorted(choices.items()):
        groups.setdefault((w,team), Counter())[r['outcome']] += 1
        if detail == 'trace':
            rows.append(r)
        elif detail != 'summary':
            rows.append(dict(wave=w,seed=seed,lineup=team,outcome=r['outcome'],
                             seconds=r['seconds'],limit=r['limit'],deaths=r['deaths'],
                             first_enemies=r['firstContact']['enemies'],
                             soul_in_range=r['nearFrames']/r['soulFrames'] if r['soulFrames'] else None))
    result = dict(model='recorded-group-waves', stage=6, build=27012123, window=window,
                  n=len(choices), groups=[dict(wave=w,lineup=k,wins=c['win'],losses=c['loss'],
                  timeouts=c['timeout']) for (w,k),c in groups.items()])
    if detail != 'summary':
        result['rows'] = rows
    return result
