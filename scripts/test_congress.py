import json
import unittest
from pathlib import Path

import refresh
from congress import (
    ARCHIVE,
    CURRENT,
    START_120,
    apply_pending_changes,
    assemble_congress,
    default_congress,
    drop_departed_posts,
    historical_chamber,
    notes_from_posts,
)


ROOT = Path(__file__).resolve().parents[1]


class CongressChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.archive = json.loads((ROOT / 'data/latest.json').read_text())
        cls.current = json.loads((ROOT / 'data/congress-120.json').read_text())
        cls.candidates = json.loads((ROOT / 'data/candidates-120.json').read_text())
        cls.budget = json.loads((ROOT / 'scripts/budget.json').read_text())

    def test_default_congress_switches_on_january_3(self):
        self.assertEqual(default_congress('2026-12-29'), ARCHIVE)
        self.assertEqual(default_congress('2027-01-02'), ARCHIVE)
        self.assertEqual(default_congress('2027-01-03'), CURRENT)
        self.assertEqual(default_congress('2027-01-04'), CURRENT)

    def test_119_archive_stays_intact(self):
        self.assertEqual(len(self.archive['members']), 533)
        self.assertEqual(len(self.archive['posts']), 662)
        self.assertEqual(sum(m['np'] for m in self.archive['members']), 662)
        seed = refresh.seed()
        self.assertEqual(len(seed['members']), 533)
        self.assertEqual(seed['meta']['dataDate'], '2026-12-22')

    def test_120_roster_counts_and_unknown_new_members(self):
        members = self.current['members']
        self.assertEqual(len(members), 535)
        self.assertEqual(sum(1 for m in members if m['c'] == 'S'), 100)
        self.assertEqual(sum(1 for m in members if m['c'] == 'H'), 435)
        untracked = [m for m in members if not m.get('tracked')]
        newly_tracked = [m for m in members if m.get('tracked') and m['b'] not in {row['b'] for row in self.archive['members']}]
        self.assertEqual(len(untracked), 22)
        self.assertEqual(len(newly_tracked), 102)
        self.assertEqual(sum(1 for m in members if m.get('tracked')), 513)
        for member in untracked:
            self.assertEqual(member['ac'], [])
            self.assertIsNone(member['np'])
            self.assertIsNone(member['cn'])
            self.assertIsNone(member['pp'])
        backfilled = {post['b'] for post in self.current['posts'] if post['b'] in {m['b'] for m in newly_tracked}}
        for member in newly_tracked:
            self.assertTrue(member['ac'])
            if member['b'] in backfilled:
                # Older helpful notes were backfilled for these new members.
                self.assertIsInstance(member['np'], int)
                self.assertGreater(member['np'], 0)
                self.assertIsInstance(member['cn'], int)
                continue
            self.assertIsNone(member['np'])
            self.assertIsNone(member['cn'])
        self.assertEqual(len(backfilled), 9)
        self.assertEqual(len(self.current['posts']), 501)
        self.assertEqual(sum(m['np'] for m in members if isinstance(m.get('np'), int)), 501)

    def test_continuing_members_keep_handles_and_history(self):
        archive = {m['b']: m for m in self.archive['members']}
        previous_date = self.archive['meta']['dataDate']
        kept = 0
        for member in self.current['members']:
            previous = archive.get(member['b'])
            if not previous or not member.get('tracked'):
                continue
            self.assertEqual(member['ac'], previous['ac'])
            if member.get('fromChamber'):
                continue
            self.assertEqual(member['c'], previous['c'])
            if self.current['meta'].get('dataDate') == previous_date:
                self.assertEqual(member['np'], previous['np'])
            kept += 1
        self.assertEqual(kept, 406)

    def test_house_to_senate_moves_keep_house_history(self):
        archive = {m['b']: m for m in self.archive['members']}
        movers = [m for m in self.current['members'] if m.get('fromChamber') == 'H']
        self.assertEqual(sorted(m['m'] for m in movers), [
            'Andy Barr', 'Barry Moore', 'Chris Pappas', 'Harriet M. Hageman', 'Julia Letlow'
        ])
        for member in movers:
            self.assertEqual(member['c'], 'S')
            self.assertEqual(archive[member['b']]['c'], 'H')
            self.assertEqual(member['ac'], archive[member['b']]['ac'])
            self.assertEqual(member['chamberFrom'], START_120)
            for post in self.current['posts']:
                if post['b'] == member['b']:
                    self.assertEqual(post['c'], 'H')
                    self.assertEqual(historical_chamber(member, post['d'], archive[member['b']]), 'H')

    def test_candidate_handles_are_unverified_and_separate(self):
        self.assertFalse(self.candidates['verified'])
        tracked_handles = {h.lower().split(' (')[0] for m in self.current['members'] for h in m.get('ac') or []}
        current = {m['b']: m for m in self.current['members']}
        for row in self.candidates['members']:
            self.assertFalse(row['verified'])
            member = current[row['id']]
            self.assertFalse(member.get('tracked'))
            self.assertEqual(member['ac'], [])
            for handle in row['handles']:
                self.assertNotIn(handle.lower(), tracked_handles)
        verified_handles = {
            'marypeltola', 'elaine luriava'.replace(' ', ''), 'jerrycarl', 'claireforqueens', 'voteojeda2020'
        }
        remaining = {handle.lower() for row in self.candidates['members'] for handle in row['handles']}
        self.assertTrue(verified_handles.isdisjoint(remaining))
        self.assertEqual(self.candidates['members'], [])

    def test_minnesota_change_waits_until_january_4(self):
        pending = self.current['pendingChanges']
        self.assertEqual(len(pending), 1)
        self.assertEqual(pending[0]['effective'], '2027-01-04')
        before = json.loads(json.dumps(self.current))
        apply_pending_changes(before, '2027-01-03')
        names = {m['m'] for m in before['members']}
        self.assertIn('Amy Klobuchar', names)
        morrison = next(m for m in before['members'] if m['b'] == 'M001234')
        self.assertEqual(morrison['c'], 'H')
        self.assertEqual(morrison['di'], 3)

        after = json.loads(json.dumps(self.current))
        apply_pending_changes(after, '2027-01-04')
        names = {m['m'] for m in after['members']}
        self.assertNotIn('Amy Klobuchar', names)
        morrison = next(m for m in after['members'] if m['b'] == 'M001234')
        self.assertEqual(morrison['c'], 'S')
        self.assertIsNone(morrison['di'])
        self.assertEqual(morrison['fromChamber'], 'H')
        self.assertEqual(morrison['chamberFrom'], '2027-01-04')
        self.assertFalse(any(m['st'] == 'MN' and m['c'] == 'H' and m['di'] == 3 for m in after['members']))
        drop_departed_posts(after)
        self.assertFalse(any(p['b'] == 'K000367' for p in after['posts']))
        self.assertEqual(after['pendingChanges'], [])

    def test_assemble_keeps_untracked_counts_unknown(self):
        data = json.loads(json.dumps(self.current))
        by_post, known = notes_from_posts(self.archive['posts'])
        # Backfilled posts of new members are not in the 119th archive; refresh
        # finds them again through the mappings in scripts/state.json.
        backfill_posts = [p for p in self.current['posts'] if p['b'] not in {m['b'] for m in self.archive['members']}]
        extra_notes, extra_known = notes_from_posts(backfill_posts)
        by_post.update(extra_notes)
        known.update(extra_known)
        assemble_congress(data, by_post, known, archive=self.archive, congress=120)
        untracked = [m for m in data['members'] if not m.get('tracked')]
        self.assertTrue(untracked)
        self.assertTrue(all(m['np'] is None and m['ac'] == [] for m in untracked))
        archive_ids = {m['b'] for m in self.archive['members']}
        expected = sum(1 for p in self.archive['posts'] if p['b'] in {m['b'] for m in self.current['members']}) + len(backfill_posts)
        self.assertEqual(len(data['posts']), expected)
        mace = next(m for m in self.archive['members'] if m['b'] == 'M000194')
        self.assertGreater(mace['np'], 0)
        self.assertFalse(any(p['b'] == 'M000194' for p in data['posts']))

    def test_119_assemble_cutoff_excludes_120th_posts(self):
        data = {
            'members': [dict(b='B', st='NJ', c='S', p='I', ac=['handle'])],
            'posts': [],
        }
        tid_2027 = '2139512060113846272'  # 2027-01-03 00:00 UTC
        notes = {tid_2027: [(1, '2', '2027-01-03', 'text')]}
        refresh.assemble(data, notes, {tid_2027: 'handle'}, post_cutoff=START_120)
        self.assertEqual(data['posts'], [])
        self.assertEqual(data['members'][0]['np'], 0)

    def test_mapping_seed_ignores_candidate_handles(self):
        seed = refresh.seed()
        handles = {h.lower() for m in seed['members'] for h in m['ac']}
        for row in self.candidates['members']:
            for handle in row['handles']:
                self.assertNotIn(handle.lower(), handles)
        self.assertNotIn('marypeltola', handles)
        self.assertEqual(self.budget['mapping'], 573)
        self.assertEqual(len(self.budget['queue']), 573)
        self.assertIn('posts', self.budget)

    def test_verified_accounts_are_mapped_without_excluded_or_archived_ids(self):
        accounts = json.loads((ROOT / 'scripts/accounts.json').read_text())
        verified = json.loads((ROOT / 'data/verified-accounts-120.json').read_text())
        current = {m['b']: m for m in self.current['members']}
        active = 0
        archived = []
        for entry in verified['members']:
            member = current[entry['id']]
            excluded = {(row.get('handle') or '').lower() for row in entry.get('excluded') or []}
            for account in entry.get('accounts') or []:
                handle = account['handle']
                self.assertNotIn(handle.lower(), excluded)
                if account['status'] == 'archived':
                    archived.append(handle)
                    self.assertIn(handle + ' (archived)', member['ac'])
                    self.assertNotIn(handle, accounts)
                else:
                    active += 1
                    self.assertIn(handle, member['ac'])
                    self.assertEqual(accounts[handle], account['id'])
            for handle in excluded:
                self.assertNotIn(handle, {h.lower().split(' (')[0] for h in member['ac']})
                # An excluded handle may already belong to another member, such as RepTiffany.
        self.assertEqual(active, 106)
        self.assertEqual(sorted(archived), ['Governor_LePage', 'RepColinAllred', 'RepJerryCarl'])
        self.assertEqual(len(accounts), 1053)
        luria = current['L000591']
        self.assertFalse(luria['tracked'])
        self.assertEqual(luria['ac'], [])
        self.assertIsNone(luria['np'])

    def test_redistricted_continuing_members_keep_archive_districts(self):
        archive = {m['b']: m for m in self.archive['members']}
        current = {m['b']: m for m in self.current['members']}
        bera = current['B001287']
        self.assertEqual(archive['B001287']['di'], 6)
        self.assertEqual(bera['di'], 3)
        self.assertEqual(bera['ac'], archive['B001287']['ac'])


if __name__ == '__main__':
    unittest.main()
