import importlib.util
from pathlib import Path
import tempfile
import tomllib
import unittest
from unittest.mock import patch
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('tty2_install', ROOT / 'boot/install-tty2.py')
installer = importlib.util.module_from_spec(spec)
spec.loader.exec_module(installer)


class Tty2InstallTest(unittest.TestCase):
    def test_overwatch_replaces_tty2_without_replacing_tty1(self):
        spec = importlib.util.spec_from_file_location('overwatch_plan', ROOT / 'boot/overwatch-tty2.py')
        overwatch = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(overwatch)
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / 'root'
            home = Path(folder) / 'home'
            theme = home / '.config/quickshell/overwatch/boot/greeter.toml'
            theme.parent.mkdir(parents=True)
            theme.write_text('[session]\ndefault = "Hyprland (uwsm-managed)"\n[appearance]\nfont_family = "GorDIN"\n')
            config = target / 'etc/greetd/config.toml'
            config.parent.mkdir(parents=True)
            original = '[terminal]\nvt=1\n[default_session]\ncommand="KDE"\nuser="greeter"\n'
            config.write_text(original)
            transaction = installer.manage.Transaction(True, state=target / 'state')
            transaction.batch(installer.system_plan(target))
            with patch.object(Path, 'home', return_value=home):
                transaction.batch(overwatch.system_plan(target))
            tty2 = tomllib.loads((target / 'etc/greetd/mannco-tty2.toml').read_text())
            self.assertEqual(tty2['default_session']['command'], '/usr/local/libexec/overwatch-tty2-greeter-session')
            self.assertEqual(config.read_text(), original)
            native = tomllib.loads((target / 'var/lib/overwatch-tty2-greeter/greeter.toml').read_text())
            self.assertEqual(native['session']['default'], 'OVERWATCH (tty2)')
            self.assertIn('Exec=/usr/local/libexec/overwatch-tty2-session',
                          (target / 'usr/share/wayland-sessions/overwatch-tty2.desktop').read_text())
            operations = []
            with patch.object(overwatch.pwd, 'getpwnam', return_value=SimpleNamespace(pw_uid=961, pw_gid=961)), \
                 patch.object(overwatch.os, 'fchown', side_effect=lambda *args: operations.append('file')), \
                 patch.object(overwatch.os, 'chown', side_effect=lambda *args, **kwargs: operations.append('directory')):
                overwatch.prepare_ownership(target)
            self.assertEqual(operations, ['file', 'directory'])

    def test_independent_login_and_restoration(self):
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder)
            original = '[terminal]\nvt = 1\n[default_session]\ncommand = "KDE"\nuser = "greeter"\n'
            config = target / 'etc/greetd/config.toml'
            config.parent.mkdir(parents=True)
            config.write_text(original)
            plan = installer.system_plan(target)
            transaction = installer.manage.Transaction(True, state=target / 'state')
            transaction.batch(plan)
            settings = tomllib.loads((target / 'etc/greetd/mannco-tty2.toml').read_text())
            self.assertEqual(settings['terminal'], {'vt': 2, 'switch': False})
            self.assertFalse(settings['general']['source_profile'])
            self.assertEqual(settings['general']['service'], 'mannco-tty2')
            self.assertEqual(settings['default_session']['command'], '/usr/local/libexec/mannco-tty2-greeter-session')
            pam = (target / 'etc/pam.d/mannco-tty2').read_text()
            self.assertIn('auth       include    system-local-login', pam)
            self.assertIn('uid >= 1000', pam)
            self.assertNotIn('pam_securetty.so', pam)
            self.assertEqual(config.read_text(), original)
            wrapper = target / 'usr/local/libexec/mannco-tty2-session'
            self.assertTrue(wrapper.stat().st_mode & 0o111)
            transaction.batch(plan)
            transaction.restore()
            self.assertFalse(wrapper.exists())
            self.assertEqual(config.read_text(), original)

    def test_preserves_existing_owned_files(self):
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder)
            config = target / 'etc/greetd/config.toml'
            config.parent.mkdir(parents=True)
            config.write_text('[default_session]\nuser = "greeter"\n')
            transaction = installer.manage.Transaction(True, state=target / 'state')
            plan = installer.system_plan(target)
            transaction.batch(plan)
            owned = target / 'etc/greetd/mannco-tty2.toml'
            owned.write_text('user edit')
            with self.assertRaises(ValueError):
                transaction.batch(plan)
            self.assertEqual(owned.read_text(), 'user edit')


if __name__ == '__main__':
    unittest.main()
