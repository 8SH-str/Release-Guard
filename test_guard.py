from pathlib import Path
import json
import subprocess
import sys
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parent / 'check.py'

class Guard(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.project = self.root / '示例 project'
        self.project.mkdir()
        for f in ['README.md','LICENSE','test_one.py']:
            (self.project / f).write_text('sample', encoding='utf8')

    def scan(self, expected=0):
        p = subprocess.run([sys.executable, str(SCRIPT), str(self.project), '--json'], capture_output=True)
        self.assertEqual(p.returncode, expected, p.stderr)
        return json.loads(p.stdout)

    def test_normal(self):
        data = self.scan()
        self.assertEqual(data['test_files'], 1)
        self.assertEqual(data['scanned'], 3)
        self.assertEqual([f['code'] for f in data['findings']], ['no_git_metadata'])

    def test_secret_redacted(self):
        sample = 'gh' + 'p_' + 'a' * 36
        (self.project / 'sample.txt').write_text('first\n' + sample)
        data = self.scan(1)
        self.assertNotIn(sample, json.dumps(data))
        self.assertEqual(data['findings'][-1]['line'], 2)

    def test_env(self):
        (self.project / '.env.example').touch()
        self.scan()
        (self.project / '.env').touch()
        self.assertIn('review_env_file', [f['code'] for f in self.scan(1)['findings']])

    def test_skip(self):
        (self.project / 'big').write_bytes(b'a' * (2**21 + 1))
        (self.project / 'binary').write_bytes(b'\x00')
        self.assertEqual(set(self.scan()['skipped']), {'big','binary'})

    def test_link(self):
        external = self.root / 'private.txt'
        external.write_text('do not read')
        try:
            (self.project / 'link').symlink_to(external)
        except OSError:
            self.skipTest('symlinks unavailable')
        self.assertIn('link', self.scan()['skipped'])

    def test_empty_project(self):
        self.project = self.root / 'empty'
        self.project.mkdir()
        self.assertIn('no_text_files_scanned', [i['code'] for i in self.scan(1)['findings']])

    def test_git(self):
        subprocess.run(['git','init','-q'],cwd=self.project,check=True)
        self.assertIn('dirty_tree', [i['code'] for i in self.scan()['findings']])
