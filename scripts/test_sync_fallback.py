import json
import os
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

import publish
from congress import notes_from_posts
from sync_fallback import MARKER, sync_fallback

ROOT = Path(__file__).resolve().parents[1]


def extract(html):
    return json.loads(html.split(MARKER)[1].split('</script>')[0])


class SyncFallbackChecks(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.cwd = os.getcwd()
        os.chdir(self.root)
        self.addCleanup(os.chdir, self.cwd)
        (self.root / 'data').mkdir()
        (self.root / 'scripts').mkdir()
        for name in ('index.html', 'data/latest.json', 'data/congress-120.json', 'scripts/state.json'):
            (self.root / name).write_bytes((ROOT / name).read_bytes())

    def load(self, name):
        return json.loads((self.root / name).read_text())

    def historical(self):
        html = (self.root / 'index.html').read_text()
        return html.split('id="congress-data" type="application/json">')[1].split('</script>')[0]

    def test_sync_escapes_script_content_and_preserves_other_html(self):
        before = (self.root / 'index.html').read_text()
        data = {'meta': {'dataDate': '2030-01-01'}, 'text': '</script><script>alert(1)</script> & text ' + chr(0x2028)}
        sync_fallback(data)
        after = (self.root / 'index.html').read_text()
        self.assertEqual(extract(after), data)
        payload = after.split(MARKER)[1].split('</script>')[0]
        self.assertNotIn('<', payload)
        self.assertEqual(before.split(MARKER)[0], after.split(MARKER)[0])
        self.assertEqual(before.split(MARKER)[1].split('</script>', 1)[1],
                         after.split(MARKER)[1].split('</script>', 1)[1])

    def test_missing_fallback_element_fails(self):
        (self.root / 'index.html').write_text('<html></html>')
        with self.assertRaises(ValueError):
            sync_fallback({})
        self.assertEqual((self.root / 'index.html').read_text(), '<html></html>')

    @patch('publish.push')
    @patch('publish.lookup')
    def test_publish_commits_synchronized_fallback(self, lookup, push):
        historical = self.historical()
        archive = self.load('data/latest.json')
        current = self.load('data/congress-120.json')
        state = self.load('scripts/state.json')
        notes, known = notes_from_posts(archive['posts'])
        more, more_known = notes_from_posts(current['posts'])
        notes.update(more)
        known.update(more_known)
        state.setdefault('matched', {}).update(known)
        archive['meta']['xTotalNotes'] += 1
        work = dict(data=deepcopy(archive), state=state, targets=[], notes=notes)
        with patch('publish.dt') as clock:
            clock.datetime.now.return_value.date.return_value.isoformat.return_value = '2026-12-30'
            publish.publish(work, {}, {})
        lookup.assert_not_called()
        saved = self.load('data/congress-120.json')
        self.assertEqual(saved['meta']['xTotalNotes'], current['meta']['xTotalNotes'] + 1)
        self.assertEqual(extract((self.root / 'index.html').read_text()), saved)
        self.assertIn(Path('index.html'), push.call_args.args[1:])
        self.assertIn(Path('data/congress-120.json'), push.call_args.args[1:])
        self.assertEqual(self.historical(), historical)
