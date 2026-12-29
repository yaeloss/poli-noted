"""119th Congress archive and 120th Congress roster helpers.

The 119th snapshot stays in data/latest.json. The 120th view lives in
data/congress-120.json. Unverified Wikidata handles stay in
data/candidates-120.json and are never treated as mapped accounts.
"""
import datetime as dt
import json
import re
from copy import deepcopy
from pathlib import Path

ARCHIVE = 119
CURRENT = 120
START_120 = '2027-01-03'
MINNESOTA_SWITCH = '2027-01-04'
LATEST_119 = Path('data/latest.json')
LATEST_120 = Path('data/congress-120.json')
CANDIDATES_120 = Path('data/candidates-120.json')
DATE = re.compile(r'^\d{4}-\d{2}-\d{2}$')


def load(path, default=None):
    path = Path(path)
    if not path.exists():
        return default
    return json.loads(path.read_text())


def default_congress(today=None):
    """119th remains the default until the 120th Congress convenes."""
    if today is None:
        today = dt.datetime.now(dt.timezone.utc).date().isoformat()
    elif isinstance(today, dt.date):
        today = today.isoformat()
    return CURRENT if today >= START_120 else ARCHIVE


def is_tracked(member):
    return bool(member.get('ac')) and member.get('tracked', True) is not False


def known_count(value):
    return isinstance(value, int)


def apply_pending_changes(data, today=None):
    """Apply dated 120th roster entries whose effective date has arrived.

    The January 4, 2027 Minnesota entry is stored on the roster and is not
    applied before that date. Successors that the draft leaves unnamed are
    not invented.
    """
    if today is None:
        today = dt.datetime.now(dt.timezone.utc).date().isoformat()
    elif isinstance(today, dt.date):
        today = today.isoformat()
    pending = list(data.get('pendingChanges') or [])
    remaining = []
    applied = list(data.get('appliedChanges') or [])
    members = list(data.get('members') or [])
    by_bio = {m['b']: m for m in members}
    changed = False
    for change in pending:
        effective = change.get('effective') or ''
        if not DATE.fullmatch(effective) or effective > today:
            remaining.append(change)
            continue
        for bio in change.get('remove') or []:
            if bio in by_bio:
                members = [m for m in members if m['b'] != bio]
                by_bio.pop(bio, None)
                changed = True
        for move in change.get('move') or []:
            member = by_bio.get(move.get('b'))
            if not member:
                continue
            previous_chamber = member.get('c')
            if 'c' in move:
                member['c'] = move['c']
            if 'di' in move:
                member['di'] = move['di']
            if 'st' in move:
                member['st'] = move['st']
            if move.get('c') and move.get('c') != previous_chamber:
                member['fromChamber'] = previous_chamber
                member['chamberFrom'] = effective
            changed = True
        applied.append(change)
        changed = True
    data['members'] = members
    data['pendingChanges'] = remaining
    data['appliedChanges'] = applied
    if changed:
        refresh_meta_counts(data)
    return data


def refresh_meta_counts(data):
    members = data.get('members') or []
    meta = data.setdefault('meta', {})
    senate = [m for m in members if m.get('c') == 'S']
    house = [m for m in members if m.get('c') == 'H']
    tracked = [m for m in members if is_tracked(m)]
    meta['totalMembers'] = len(members)
    meta['senateCount'] = len(senate)
    meta['houseCount'] = len(house)
    meta['trackedMembers'] = len(tracked)
    meta['untrackedMembers'] = len(members) - len(tracked)
    meta['totalAccounts'] = sum(len(m.get('ac') or []) for m in tracked)
    meta['senateAccounts'] = sum(len(m.get('ac') or []) for m in tracked if m.get('c') == 'S')
    meta['houseAccounts'] = sum(len(m.get('ac') or []) for m in tracked if m.get('c') == 'H')
    return data


def historical_chamber(member, post_date, archive_member=None):
    """Keep House-era posts attributed to the House after a chamber switch."""
    switch = member.get('chamberFrom') or (START_120 if member.get('fromChamber') else None)
    if switch and post_date and post_date < switch:
        return member.get('fromChamber') or (archive_member or {}).get('c') or member.get('c')
    return member.get('c')


def assemble_congress(data, by_post, known, archive=None, congress=CURRENT, post_cutoff=None):
    """Rebuild posts and counts for one Congress roster.

    Untracked members keep unknown counts (null), not zero. Candidate handles
    are ignored even if they appear in the candidate file.
    """
    archive_members = {m['b']: m for m in (archive or {}).get('members') or []}
    roster = {}
    for member in data.get('members') or []:
        if not is_tracked(member):
            continue
        for handle in member.get('ac') or []:
            roster[handle] = member
    previous = list(data.get('posts') or [])
    posts = []
    for tid, handle in known.items():
        if tid not in by_post or handle not in roster:
            continue
        member = roster[handle]
        notes = [dict(id=nid, d=d, s=text) for _, nid, d, text in sorted(by_post[tid], key=lambda x: x[1])]
        first = notes[0]
        post_date = dt.datetime.fromtimestamp(((int(tid) >> 22) + 1288834974657) / 1000, dt.timezone.utc).date().isoformat()
        if post_cutoff and post_date >= post_cutoff:
            continue
        archive_member = archive_members.get(member['b'])
        post = {
            'b': member['b'],
            'p': member['p'],
            'st': member['st'],
            'c': historical_chamber(member, post_date, archive_member) if congress == CURRENT else member['c'],
        }
        post.update(tid=tid, h=handle, d=post_date, nd=first['d'], nid=first['id'], s=first['s'], n=len(notes))
        if len(notes) > 1:
            post['allNotes'] = notes
        posts.append(post)
    if previous and len(posts) < len(previous) * 0.95:
        raise ValueError('Unexpected drop in matched posts')
    data['posts'] = sorted(posts, key=lambda p: int(p['tid']), reverse=True)
    for member in data.get('members') or []:
        if not is_tracked(member):
            member['np'] = None
            member['cn'] = None
            member['ld'] = ''
            member['tracked'] = False
            continue
        group = [p for p in posts if p['b'] == member['b']]
        member['np'] = len(group)
        member['cn'] = sum(p['n'] for p in group)
        member['ld'] = max((p['d'] for p in group), default='')
        member['tracked'] = True
    refresh_meta_counts(data)
    return data


def notes_from_posts(posts):
    """Rebuild the assemble() note map from an existing snapshot."""
    by_post = {}
    known = {}
    for post in posts or []:
        notes = post.get('allNotes') or [{'id': post['nid'], 'd': post['nd'], 's': post['s']}]
        by_post[post['tid']] = [(0, n['id'], n['d'], n['s']) for n in notes]
        known[post['tid']] = post['h']
    return by_post, known


def drop_departed_posts(data):
    bios = {m['b'] for m in data.get('members') or []}
    data['posts'] = [p for p in data.get('posts') or [] if p.get('b') in bios]
    for member in data.get('members') or []:
        if not is_tracked(member):
            member['np'] = None
            member['cn'] = None
            member['ld'] = ''
            continue
        group = [p for p in data['posts'] if p['b'] == member['b']]
        member['np'] = len(group)
        member['cn'] = sum(p.get('n') or 0 for p in group)
        member['ld'] = max((p.get('d') or '' for p in group), default='')
    refresh_meta_counts(data)
    return data


def candidate_handles(candidates, member):
    if not candidates:
        return []
    by_id = {row.get('id'): row for row in candidates.get('members') or []}
    row = by_id.get(member.get('b'))
    if not row:
        return []
    return list(row.get('handles') or [])
