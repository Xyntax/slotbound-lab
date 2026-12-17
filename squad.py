"""Original synthetic multi-target sandbox. No game or file access.

The public entry point is compare(cfg, catalog). See squad.md for assumptions.
"""
from math import ceil, hypot
from random import Random
from statistics import mean

DT = 0.2
EVENT_CAP = 600
MODELED_MARKS = set("""
fortify pierce brace volley blind transfer overdrive relentless bash knockback
poison block lifesteal self_destruct fear chain chill shrink enlarge execute
earthquake skyward_strike meteor shadow_clone soul_split revival majesty ruin
colossus_descent overlord undying_soul timeless amplify
""".split())

# Rank-two and rank-three approximations. Each triple describes cooldown,
# aggregate attack coefficient per target and maximum number of targets.
# These summarize selected effects. They do not encode the original animation.
_PROFILES = {
    'W10a': ((4,0,0),(4,0,0)), 'W10b': ((4,1,2),(4,1.3,3)),
    'W20a': ((4,1.2,1),(4,1,2)), 'W20b': ((4,1,1),(4,1.1,2)),
    'W30a': ((5,0,0),(6,0,0)), 'W30b': ((5,1.1,3),(6,1,3)),
    'W40a': ((6,1.4,1),(7,.9,3)), 'W50b': ((7,.6,2),(8,.7,3)),
    'A10a': ((4,.8,2),(4,1,3)), 'A10b': ((4,1.8,1),(4,2,1)),
    'A20a': ((4,1.2,1),(4,2.55,1)), 'A20b': ((4,1.2,2),(5,2,1)),
    'A30a': ((5,1.5,1),(6,2,1)), 'A30b': ((6,1.1,3),(7,1.4,3)),
    'A40a': ((7,2.1,1),(8,3,1)), 'A40b': ((7,1.7,1),(8,2.4,1)),
    'A50b': ((7,2.4,1),(8,3,1)), 'S10a': ((4,1.4,1),(4,1.7,1)),
    'S10b': ((4,.5,1),(4,1.3,1)), 'S20a': ((5,0,0),(5,0,0)),
    'S20b': ((5,0,0),(5,1.6,1)), 'S30a': ((5,1.2,2),(6,1.5,2)),
    'S30b': ((5,1.3,1),(6,1.25,3)), 'S40a': ((7,1.5,1),(7,1.8,1)),
    'S40b': ((7,1.3,3),(8,1.8,4)), 'S50a': ((7,1.8,1),(8,2,1)),
    'S50b': ((7,0,0),(8,0,0)), 'M10a': ((4,1.1,3),(4,.4,3)),
    'M10b': ((4,0,0),(4,0,0)), 'M20a': ((4,1.25,1),(5,.9,3)),
    'M30a': ((6,1.1,2),(7,1.1,3)), 'M40a': ((6,4.8,1),(6,6.6,1)),
    'M40b': ((6,1.6,1),(7,1.8,2)), 'H10a': ((4,1.2,2),(4,1.4,2)),
    'H10b': ((4,2,2),(4,2.2,3)), 'H20a': ((4,1.3,1),(5,1,2)),
    'H20b': ((4,1.6,1),(5,1.8,1)), 'H30a': ((7,1.2,3),(8,1.6,4)),
    'H50a': ((7,1.2,1),(8,1.4,2)), 'H50b': ((8,2,1),(9,2.4,1)),
    'D10a': ((4,2.4,1),(5,3,1)), 'D10b': ((4,1.2,2),(6,1.6,2)),
    'D20a': ((5,1.15,1),(6,.8,3)), 'D20b': ((4,1.5,1),(6,.9,4)),
    'D30a': ((6,1.8,1),(7,1.8,2)), 'D30b': ((6,1.1,2),(7,.8,3)),
    'D40a': ((7,1.4,1),(7,1.4,2)), 'D40b': ((7,1.6,3),(7,1.8,4)),
    'D50a': ((8,4,1),(9,4.5,1)), 'D50b': ((8,1.8,3),(9,2,4)),
    'M20b': ((8,0,1),(10,0,1)), 'M30b': ((8,0,1),(8,0,1)),
    'M50a': ((8,0,1),(9,0,2)), 'M50b': ((8,0,3),(8,0,3)),
    'H40b': ((8,0,2),(9,0,3)),
    'J10a': ((7,0,1),(10,0,2)), 'J10b': ((7,0,1),(8,0,2)),
}
_PASSIVES = {'W40b','W50a','A50a','H40a','H30b'}
PROFILES = {name + suffix: pair[i] for name,pair in _PROFILES.items()
            for i,suffix in enumerate(('', '3'))}
PROFILES['J10'] = (6,0,1)
CAST_REACH = {'S50a':170, 'S50a3':180, 'D50a':150, 'D50a3':160}
MODELED_SKILLS = set(PROFILES) | {p+s for p in _PASSIVES for s in ('', '3')}


def growth(level):
    """Multipliers for health, attack and attack speed."""
    common = min(level,30)-1 + .5*max(0,level-30)
    speed = min(level,30)-1 + .5*min(170,max(0,level-30)) + .1*max(0,level-200)
    return 1+.015*common, 1+.01*common, 1+.005*speed


def distance(a,b):
    return hypot(a.x-b.x, a.y-b.y)


def advance(a,b,dist,speed):
    fraction = min(1., DT * speed / max(.001,dist))
    a.x += (b.x-a.x)*fraction
    a.y += (b.y-a.y)*fraction


def nearest(source, units):
    best, best_d = None, float('inf')
    for target in units:
        if target.hp <= 0:
            continue
        dx,dy = target.x-source.x,target.y-source.y
        d = dx*dx+dy*dy
        if d < best_d:
            best,best_d = target,d
    return best


def nearby(source, units, radius, limit):
    return sorted((u for u in units if u is not source and u.hp > 0
                   and distance(source,u) <= radius), key=lambda u: distance(source,u))[:limit]


class Ally:
    def __init__(self, row, base, seed):
        h, a, s = growth(row['level'])
        self.uid = row['id']
        self.damage = self.healing = self.taken = 0.
        self.attacks = self.casts = 0
        self.triggers, self.damage_by_source = {}, {}
        self.family = self.uid[:4]
        self.high = base['rank'] == 3
        self.faction = base.get('faction')
        self.m = {k:v for k,v in row.get('marks',{}).items() if v>0}
        self.rng = Random(seed)
        self.target = None
        self.hp = self.maxhp = base['hp']*h
        self.atk = base['atk']*a
        self.aspd = base['aspd']*s
        self.reach = base['distance']
        self.speed = 62 if self.uid.startswith('H') else 42 if self.reach < 100 else 32
        self.x,self.y = row['x'],row['y']
        self.left = self.cast = self.busy = self.guard = self.counter = self.buff = 0.
        self.revive_at = self.boost = self.shield = self.expire = self.large = 0.
        self.combo = self.hits = self.followers = self.judgments = 0
        self.last = -10
        self.cast_reach = CAST_REACH.get(self.uid,self.reach)
        self.judgment_target = None
        self.signal = self.boss_hits = 0
        self.memory_end = self.memory_pool = 0.
        self.echo_until = self.arsenal_until = self.spears = 0
        self.echo_used = set()
        self.deployed = False
        if self.family=='M50a':
            self.cast=2.+DT
        self.spirit = self.revived = self.saved = self.rescued = self.charged = False
        self.cd = {}
        self.profile = PROFILES.get(self.uid) if base.get('skill') else None

    def roll(self, key, t, probability, cooldown):
        if t < self.cd.get(key,0) or self.rng.random() >= probability:
            return False
        self.cd[key] = t + cooldown
        return True

    def diagnostics(self):
        return dict(id=self.uid, seat=self.seat, damage=self.damage, healing=self.healing,
                    damage_taken=self.taken, attacks=self.attacks, casts=self.casts,
                    triggers=self.triggers, damage_by_source=self.damage_by_source,
                    attack_type='projectile' if self.reach>=100 else 'melee')


class Companion:
    # Independent movement and HP. All contributions belong to the owner's seat.
    def __init__(self,owner,kind,hp,atk,speed=42,reach=50,aspd=1.):
        self.owner,self.label,self.kind=owner,owner.label,kind
        self.x,self.y=owner.x,owner.y
        self.hp=self.maxhp=hp
        self.atk,self.speed,self.reach,self.aspd=atk,speed,reach,aspd
        self.left=0.


class Enemy:
    def __init__(self, i, cfg, rng, hp_factor, atk_factor):
        mode = cfg['mode']
        self.label = 'E'+str(i+1)
        self.boss = mode=='boss'
        self.elite = mode=='judgment' and i%3==0
        self.ranged = mode=='ranged'
        self.birth = (i//4 if mode=='swarm' else i) * cfg['spawn']
        self.x = 555 + rng.uniform(-10,10)
        self.y = 209 if self.boss else 176 + i%5*16 + rng.uniform(-4,4)
        self.hp = self.maxhp = cfg['hp']*hp_factor
        self.remainder = 0.
        self.atk = cfg['atk']*atk_factor
        self.reach = max(145,cfg['range']) if self.ranged else cfg['range']
        self.speed = (66 if mode=='swarm' else 30 if self.ranged else 39)*rng.uniform(.9,1.1)
        self.period = rng.uniform(.95,1.25)
        self.left = rng.uniform(.15,.7)
        self.pulse = 5.0
        self.stun = self.blind = self.silence = self.chill = self.weak = self.soul = 0.
        self.slow = self.cut = self.vulnerable = self.poison = self.poison_rate = 0.
        self.poison_tick = 0.
        self.owner = self.target = self.card = None


class Trial:
    def __init__(self, cfg, team, units, seed):
        self.cfg, self.seed, self.time = cfg,seed,0.
        self.party = [Ally(row,units[row['id']],seed*101+i+17) for i,row in enumerate(team)]
        self.companions = []
        self.queens = [a for a in self.party if a.family=='H40b']
        self.mirrors = [a for a in self.party if a.family=='M50a']
        self.arsenals = [a for a in self.party if a.family=='S50a']
        self.wings = self.signal = 0.
        self.event_log = []
        self.event_count = 0
        self.logging = False
        for seat, a in enumerate(self.party,1):
            a.seat, a.label = seat, 'A'+str(seat)
        kinds = {}
        for a in self.party:
            kinds.setdefault(a.faction,set()).add(a.uid[:4])
        self.healing = (1.,1.,1.2,1.35)[min(3,len(kinds.get('holy',())))]
        self.abyss = (1.,1.,1.2,1.3,1.4)[min(4,len(kinds.get('abyss',())))]
        self.arcane = (1.,1.,1.12,1.22,1.4)[min(4,len(kinds.get('arcane',())))]
        level = max(a.m.get('majesty',0) for a in self.party)
        rng = Random(seed)
        self.size = 1 if cfg['mode']=='boss' else cfg['enemies']
        self.all = [Enemy(i,cfg,rng,1-(0,.15,.23,.30,.38,.45)[level],
                          1-(0,.12,.20,.27,.35,.42)[level]) for i in range(self.size)]
        self.initial = sum(e.maxhp for e in self.all)
        self.active = []
        self.next_enemy = self.kills = self.damage = self.freeze = self.lock = 0
        self.delayed = []
        self.neighbors = {}
        self.traces = []
        self.mult = 1.

    def adjacent(self,source,radius,limit):
        # Reuse one sorted enemy list across attackers within a single step.
        if source not in self.neighbors:
            ranked = [(distance(source,v),v) for v in self.active if v is not source and v.hp>0]
            ranked.sort(key=lambda pair:pair[0])
            self.neighbors[source] = ranked
        matches = []
        for d,v in self.neighbors[source]:
            if d>radius or len(matches)>=limit:
                break
            if v.hp>0:
                matches.append(v)
        return matches

    def log(self,kind,source,target,damage=0.,healing=0.):
        if self.logging:
            self.event_count+=1
            if len(self.event_log)<EVENT_CAP:
                self.event_log.append(dict(time=self.time,type=kind,source=source.label,
                    target=target.label if target else None,damage=damage,healing=healing))

    def trigger(self,a,key,target=None):
        a.triggers[key]=a.triggers.get(key,0)+1
        if self.logging:
            self.log('trigger_'+key,a,target)

    def heal(self,source,target,amount,kind='heal'):
        if target.hp<=0:
            return
        before=target.hp
        target.hp=min(target.maxhp,before+amount*self.healing*(.5 if self.time>60 else 1))
        gained=target.hp-before
        if gained>0:
            source.healing+=gained
            self.log(kind,source,target,healing=gained)

    def deal(self,a,e,amount,kind):
        if e.hp <= 0 or amount <= 0:
            return 0.
        if self.time < e.vulnerable:
            amount *= 1.15
        if a.faction=='abyss' and self.time < getattr(e,'abyss_until',0):
            amount *= self.abyss
        # Compensated subtraction preserves small hits on very large HP pools.
        # Apply only the remaining health on a lethal hit and exclude overkill.
        applied=min(e.hp,amount)
        adjusted=applied+e.remainder
        after=max(0.,e.hp-adjusted)
        e.remainder=adjusted-(e.hp-after)
        e.hp=after
        self.damage += applied
        a.damage+=applied
        a.damage_by_source[kind]=a.damage_by_source.get(kind,0.)+applied
        self.log(kind,a,e,damage=applied)
        if e.hp <= 0:
            self.kills += 1
            self.log("kill",a,e)
            if a.family=='H30b' and a.hp>0:
                self.charge(a,e)
            a.charged = 'overdrive' in a.m
            if 'overlord' in a.m:
                self.trigger(a,'overlord',e)
                a.followers = min((0,2,3,4,4,4)[a.m['overlord']],a.followers+1)
            if a.family=='W40b' and a.roll('harvest',self.time,1,5 if a.high else 3):
                self.trigger(a,'harvest',e)
                a.shield, a.expire = .15*a.maxhp, self.time + (3 if a.high else 2)
                if a.high:
                    for other in self.adjacent(e,64,3):
                        self.deal(a,other,.7*a.atk*self.mult,'harvest')
        return applied

    def charge(self,a,e):
        self.trigger(a,'signal_charge',e)
        a.signal+=1
        if a.signal==4:
            a.signal=0
            self.trigger(a,'wings_of_victory' if a.high else 'victory_signal')
            if a.high:
                self.wings=self.time+4
            else:
                self.signal=self.time+4

    def summon(self,a,power):
        existing=[p for p in self.companions if p.owner is a and p.hp>0]
        def add(kind,*stats):
            self.trigger(a,'summon_'+kind)
            pet=Companion(a,kind,*stats)
            self.companions.append(pet)
            return pet

        if a.family=='M20b':
            a.busy=1.05
            if existing:
                pet=existing[0]
                self.heal(a,pet,50 if a.high else 35,'companion_heal')
            elif a.high:
                pet=add('bear',1.1*a.maxhp,.9*a.atk)
            else:
                pet=add('boar',.75*a.maxhp,.8*a.atk)
            if a.high:
                for e in self.active:
                    if e.hp>0 and distance(pet,e)<=150:
                        e.target=pet
                        self.trigger(a,'bear_taunt',e)
        elif a.family=='M30b':
            if existing:
                self.trigger(a,'flame_burst')
                for v in nearby(existing[0],self.active,50,3 if a.high else 2):
                    self.deal(a,v,power*(1.1 if a.high else .7)*self.mult,'flame_burst')
            elif a.high:
                add('fire_spirit',170,18,55,55,.8)
            else:
                add('fire_spirit',100,12,60,50,.7)
        else:
            # A declared sensitivity assumption in place of an unknown roster.
            for _ in range(min(2 if a.deployed else 3,3-len(existing))):
                add('undead',.2*a.maxhp,.2*a.atk)
            a.deployed=True

    def companion_turn(self,p):
        if p.hp<=0 or p.owner.hp<=0:
            return
        p.left=max(-DT,p.left-DT)
        e=nearest(p,self.active)
        if e is None:
            p.left=0.
            return
        dist=distance(p,e)
        if dist>p.reach:
            p.left=0.
            advance(p,e,dist,p.speed)
        elif p.left<=1e-8:
            self.trigger(p.owner,p.kind+'_attack',e)
            self.deal(p.owner,e,p.atk*self.mult,p.kind)
            p.left+=1/p.aspd

    def store_memory(self,lost):
        for b in self.queens:
            if b.hp>0 and self.time<b.memory_end:
                cap=4*b.atk if b.high else 3*min(150,b.atk)
                b.memory_pool=min(cap,b.memory_pool+lost*(.35 if b.high else .3))

    def settle_memory(self,b):
        pool=b.memory_pool
        b.memory_end=b.memory_pool=0.
        if b.hp<=0 or pool<=0:
            return
        self.trigger(b,'memory_release')
        wounded=sorted((a for a in self.party if 0<a.hp<a.maxhp),
                       key=lambda a:a.hp/a.maxhp)[:3 if b.high else 2]
        for a in wounded:
            self.heal(b,a,pool/len(wounded),'memory_heal')
        if b.high:
            self.delayed.append((self.time+.75,'requital',b,0,0,.5*pool,1,260))

    def card(self,a,e):
        if a.rng.random()<.5:
            e.card=a
            self.trigger(a,'card_pending',e)
            return
        options=[]
        for b in self.party:
            if b is a or b.hp<=0 or (self.time<self.freeze and 'timeless' not in b.m):
                continue
            v=nearest(b,self.active)
            if v and distance(v,b)<=b.reach:
                options.append((b,v))
        if options:
            b,v=a.rng.choice(options)
            self.trigger(a,'card_assist',b)
            self.attack(b,v,b.atk)
        else:
            self.trigger(a,'card_miss')

    def follow_cast(self,a,e,power,coef):
        # Echoes copy a nominal primary coefficient and cannot trigger more casts.
        if coef>0:
            for b in self.mirrors:
                if (b is not a and b.hp>0 and b.echo_until>self.time and
                        a not in b.echo_used and len(b.echo_used)<b.profile[2]):
                    b.echo_used.add(a)
                    self.trigger(b,'spell_echo',a)
                    self.deal(b,e,(.8*b.atk if b.high else .5*power)*coef*self.mult,'spell_echo')
        for b in self.arsenals:
            if b is not a and b.hp>0 and b.arsenal_until>self.time and b.spears:
                target=nearest(b,self.active)
                if target and distance(b,target)<=b.cast_reach:
                    b.spears-=1
                    self.trigger(b,'arsenal_spear',a)
                    self.deal(b,target,b.atk*self.mult,'arsenal_spear')

    def hurt(self,a,e,value):
        if isinstance(a,Companion):
            loss=min(a.hp,value)
            a.hp-=loss
            if loss:
                self.log('companion_hit',e,a,damage=loss)
                if a.hp<=0:
                    self.log('companion_down',e,a)
            return
        t,m = self.time,a.m
        if a.hp <= 0 or t < a.guard:
            if a.hp > 0 and t < a.counter:
                self.trigger(a,'counter',e)
                self.deal(a,e,value,'counter')
            return
        if 'block' in m and a.rng.random() < (0,.15,.18,.22,.26,.30)[m['block']]:
            self.trigger(a,'block',e)
            return
        if a.faction=='abyss':
            e.abyss_until = t+5
        if 'enlarge' in m and t>=a.large:
            n=m['enlarge']
            if a.rng.random() < .15:
                self.trigger(a,'enlarge',a)
                a.large=t+2.5+.5*n
                a.shield=a.maxhp*(0,.3,.32,.35,.38,.4)[n]
                a.expire=a.large
        if t < a.buff and a.family in ('W20a','H20a','S20a'):
            value *= .7 if a.family=='S20a' else .8
        if 'fortify' in m:
            self.trigger(a,'fortify',a)
        value *= 1-(0,.15,.22,.27,.31,.34)[m.get('fortify',0)]
        if t < a.expire:
            absorbed=min(a.shield,value)
            a.shield-=absorbed
            value-=absorbed
        before=a.hp
        a.hp=max(0.,a.hp-value)
        if a.hp<before:
            a.taken+=before-a.hp
            if self.queens:
                self.store_memory(before-a.hp)
            self.log('enemy_hit',e,a,damage=before-a.hp)
        if a.hp > 0:
            return
        self.log('down',e,a)
        a.memory_end=a.memory_pool=a.echo_until=a.arsenal_until=0.
        for p in self.companions:
            if p.owner is a:
                p.hp=0.
        if 'self_destruct' in m:
            self.trigger(a,'self_destruct',a)
            for target in nearby(a,self.active,72,8):
                self.deal(a,target,a.maxhp*(.5+.1*m['self_destruct'])*self.mult,'self_destruct')
                target.stun=max(target.stun,1.)
        if 'undying_soul' in m:
            self.trigger(a,'undying_soul',a)
            a.spirit=True
        elif 'revival' in m and not a.revived:
            a.revived=True
            a.revive_at=t+1.6
        elif not a.rescued:
            saver=next((b for b in self.party if b.hp>0 and b.family=='A50a' and not b.saved),None)
            if saver and 'self_destruct' not in m:
                self.trigger(saver,'celestial_return',a)
                saver.saved=a.rescued=True
                a.hp=a.maxhp*(.6 if saver.high else .4)
                self.log('revive',saver,a)
                a.cast=0.

    def spell(self,a,e,power):
        cd,coef,n=a.profile
        key, high, t=a.family,a.high,self.time
        a.casts+=1
        self.log('cast',a,e)
        if 'amplify' in a.m:
            self.trigger(a,'amplify',a)
        a.cast=cd
        a.busy=.4
        if key=='D50a':
            if a.judgment_target is not e:
                a.judgment_target=e
                a.judgments=0
            coef=((4.5,6.5,8.5) if high else (4,5.5,7))[min(2,a.judgments)]
            a.judgments+=1
        if self.mirrors or self.arsenals:
            self.follow_cast(a,e,power,coef)
        if key in ('M20b','M30b','M50b'):
            self.summon(a,power)
            return
        if key=='H40b':
            if not a.memory_end:
                a.memory_end=t+(5 if high else 4)
                a.memory_pool=0.
            return
        if key=='M50a':
            a.echo_until=t+(6 if high else 5)
            a.echo_used.clear()
            return
        if key=='J10':
            self.card(a,e)
            return
        if key=='S50a':
            a.arsenal_until=t+(5 if high else 4)
            a.spears=3 if high else 2
            a.busy=a.arsenal_until-t
        if key=='W10a':
            a.guard=t+(1.5 if high else 1)
            a.counter=a.guard if high else 0
            a.busy=a.guard-t
        elif key in ('W30a','W50b'):
            for u in sorted((u for u in self.party if u.hp>0),key=lambda u:u.hp/u.maxhp)[:3]:
                u.shield=max(u.shield if u.expire>t else 0,.4*a.maxhp/3)
                u.expire=t+3
        elif key in ('W20a','S20a','H20a','S20b','H20b','H50b','S50b'):
            a.buff=t+(4 if key=='S50b' and high else 3)
            if key=='S20a' and high:
                a.guard=t+1.5
        elif key=='M10b':
            a.busy=3
            for j in range(1,7):
                self.delayed.append((t+.5*j,'heal',a,0,0,.07 if high else .05,3 if high else 2,0))
        elif key=='M40a':
            a.busy=3
            steps=(.2,.2,.35,.35,.55,.55) if high else (.4,.4,.8,.8,1.2,1.2)
            for j,mul in enumerate(steps):
                self.delayed.append((t+.4+.5*j,'ray',a,0,0,power*mul,3 if high else 1,0))
            return
        elif key=='H10b':
            a.hp*=.85 if high else .90
        elif key=='D10a':
            a.busy=1.2 if high else 2.
        elif key=='J10b':
            for b in sorted((b for b in self.party if b is not a and b.hp>0),
                            key=lambda b:-b.cast)[:n]:
                b.cast=max(0.,b.cast-2.)
            return
        if not n:
            return
        radius=70*(1+.25+.05*a.m['amplify']) if 'amplify' in a.m else 70
        targets=[e]+self.adjacent(e,radius,n-1) if n>1 else [e]
        for v in targets:
            if key in ('D30b','M20a','H50a','J10a','H20b','H10a'):
                duration={'D30b':1.5 if high else 1,'M20a':1,'H50a':3,'J10a':3,
                          'H20b':.5,'H10a':.5}[key]
                if not (v.boss and key=='J10a'):
                    v.stun=max(v.stun,duration*(.5 if v.boss else 1))
            if key=='D30a':
                v.silence=t+(3 if high else 2)*(.5 if v.boss else 1.)
            if key=='D40a':
                v.cut,v.weak=(.1 if v.boss else .35),t+3
            if key=='A20b' and high:
                v.vulnerable=t+3
            if key in ('S10a','M30a','H30a','A40a') and not v.boss:
                self.neighbors.clear()
                v.x=min(610,v.x+15)
            if key in ('W20b','A20a'):
                v.slow,v.chill=.3,t+2
            if key=='S40a' and not v.boss:
                self.neighbors.clear()
                v.x-=min(30,max(0,v.x-a.x))
            bonus=.5 if key=='A10b' and high and v.hp<=.5*v.maxhp else 0
            hit=self.deal(a,v,power*(coef+bonus)*self.mult,'skill')
            if key=='D20a':
                self.heal(a,a,a.maxhp*(.04 if high else .08))
            if key in ('M40b','M30a'):
                u=min((b for b in self.party if b.hp>0), key=lambda b:b.hp/b.maxhp, default=None)
                if u is not None:
                    self.heal(a,u,.5*hit if key=='M40b' else .06*u.maxhp)

    def events(self):
        t=self.time
        for b in self.queens:
            if b.memory_end and t+1e-8>=b.memory_end:
                self.settle_memory(b)
        keep=[]
        for event in self.delayed:
            due,kind,a,x,y,amount,n,radius=event
            if t+1e-8<due:
                keep.append(event)
            elif kind=='meteor':
                victims=[e for e in self.active if e.hp>0 and hypot(e.x-x,e.y-y)<=radius]
                for v in sorted(victims,key=lambda e:hypot(e.x-x,e.y-y))[:n]:
                    self.deal(a,v,amount*self.mult,'meteor')
            elif a.hp>0 and kind=='heal':
                for b in sorted((b for b in self.party if b.hp>0),key=lambda b:b.hp/b.maxhp)[:n]:
                    self.heal(a,b,b.maxhp*amount)
            elif a.hp>0 and kind=='requital':
                v=max((e for e in self.active if e.hp>0 and distance(a,e)<=radius),
                      key=lambda e:e.hp,default=None)
                if v:
                    self.deal(a,v,amount*self.mult,'requital')
            elif a.hp>0 and kind=='ray':
                victims=nearby(a,self.active,float('inf'),n)
                if victims:
                    for j in range(n):
                        self.deal(a,victims[j%len(victims)],amount*self.mult,'ray')
        self.delayed=keep

    def attack(self,a,e,power):
        t,m=self.time,a.m
        a.hits+=1
        a.attacks+=1
        if a.family=='H30b' and e.boss:
            a.boss_hits+=1
            if a.boss_hits%6==0:
                self.charge(a,e)
        if 'relentless' in m:
            self.trigger(a,'relentless',e)
            n=m['relentless']
            a.combo=min((0,4,4,5,5,6)[n],a.combo+1) if t-a.last<=.5 else 1
        a.last=t
        bonus=1.
        if 'brace' in m and a.hits%2==0:
            self.trigger(a,'brace',e)
            bonus*=(0,1.25,1.35,1.5,1.65,1.8)[m['brace']]
        if 'volley' in m and a.hits%3==0:
            self.trigger(a,'volley',e)
            bonus+=(0,.4,.6,.8,1,1.3)[m['volley']]
        if a.charged:
            self.trigger(a,'overdrive',e)
            bonus+=.5+.5*m['overdrive']
            a.charged=False
        if a.family=='H40a' and a.roll('flurry',t,.2,2):
            self.trigger(a,'flurry',e)
            bonus+=1.8 if a.high else 1.
        if a.family=='S50b' and t<a.buff:
            bonus+=.3
            for v in self.adjacent(e,55,2 if a.high else 1):
                self.deal(a,v,.6*power*self.mult,'lance')
        if 'timeless' in m and t>=self.lock:
            n=m['timeless']
            duration=(0,3,3.5,4,5,6)[n]
            if a.roll('timeless',t,(0,.08,.1,.12,.15,.18)[n],duration+8):
                self.trigger(a,'timeless',e)
                self.freeze,self.lock=t+duration,t+duration+2
        if 'soul_split' in m and t>=e.soul and a.roll('soul',t,1,8):
            self.trigger(a,'soul_split',e)
            e.soul=t+2.5+.5*m['soul_split']
            e.sx,e.sy=min(590,e.x+(20 if e.boss else 26)),e.y
        raw=bonus*power*self.mult
        dealt=self.deal(a,e,raw,'basic')
        if 'lifesteal' in m:
            self.trigger(a,'lifesteal',a)
            self.heal(a,a,dealt*(.02+.02*m['lifesteal']),'lifesteal')
        if 'transfer' in m:
            n=m['transfer']
            cap=(0,1,1,2,2,3)[n]
            # A soul is a nearby hit opportunity with shared HP, never an extra enemy.
            options=[(distance(e,v),v) for v in self.adjacent(e,36,cap)]
            if e.hp>0 and e.soul>t:
                d=hypot(e.x-e.sx,e.y-e.sy)
                if d<=36:
                    options.append((d,e))
            if options:
                self.trigger(a,'transfer',e)
            for _,v in sorted(options,key=lambda x:x[0])[:cap]:
                source='transfer_soul' if v is e else 'transfer_nearby'
                self.trigger(a,source,v)
                self.deal(a,v,raw*(0,.30,.40,.35,.40,.30)[n]*self.mult,source)
        if 'pierce' in m:
            n=m['pierce']
            for v in self.adjacent(e,62,(0,1,1,2,2,3)[n]):
                self.trigger(a,'pierce',v)
                self.deal(a,v,power*(0,.25,.35,.35,.45,.35)[n]*self.mult,'pierce')
        if 'chain' in m and a.rng.random()<.30:
            self.trigger(a,'chain',e)
            for v in self.adjacent(e,110,m['chain']):
                self.deal(a,v,power*.4*self.mult,'chain')
        if a.family=='W50a' and a.hits%7==0:
            self.trigger(a,'flash',e)
            self.deal(a,e,power*(3 if a.high else 1.5)*self.mult,'flash')
            if a.high:
                for v in self.adjacent(e,85,2):
                    self.deal(a,v,power*1.5*self.mult,'flash')
        if 'earthquake' in m:
            n=m['earthquake']
            if a.roll('quake',t,.12,(0,7,7,6.5,6.5,6)[n]):
                self.trigger(a,'earthquake',e)
                for v in self.active:
                    v.stun=max(v.stun,1. if v.boss else 2.)
                    self.deal(a,v,power*(.8+.2*n),'earthquake')
        if 'meteor' in m and a.roll('meteor',t,.10,6):
            self.trigger(a,'meteor',e)
            size=2+int(a.maxhp>=500)+int(a.maxhp>=1000)
            self.delayed.append((t+1.3,'meteor',a,e.x,e.y,power*(1.5+.3*m['meteor']),size,25*size))
        if 'colossus_descent' in m and a.hits%5==0:
            self.trigger(a,'colossus_descent',e)
            n=m['colossus_descent']
            for v in [e]+self.adjacent(e,80,4):
                self.deal(a,v,power*(0,.4,.5,.6,.75,.9)[n]*(0,1,1.4,2,2.4,3)[n]*self.mult,'colossus_descent')
                v.stun=max(v.stun,(0,0,0,.4,.6,.8)[n])
        if e.hp<=0:
            return
        if 'chill' in m:
            self.trigger(a,'chill',e)
            e.slow=(.2+.05*m['chill'])*(.5 if e.boss else 1)
            e.chill=t+2
        if 'bash' in m and a.roll('bash',t,.18,2):
            self.trigger(a,'bash',e)
            e.stun=max(e.stun,.3+.2*m['bash'])
        if 'blind' in m and a.roll('blind',t,.16,2):
            self.trigger(a,'blind',e)
            e.blind=t+(0,.4,.6,.8,1,1.3)[m['blind']]
        if 'fear' in m:
            n=m['fear']
            if a.roll('fear',t,(0,.15,.17,.19,.22,.25)[n],(0,3,3,2.8,2.6,2.4)[n]):
                self.trigger(a,'fear',e)
                e.stun=max(e.stun,(.7+.1*n)*(.5 if e.boss else 1))
        if 'shrink' in m:
            n=m['shrink']
            if a.rng.random() < (0,.1,.12,.14,.16,.2)[n]:
                self.trigger(a,'shrink',e)
                e.cut,e.weak=.15+.05*n,t+3
        if 'poison' in m and a.rng.random()<.25:
            self.trigger(a,'poison',e)
            n=m['poison']
            if e.poison<=t:
                e.poison_tick=t+.5
            e.poison=t+(0,2,2.5,3,4,5)[n]*(.5 if e.boss else 1.)
            e.poison_rate=(0,.012,.014,.016,.018,.020)[n]*e.maxhp
            e.owner=a
        if not e.boss:
            if 'knockback' in m and a.roll('kb',t,.18,2):
                self.neighbors.clear()
                self.trigger(a,'knockback',e)
                e.x=min(610,e.x+8+2*m['knockback'])
            if 'skyward_strike' in m and a.roll('sky',t,.12,6):
                self.trigger(a,'skyward_strike',e)
                n=m['skyward_strike']
                e.stun=max(e.stun,.7+.1*n)
                self.deal(a,e,power*(0,1.1,1.3,1.5,1.75,2)[n]*self.mult,'skyward_strike')
            if 'execute' in m:
                n=m['execute']
                if e.hp/e.maxhp<=.08+.02*n and a.roll('execute',t,1,(0,1.5,1.3,1.1,.9,.7)[n]):
                    self.trigger(a,'execute',e)
                    self.deal(a,e,e.hp,'execute')

    def ally_turn(self,a):
        t,m=self.time,a.m
        if t<self.freeze and 'timeless' not in m:
            return
        if a.hp<=0 and not a.spirit:
            if not a.revive_at or t<a.revive_at:
                return
            n=m['revival']
            self.trigger(a,'revival',a)
            self.log('revive',a,a)
            a.hp=a.maxhp*(.3+.1*n)
            a.boost=t+(0,8,10,12,14,16)[n]
            a.revive_at=0
        a.cast=max(0.,a.cast-DT)
        a.busy=max(0.,a.busy-DT)
        a.left=max(0.,a.left-DT) if a.target is None else max(-DT,a.left-DT)
        if a.busy>1e-8 or not self.active:
            return
        e=a.target
        if e is None or e.hp<=0 or distance(a,e)>a.reach:
            e=a.target=nearest(a,self.active)
        if not e:
            return
        power=a.atk
        if a.spirit:
            power*=.3+.1*m['undying_soul']
        if t<a.large:
            power*=1+(0,.25,.27,.3,.33,.35)[m['enlarge']]
        if t<a.boost:
            power*=1.15+.05*m['revival']
        if t<a.buff and a.family=='S20b':
            power*=1.25 if a.high else 1.2
        if 'shadow_clone' in m and t%10<8:
            if a.cd.get('clone_cycle')!=int(t//10):
                a.cd['clone_cycle']=int(t//10)
                self.trigger(a,'shadow_clone',a)
            power*=1.65+.05*m['shadow_clone']
        if a.followers:
            power*=1+.2*a.followers*(0,1,1,1,1.25,1.5)[m['overlord']]
        if 'ruin' in m and a.roll('ruin',t,1.,1.):
            self.trigger(a,'ruin',e)
            for v in self.active:
                self.deal(a,v,power*(0,.06,.09,.12,.16,.2)[m['ruin']]*self.mult,'ruin')
        if e.hp<=0:
            return
        dist=distance(a,e)
        if (a.profile and not a.spirit and a.cast<=1e-8 and
                dist<=a.cast_reach*(1.25+.05*m['amplify'] if 'amplify' in m else 1.)):
            self.spell(a,e,power*(self.arcane if a.faction=='arcane' else 1.))
            return
        if dist>a.reach:
            a.left=max(0.,a.left)
            advance(a,e,dist,a.speed*(1.3 if t<self.wings else 1.))
            return
        if a.left<=1e-8 and e.hp>0:
            if a.spirit:
                a.attacks+=1
                self.deal(a,e,power*self.mult,'spirit')
            else:
                self.attack(a,e,power)
            speed=a.aspd*(1.25 if t<self.wings else 1.15 if t<self.signal else 1.)
            if t<a.buff and a.family in ('H20b','H50b'):
                speed*=1.5 if a.family=='H50b' else 1.2
            if a.combo:
                speed*=1+a.combo*(0,.04,.05,.05,.06,.06)[m['relentless']]
            a.left+=max(DT,1/speed)
            if 'brace' in m and a.hits%2:
                a.left+=.25

    def enemy_turn(self,e,live):
        t=self.time
        if e.hp<=0 or t<self.freeze:
            return
        if e.stun>1e-8:
            e.stun-=DT
            return
        a=e.target
        if a is None or a.hp<=0:
            a=e.target=nearest(e,live)
        if not a:
            return
        rate=1.-e.slow if t<e.chill else 1.
        e.left-=DT*rate
        e.pulse-=DT
        dist=distance(e,a)
        if dist>e.reach:
            advance(e,a,dist,e.speed*rate)
            return
        raw=e.atk*self.mult*(1-e.cut if t<e.weak else 1.)
        if (e.boss or e.elite) and e.pulse<=0 and t>=e.silence:
            e.pulse=6
            for victim in [a]+nearby(a,live,48,2):
                if e.hp<=0:
                    break
                self.hurt(victim,e,raw*1.4)
            return
        if e.left<=0:
            e.left=e.period
            if t>=e.blind:
                if e.card:
                    caster,e.card=e.card,None
                    other=nearest(e,(v for v in self.active if v is not e))
                    if other:
                        self.trigger(caster,'card_redirect',other)
                        self.deal(caster,other,raw,'card_redirect')
                        return
                    self.trigger(caster,'card_miss',e)
                self.hurt(a,e,raw)

    def record(self):
        remaining=sum(v.hp for v in self.all)/self.initial
        point=[round(self.time,4),sum(a.hp>0 for a in self.party),
               sum(e.hp>0 for e in self.active),max(0.,min(1.,remaining))]
        if self.traces and self.traces[-1][0]==point[0]:
            self.traces[-1]=point
        else:
            self.traces.append(point)

    def fight(self,trace=False):
        limit=self.cfg['limit']
        self.logging=trace
        strongest=max(self.party,key=lambda a:a.m.get('majesty',0))
        if 'majesty' in strongest.m:
            self.trigger(strongest,'majesty',strongest)
        outcome='timeout'
        for step in range(ceil(limit/DT)):
            t=self.time=round(step*DT,6)
            self.mult=min(1e9,1.06**max(0,t-60))
            while self.next_enemy<self.size and self.all[self.next_enemy].birth<=t+1e-8:
                self.active.append(self.all[self.next_enemy])
                self.next_enemy+=1
            if trace and step%5==0:
                self.record()
            self.neighbors.clear()
            self.events()
            for e in self.active:
                if e.hp>0 and e.owner and e.poison_tick<=t+1e-8 and e.poison_tick<=e.poison:
                    self.deal(e.owner,e,e.poison_rate,'poison')
                    e.poison_tick+=.5
            for a in self.party:
                self.ally_turn(a)
            live=[a for a in self.party if a.hp>0]
            if live and self.freeze<=t:
                if self.companions:
                    self.companions=[p for p in self.companions if p.hp>0 and p.owner.hp>0]
                    for p in self.companions:
                        self.companion_turn(p)
                    live.extend(self.companions)
                for e in self.active:
                    self.enemy_turn(e,live)
            self.active=[e for e in self.active if e.hp>0]
            self.time=min(limit,round((step+1)*DT,6))
            if self.kills==self.size:
                outcome='win'
                break
            if not any(a.hp>0 or a.revive_at for a in self.party):
                outcome='loss'
                break
        if trace:
            self.record()
        return dict(seed=self.seed,outcome=outcome,seconds=self.time,kills=self.kills,
                    survivors=sum(a.hp>0 for a in self.party),damage=min(self.initial,self.damage),
                    seats=[a.diagnostics() for a in self.party])


def compare(cfg,catalog):
    """Compare two teams on identical synthetic enemy waves and seed ranges."""
    units={r['id']:r for r in catalog['units']}
    notes=[
        "Synthetic fights only. HP and attack are per enemy. Positions, speeds, spawn lanes, aggro and casts are approximations.",
        "Each step is 0.2 s, with at most five basic attacks per second. Allies act first. No collision, projectile travel, gear, traits, awakening, economy or campaign progression.",
        "Skills use reduced hit or support profiles. Secondary effects, actual animation frames and targeting rules are incomplete.",
        "Only Holy healing, Abyss marks and Arcane cast damage have faction proxies. Other faction bonuses are omitted.",
        "Overtime increases both sides' direct damage after 60 s. This synthetic encounter has no official wave number or ranking.",
        "The first seed logs up to 600 events. Basic hit totals include projectile or melee damage and folded bonuses. Cast and trigger counts are approximate.",
        "The trace uses the first seed. Remaining HP includes future arrivals. Damage counts effective HP removed after initial Majesty adjustment."
    ]
    lineup=list(cfg['a'])+list(cfg['b'])
    ids={row['id'] for row in lineup}
    missing=sorted(uid for uid in ids if units[uid].get('skill') and uid not in MODELED_SKILLS)
    if missing:
        notes.append("No class skill model for "+", ".join(missing)+". Basic attacks and marks still apply.")
    families={uid[:4] for uid in ids}
    for keys,msg in [
        ('M20b M30b M50b',"Class companions have separate HP. Targeting, scaling, cadence and survival follow simplified rules. Fire spirit burn is omitted."),
        ('M50b',"M50b and M50b3 use identical placeholder undead at 20% of owner HP and ATK. The actual summon tables are unavailable."),
        ('M50a',"Echo uses only the main damage coefficient from distinct allies. It omits copied support, area, timing and secondary effects."),
        ('H30b',"Victory charges count the carrier's kills or six personal boss basics. Team speed buffs never multiply together."),
        ('H40b',"Memory splits capped direct HP loss among wounded allies. Storage caps and target choice are approximations."),
        ('J10',"Two Faced Card uses an assumed 50/50 draw. A bonus basic can exceed the normal attack rate."),
        ('M40a S50a D50a',"Ray distribution, arsenal follow-ups and judgment targeting are time-step approximations."),
    ]:
        if families.intersection(keys.split()):
            notes.append(msg)
    marks={k for row in lineup for k in row.get('marks',{})}
    if marks-MODELED_MARKS:
        notes.append("Unmodeled marks include "+", ".join(sorted(marks-MODELED_MARKS))+".")
    warnings=[
        ('soul_split transfer',"A soul is a fixed nearby point sharing body HP. Transfer can apply the overtime multiplier twice. No recursion or full target AI."),
        ('timeless bash fear blind earthquake chill skyward_strike knockback',"Control uses simplified duration and accuracy rules. Time stop pauses noncarriers without deferring damage. Stuns overlap without stacking."),
        ('shadow_clone overlord colossus_descent',"Mark summons use extra damage only. No separate bodies, targeting, copied triggers or follower persistence."),
        ('poison',"Poison uses the early-wave fraction without deep-wave suppression. It can greatly overstate late damage."),
        ('majesty',"Only the strongest Majesty applies at spawn. Its effect persists after the bearer dies."),
        ('undying_soul revival self_destruct',"Survival and death triggers are approximate. Spirits only make reduced basic attacks and cannot keep a team alive."),
        ('enlarge fortify block lifesteal',"Enlarge grants temporary shielding. Mitigation and healing order are simplified."),
        ('meteor',"Meteor uses 2, 3 or 4 targets by caster HP at every rank. This can differ from the rank I tooltip reporting up to 3."),
        ('pierce chain meteor ruin brace volley relentless overdrive execute shrink amplify',"Secondary attacks, radii, stacking, timing and trigger eligibility are reduced assumptions.")
    ]
    notes.extend(msg for names,msg in warnings if marks.intersection(names.split()))
    if cfg['mode']=='boss':
        notes.append("Boss mode forces a single target and suppresses Execute, launch and knockback.")
    def one(team):
        rows=[]
        for k in range(cfg['count']):
            trial=Trial(cfg,team,units,cfg['seed']+k)
            rows.append(trial.fight(trace=k==0))
            if k==0:
                trace=trial.traces
                log,total=trial.event_log,trial.event_count
        clears=[r['seconds'] for r in rows if r['outcome']=='win']
        return dict(wins=len(clears),losses=sum(r['outcome']=='loss' for r in rows),
                    timeouts=sum(r['outcome']=='timeout' for r in rows),
                    mean_clear=mean(clears) if clears else None,
                    mean_damage=mean(r['damage'] for r in rows),
                    mean_survivors=mean(r['survivors'] for r in rows),
                    mean_kills=mean(r['kills'] for r in rows),traces=trace,rows=rows,events=log,events_total=total)
    return dict(a=one(cfg['a']),b=one(cfg['b']),notes=notes)
