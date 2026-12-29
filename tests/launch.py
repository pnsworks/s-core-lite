"""Check CLI launches with temporary workspaces and no browser."""
import json
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import time
import unittest

ENTRY = Path(__file__).resolve().parents[1] / 'app' / 'lite_entry.py'


class LaunchTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.cmd = [sys.executable, '-B', str(ENTRY), '--no-browser',
                    '--data-dir', str(self.root / 'data')]

    def start(self, *args):
        proc = subprocess.Popen(self.cmd + list(args), stdout=subprocess.DEVNULL,
                                stderr=subprocess.DEVNULL)
        self.addCleanup(proc.wait, timeout=5)
        self.addCleanup(proc.terminate)
        runtime = self.root / 'data' / 'runtime.json'
        for _ in range(200):
            if proc.poll() is not None:
                return None
            if runtime.exists() and runtime.stat().st_size:
                return json.loads(runtime.read_bytes())['port']
            time.sleep(.05)
        self.fail('Launch timed out')

    def test_duplicate_prints_existing_address(self):
        port = self.start('--port', '0')
        self.assertTrue(port)
        output = subprocess.check_output(self.cmd + ['--port', '0'], text=True, timeout=10)
        self.assertIn(f'http://127.0.0.1:{port}', output)

    def test_explicit_busy_port_never_silently_changes(self):
        with socket.socket() as busy:
            busy.bind(('127.0.0.1', 0))
            busy.listen()
            self.assertIsNone(self.start(f'--port={busy.getsockname()[1]}'))


if __name__ == '__main__':
    unittest.main()
