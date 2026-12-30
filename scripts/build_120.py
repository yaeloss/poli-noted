"""Build the January 3, 2027 120th Congress roster from the transition draft.

This script does not call X and does not treat Wikidata handles as verified.
"""
import csv
import json
import re
import unicodedata
from pathlib import Path
from urllib.parse import unquote

from congress import (
    CANDIDATES_120,
    LATEST_119,
    LATEST_120,
    MINNESOTA_SWITCH,
    START_120,
    refresh_meta_counts,
)
from names import apply_display_names

# Former members matched to congress-legislators historical Bioguide IDs.
FORMER_BIOGUIDES = {
    'Mary Peltola': 'P000619',
    'Jerry Carl': 'C001054',
    'Melissa Bean': 'B001253',
    'Hilda Solis': 'S001153',
    'Colin Allred': 'A000376',
    'Ben McAdams': 'M001209',
    'Elaine Luria': 'L000591',
}


def norm(value):
    text = unicodedata.normalize('NFKD', value or '').encode('ascii', 'ignore').decode().lower()
    text = re.sub(r'\(.*?\)', '', text)
    return re.sub(r'[^a-z0-9]+', ' ', text).strip()


def slug(value):
    return re.sub(r'[^a-z0-9]+', '-', norm(value)).strip('-')


def wiki_title(url):
    if not url:
        return ''
    return unquote(url.rsplit('/', 1)[-1]).replace('_', ' ')


def member_id(row):
    if row.get('bioguide'):
        return row['bioguide']
    if row['name'] in FORMER_BIOGUIDES:
        return FORMER_BIOGUIDES[row['name']]
    chamber = 's' if row['chamber'] == 'Senate' else 'h'
    district = row.get('district') or 's'
    return f"n120-{row['state'].lower()}-{chamber}-{district}-{slug(row['name'])}"


def parse_handles(raw):
    return re.findall(r'@([A-Za-z0-9_]+)', raw or '')


def district_value(row):
    if row['chamber'] == 'Senate':
        return None
    district = (row.get('district') or '').strip()
    if district in ('', 'at-large', 'AL', '0'):
        return 0
    return int(district)


def wikidata_index(raw):
    index = {}
    for key, value in (raw or {}).items():
        index[norm(key)] = value
        index[norm(key.split('(')[0])] = value
    return index


def lookup_wikidata(index, row):
    for key in (row['name'], wiki_title(row.get('source'))):
        hit = index.get(norm(key))
        if hit:
            return hit
    return None


def build(transition_csv, wikidata_json, latest_path=LATEST_119):
    latest = json.loads(Path(latest_path).read_text())
    archive = {m['b']: m for m in latest['members']}
    wiki = wikidata_index(json.loads(Path(wikidata_json).read_text()))
    rows = list(csv.DictReader(Path(transition_csv).open()))
    members = []
    candidates = []
    for row in rows:
        if row['status'] == 'Departing or departed':
            continue
        chamber = 'S' if row['chamber'] == 'Senate' else 'H'
        party = 'D' if row['party'] == 'DFL' else row['party']
        bio = member_id(row)
        if row['status'] in ('Continuing', 'Switching chambers'):
            previous = archive[row['bioguide']]
            member = {
                'b': previous['b'],
                'm': previous['m'],
                'c': chamber,
                'p': previous['p'],
                'st': row['state'],
                'di': district_value(row),
                'np': previous['np'],
                'cn': previous['cn'],
                'pp': previous['pp'],
                'ld': previous['ld'],
                'ac': list(previous['ac']),
                'tracked': True,
            }
            if row['status'] == 'Switching chambers':
                member['fromChamber'] = previous['c']
                member['fromDistrict'] = previous['di']
                member['chamberFrom'] = START_120
        else:
            member = {
                'b': bio,
                'm': row['name'],
                'c': chamber,
                'p': party,
                'st': row['state'],
                'di': district_value(row),
                'np': None,
                'cn': None,
                'pp': None,
                'ld': '',
                'ac': [],
                'tracked': False,
            }
            wiki_row = lookup_wikidata(wiki, row) or {}
            handles = list(wiki_row.get('twitter') or parse_handles(row.get('x_handles')))
            if handles:
                candidates.append({
                    'id': bio,
                    'name': row['name'],
                    'st': row['state'],
                    'c': chamber,
                    'di': district_value(row),
                    'handles': handles,
                    'wikidata': wiki_row.get('wikidata') or '',
                    'source': 'Wikidata',
                    'verified': False,
                })
        members.append(member)

    bios = {m['b'] for m in members if m.get('tracked')}
    posts = []
    for post in latest['posts']:
        if post['b'] not in bios:
            continue
        kept = dict(post)
        # House-era history stays attributed to the House after a chamber switch.
        posts.append(kept)

    data = {
        'meta': {
            'congress': 120,
            'starts': START_120,
            'dataDate': latest['meta']['dataDate'],
            'bwCutoff': latest['meta'].get('bwCutoff'),
            'xTotalNotes': latest['meta'].get('xTotalNotes'),
            'xTotalCrhNotes': latest['meta'].get('xTotalCrhNotes'),
            'bwResolvedPct': latest['meta'].get('bwResolvedPct'),
            'rosterSource': 'Wikipedia revision 1393781470, January 3, 2027 roster, excluding six non-voting delegates',
            'archiveCongress': 119,
        },
        'members': members,
        'posts': posts,
        'pendingChanges': [
            {
                'id': 'mn-senate-2027-01-04',
                'effective': MINNESOTA_SWITCH,
                'summary': (
                    'Kelly Morrison is expected to succeed Amy Klobuchar in the Senate on '
                    'January 4, 2027. Morrison leaves Minnesota House district 3. The draft '
                    'does not name a successor for that House seat or for any other vacancy.'
                ),
                'remove': ['K000367'],
                'move': [{'b': 'M001234', 'c': 'S', 'di': None, 'st': 'MN'}],
            }
        ],
        'appliedChanges': [],
    }
    refresh_meta_counts(data)
    apply_display_names(data)
    candidate_doc = {
        'source': 'Wikidata',
        'verified': False,
        'note': (
            'Candidate X handles from Wikidata for incoming members. These are unverified '
            'and are not Poli Noted account mappings. Do not copy them into member ac lists '
            'or scripts/accounts.json until each handle is verified.'
        ),
        'members': candidates,
    }
    return data, candidate_doc


def main():
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('--transition', required=True)
    parser.add_argument('--wikidata', required=True)
    parser.add_argument('--latest', default=str(LATEST_119))
    args = parser.parse_args()
    data, candidates = build(args.transition, args.wikidata, args.latest)
    LATEST_120.write_text(json.dumps(data, ensure_ascii=False, separators=(',', ':')) + '\n')
    CANDIDATES_120.write_text(json.dumps(candidates, ensure_ascii=False, indent=2) + '\n')
    print('Wrote', LATEST_120, 'members', len(data['members']), 'posts', len(data['posts']))
    print('Wrote', CANDIDATES_120, 'candidates', len(candidates['members']))


if __name__ == '__main__':
    main()
