"""Preferred public display names for roster members."""

DISPLAY_NAMES = {
    'S000033': 'Bernie Sanders',
}


def apply_display_names(data):
    for member in data.get('members', []):
        name = DISPLAY_NAMES.get(member.get('b'))
        if name:
            member['m'] = name
    return data
