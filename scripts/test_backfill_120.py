"""Older helpful notes backfilled for new 120th Congress members."""
import json
import unittest
from copy import deepcopy
from pathlib import Path

import refresh
from congress import assemble_congress, notes_from_posts

ROOT = Path(__file__).resolve().parents[1]

# post id -> (120th member id, handle)
BACKFILL = {
    '2125630125324808483': ('n120-ny-h-7-claire-valdez', 'claireforny'),
    '2094952094234988882': ('n120-ny-h-13-darializa-avila-chevalier', 'DarializaforNY'),
    '2079630311407644816': ('n120-mi-s-s-abdul-el-sayed', 'AbdulElSayed'),
    '2073085675365101833': ('n120-mi-s-s-abdul-el-sayed', 'AbdulElSayed'),
    '2061880535924851057': ('n120-ny-h-10-brad-lander', 'bradlander'),
    '2061597770293842055': ('n120-ny-h-10-brad-lander', 'bradlander'),
    '2056814453535228072': ('n120-ky-h-4-ed-gallrein', 'EdGallrein'),
    '2056774470488957387': ('n120-ky-h-4-ed-gallrein', 'EdGallrein'),
    '2055104347692830807': ('n120-ky-h-4-ed-gallrein', 'EdGallrein'),
    '2053269671735087210': ('n120-ky-h-4-ed-gallrein', 'EdGallrein'),
    '2053181423809429821': ('n120-ky-h-4-ed-gallrein', 'EdGallrein'),
    '2048387398577336690': ('n120-ky-h-4-ed-gallrein', 'EdGallrein'),
    '2048025636023734691': ('n120-ky-h-4-ed-gallrein', 'EdGallrein'),
    '2047113513135387052': ('n120-ky-h-4-ed-gallrein', 'EdGallrein'),
    '2046709251691684031': ('n120-ky-h-4-ed-gallrein', 'EdGallrein'),
    '2045846799991124137': ('n120-mi-s-s-abdul-el-sayed', 'AbdulElSayed'),
    '2045640248416149996': ('n120-ky-h-4-ed-gallrein', 'EdGallrein'),
    '2043816006984876035': ('n120-ky-h-4-ed-gallrein', 'EdGallrein'),
    '2030454099670343921': ('n120-ny-h-10-brad-lander', 'bradlander'),
    '2026432014279180789': ('n120-ky-h-4-ed-gallrein', 'EdGallrein'),
    '2021721103526404333': ('n120-ky-h-4-ed-gallrein', 'EdGallrein'),
    '2014477504069697560': ('n120-ky-h-4-ed-gallrein', 'EdGallrein'),
    '2013990568007802901': ('n120-ky-h-4-ed-gallrein', 'EdGallrein'),
    '2007871405900112085': ('n120-ky-h-4-ed-gallrein', 'EdGallrein'),
    '2007109353791508897': ('n120-ky-h-4-ed-gallrein', 'EdGallrein'),
    '1959788081990795269': ('n120-ca-h-11-scott-wiener', 'Scott_Wiener'),
    '1954263914931183746': ('n120-il-s-s-juliana-stratton', 'LtGovStratton'),
    '1932301695306088875': ('n120-ny-h-21-anthony-constantino', 'constantino'),
    '1930570983661850699': ('n120-ny-h-10-brad-lander', 'bradlander'),
    '1924190404217303412': ('n120-ny-h-21-anthony-constantino', 'constantino'),
    '1923247970306150842': ('n120-ny-h-21-anthony-constantino', 'constantino'),
    '1900758619202670682': ('n120-ny-h-21-anthony-constantino', 'constantino'),
    '1880342230373921094': ('n120-mn-s-s-peggy-flanagan', 'LtGovFlanagan'),
    '1710070558824509724': ('n120-ny-h-10-brad-lander', 'bradlander'),
    '1661450808758800384': ('n120-ca-h-11-scott-wiener', 'Scott_Wiener'),
    '1631826546691567617': ('n120-ca-h-11-scott-wiener', 'Scott_Wiener'),
}


class BackfillChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.archive = json.loads((ROOT / 'data/latest.json').read_text())
        cls.current = json.loads((ROOT / 'data/congress-120.json').read_text())
        cls.state = json.loads((ROOT / 'scripts/state.json').read_text())
        cls.accounts = json.loads((ROOT / 'scripts/accounts.json').read_text())

    def test_backfilled_posts_are_in_the_120th_view(self):
        posts = {p['tid']: p for p in self.current['posts']}
        members = {m['b']: m for m in self.current['members']}
        self.assertEqual(len(BACKFILL), 36)
        notes = 0
        for tid, (member_id, handle) in BACKFILL.items():
            self.assertIn(tid, posts)
            post = posts[tid]
            self.assertEqual(post['h'], handle)
            if member_id:
                self.assertEqual(post['b'], member_id)
            member = members[post['b']]
            self.assertIn(handle, member['ac'])
            self.assertTrue(member.get('tracked'))
            self.assertEqual(post['n'], len(post.get('allNotes') or [1]))
            notes += post['n']
        self.assertEqual(notes, 48)
        self.assertEqual(len({posts[t]['b'] for t in BACKFILL}), 9)
        self.assertEqual(len(posts), len(self.current['posts']))

    def test_member_counts_match_their_posts(self):
        for member in self.current['members']:
            group = [p for p in self.current['posts'] if p['b'] == member['b']]
            if member['b'] in {self.current_post_member(t) for t in BACKFILL}:
                self.assertEqual(member['np'], len(group))
                self.assertEqual(member['cn'], sum(p['n'] for p in group))
                self.assertEqual(member['ld'], max(p['d'] for p in group))

    def current_post_member(self, tid):
        return next(p['b'] for p in self.current['posts'] if p['tid'] == tid)

    def test_state_keeps_the_mappings_for_later_refreshes(self):
        for tid, (_, handle) in BACKFILL.items():
            self.assertEqual(self.state['matched'].get(tid), handle)
            self.assertIn(handle, self.accounts)

    def test_backfill_stays_out_of_the_119th_archive(self):
        archive_ids = {p['tid'] for p in self.archive['posts']}
        self.assertTrue(archive_ids.isdisjoint(BACKFILL))
        handles_119 = {h.lower() for m in self.archive['members'] for h in m['ac']}
        for _, handle in BACKFILL.values():
            self.assertNotIn(handle.lower(), handles_119)
        html = (ROOT / 'index.html').read_text()
        embedded = json.loads(html.split('id="congress-data" type="application/json">')[1].split('</script>')[0])
        self.assertTrue({p['tid'] for p in embedded['posts']}.isdisjoint(BACKFILL))

    def snapshot_notes(self):
        by_post, _ = notes_from_posts(self.archive['posts'])
        current_notes, _ = notes_from_posts(self.current['posts'])
        by_post.update(current_notes)
        return by_post

    def test_refresh_keeps_backfilled_posts_in_the_120th_view(self):
        data = deepcopy(self.current)
        assemble_congress(data, self.snapshot_notes(), dict(self.state['matched']), archive=self.archive, congress=120)
        kept = {p['tid'] for p in data['posts']}
        self.assertTrue(set(BACKFILL) <= kept)

    def test_refresh_does_not_leak_backfilled_posts_into_the_119th_archive(self):
        known = dict(self.state['matched'])
        known.update({p['tid']: p['h'] for p in self.archive['posts']})
        data = deepcopy(self.archive)
        refresh.assemble(data, self.snapshot_notes(), known, post_cutoff='2027-01-03')
        self.assertTrue({p['tid'] for p in data['posts']}.isdisjoint(BACKFILL))
        self.assertEqual(len(data['posts']), len(self.archive['posts']))

    def test_bundled_120th_fallback_matches_the_data_file(self):
        html = (ROOT / 'index.html').read_text()
        embedded = json.loads(html.split('id="congress-120-data" type="application/json">')[1].split('</script>')[0])
        self.assertEqual(embedded, self.current)


if __name__ == '__main__':
    unittest.main()
