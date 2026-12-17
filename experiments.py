"""Experiment entry point for human and agent clients. Python 3.9+, standard library."""
import argparse
import json
import sys
from dataclasses import asdict
from statistics import mean
from evidence import read_waves, dataset
from copy import deepcopy
from pathlib import Path

from env import Build, IceEnv, HP, rollout
from compare_builds import summarize

ROOT = Path(__file__).resolve().parent
PROTOCOL = 1
CAT = json.loads((ROOT / 'data' / 'catalog.json').read_text(encoding='utf-8'))
UNIT = {row['id']: row for row in CAT['units']}
# Synthetic scenarios are test fixtures, not inferred campaign waves.
SCENARIOS = {
    'pack':      dict(enemies=10, hp=50000, atk=150, spawn=0.5, range=90),
    'swarm':     dict(enemies=24, hp=8500, atk=90, spawn=0.15, range=40),
    'ranged':    dict(enemies=8, hp=38000, atk=200, spawn=0.4, range=195),
    'judgment':  dict(enemies=7, hp=95000, atk=275, spawn=0, range=120),
    'boss':      dict(enemies=1, hp=500000, atk=450, spawn=0, range=100)
}
BOUNDS = {'seed': (0,2147483600), 'count': (1,20), 'limit': (5,450),
          'enemies': (1,40), 'hp': (1,1e30), 'atk': (0,1e20),
          'spawn': (0,5), 'range': (10,300)}
MAX_LINE = 65536


def catalog():
    import squad
    return dict(CAT, modeled_marks=sorted(squad.MODELED_MARKS), scenarios=SCENARIOS,
                modeled_skills=sorted(squad.MODELED_SKILLS), protocol=PROTOCOL, bounds=BOUNDS,
                build=27012123, models=dict(
                    engine=dict(kind="external",available=False,build=27012123),
                    squad=dict(kind='synthetic', team_size=[1,8], level=[1,50000], x=[234,394], y=[174,244],
                               imprint_rank=[1,5], default=dict(mode='pack',seed=53,count=5,limit=90,
                                                              a='baseline',b='volley')),
                    ice=dict(kind='calibrated',waves=sorted(HP),build=asdict(Build()),count=[1,40]),
                    measured=dict(kind='recorded',waves=[1000],seeds=[53,54,55]),
                    waves=dict(kind='recorded',waves=[93,995,999,1001],windows=[450,1200,'longest'])))


def number(x, lo, hi, integer=True, field='value'):
    if type(x) not in ((int,) if integer else (int,float)) or not lo <= x <= hi:
        raise ValueError(f'{field} must be {"an integer " if integer else ""}in [{lo}, {hi}]')
    return x


def keys(d, allowed):
    if type(d) is not dict:
        raise ValueError('Expected a JSON object')
    extra = set(d) - set(allowed)
    if extra:
        raise ValueError('Unexpected field: ' + str(next(iter(extra)))[:64])


def team(t):
    if type(t) is str:
        if t not in CAT['presets']:
            raise ValueError('Unknown team preset')
        return deepcopy(CAT['presets'][t]['team'])
    if type(t) is not list or not 1 <= len(t) <= 8:
        raise ValueError('Choose a preset or a list of 1 to 8 members')
    out=[]
    for i, m in enumerate(t):
        keys(m, {'id','level','x','y','marks'})
        uid=m.get('id')
        if type(uid) is not str or uid not in UNIT:
            raise ValueError(f'Unknown unit in seat {i+1}')
        z=UNIT[uid]
        marks=m.get('marks',{})
        if type(marks) is not dict or len(marks)>z['slots'] or set(marks)-set(CAT['marks']):
            raise ValueError(f'Invalid marks or too many slots for {uid}')
        for key,rank in marks.items():
            number(rank,1,5,field=key)
        out.append(dict(id=uid,level=number(m.get('level',max(1,z['min_level'])),1,50000,field='level'),
                        x=number(m.get('x',390-49*(i//3)),234,394,False,'x'),
                        y=number(m.get('y',175+34*(i%3)),174,244,False,'y'),
                        marks=dict(marks)))
    return out


def normalize(cfg):
    keys(cfg,{'mode','a','b',*BOUNDS})
    mode=cfg.get('mode','pack')
    if type(mode) is not str or mode not in SCENARIOS:
        raise ValueError('Choose pack, swarm, judgment, ranged or boss')
    defaults=dict(SCENARIOS[mode],seed=53,count=5,limit=90)
    x={k:number(cfg.get(k,defaults[k]),lo,hi,k in ('limit','seed','count','enemies'),k)
       for k,(lo,hi) in BOUNDS.items()}
    if mode=='boss' and x['enemies']!=1:
        raise ValueError('Use exactly one enemy in boss mode')
    return dict(x,mode=mode,a=team(cfg.get('a','baseline')),b=team(cfg.get('b','volley')))


def squad_trial(cfg):
    import squad
    z=normalize(cfg)
    out=squad.compare(z,catalog())
    below=sorted({m['id']for v in ('a','b') for m in z[v] if m['level']<UNIT[m['id']]['min_level']})
    if below:
        out.setdefault('notes',[]).append('Hypothetical level below the normal threshold: '+', '.join(below))
    pairs=list(zip(out['a']['rows'], out['b']['rows']))
    diffs=[b['seconds']-a['seconds'] for a,b in pairs if a['outcome']==b['outcome']=='win']
    out['paired'] = dict(n=len(pairs),both_won=len(diffs),
                         only_a=sum(a['outcome']=='win' and b['outcome']!='win' for a,b in pairs),
                         only_b=sum(b['outcome']=='win' and a['outcome']!='win' for a,b in pairs),
                         mean_seconds_b_minus_a=mean(diffs) if diffs else None,
                         mean_damage_b_minus_a=mean(b['damage']-a['damage'] for a,b in pairs))
    return dict(out, config=z, model='synthetic-squad-v1')


def parse(text):
    def obj(pairs):
        data=dict(pairs)
        if len(pairs)!=len(data):raise ValueError('Duplicate JSON key')
        return data
    def badnum(_):
        raise ValueError('Nonfinite number')
    return json.loads(text,object_pairs_hook=obj,parse_constant=badnum)


def evaluate(req, adapter=None):
    keys(req,{'id','model','config','detail','protocol'})
    if type(req.get('id')) not in (int,str,type(None)):
        raise ValueError('Use a string or integer id')
    if type(req.get('protocol',1)) is not int or req.get('protocol',1)!=1:
        raise ValueError('Unsupported protocol')
    model=req.get('model','squad')
    cfg=req.get('config',{})
    detail=req.get('detail','rows')
    if detail not in ('summary','rows','trace'):
        raise ValueError('detail must be summary, rows or trace')
    if model=='engine':
        if adapter is None:
            raise ValueError('No local battle adapter selected. Supply --engine PATH. No fallback was run.')
        result=adapter.run(cfg,detail)
    elif model=='squad':
        result=squad_trial(cfg)
        if detail!='trace':
            for k in ('a','b'):
                for field in ('events','traces'):
                    result[k].pop(field,None)
        if detail=='summary':
            for k in ('a','b'):
                result[k].pop('rows',None)
            result.pop('config')
            result['notes'] = [x for x in result['notes'] if x.startswith(('No class','Unmodeled','Hypothetical','Poison','Meteor'))]
    elif model=='ice':
        keys(cfg,{'wave','seed','count','limit','proximity','exposure_budget','build'})
        args=dict(wave=cfg.get('wave',1000),limit=number(cfg.get('limit',450),1,1200,field='limit'),
                  proximity=number(cfg.get('proximity',1),0,1,False,'proximity'))
        if cfg.get('exposure_budget') is not None:
            args['exposure_budget']=number(cfg['exposure_budget'],0.01,1200,False,'exposure_budget')
        values=cfg.get('build',{})
        keys(values,Build.__dataclass_fields__)
        action=Build(**values)
        first=number(cfg.get('seed',53),0,2147483600,field='seed')
        n=number(cfg.get('count',3),1,40,field='count')
        rows=[rollout(lambda _:action,seed,**args) for seed in range(first,first+n)]
        wins=[x['seconds'] for x in rows if x['status']=='clear']
        result=dict(model='ice-v1',clears=len(wins),n=n,mean_clear=sum(wins)/len(wins) if wins else None,
                    censored=sum(x['status']=='censored'for x in rows),
                    stress_stops=sum(x['status']=='stress_stop'for x in rows),
                    mean_reward=sum(x['reward']for x in rows)/n)
        if detail!='summary':result['rows']=rows
        if detail=='trace':
            runner=IceEnv(**args)
            obs=runner.reset(first)
            trace=[obs]
            while obs['status'] in ('choose','running'):
                obs,_,done=runner.step(action if obs['status']=='choose' else None)
                trace.append(obs)
            result['trace']=trace
    elif model=='waves':
        keys(cfg,{'wave','window'})
        result=read_waves(cfg.get('wave'),cfg.get('window','longest'),detail)
    elif model=='measured':
        keys(cfg,{'seeds'})
        seeds=cfg.get('seeds',[53,54,55])
        if type(seeds) is not list or not 1<=len(seeds)<=3 or any(type(x)is not int or x not in (53,54,55)for x in seeds)or len(set(seeds))!=len(seeds):
            raise ValueError('Choose distinct seeds from 53, 54 and 55')
        result={'model':'recorded-comparison','rows':summarize(dataset('challenger'),seeds)}
    else:
        raise ValueError('Unknown model. Choose squad, ice, measured or waves')
    return {'protocol':PROTOCOL,'id':req.get('id'),'ok':True,'result':result}


def batch(stream, adapter=None):
    """One object per line. A rejected row does not stop the rest of the batch."""
    errors=0
    for line in stream:
        if not line.strip():continue
        req=None
        try:
            if len(line)>MAX_LINE:raise ValueError('Row exceeds 65536 characters')
            req=parse(line)
            row=json.dumps(evaluate(req,adapter),separators=(',',':'),allow_nan=False)
        except (ValueError,KeyError,TypeError,OverflowError,RecursionError)as exc:
            errors+=1
            tag=req.get('id')if isinstance(req,dict)else None
            row=json.dumps(dict(protocol=1,id=tag if type(tag)in(int,str)else None,ok=False,error=str(exc)[:256]))
        print(row,flush=True)
    return 1 if errors else 0


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--engine',metavar='PATH',help='Trusted local adapter .py, required for engine requests')
    options=p.add_mutually_exclusive_group()
    options.add_argument('--demo',action='store_true',help='Run the bundled examples and print one result per line')
    options.add_argument('--schema',action='store_true',help='Print JSON Schema for a request')
    options.add_argument('--catalog',action='store_true',help='Print machine-readable options, presets and limits')
    options.add_argument('--input',metavar='JSONL',help='Read a JSONL file instead of stdin')
    opts=p.parse_args()
    from adapter import BattleAdapter
    adapter=BattleAdapter(opts.engine,catalog()) if opts.engine else None
    if adapter:
        adapter.catalog['models']['engine']['available']=True
    if opts.catalog:
        print(json.dumps(adapter.catalog if adapter else catalog(),ensure_ascii=True));return 0
    if opts.schema:
        from request_schema import schema
        print(json.dumps(schema(catalog())))
        return 0
    if opts.demo:
        opts.input=ROOT/'examples'/'requests.jsonl'
    if opts.input:
        with open(opts.input,encoding='utf-8') as stream:
            return batch(stream,adapter)
    return batch(sys.stdin,adapter)


if __name__=='__main__':
    raise SystemExit(main())
