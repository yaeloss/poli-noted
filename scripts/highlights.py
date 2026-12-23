"""Resolve front-page highlighted posts from data/highlights.json."""
import json
import re
from pathlib import Path

HIGHLIGHTS = Path('data/highlights.json')
DATE = re.compile(r'^\d{4}-\d{2}-\d{2}$')
TID = re.compile(r'^\d+$')


def load_highlights(path=HIGHLIGHTS):
    path = Path(path)
    if not path.exists():
        return []
    try:
        raw = json.loads(path.read_text())
    except (OSError, json.JSONDecodeError):
        return []
    return parse_highlights(raw)


def parse_highlights(raw):
    if isinstance(raw, list):
        items = raw
    elif isinstance(raw, dict) and isinstance(raw.get('highlights'), list):
        items = raw['highlights']
    else:
        return []
    parsed = []
    for item in items:
        if isinstance(item, str) and TID.fullmatch(item):
            parsed.append({'tid': item})
        elif isinstance(item, dict) and TID.fullmatch(str(item.get('tid', ''))):
            entry = {'tid': str(item['tid'])}
            for key in ('b', 'h', 'd', 'nd', 'nid', 's', 'p', 'st', 'c'):
                if key in item:
                    entry[key] = item[key]
            if 'n' in item:
                entry['n'] = item['n']
            parsed.append(entry)
    return parsed


def _member_for(entry, members):
    by_bio = {m['b']: m for m in members}
    if entry.get('b') in by_bio:
        return by_bio[entry['b']]
    handle = entry.get('h')
    if handle:
        for member in members:
            if handle in member.get('ac', []):
                return member
    return None


def inline_post(entry, members):
    member = _member_for(entry, members)
    if not member:
        return None
    tid = str(entry.get('tid', ''))
    handle = entry.get('h') or (member['ac'][0] if member.get('ac') else '')
    note = entry.get('s')
    date = entry.get('d')
    if not (TID.fullmatch(tid) and handle in member.get('ac', []) and DATE.fullmatch(str(date or ''))
            and isinstance(note, str) and note.strip()):
        return None
    nid = str(entry.get('nid', ''))
    if nid and not TID.fullmatch(nid):
        return None
    nd = entry.get('nd') or date
    if not DATE.fullmatch(str(nd)):
        return None
    count = entry.get('n', 1)
    if not isinstance(count, int) or count < 1:
        return None
    post = {k: member[k] for k in ('b', 'p', 'st', 'c')}
    post.update(tid=tid, h=handle, d=date, nd=nd, nid=nid, s=note, n=count, highlight=True)
    return post


def resolve_featured(posts, highlights, members, allowed=None, archive=None):
    official = {str(p['tid']): p for p in posts}
    archived = {str(p['tid']) for p in (posts if archive is None else archive)}
    allowed_bios = None if allowed is None else set(allowed)
    picked = []
    seen = set()
    for entry in highlights:
        tid = str(entry.get('tid', ''))
        if not TID.fullmatch(tid) or tid in seen:
            continue
        post = official.get(tid)
        if post is None and tid not in archived:
            post = inline_post(entry, members)
        if post is None:
            continue
        if allowed_bios is not None and post.get('b') not in allowed_bios:
            continue
        picked.append(post)
        seen.add(tid)
    return picked


def resolve_latest(posts, highlights, members, allowed=None, limit=3, archive=None):
    featured = resolve_featured(posts, highlights, members, allowed=allowed, archive=archive)
    seen = {str(p['tid']) for p in featured}
    newest = sorted(
        (p for p in posts if p.get('d') and str(p['tid']) not in seen),
        key=lambda p: (p.get('d') or '', str(p['tid'])),
        reverse=True,
    )
    return newest[:limit]
