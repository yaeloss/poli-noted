import collections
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
    is_tracked,
    notes_from_posts,
)


ROOT = Path(__file__).resolve().parents[1]


MN_CHANGE = 'mn-senate-2027-01-04'


def minnesota_applied(data):
    return any(change.get('id') == MN_CHANGE for change in data.get('appliedChanges') or [])


def groups_by_member(data):
    groups = collections.defaultdict(list)
    for post in data['posts']:
        groups[post['b']].append(post)
    return groups


def check_snapshot(test, data, congress):
    """Check one snapshot without depending on how many posts a refresh found."""
    members = {m['b']: m for m in data['members']}
    test.assertEqual(len(members), len(data['members']))
    ids = [post['tid'] for post in data['posts']]
    test.assertEqual(len(ids), len(set(ids)), 'duplicate posts')
    test.assertEqual(ids, sorted(ids, key=int, reverse=True))
    for post in data['posts']:
        test.assertIn(post['b'], members)
        member = members[post['b']]
        test.assertIn(post['h'], member['ac'])
        test.assertEqual(post['d'], refresh.day((int(post['tid']) >> 22) + 1288834974657))
        if congress == ARCHIVE:
            test.assertLess(post['d'], START_120)
        notes = post.get('allNotes')
        if notes is None:
            test.assertEqual(post['n'], 1)
        else:
            test.assertGreater(len(notes), 1)
            test.assertEqual(post['n'], len(notes))
            test.assertEqual(post['nid'], notes[0]['id'])
            test.assertEqual(post['nd'], notes[0]['d'])
            test.assertEqual(post['s'], notes[0]['s'])
    groups = groups_by_member(data)
    for member in data['members']:
        group = groups[member['b']]
        if congress == CURRENT and not is_tracked(member):
            test.assertEqual(member['ac'], [])
            test.assertIsNone(member['np'])
            test.assertIsNone(member['cn'])
            test.assertIsNone(member['pp'])
            test.assertEqual(group, [])
            continue
        if congress == CURRENT and member['np'] is None:
            # A verified new member stays unknown until the first refresh,
            # unless older posts were backfilled.
            test.assertIsNone(member['cn'])
            test.assertEqual(group, [])
            continue
        test.assertIsInstance(member['np'], int)
        test.assertEqual(member['np'], len(group), member['m'])
        test.assertEqual(member['cn'], sum(post['n'] for post in group), member['m'])
        test.assertEqual(member['ld'], max((post['d'] for post in group), default=''), member['m'])


def embedded(element):
    html = (ROOT / 'index.html').read_text()
    return json.loads(html.split(f'id="{element}" type="application/json">')[1].split('</script>')[0])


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
        seed = refresh.seed()
        self.assertEqual(len(seed['members']), 533)
        self.assertEqual(seed['meta']['dataDate'], '2026-12-22')
        self.assertEqual(len(self.archive['members']), 533)
        # Refresh may add or remove noted posts, but the archived roster and
        # the January 3 cutoff stay the same.
        fields = ('b', 'm', 'c', 'p', 'st', 'di', 'ac')
        self.assertEqual(
            [tuple(m.get(k) for k in fields) for m in self.archive['members']],
            [tuple(m.get(k) for k in fields) for m in seed['members']],
        )
        self.assertTrue(self.archive['posts'])
        check_snapshot(self, self.archive, ARCHIVE)

    def test_120_roster_counts_and_unknown_new_members(self):
        members = self.current['members']
        # On January 4 Kelly Morrison moves to the Senate and MN-3 stays vacant.
        applied = minnesota_applied(self.current)
        self.assertEqual(len(members), 534 if applied else 535)
        self.assertEqual(sum(1 for m in members if m['c'] == 'S'), 100)
        self.assertEqual(sum(1 for m in members if m['c'] == 'H'), 434 if applied else 435)
        untracked = [m for m in members if not m.get('tracked')]
        newly_tracked = [m for m in members if m.get('tracked') and m['b'] not in {row['b'] for row in self.archive['members']}]
        self.assertEqual(len(untracked), 22)
        self.assertEqual(len(newly_tracked), 102)
        self.assertEqual(sum(1 for m in members if m.get('tracked')), 512 if applied else 513)
        for member in newly_tracked:
            self.assertTrue(member['ac'])
        check_snapshot(self, self.current, CURRENT)
        tracked = [m for m in members if is_tracked(m)]
        # Verified members may remain unknown only until their first refresh.
        # Untracked members always keep unknown counts.
        for member in untracked:
            self.assertEqual(member['ac'], [])
            self.assertIsNone(member['np'])
            self.assertIsNone(member['cn'])
            self.assertIsNone(member['pp'])
        meta = self.current['meta']
        self.assertEqual(meta['totalMembers'], len(members))
        self.assertEqual(meta['trackedMembers'], len(tracked))
        self.assertEqual(meta['untrackedMembers'], len(untracked))

    def test_continuing_members_keep_handles_and_history(self):
        archive = {m['b']: m for m in self.archive['members']}
        same_date = self.current['meta'].get('dataDate') == self.archive['meta']['dataDate']
        archive_posts = groups_by_member(self.archive)
        current_posts = groups_by_member(self.current)
        applied = minnesota_applied(self.current)
        if applied:
            self.assertNotIn('K000367', {m['b'] for m in self.current['members']})
            self.assertIn('K000367', archive)
        kept = 0
        for member in self.current['members']:
            previous = archive.get(member['b'])
            if not previous or not member.get('tracked'):
                continue
            self.assertEqual(member['ac'], previous['ac'])
            if not member.get('fromChamber'):
                self.assertEqual(member['c'], previous['c'])
                kept += 1
            if same_date:
                # Posts from January 3, 2027 onward appear only in the 120th view.
                earlier = [p for p in current_posts[member['b']] if p['d'] < START_120]
                self.assertEqual(
                    [(p['tid'], p['n']) for p in earlier],
                    [(p['tid'], p['n']) for p in archive_posts[member['b']]],
                    member['m'],
                )
        # Klobuchar leaves and Morrison changes chamber on January 4.
        self.assertEqual(kept, 404 if applied else 406)

    def test_house_to_senate_moves_keep_house_history(self):
        archive = {m['b']: m for m in self.archive['members']}
        movers = [m for m in self.current['members'] if m.get('fromChamber') == 'H']
        applied = minnesota_applied(self.current)
        expected = ['Andy Barr', 'Barry Moore', 'Chris Pappas', 'Harriet M. Hageman', 'Julia Letlow']
        if applied:
            expected.append('Kelly Morrison')
        self.assertEqual(sorted(m['m'] for m in movers), sorted(expected))
        for member in movers:
            switch = '2027-01-04' if member['b'] == 'M001234' else START_120
            self.assertEqual(member['c'], 'S')
            self.assertEqual(archive[member['b']]['c'], 'H')
            self.assertEqual(member['ac'], archive[member['b']]['ac'])
            self.assertEqual(member['chamberFrom'], switch)
            for post in self.current['posts']:
                if post['b'] == member['b']:
                    chamber = 'H' if post['d'] < switch else 'S'
                    self.assertEqual(post['c'], chamber)
                    self.assertEqual(historical_chamber(member, post['d'], archive[member['b']]), chamber)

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
        pending = self.current.get('pendingChanges') or []
        applied = self.current.get('appliedChanges') or []
        records = [c for c in pending + applied if c.get('id') == MN_CHANGE]
        self.assertEqual(len(records), 1)
        change = records[0]
        self.assertEqual(change['effective'], '2027-01-04')
        self.assertEqual(change['remove'], ['K000367'])
        self.assertEqual(change['move'], [{'b': 'M001234', 'c': 'S', 'di': None, 'st': 'MN'}])

        current = {m['b']: m for m in self.current['members']}
        if minnesota_applied(self.current):
            self.assertNotIn('K000367', current)
            self.assertFalse(any(p['b'] == 'K000367' for p in self.current['posts']))
            self.assertEqual((current['M001234']['c'], current['M001234']['di']), ('S', None))
        else:
            self.assertEqual(current['K000367']['c'], 'S')
            self.assertEqual((current['M001234']['c'], current['M001234']['di']), ('H', 3))

        # Rebuild the pre-January 4 Minnesota seats from the 119th archive so
        # the timing checks still run after the change has been applied.
        before = json.loads(json.dumps(self.current))
        archive = {m['b']: m for m in self.archive['members']}
        if minnesota_applied(before):
            klobuchar = json.loads(json.dumps(archive['K000367']))
            klobuchar['tracked'] = True
            before['members'] = [m for m in before['members'] if m['b'] != 'K000367'] + [klobuchar]
            before['posts'] += [json.loads(json.dumps(p)) for p in self.archive['posts'] if p['b'] == 'K000367']
            before['posts'].sort(key=lambda p: int(p['tid']), reverse=True)
            morrison = next(m for m in before['members'] if m['b'] == 'M001234')
            morrison.update(c='H', di=3, st='MN')
            morrison.pop('fromChamber', None)
            morrison.pop('chamberFrom', None)
            before['appliedChanges'] = [c for c in before['appliedChanges'] if c.get('id') != MN_CHANGE]
            before.setdefault('pendingChanges', []).append(json.loads(json.dumps(change)))

        apply_pending_changes(before, '2027-01-03')
        names = {m['m'] for m in before['members']}
        self.assertIn('Amy Klobuchar', names)
        morrison = next(m for m in before['members'] if m['b'] == 'M001234')
        self.assertEqual(morrison['c'], 'H')
        self.assertEqual(morrison['di'], 3)

        after = json.loads(json.dumps(before))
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
        self.assertEqual(sum(1 for c in after['appliedChanges'] if c.get('id') == MN_CHANGE), 1)
        repeated = json.loads(json.dumps(after))
        apply_pending_changes(repeated, '2027-01-05')
        self.assertEqual(repeated, after)

    def test_assemble_keeps_untracked_counts_unknown(self):
        data = json.loads(json.dumps(self.current))
        by_post, known = notes_from_posts(self.current['posts'])
        # Posts in the 119th archive by members who left Congress must not
        # appear in the 120th view, even when their mappings are shared.
        current_ids = {m['b'] for m in self.current['members']}
        departed = [p for p in self.archive['posts'] if p['b'] not in current_ids]
        extra_notes, extra_known = notes_from_posts(departed)
        by_post.update(extra_notes)
        known.update(extra_known)
        assemble_congress(data, by_post, known, archive=self.archive, congress=120)
        untracked = [m for m in data['members'] if not m.get('tracked')]
        self.assertTrue(untracked)
        self.assertTrue(all(m['np'] is None and m['cn'] is None and m['ac'] == [] for m in untracked))
        tracked = [m for m in data['members'] if is_tracked(m)]
        self.assertTrue(all(isinstance(m['np'], int) and isinstance(m['cn'], int) for m in tracked))
        self.assertEqual([p['tid'] for p in data['posts']], [p['tid'] for p in self.current['posts']])
        mace = next(m for m in self.archive['members'] if m['b'] == 'M000194')
        self.assertEqual(mace['c'], 'H')
        self.assertFalse(any(p['b'] == 'M000194' for p in data['posts']))
        self.assertNotIn('M000194', current_ids)

    def test_verified_new_member_counts_resolve_on_first_refresh(self):
        def member(bio, accounts, tracked):
            return dict(b=bio, m=bio, st='NY', c='H', p='D', di=1, ac=accounts,
                        tracked=tracked, np=None, cn=None, pp=None, ld='')
        data = {
            'members': [
                member('zero', ['zero_handle'], True),
                member('noted', ['noted_handle'], True),
                member('untracked', [], False),
            ],
            'posts': [],
        }
        self.assertTrue(all(m['np'] is None and m['cn'] is None for m in data['members']))
        tid = '2125630125324808483'
        notes = {tid: [(1, '2', '2026-12-22', 'text')]}
        assemble_congress(data, notes, {tid: 'noted_handle'}, archive={'members': []}, congress=120)
        zero, noted, untracked = data['members']
        self.assertEqual((zero['np'], zero['cn']), (0, 0))
        self.assertEqual((noted['np'], noted['cn']), (1, 1))
        self.assertEqual((untracked['np'], untracked['cn']), (None, None))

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
