"""Independent, data-calibrated, stage-six boss surrogate. Standard library only."""
import argparse
import json
import math
import random
import statistics
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Optional

# Max HP of the first boss after the fixed debuff, for four specific encounters.
HP = {1000: 4.54950318081161e19, 1100: 1.6088984794456e21,
      1200: 6.3694253702259e22, 1300: 2.44131709656234e24}
DT = 0.5
RATE = math.log(1.06)
CAP = 60 + math.log(1e9) / RATE
LINEAR, PAIR = 23563., 6671.  # rounded fit, see calibrate()
CONTACT = 8.0


def overtime(t):
    return 1e9 if t >= CAP else 1.06 ** max(0., t - 60.)


def integral(t, power):
    """Integral of overtime(s)**power from modeled first contact to t."""
    early = max(0., min(60., t) - CONTACT)
    rising = max(0., min(CAP, t) - 60.)
    return (early + math.expm1(RATE * power * rising) / (RATE * power)
            + max(0., t - CAP) * 1e9 ** power)


@dataclass(frozen=True)
class Build:
    """Counts of max-rank marks assigned to eight fixed units."""
    transfer: int = 8
    soul_split: int = 2
    timeless: int = 8
    bash: int = 5
    earthquake: int = 8

    def __post_init__(self):
        if any(type(n) is not int or not 0 <= n <= 8 for n in asdict(self).values()):
            raise ValueError('mark counts must be whole numbers from 0 to 8')
        if self.soul_split + self.bash > 7:
            raise ValueError('one final slot reserved for majesty')

    def lineup(self):
        rows = []
        for i in range(8):
            row = ['shadow_clone']
            for mark in ('timeless', 'earthquake', 'transfer'):
                if i < getattr(self, mark):
                    row.append(mark)
            if i == 0:
                row.append('majesty')
            elif i <= self.soul_split:
                row.append('soul_split')
            elif i <= self.soul_split + self.bash:
                row.append('bash')
            rows.append(tuple(row))
        return tuple(rows)


class IceEnv:
    """One pre-combat action, then automatic half-second updates. No game I/O."""
    def __init__(self, wave=1000, limit=450, *, proximity=1., exposure_budget=None):
        if type(wave) is not int or wave not in HP:
            raise ValueError('unsupported encounter')
        if not 0 < limit <= 1200 or limit % DT:
            raise ValueError('limit must be a positive multiple of 0.5 up to 1200')
        if not 0 <= proximity <= 1:
            raise ValueError('proximity must be in [0, 1]')
        if exposure_budget is not None and not 0 < exposure_budget <= 1200:
            raise ValueError('invalid stress-test budget')
        self.wave, self.limit = wave, limit
        self.proximity, self.budget = proximity, exposure_budget
        self.reset()

    def reset(self, seed=53):
        self.rng = random.Random(seed)
        self.seed, self.action = seed, None
        self.t = self.dealt = self.pending = self.exposure = self.near = 0.
        self.freeze = self.team_cd = self.soul = self.stun = 0.
        self.cd = [[0.] * 8 for _ in range(4)]
        self.status = 'choose'
        return self.observe()

    def observe(self):
        return dict(wave=self.wave, seconds=self.t, limit=self.limit, status=self.status,
                    hp_fraction=max(0., 1 - self.dealt / HP[self.wave]),
                    pending_fraction=self.pending / HP[self.wave], multiplier=overtime(self.t),
                    exposed_seconds=self.exposure, near_seconds=self.near,
                    frozen=self.t < self.freeze, stunned=self.t < self.stun)

    def step(self, action: Optional[Build] = None):
        if self.status == 'choose':
            if not isinstance(action, Build):
                raise ValueError('choose a Build once before combat')
            self.action, self.status = action, 'running'
        elif self.status != 'running':
            raise RuntimeError('episode ended, call reset')
        elif action is not None:
            raise ValueError('automatic combat has no actions')

        t, a = self.t, self.action
        if t >= CONTACT:
            # Fixed number of draws per interval keeps different choices paired by seed.
            draws = [self.rng.random() for _ in range(25)]
            if t >= self.team_cd:
                for i in range(a.timeless):
                    if t >= self.cd[0][i] and draws[i] < .18:
                        self.freeze, self.team_cd, self.cd[0][i] = t+6, t+8, t+14
                        break
            active = a.timeless if t < self.freeze else 8
            if t >= self.soul:
                for i in range(1, min(1 + a.soul_split, active)):
                    if t >= self.cd[1][i]:
                        self.soul, self.cd[1][i] = t+5, t+8
                        break
            # No additive credit for overlapping stuns. Boss resistance is uncertain.
            for i in range(active):
                if (a.soul_split < i <= a.soul_split + a.bash and
                        t >= self.cd[2][i] and draws[8+i] < .18):
                    self.stun, self.cd[2][i] = max(self.stun, t+1.3), t+2
                if i < a.earthquake and t >= self.cd[3][i] and draws[16+i] < .12:
                    self.stun, self.cd[3][i] = max(self.stun, t+1), t+6
            self.exposure += max(0., t + DT - max(t, self.freeze, self.stun))
            paired = t < self.soul and draws[24] < self.proximity
            self.near += DT * paired
            m = overtime(t + DT/2)
            self.pending += DT * m * (LINEAR * active / 8 +
                            PAIR * m * min(active, a.transfer) / 8 * paired)
            if t + DT >= self.freeze:
                self.dealt += self.pending
                self.pending = 0.
        self.t += DT
        if self.dealt >= HP[self.wave]:
            self.status = 'clear'
        elif self.budget is not None and self.exposure >= self.budget:
            self.status = 'stress_stop'
        elif self.t >= self.limit:
            self.status = 'censored'
        done = self.status != 'running'
        # Score the outcome, not an action inside the fight.
        reward = (1 + (self.limit - self.t) / self.limit if self.status == 'clear'
                  else min(1., self.dealt / HP[self.wave]) if done else 0.)
        return self.observe(), reward, done


def rollout(policy, seed=53, **kwargs):
    env = IceEnv(**kwargs)
    action = policy(env.reset(seed))
    obs, reward, done = env.step(action)
    while not done:
        obs, reward, done = env.step()
    return dict(obs, reward=reward, seed=seed, build=asdict(action))


def compare(seeds=(53, 54, 55), **kwargs):
    arms = {'paired': Build(), 'no_transfer': Build(transfer=0),
            'no_split': Build(soul_split=0), 'neither': Build(soul_split=0, transfer=0),
            'one_split': Build(soul_split=1, bash=6), 'half_transfer': Build(transfer=4),
            'no_timeless': Build(timeless=0), 'no_stuns': Build(earthquake=0, bash=0)}
    result = {}
    seeds = tuple(seeds)
    for name, build in arms.items():
        rows = [rollout(lambda _: build, s, **kwargs) for s in seeds]
        clears = [r['seconds'] for r in rows if r['status']=='clear']
        result[name] = dict(n=len(rows), cleared=len(clears),
                            censored=sum(r['status']=='censored' for r in rows),
                            stress_stop=sum(r['status']=='stress_stop' for r in rows),
                            mean_clear_seconds=statistics.mean(clears) if clears else None,
                            mean_exposure=statistics.mean(r['exposed_seconds'] for r in rows),
                            mean_progress=statistics.mean(1-r['hp_fraction'] for r in rows))
    return result


def _records(root, name):
    raw = (Path(root) / name).read_text(encoding='utf-8')
    if name.endswith('.ndjson'):
        return [json.loads(line) for line in raw.splitlines() if line.strip()]
    return json.loads(raw)


def calibrate(root):
    ctrl = _records(root, 'ice_control.json')
    ref = _records(root, 'ice-replay.json')
    trace = ref['trace']
    if len(ctrl) != 2 or {r['removed'] for r in ctrl} != {'transfer', 'soul_split'}:
        raise ValueError('expected one ablation per mark')
    for r in [ref] + ctrl:
        c = r['config']
        if (c['stage'],c['wave'],c['level'],c['seed']) != (6,1000,1000,53):
            raise ValueError('unexpected calibration cohort')
    linear = statistics.mean((i['firstMax']-i['lastHP'])/integral(i['seconds'],1) for i in ctrl)
    samples = []
    for frame in trace:
        t = frame['t']
        if 240 < t < 354 and frame['e']:
            hp, maximum = frame['e'][0][2:4]
            samples.append((maximum-hp-linear*integral(t,1))/integral(t,2))
    return {'linear':linear,'pair':statistics.median(samples),'trace_points':len(samples)}


def _curve_error(replay):
    c = replay['config']
    env = IceEnv(c['wave'], c['secondsLimit'])
    env.reset(c['seed'])
    errors = []
    for point in replay['trace']:
        if not point['e']:
            continue
        nearest = DT * math.floor(point['t']/DT + 0.5)
        while env.t < nearest and env.status in ('choose', 'running'):
            env.step(Build() if env.action is None else None)
        hp, maximum = point['e'][0][2:4]
        errors.append(abs(env.observe()['hp_fraction'] - hp / maximum))
    return dict(n=len(errors), mean_abs_hp_fraction=statistics.mean(errors),
                max_abs_hp_fraction=max(errors))


def validate(root):
    """Descriptive held-out checks. Repeated time cuts are not independent fights."""
    held = [r for r in _records(root, 'ice.ndjson') if r['config']['seed'] != 53]
    extended = _records(root, 'extended.json')
    held += _records(root, 'frontier.json') + [extended]
    checks = []
    for r in held:
        c = r['config']
        limit = c.get('secondsLimit', 450)
        result = rollout(lambda _: Build(), c['seed'], wave=c['wave'], limit=limit)
        checks.append(dict(wave=c['wave'], seed=c['seed'], limit=limit, actual=r['outcome'],
                           predicted=result['status'], final_hp_error=abs(result['hp_fraction']-
                                r['lastHP']/r['firstMax']),
                           observed_seconds=r['seconds'], predicted_seconds=result['seconds']))
    diffs = [abs(r['observed_seconds']-r['predicted_seconds']) for r in checks
             if r['actual']=='win' and r['predicted']=='clear']
    return dict(checks=checks, extended_curve=_curve_error(extended), matched_clears=len(diffs),
                mean_abs_seconds=statistics.mean(diffs) if diffs else None,
                correct_horizon=sum((r['actual']=='win')==(r['predicted']=='clear') for r in checks))


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--wave',type=int,choices=sorted(HP),default=1000)
    p.add_argument('--limit',type=float,default=450.)
    p.add_argument('--proximity',type=float,default=1.)
    p.add_argument('--exposure-budget',type=float)
    p.add_argument('--seeds',type=int,nargs='+',default=[53,54,55])
    p.add_argument('--validate',type=Path,metavar='DATA_DIR')
    args = p.parse_args()
    if args.validate:
        report = dict(fit=calibrate(args.validate), validation=validate(args.validate))
    else:
        report = compare(args.seeds,wave=args.wave,limit=args.limit,
                         proximity=args.proximity,exposure_budget=args.exposure_budget)
    print(json.dumps(report,indent=2,allow_nan=False))
