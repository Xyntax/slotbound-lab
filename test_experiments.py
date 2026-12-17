"""Protocol tests. No external adapter or installation required."""
import contextlib
import io
import json
import unittest
from pathlib import Path

from adapter import normalize, check_result
from experiments import batch, catalog, evaluate, parse, team, UNIT, SCENARIOS
from request_schema import schema

ROOT = Path(__file__).resolve().parent


class Protocol(unittest.TestCase):
    def test_catalog(self):
        data=catalog()
        self.assertEqual(155,len(UNIT))
        self.assertEqual({k for k,u in UNIT.items() if u['skill']},set(data['modeled_skills']))
        self.assertEqual(set(data['marks']),set(data['modeled_marks']))
        self.assertEqual(33,len(data['marks']))
        for cfg in data['presets'].values():
            self.assertEqual(team(cfg['team']),cfg['team'])
        self.assertEqual(5,len(schema(data)['oneOf']))

    def test_all_forms(self):
        ids=list(UNIT)
        for j in range(0,len(ids),8):
            lineup=[dict(id=k,level=110) for k in ids[j:j+8]]
            cfg=dict(a=lineup,b=lineup,count=1,limit=10)
            result=evaluate(dict(model='squad',config=cfg))['result']
            self.assertEqual(result['a'],result['b'])
            self.assertEqual(len(lineup),len(result['a']['rows'][0]['seats']))

    def test_validation_and_partial_failure(self):
        bad=['{', '[]', '{"model":"ice","config":{"count":true}}','{"id":1,"id":2}',
             '{"config":{"hp":NaN}}','{"config":{"atk":1e600}}', '{"protocol":true}',
             '{"model":"engine"}','{"id":"bad","config":{"a":[{"id":"W10","marks":{"bash":3,"blind":2}}]}}',
             '{"config":{"mode":"boss","enemies":2}}', '{"config":{"a":"typo"}}']
        out=io.StringIO()
        with contextlib.redirect_stdout(out):
            code=batch(bad+['','{"id":66,"model":"waves","config":{"wave":93}}'])
        rows=[json.loads(x) for x in out.getvalue().splitlines()]
        self.assertEqual(1,code)
        self.assertEqual(len(bad)+1,len(rows))
        self.assertTrue(all(not x['ok'] for x in rows[:-1]))
        self.assertEqual(66,rows[-1]['id'])
        self.assertEqual(2,rows[-1]['result']['n'])
        self.assertIn('No fallback',rows[7]['error'])

    def test_longest_window(self):
        def waves(window):
            return evaluate(dict(model='waves',config=dict(window=window)))['result']
        data=waves('longest')
        self.assertEqual(16,data['n'])
        self.assertEqual(3,waves(1200)['n'])
        self.assertEqual(3,sum(r['outcome']=='timeout' for r in waves(450)['rows']))
        self.assertEqual(1,sum(r['outcome']=='timeout' for r in data['rows']))
        self.assertEqual(2,sum(r['wave']==1001 and r['outcome']=='loss' for r in data['rows']))

    def test_traces(self):
        for name in SCENARIOS:
            cfg=dict(a='mixed',b='mixed',mode=name,seed=70,count=2,limit=25)
            trial=evaluate(dict(config=cfg,detail='trace'))['result']
            self.assertEqual(trial['a'],trial['b'])
            self.assertEqual(0,trial['paired']['mean_damage_b_minus_a'])
            self.assertTrue(trial['a']['events'])
            self.assertIn('traces',trial['a'])
            for detail in ('rows','summary'):
                res=evaluate(dict(config=cfg,detail=detail))['result']
                self.assertNotIn('events',res['a'])
                self.assertEqual(detail=='rows','rows' in res['a'])
        ice=evaluate(dict(model='ice',detail='trace',config=dict(count=1,limit=2)))['result']
        self.assertEqual(5,len(ice['trace']))
        self.assertEqual('censored',ice['trace'][-1]['status'])

    def test_bundled_examples(self):
        for line in (ROOT/'examples/requests.jsonl').read_text().splitlines():
            result=evaluate(parse(line))
            self.assertTrue(result['ok'])
            json.dumps(result,allow_nan=False)

    def test_audit(self):
        from audit import inspect_report, compare_client
        report=json.loads((ROOT/'data/battle.json').read_text())
        audit=inspect_report(report)
        self.assertEqual([],audit['mismatches'])
        self.assertTrue(audit['counter_deltas_checked'])
        self.assertIsNone(audit['client_observation'])
        ref=dict(stage=6,wave=93,build=27012123,outcome='loss')
        self.assertEqual(0,compare_client(report,ref)['exact_matches'])
        with self.assertRaises(ValueError):
            compare_client(report,dict(ref,stage=1))
        with self.assertRaises(ValueError):
            compare_client(report,dict(ref,seats=[dict(seat=1,id='W10',damage=0)]))
        report['scoreboard']['rows'][0]['damage']+=10
        self.assertTrue(inspect_report(report)['mismatches'])

    def test_external_contract(self):
        cat=catalog()
        cfg=normalize(dict(stage=6,wave=93,team='baseline',limit=120),cat)
        demo=json.loads((ROOT/'data/battle.json').read_text())
        check_result(demo,cfg)
        self.assertEqual(demo['totals']['damage'],sum(s['damage'] for s in demo['telemetry']['seats']))
        self.assertFalse(demo['traceTruncated'])
        self.assertTrue(any(s['y']!=m['y'] for s,m in zip(demo['initial'],cfg['team'])))
        for bad in (dict(saved=True),dict(stage=7),dict(wave=0),dict(rng='other'),
                    dict(team=[dict(id='W10',aw=['A01','A02','A03'])]),
                    dict(saved=True,team=[]),dict(path='user-input')):
            with self.assertRaises(ValueError):
                normalize(bad,cat)
        with self.assertRaises(ValueError):
            check_result(dict(demo,reason='horizon'),cfg)
        with self.assertRaises(ValueError):
            check_result(demo,dict(cfg,wave=94))


if __name__=='__main__':
    unittest.main()
