"""Optional, explicitly selected local battle adapter. Never selected by request data."""
import json
import math
import subprocess
import sys
from pathlib import Path
from copy import deepcopy

BUILD = 27012123
BOUNDS = dict(stage=(1,6), wave=(1,1500), seed=(0,2147483600),
              stride=(1,600), limit=(5,1200))
DEFAULTS = dict(stage=1, wave=93, seed=53, stride=6, limit=450)


def normalize(cfg, catalog):
    from experiments import keys, number, team
    keys(cfg, {'team','rng','saved','positions',*BOUNDS})
    if type(cfg.get('saved',False)) is not bool:
        raise ValueError('saved must be a boolean')
    saved = cfg.get('saved',False)
    if saved and ('team' in cfg or 'wave' in cfg):
        raise ValueError('Saved mode supplies its own team and wave')
    if cfg.get('rng','native') not in ('native','compat'):
        raise ValueError('Unsupported random stream')
    out = dict(rng=cfg.get('rng','native'))
    for k,(lo,hi) in BOUNDS.items():
        if k=='wave' and saved:
            continue
        out[k] = number(cfg.get(k,DEFAULTS[k]),lo,hi,field=k)
    if saved:
        if not any(slot['stage']==out['stage'] for slot in catalog.get('saved',[])):
            raise ValueError('No locally enabled saved formation for this stage')
        if 'positions' in cfg:
            maximum=next(s['seats'] for s in catalog['saved'] if s['stage']==out['stage'])
            positions=cfg['positions']
            if type(positions) is not list or len(positions)>maximum:
                raise ValueError('Invalid saved positions')
            seen=set()
            for pos in positions:
                keys(pos, {'seat','x','y'})
                seat=number(pos.get('seat'),1,maximum,field='seat')
                if seat in seen:
                    raise ValueError('Duplicate seat override')
                seen.add(seat)
                number(pos.get('x'),234,394,False,'x')
                number(pos.get('y'),174,244,False,'y')
            out['positions']=deepcopy(positions)
        return dict(out,saved=True)
    if 'positions' in cfg:
        raise ValueError('Custom teams specify x and y on each member')
    raw = cfg.get('team','baseline')
    if type(raw) is str:
        out['team'] = team(raw)
        return out
    if type(raw) is not list or any(type(m) is not dict for m in raw):
        raise ValueError('Invalid engine team')
    units = {u['id']:u for u in catalog['units']}
    out['team'] = team([{k:v for k,v in row.items() if k!='aw'} for row in raw])
    for seat,member in zip(out['team'],raw):
        if 'aw' not in member:
            continue
        choices = member['aw']
        allowed = units[seat['id']].get('aw',[])
        if (type(choices) is not list or len(choices)!=3
                or any(type(v) is not str or v not in allowed for v in choices)
                or len(set(choices))!=3):
            raise ValueError('Expected three different eligible awakening IDs')
        seat['aw'] = choices[:]
    return out


def check_result(out, cfg):
    if (type(out) is not dict or out.get('build')!=BUILD
            or out.get('model')!='isolated-battle-v1'
            or out.get('outcome') not in ('win','loss','timeout')):
        raise ValueError('Incompatible battle result or build')
    if (not math.isfinite(out['seconds']) or out['seconds']<0 or out['ticks']<1
            or out['telemetry']['ticks']!=out['ticks']):
        raise ValueError('Invalid battle timing')
    if (out['reason']=='callback') != (out['outcome'] in ('win','loss')):
        raise ValueError('Outcomes require a settlement callback')
    if any(out['config'].get(k)!=v for k,v in cfg.items()):
        raise ValueError('Input and reported configuration differ')
    seats=out['telemetry']['seats']
    roster=out['config']['team']
    if len(seats)!=len(roster) or len(out['initial'])!=len(roster):
        raise ValueError('Incomplete roster')
    for i,(r,spawn,member) in enumerate(zip(seats,out['initial'],roster),1):
        if (r['seat']!=i or not r['attached'] or spawn['seat']!=i
                or spawn['id']!=member['id'] or spawn['level']!=member['level']):
            raise ValueError('Unverified initial roster')
        for k in ('damage','taken','healed','kills','skillDamage','itemDamage','shieldTaken','itemHealing'):
            if not math.isfinite(r[k]) or r[k]<0:
                raise ValueError('Invalid counter')
    trace=out.get('trace',[])
    if trace and (trace[0]['tick']!=0 or trace[-1]['tick']!=out['ticks'] or
                  any(a['tick']>=b['tick'] for a,b in zip(trace,trace[1:]))):
        raise ValueError('Invalid replay boundaries')
    return out


class BattleAdapter:
    """The user chooses a trusted adapter via a CLI argument. No shell invocation."""
    def __init__(self, path, catalog):
        self.path = Path(path).expanduser().resolve(strict=True)
        if not self.path.is_file() or self.path.suffix!='.py':
            raise ValueError('Select a trusted Python battle adapter')
        meta = self.call({'op':'catalog'},60)
        if meta.get('build')!=BUILD:
            raise ValueError('Incompatible battle adapter build')
        self.catalog = deepcopy(catalog)
        self.catalog['models']['engine']['available']=True
        self.catalog.update(aw_names=meta.get('aw_names',{}), saved=meta.get('saved',[]), available=True)
        for unit in self.catalog['units']:
            extra = meta.get('choices',{}).get(unit['id'],{})
            unit.update(aw=extra.get('aw',[]),defaults=extra.get('defaults',[]))

    def call(self, req, limit):
        try:
            p = subprocess.run([sys.executable,'-B',str(self.path)],input=json.dumps(req),
                               capture_output=True, text=True,timeout=limit,check=False)
        except (OSError,subprocess.TimeoutExpired) as e:
            raise ValueError('Adapter unavailable or timed out. No outcome recorded.') from e
        if p.returncode:
            raise ValueError('Local adapter rejected the run. Check build, dependencies and formation.')
        return json.loads(p.stdout)

    def run(self, cfg, detail='trace'):
        cfg=normalize(cfg,self.catalog)
        result=self.call(dict(op='run',detail=detail,config=cfg),900)
        return check_result(result,cfg)
