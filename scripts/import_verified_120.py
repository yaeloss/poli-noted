"""Import owner-approved verified X accounts for new 120th Congress members.

This does not call X and does not change scripts/budget.json. Archived handles
stay on the roster with an (archived) suffix and are omitted from
scripts/accounts.json, matching deleted and suspended handles.
"""
import json
from pathlib import Path

from congress import CANDIDATES_120, LATEST_120, refresh_meta_counts

ACCOUNTS = Path('scripts/accounts.json')
VERIFIED = Path('data/verified-accounts-120.json')


def roster_handle(account):
    handle = account['handle']
    if account.get('status') == 'archived':
        return f'{handle} (archived)'
    return handle


def import_verified(roster, candidates, accounts, verified):
    by_id = {member['b']: member for member in roster['members']}
    imported_ids = {}
    for entry in verified['members']:
        member = by_id.get(entry['id'])
        if member is None:
            raise ValueError('Unknown member id ' + entry['id'])
        excluded = {(row.get('handle') or '').lower() for row in entry.get('excluded') or []}
        handles = []
        for account in entry.get('accounts') or []:
            handle = account['handle']
            uid = str(account['id'])
            status = account.get('status')
            if status not in ('verified', 'archived'):
                raise ValueError('Refusing non-verified account ' + handle)
            if handle.lower() in excluded:
                raise ValueError('Refusing excluded account ' + handle)
            if not uid.isdigit():
                raise ValueError('Missing numeric id for ' + handle)
            handles.append(roster_handle(account))
            if status == 'verified':
                if handle in accounts and accounts[handle] != uid:
                    raise ValueError('Account id collision for ' + handle)
                if uid in accounts.values() and accounts.get(handle) != uid:
                    owner = next(key for key, value in accounts.items() if value == uid)
                    raise ValueError(f'Numeric id {uid} already mapped to {owner}')
                accounts[handle] = uid
                imported_ids[handle] = uid
        if handles:
            member['ac'] = handles
            member['tracked'] = True
            # Counts stay unknown until refresh matches posts by numeric id.
            member['np'] = None
            member['cn'] = None
            member['pp'] = None
            member['ld'] = ''
        else:
            member['ac'] = []
            member['tracked'] = False
            member['np'] = None
            member['cn'] = None
            member['pp'] = None
            member['ld'] = ''
    refresh_meta_counts(roster)

    verified_handles = {
        account['handle'].lower()
        for entry in verified['members']
        for account in entry.get('accounts') or []
    }
    excluded_handles = {
        (row.get('handle') or '').lower()
        for entry in verified['members']
        for row in entry.get('excluded') or []
    }
    remaining = []
    for row in candidates.get('members') or []:
        handles = [
            handle for handle in row.get('handles') or []
            if handle.lower() not in verified_handles and handle.lower() not in excluded_handles
        ]
        if not handles:
            continue
        kept = dict(row)
        kept['handles'] = handles
        kept['verified'] = False
        remaining.append(kept)
    candidates['members'] = remaining
    candidates['verified'] = False
    candidates['note'] = (
        'Remaining unverified candidate X handles. Verified accounts have been moved '
        'onto the 120th roster. Suspended, unavailable, and unrelated handles are omitted. '
        'Do not copy remaining candidates into member ac lists or scripts/accounts.json.'
    )
    return roster, candidates, accounts, imported_ids


def main():
    roster = json.loads(LATEST_120.read_text())
    candidates = json.loads(CANDIDATES_120.read_text())
    accounts = json.loads(ACCOUNTS.read_text())
    verified = json.loads(VERIFIED.read_text())
    roster, candidates, accounts, imported = import_verified(roster, candidates, accounts, verified)
    LATEST_120.write_text(json.dumps(roster, ensure_ascii=False, separators=(',', ':')) + '\n')
    CANDIDATES_120.write_text(json.dumps(candidates, ensure_ascii=False, indent=2) + '\n')
    ACCOUNTS.write_text(json.dumps(accounts, ensure_ascii=False, sort_keys=True, indent=2) + '\n')
    print('Imported active account ids:', len(imported))
    print('Tracked members:', roster['meta']['trackedMembers'])
    print('Untracked members:', roster['meta']['untrackedMembers'])
    print('Remaining candidates:', len(candidates['members']))


if __name__ == '__main__':
    main()
