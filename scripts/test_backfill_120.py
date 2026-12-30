"""Older helpful notes backfilled for new 120th Congress members."""
import datetime as dt
import json
import unittest
from copy import deepcopy
from pathlib import Path

import refresh
from congress import CURRENT, assemble_congress, notes_from_posts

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
        self.assertEqual(len({member_id for member_id, _ in BACKFILL.values()}), 9)
        for tid, (member_id, handle) in BACKFILL.items():
            self.assertIn(member_id, members)
            self.assertIn(handle, members[member_id]['ac'])
            # Later refreshes drop a backfilled post if its notes stop being helpful.
            if tid not in posts:
                continue
            post = posts[tid]
            self.assertEqual(post['h'], handle)
            self.assertEqual(post['b'], member_id)
            self.assertTrue(members[member_id].get('tracked'))
            self.assertEqual(post['n'], len(post.get('allNotes') or [1]))
        self.assertEqual(len(posts), len(self.current['posts']))

    def test_bundled_120th_fallback_is_a_valid_independent_snapshot(self):
        from test_congress import check_snapshot, embedded
        fallback = embedded('congress-120-data')
        # Refresh updates data files only. The bundled fallback may therefore
        # be older than the live data.
        self.assertEqual(fallback['meta']['congress'], 120)
        self.assertEqual(fallback['meta']['starts'], '2027-01-03')
        self.assertEqual(fallback['meta'].get('archiveCongress'), 119)
        bundled_date = fallback['meta']['dataDate']
        current_date = self.current['meta']['dataDate']
        dt.date.fromisoformat(bundled_date)
        self.assertLessEqual(bundled_date, current_date)
        check_snapshot(self, fallback, CURRENT)
        fallback_members = {m['b']: m for m in fallback['members']}
        for tid, (member_id, handle) in BACKFILL.items():
            self.assertIn(handle, fallback_members[member_id]['ac'])

    def test_member_counts_match_their_posts(self):
        member_ids = {member_id for member_id, _ in BACKFILL.values()}
        for member in self.current['members']:
            if member['b'] in member_ids:
                group = [p for p in self.current['posts'] if p['b'] == member['b']]
                self.assertEqual(member['np'], len(group))
                self.assertEqual(member['cn'], sum(p['n'] for p in group))
                self.assertEqual(member['ld'], max((p['d'] for p in group), default=''))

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
        notes = self.snapshot_notes()
        # Supply helpful notes for every backfilled post so this check does not
        # depend on which notes are still helpful in the latest snapshot.
        for tid in BACKFILL:
            if tid not in notes:
                notes[tid] = [(1, str(int(tid) + 1), '2026-01-01', 'helpful note')]
        data = deepcopy(self.current)
        data['posts'] = []
        assemble_congress(data, notes, dict(self.state['matched']), archive=self.archive, congress=120)
        kept = {p['tid']: p for p in data['posts']}
        self.assertTrue(set(BACKFILL) <= set(kept))
        for tid, (member_id, handle) in BACKFILL.items():
            self.assertEqual((kept[tid]['b'], kept[tid]['h']), (member_id, handle))

        removed = next(iter(BACKFILL))
        del notes[removed]
        assemble_congress(data, notes, dict(self.state['matched']), archive=self.archive, congress=120)
        remaining = {p['tid'] for p in data['posts']}
        self.assertNotIn(removed, remaining)
        self.assertTrue(set(BACKFILL) - {removed} <= remaining)

    def test_refresh_does_not_leak_backfilled_posts_into_the_119th_archive(self):
        known = dict(self.state['matched'])
        known.update({p['tid']: p['h'] for p in self.archive['posts']})
        data = deepcopy(self.archive)
        refresh.assemble(data, self.snapshot_notes(), known, post_cutoff='2027-01-03')
        self.assertTrue({p['tid'] for p in data['posts']}.isdisjoint(BACKFILL))
        self.assertEqual(len(data['posts']), len(self.archive['posts']))



if __name__ == '__main__':
    unittest.main()
