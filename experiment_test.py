"""Offline integration checks. Run python3 -m unittest env_test experiment_test."""
from dataclasses import asdict
import json
from pathlib import Path
import unittest

from compare_builds import summarize
from env import Build
from sandbox import compare


class Experiments(unittest.TestCase):
    def test_pairing(self):
        src = json.loads((Path(__file__).parent / 'data' / 'challenger.json').read_text())
        rows = summarize(src)
        self.assertEqual(rows[0]['build'], 'volley2')
        self.assertAlmostEqual(rows[0]['mean_saved'], 4.94, places=4)
        self.assertEqual(rows[0]['faster'], 3)
        self.assertIsNone(rows[-1]['mean_seconds'])
        self.assertEqual(summarize(src, [54])[0]['build'], 'brace2')

    def test_same_policy(self):
        r = compare(dict(wave=1000, limit=450, seed=53, count=3, proximity=100,
                         budget=0, build=asdict(Build())))
        self.assertEqual(r['paired_count'], 3)
        self.assertEqual(r['mean_paired_delta'], 0)

    def test_timeouts(self):
        r = compare(dict(wave=1300, limit=450, seed=53, count=1, proximity=100,
                         budget=0, build=asdict(Build(transfer=0))))
        self.assertEqual(r['paired_count'], 0)
        self.assertIsNone(r['mean_paired_delta'])
