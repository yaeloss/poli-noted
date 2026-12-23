import json
import unittest
from pathlib import Path

from highlights import inline_post, load_highlights, parse_highlights, resolve_featured, resolve_latest


MEMBERS = [
    {'b': 'S000033', 'm': 'Bernie Sanders', 'p': 'I', 'st': 'VT', 'c': 'S', 'ac': ['BernieSanders']},
    {'b': 'W000817', 'm': 'Elizabeth Warren', 'p': 'D', 'st': 'MA', 'c': 'S', 'ac': ['SenWarren', 'ewarren']},
    {'b': 'M000194', 'm': 'Nancy Mace', 'p': 'R', 'st': 'SC', 'c': 'H', 'ac': ['NancyMace']},
]
POSTS = [
    {'tid': '30', 'b': 'S000033', 'h': 'BernieSanders', 'd': '2026-12-19', 'nd': '2026-12-19', 'nid': '31', 's': 'sanders note', 'n': 1, 'p': 'I', 'st': 'VT', 'c': 'S'},
    {'tid': '20', 'b': 'M000194', 'h': 'NancyMace', 'd': '2026-12-18', 'nd': '2026-12-18', 'nid': '21', 's': 'mace note', 'n': 1, 'p': 'R', 'st': 'SC', 'c': 'H'},
    {'tid': '10', 'b': 'W000817', 'h': 'SenWarren', 'd': '2026-12-13', 'nd': '2026-12-14', 'nid': '11', 's': 'warren note', 'n': 1, 'p': 'D', 'st': 'MA', 'c': 'S'},
]


class HighlightChecks(unittest.TestCase):
    def test_empty_or_invalid_highlights_hide_featured_and_keep_newest_three(self):
        self.assertEqual(parse_highlights(None), [])
        self.assertEqual(parse_highlights({'highlights': []}), [])
        self.assertEqual(resolve_featured(POSTS, [], MEMBERS), [])
        latest = resolve_latest(POSTS, [], MEMBERS)
        self.assertEqual([p['tid'] for p in latest], ['30', '20', '10'])

    def test_featured_existing_post_is_excluded_from_latest(self):
        highlights = parse_highlights({'highlights': [{'tid': '30'}]})
        featured = resolve_featured(POSTS, highlights, MEMBERS)
        latest = resolve_latest(POSTS, highlights, MEMBERS)
        self.assertEqual([p['tid'] for p in featured], ['30'])
        self.assertEqual([p['tid'] for p in latest], ['20', '10'])

    def test_inline_highlight_used_until_official_post_arrives(self):
        inline = {
            'tid': '40',
            'b': 'W000817',
            'h': 'SenWarren',
            'd': '2026-12-21',
            's': 'Official archive note text',
            'nid': '41',
            'nd': '2026-12-22',
            'n': 1,
        }
        highlights = parse_highlights({'highlights': [inline]})
        featured = resolve_featured(POSTS, highlights, MEMBERS)
        latest = resolve_latest(POSTS, highlights, MEMBERS)
        self.assertEqual([p['tid'] for p in featured], ['40'])
        self.assertEqual(featured[0]['s'], 'Official archive note text')
        self.assertEqual([p['tid'] for p in latest], ['30', '20', '10'])

        official = POSTS + [{
            'tid': '40', 'b': 'W000817', 'h': 'SenWarren', 'd': '2026-12-21',
            'nd': '2026-12-22', 'nid': '99', 's': 'Archived helpful note', 'n': 1,
            'p': 'D', 'st': 'MA', 'c': 'S',
        }]
        featured = resolve_featured(official, highlights, MEMBERS)
        latest = resolve_latest(official, highlights, MEMBERS)
        self.assertEqual([p['tid'] for p in featured], ['40'])
        self.assertEqual(featured[0]['s'], 'Archived helpful note')
        self.assertEqual(featured[0]['nid'], '99')
        self.assertEqual([p['tid'] for p in latest], ['30', '20', '10'])

    def test_filtered_out_official_post_is_not_replaced_by_inline_fields(self):
        highlights = parse_highlights({'highlights': [{
            'tid': '10', 'b': 'W000817', 'h': 'SenWarren', 'd': '2026-12-13', 's': 'inline fallback'
        }]})
        filtered = [p for p in POSTS if p['b'] != 'W000817']
        featured = resolve_featured(filtered, highlights, MEMBERS, allowed={'S000033', 'M000194'}, archive=POSTS)
        latest = resolve_latest(filtered, highlights, MEMBERS, allowed={'S000033', 'M000194'}, archive=POSTS)
        self.assertEqual(featured, [])
        self.assertEqual([p['tid'] for p in latest], ['30', '20'])

    def test_incomplete_inline_highlight_is_skipped(self):
        highlights = parse_highlights({'highlights': [{'tid': '40', 'b': 'W000817', 'h': 'SenWarren'}]})
        self.assertEqual(resolve_featured(POSTS, highlights, MEMBERS), [])
        latest = resolve_latest(POSTS, highlights, MEMBERS)
        self.assertEqual([p['tid'] for p in latest], ['30', '20', '10'])

    def test_repo_highlights_file_is_valid_against_latest(self):
        path = Path('data/highlights.json')
        raw = json.loads(path.read_text())
        raw_items = raw if isinstance(raw, list) else raw.get('highlights')
        self.assertIsInstance(raw_items, list)
        highlights = load_highlights(path)
        self.assertEqual(len(highlights), len(raw_items))
        latest_data = json.loads(Path('data/latest.json').read_text())
        members = latest_data['members']
        posts = latest_data['posts']
        official_tids = {str(p['tid']) for p in posts}
        for entry in highlights:
            if entry['tid'] not in official_tids:
                self.assertIsNotNone(inline_post(entry, members), f'Invalid inline highlight: {entry}')
        featured = resolve_featured(posts, highlights, members)
        latest = resolve_latest(posts, highlights, members)
        self.assertEqual([p['tid'] for p in featured], [h['tid'] for h in highlights])
        self.assertTrue({p['tid'] for p in featured}.isdisjoint({p['tid'] for p in latest}))

        inline_only = [h for h in highlights if h['tid'] not in official_tids]
        if inline_only:
            first = inline_post(inline_only[0], members)
            official = posts + [{
                'tid': first['tid'], 'b': first['b'], 'h': first['h'],
                'd': first['d'], 'nd': first['nd'], 'nid': '9999999999999999999',
                's': 'Archived helpful note from the official dump', 'n': 1,
                'p': first['p'], 'st': first['st'], 'c': first['c'],
            }]
            replaced = resolve_featured(official, highlights, members)
            matched = next(p for p in replaced if p['tid'] == first['tid'])
            self.assertEqual(matched['s'], 'Archived helpful note from the official dump')
            self.assertEqual(matched['nid'], '9999999999999999999')
