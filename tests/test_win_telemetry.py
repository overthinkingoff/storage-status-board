import json, pathlib, sys, unittest
from unittest import mock
from win_telemetry import PS_SCRIPT, collect, parse_normalize

FIXTURES = json.loads(pathlib.Path(__file__).with_name('windows_fixtures.json').read_text('utf-8'))

def get(node, path):
    for key in path.split('.'):
        node = node[int(key)] if isinstance(node, list) else node[key]
    return node

class AdapterTests(unittest.TestCase):
    def test_fixtures(self):
        for f in FIXTURES:
            with self.subTest(f['name']):
                raw = '\n'.join(x if isinstance(x, str) else json.dumps(x) for x in f['raw'])
                m = parse_normalize(raw, now=1000)
                self.assertEqual(len(m['storage']), f['cards'])
                for path, want in f['expect'].items():
                    self.assertEqual(get(m, path), want, path)
                for text in f.get('absent', []):
                    self.assertNotIn(text, json.dumps(m))

    def test_row_cap(self):
        row = {'kind': 'fixed', 'size': 100, 'free': 50}
        raw = json.dumps({'p': 'volumes', 's': 'ok', 'r': [row] * 40})
        self.assertEqual(len(parse_normalize(raw)['storage']), 32)

    def test_hostile_raw(self):
        for raw in (None, 7, b'\xff\xfe', '[' * 50000, 'x' * 70000):
            self.assertEqual(parse_normalize(raw)['storage'], [])

    def test_script_guardrails(self):
        low = PS_SCRIPT.lower()
        for bad in ('"', '@@', 'serialnumber', 'uniqueid', 'friendlyname', 'machinename',
                    'filesystemlabel', '-computername', '-cimsession', 'pssession', 'invoke-',
                    'executionpolicy', 'runas', 'set-', 'remove-', 'clear-', 'format-'):
            self.assertNotIn(bad, low)

    def test_non_windows_spawns_nothing(self):
        with mock.patch.object(sys, 'platform', 'linux'), mock.patch('subprocess.run') as run:
            self.assertEqual(collect()['storage'], [])
            run.assert_not_called()

if __name__ == '__main__':
    unittest.main()