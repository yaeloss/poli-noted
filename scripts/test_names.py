import json
import unittest
from pathlib import Path

import refresh
from names import apply_display_names


class DisplayNameChecks(unittest.TestCase):
    def test_override_rewrites_bernard_sanders(self):
        data = {'members': [{'b': 'S000033', 'm': 'Bernard Sanders'}]}
        apply_display_names(data)
        self.assertEqual(data['members'][0]['m'], 'Bernie Sanders')

    def test_seed_and_latest_use_bernie_sanders(self):
        seed = refresh.seed()
        latest = json.loads(Path('data/latest.json').read_text())
        for data in (seed, latest):
            sanders = next(m for m in data['members'] if m['b'] == 'S000033')
            self.assertEqual(sanders['m'], 'Bernie Sanders')
            self.assertNotEqual(sanders['m'], 'Bernard Sanders')

    def test_refresh_load_applies_display_names(self):
        data = refresh.load(refresh.LATEST, refresh.seed())
        apply_display_names(data)
        sanders = next(m for m in data['members'] if m['b'] == 'S000033')
        self.assertEqual(sanders['m'], 'Bernie Sanders')
