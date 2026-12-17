"""Run with python3 -m unittest -v env_test. No network or game dependency."""
import json
import unittest
from pathlib import Path

from env import (IceEnv, Build, rollout, compare, overtime, integral, CAP,
                 calibrate, validate, LINEAR, PAIR)

HERE = Path(__file__).resolve().parent
DATA = HERE / 'data' if (HERE/'data').is_dir() else HERE


class Contracts(unittest.TestCase):
    def test_lineup_and_limits(self):
        rows = Build().lineup()
        self.assertEqual(len(rows), 8)
        self.assertTrue(all(len(row) == len(set(row)) == 5 for row in rows))
        self.assertEqual(sum('soul_split' in row for row in rows), 2)
        for kwargs in [dict(transfer=9), dict(bash=6), dict(timeless=-1),
                       dict(earthquake=True), dict(transfer=1.5)]:
            with self.assertRaises(ValueError):
                Build(**kwargs)
        for kwargs in [dict(wave=1001), dict(limit=0), dict(limit=81.11),
                       dict(proximity=1.1), dict(exposure_budget=0)]:
            with self.assertRaises(ValueError):
                IceEnv(**kwargs)

    def test_action_once(self):
        env = IceEnv(limit=1)
        self.assertEqual(env.reset(1)['status'], 'choose')
        with self.assertRaises(ValueError):
            env.step()
        obs, reward, done = env.step(Build())
        self.assertEqual((obs['seconds'],reward,done),(.5,0.,False))
        with self.assertRaises(ValueError):
            env.step(Build())
        obs, _, done = env.step()
        self.assertTrue(done)
        self.assertEqual(obs['status'], 'censored')
        with self.assertRaises(RuntimeError):
            env.step()
        self.assertEqual(env.reset(1)['seconds'],0.)

    def test_reproducible_and_serializable(self):
        policy = lambda _: Build()
        a = rollout(policy, 53)
        self.assertEqual(a, rollout(policy, 53))
        self.assertNotEqual(a['exposed_seconds'], rollout(policy,54)['exposed_seconds'])
        json.dumps(a, allow_nan=False)

    def test_clock(self):
        self.assertEqual(overtime(60),1.)
        self.assertAlmostEqual(overtime(90),5.74349117)
        self.assertEqual(overtime(CAP+10),1e9)
        for p in (1,2):
            self.assertAlmostEqual((integral(701,p)-integral(700,p))/1e9**p,1.)

    def test_interaction_requires_contact(self):
        without = rollout(lambda _: Build(transfer=0))
        for row in (rollout(lambda _: Build(soul_split=0)),
                    rollout(lambda _: Build(),proximity=0.)):
            self.assertEqual(row['hp_fraction'],without['hp_fraction'])
            self.assertEqual(row['status'],'censored')
        self.assertGreater(without['hp_fraction'],.999)
        self.assertEqual(rollout(lambda _: Build())['status'],'clear')

    def test_conditional_stress_not_loss(self):
        row = rollout(lambda _: Build(timeless=0, earthquake=0, bash=0),
                      exposure_budget=2)
        self.assertEqual(row['status'],'stress_stop')
        self.assertEqual(row['exposed_seconds'],2.)
        self.assertEqual(compare([53],wave=1300)['paired']['censored'],1)

    def test_public_numbers(self):
        if not (DATA/'ice-replay.json').exists():
            self.skipTest('optional public samples not present')
        fit = calibrate(DATA)
        self.assertEqual((round(fit['linear']),round(fit['pair'])),(LINEAR,PAIR))
        sample = json.loads((DATA/'ice-replay.json').read_text(encoding='utf-8'))
        self.assertEqual([set(u['marks']) for u in sample['config']['team']],
                         [set(m) for m in Build().lineup()])
        result = validate(DATA)
        self.assertEqual(result['matched_clears'],5)
        self.assertAlmostEqual(result['mean_abs_seconds'],5.121,places=3)
        self.assertLess(result['extended_curve']['mean_abs_hp_fraction'],.01)


if __name__ == '__main__':
    unittest.main()
