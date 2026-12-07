import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / 'shell/scripts/screenshot.py'


class ScreenshotTests(unittest.TestCase):
    def fixture(self, folder, name, code):
        file = folder / name
        file.write_text('#!' + sys.executable + '\n' + code)
        file.chmod(0o700)

    def test_editor_outlives_capture_and_receives_the_image(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            self.fixture(folder, 'grim', 'import sys;sys.stdout.buffer.write(b"\\x89PNG\\r\\n\\x1a\\nfixture")\n')
            self.fixture(folder, 'swash', 'import os,pathlib,sys,time;root=pathlib.Path("'+tmp+'");(root/"pid").write_text(str(os.getpid()));(root/"received").write_bytes(sys.stdin.buffer.read())\nwhile not (root/"release").exists():time.sleep(.05)\n')
            try:
                p = subprocess.run([sys.executable, str(SCRIPT)], env={**os.environ, 'PATH':tmp}, capture_output=True, timeout=15)
                self.assertEqual(p.returncode, 0, p.stderr)
                end=time.monotonic()+10
                while not (folder/'received').exists() and time.monotonic()<end:time.sleep(.05)
                self.assertEqual((folder/'received').read_bytes(), b'\x89PNG\r\n\x1a\nfixture')
                os.kill(int((folder/'pid').read_text()), 0)
            finally:
                (folder/'release').touch()
                if (folder/'pid').exists():
                    try: os.kill(int((folder/'pid').read_text()), 15)
                    except ProcessLookupError: pass

    def test_region_cancellation_does_not_launch_an_editor(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            self.fixture(folder, 'grim', 'raise SystemExit(99)\n')
            self.fixture(folder, 'swash', 'raise SystemExit(99)\n')
            self.fixture(folder, 'slurp', 'raise SystemExit(1)\n')
            p = subprocess.run([sys.executable, str(SCRIPT), '--region'], env={**os.environ, 'PATH':tmp}, capture_output=True, timeout=3)
            self.assertEqual(p.returncode, 3, p.stderr)
            self.assertEqual(p.stderr, b'')

    def test_region_selector_does_not_wait_for_worker_input(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            self.fixture(folder, 'slurp', 'import sys;assert sys.stdin.read()=="";print("10,20 30x40")\n')
            self.fixture(folder, 'grim', 'import sys;sys.stdout.buffer.write(b"image")\n')
            self.fixture(folder, 'swash', 'import sys;assert sys.stdin.buffer.read()==b"image"\n')
            p = subprocess.Popen([sys.executable, str(SCRIPT), '--region'],
                env={**os.environ, 'PATH':tmp}, stdin=subprocess.PIPE,
                stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            try:
                p.wait(timeout=15)  # Keep the worker's input pipe open.
                _, error = p.communicate()
                self.assertEqual(p.returncode, 0, error)
            finally:
                if p.poll() is None:p.kill()
                p.communicate()

    def test_capture_failure_is_reported_without_launching_an_editor(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            self.fixture(folder, 'grim', 'import sys;print("Capture protocol unavailable",file=sys.stderr);raise SystemExit(1)\n')
            self.fixture(folder, 'swash', 'raise SystemExit(99)\n')
            p = subprocess.run([sys.executable, str(SCRIPT)], env={**os.environ, 'PATH':tmp}, capture_output=True, timeout=3)
            self.assertEqual(p.returncode, 2)
            self.assertIn(b'Capture protocol unavailable', p.stderr)
