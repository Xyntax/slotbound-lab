"""Summarize the observed, paired wave-1000 comparisons. No extrapolation."""
import argparse
import json
import statistics
from pathlib import Path

NAMES = {'split': 'Seraph / baseline', 'phantom': 'Phantom', 'prophet': 'Oracle',
         'eclipse': 'Eclipse', 'volley2': 'Seraph / 2 Volley',
         'combo2': 'Seraph / 2 Relentless', 'brace2': 'Seraph / 2 Buildup'}


def summarize(dataset, seeds=(53, 54, 55)):
    """Return paired descriptive statistics. Exclude incomplete groups from ranking."""
    runs = {}
    for r in dataset['primary'] + dataset['retest']:
        cfg = r['config']
        if (cfg['wave'], cfg['stage'], cfg['level'], cfg['hp'], cfg['atk']) != (1000, 6, 1000, 1, 1):
            raise ValueError('Reference encounter changed')
        key = r['label'], cfg['seed']
        if key in runs:
            raise ValueError('Duplicate (build, seed)')
        runs[key] = r
    rows = []
    for label, name in NAMES.items():
        cells = [runs.get((label, seed)) for seed in seeds]
        seconds = [c['seconds'] if c and c['outcome']=='win' else None for c in cells]
        differences = [runs['split', seed]['seconds'] - t for t, seed in zip(seconds, seeds)
                       if t is not None and runs['split',seed]['outcome']=='win']
        valid = len(differences) == len(seeds)
        rows.append(dict(build=label, name=name, seeds=seeds, seconds=seconds,
                         timeouts=sum(1 for c in cells if c and c['outcome']=='timeout'),
                         missing=cells.count(None),
                         faster=sum(1 for x in differences if x > 0),
                         mean_seconds=statistics.mean(seconds) if valid else None,
                         mean_saved=statistics.mean(differences) if valid else None))
    return sorted(rows, key=lambda v: v['mean_seconds'] or float('inf'))


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--seeds', nargs='+', type=int, choices=(53,54,55), default=(53,54,55))
    p.add_argument('--json', action='store_true')
    a = p.parse_args()
    if len(set(a.seeds)) != len(a.seeds):
        p.error('Choose unique seeds.')
    rows = summarize(json.loads(Path(__file__).with_name('data').joinpath('challenger.json').read_text()), a.seeds)
    if a.json:
        print(json.dumps(rows, indent=2))
    else:
        print('Recorded clear times, stage 6, wave 1000, seeds', *a.seeds)
        for row in rows:
            if row['mean_seconds'] is not None:
                print(f"{row['name']:25} mean {row['mean_seconds']:8.4f} s   "
                      f"faster than baseline {row['faster']}/{len(a.seeds)}   "
                      f"mean saving {row['mean_saved']:+8.4f} s")
            else:
                print(f"{row['name']:25} excluded: {row['timeouts']} timeout(s), {row['missing']} missing")
