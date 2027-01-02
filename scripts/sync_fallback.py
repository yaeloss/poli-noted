"""Keep the 120th Congress offline fallback in index.html in sync with its data.

The 119th Congress embedded edition is a historical archive and is not changed.
Run from the repository root: python3 scripts/sync_fallback.py
"""
import json
from pathlib import Path

INDEX = Path('index.html')
MARKER = '<script id="congress-120-data" type="application/json">'


def sync_fallback(data, index=INDEX):
    index = Path(index)
    html = index.read_bytes().decode('utf-8')
    if html.count(MARKER) != 1:
        raise ValueError('Expected exactly one bundled 120th Congress data element')
    start = html.index(MARKER) + len(MARKER)
    end = html.find('</script>', start)
    if end < 0:
        raise ValueError('Unclosed bundled 120th Congress data element')
    payload = json.dumps(data, ensure_ascii=False, separators=(',', ':'))
    # Note text must not be able to close or alter the script element.
    for char in ('<', '>', '&', chr(0x2028), chr(0x2029)):
        payload = payload.replace(char, chr(92) + 'u%04x' % ord(char))
    updated = html[:start] + payload + html[end:]
    if updated != html:
        index.write_bytes(updated.encode('utf-8'))
    return index


if __name__ == '__main__':
    from congress import LATEST_120
    sync_fallback(json.loads(LATEST_120.read_text()))
