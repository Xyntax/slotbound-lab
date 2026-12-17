"""Self-contained checks for the synthetic model. No game files needed."""
import json
import unittest

from squad import MODELED_MARKS, MODELED_SKILLS, Trial, compare, growth


def base(uid='A50a3', **changes):
    data = dict(id=uid, name='Example', rank=3, hp=300, atk=75, aspd=1.5,
                distance=150, faction=None, slots=5, skill='Example skill')
    return dict(data, **changes)


def unit(uid='A50a3', x=390, y=209, level=1, **marks):
    return dict(id=uid, x=x, y=y, level=level, marks=marks)


def fight(**changes):
    values = dict(a=[unit()], b=[unit()], mode='pack', hp=500, atk=20, enemies=4,
                  spawn=.5, range=55, limit=30, count=2, seed=11)
    return dict(values, **changes)


CATALOG = {'units': [base(), base('W10a3', distance=50), base('M40b3'), base('M30a3'),
                     base('M50b3')]}


class SquadTest(unittest.TestCase):
    def test_contract_and_fairness(self):
        for mode in ['pack','boss','swarm','judgment','ranged']:
            result = compare(fight(mode=mode), CATALOG)
            self.assertEqual(result['a'], result['b'])
            json.dumps(result, allow_nan=False)
            r = result['a']
            self.assertEqual([x['seed'] for x in r['rows']], [11,12])
            self.assertEqual(r['wins']+r['losses']+r['timeouts'],2)
            self.assertEqual(r['traces'][0], [0.,1,4 if mode=='swarm' else 1,1.])
            self.assertEqual(r['traces'][-1][0],r['rows'][0]['seconds'])
            self.assertTrue(all(0 <= x[3] <= 1 for x in r['traces']))
            self.assertTrue(all(x['kills'] <= (1 if mode=='boss' else 4) for x in r['rows']))

    def test_reproducible_after_swap(self):
        a = [unit(transfer=5, soul_split=5, bash=5)]
        b = [unit('W10a3',timeless=2)]
        x = compare(fight(a=a,b=b),CATALOG)
        y = compare(fight(a=b,b=a),CATALOG)
        self.assertEqual(x['a'],y['b'])
        self.assertEqual(x['b'],y['a'])

    def test_growth(self):
        self.assertEqual(growth(1),(1.,1.,1.))
        self.assertAlmostEqual(growth(30)[1],1.29)
        self.assertAlmostEqual(growth(200)[2],1.57)
        self.assertAlmostEqual(growth(1000)[1],6.14)
        self.assertAlmostEqual(growth(1000)[2],1.97)

    def test_future_enemies_and_damage_cap(self):
        r=compare(fight(hp=1,atk=0,spawn=5,limit=5),CATALOG)['a']
        self.assertEqual(r['timeouts'],2)
        self.assertIsNone(r['mean_clear'])
        self.assertLessEqual(r['mean_damage'],1.)
        self.assertEqual(r['traces'][-1][3],.75)
        short=compare(fight(hp=1,spawn=0,mode='boss'),CATALOG)['a']
        self.assertEqual(short['mean_damage'],1)
        self.assertEqual(short['wins'],2)

    def test_pair_requires_both(self):
        x=compare(fight(a=[unit(transfer=5,soul_split=5)],b=[unit(transfer=5)],
                        mode='boss',hp=1e25,atk=0,limit=100),CATALOG)
        self.assertGreater(x['a']['mean_damage'], x['b']['mean_damage']*1.5)

    def test_target_position_and_survival(self):
        x=compare(fight(a=[unit(x=394)], b=[unit(x=234)], mode='boss',
                        hp=100000,atk=0,limit=5),CATALOG)
        self.assertGreater(x['a']['mean_damage'],x['b']['mean_damage'])
        r=compare(fight(a=[unit(undying_soul=5)], atk=1e8, range=300),CATALOG)['a']
        self.assertEqual(r['losses'],2)
        self.assertEqual(r['mean_survivors'],0)

    def test_damage_accounting_and_truncation(self):
        team=[unit(transfer=5,soul_split=5,earthquake=5,level=500) for _ in range(4)]
        result=compare(fight(a=team,mode='pack',spawn=0,hp=1e12,atk=0,limit=100),CATALOG)['a']
        self.assertEqual(len(result['events']),600)
        self.assertGreater(result['events_total'],len(result['events']))
        self.assertTrue(all(a['time']<=b['time'] for a,b in zip(result['events'],result['events'][1:])))
        for row in result['rows']:
            self.assertEqual([s['seat'] for s in row['seats']], [1,2,3,4])
            total=sum(s['damage'] for s in row['seats'])
            self.assertAlmostEqual(total/row['damage'],1.)
            for seat in row['seats']:
                self.assertAlmostEqual(sum(seat['damage_by_source'].values())/seat['damage'],1.)
            self.assertGreater(sum(s['triggers'].get('soul_split',0) for s in row['seats']),0)
            for key in ['transfer_soul','transfer_nearby']:
                self.assertGreater(sum(s['damage_by_source'].get(key,0) for s in row['seats']),0)

    def test_realized_heals_and_no_overkill(self):
        r=compare(fight(a=[unit('M40b3',level=120)],hp=20000,atk=20,mode='boss',
                        range=200,limit=65),CATALOG)['a']
        s=r['rows'][0]['seats'][0]
        self.assertGreater(s['casts'],0)
        self.assertGreater(s['healing'],0)
        self.assertLessEqual(s['healing'],s['damage_taken']+1e-8)
        self.assertLessEqual(s['damage'],20000+1e-8)
        self.assertEqual(s['attack_type'],'projectile')

    def test_no_live_healing_target(self):
        for uid in ('M40b3','M30a3'):
            trial=Trial(fight(), [unit(uid)], {uid:base(uid)}, 0)
            a=trial.party[0]
            a.hp=0
            trial.active=[trial.all[0]]
            trial.spell(a,trial.active[0],10)
            self.assertEqual(a.hp,0)

    def trial(self,*ids):
        t=Trial(fight(hp=1e6),[unit(i) for i in ids],
                {i:base(i,rank=3 if i.endswith('3') else 2) for i in ids},1)
        t.active=t.all
        for e in t.active:
            e.x,e.y=400,209
        return t

    def test_companions(self):
        for uid in ('M20b','M20b3','M30b','M30b3','M50b','M50b3'):
            t=self.trial(uid)
            a,e=t.party[0],t.active[0]
            t.spell(a,e,100)
            self.assertEqual(len(t.companions),3 if uid.startswith('M50') else 1)
            for p in t.companions:
                t.companion_turn(p)
                t.hurt(p,e,10)
            self.assertGreater(a.damage,0)
            self.assertEqual(a.taken,0)
            t.spell(a,e,100)
            if uid.startswith('M30'):
                self.assertAlmostEqual(a.damage_by_source['flame_burst'],330 if a.high else 140)
            if uid.startswith('M20'):
                self.assertEqual(a.healing,10)
            for p in t.companions:
                t.hurt(p,e,p.hp)
            t.spell(a,e,100)
            self.assertEqual(sum(p.hp>0 for p in t.companions),2 if uid.startswith('M50') else 1)

    def test_spell_copy_and_arsenal(self):
        t=self.trial('M50a3','S50a3','D50a3')
        a,b,c=t.party
        e=t.active[0]
        for source in (a,b,c,c):
            t.spell(source,e,100)
        self.assertEqual(a.triggers['spell_echo'],2)
        self.assertEqual(b.triggers['arsenal_spear'],2)
        self.assertAlmostEqual(a.damage,.8*a.atk*(2+4.5))
        self.assertAlmostEqual(c.damage,1100)
        t.spell(c,t.active[1],100)
        self.assertAlmostEqual(c.damage,1550)

    def test_memory_and_victory(self):
        t=self.trial('H40b3','H30b3')
        a,b=t.party
        e=t.active[0]
        t.spell(a,e,100)
        t.hurt(b,e,100)
        t.time=5
        t.events()
        self.assertEqual(a.healing,35)
        t.time=5.8
        t.events()
        self.assertEqual(a.damage_by_source['requital'],17.5)
        e.boss=True
        for _ in range(24):
            t.attack(b,e,b.atk)
        self.assertEqual(b.triggers['signal_charge'],4)
        self.assertEqual(b.triggers['wings_of_victory'],1)

    def test_card_and_ray(self):
        t=self.trial('J10','M40a3')
        a,b=t.party
        e=t.active[0]
        e.left=0
        for _ in range(18):
            t.spell(a,e,a.atk)
            e.left=0
            t.enemy_turn(e,t.party)
        self.assertGreater(a.triggers['card_redirect'],0)
        self.assertGreater(a.triggers['card_assist'],0)
        t.spell(b,e,100)
        t.time=3
        t.events()
        self.assertAlmostEqual(b.damage_by_source['ray'],660)

    def test_coverage_and_notes(self):
        self.assertEqual(len(MODELED_MARKS),33)
        self.assertEqual(len(MODELED_SKILLS),125)
        result=compare(fight(a=[unit('M50b3',meteor=1)]),CATALOG)
        self.assertIn('M50b3',str(result['notes']))
        self.assertIn('Meteor',str(result['notes']))
        for mark in sorted(MODELED_MARKS):
            result=compare(fight(a=[unit(**{mark:5})],count=1),CATALOG)
            json.dumps(result,allow_nan=False)


if __name__ == '__main__':
    unittest.main()
