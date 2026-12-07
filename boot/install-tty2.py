#!/usr/bin/env python3
"""Prepare a separate user desktop or a backed-up tty2 login service."""
import argparse
import os
import pwd
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import manage


def user_plan():
    base = Path.home() / '.config'
    dest = base / 'mannco-tty2'
    main = (base / 'hypr/hyprland.lua').read_text()
    auto = (base / 'hypr/config/autostart.lua').read_text()
    if manage.detected_shell(auto) != 'mannco' or '/mannco/hypr.lua' not in main:
        raise ValueError('Expected the existing Mann Co. Hyprland wiring')
    with tempfile.TemporaryDirectory(prefix='mannco-tty2-') as folder:
        stage = Path(folder)
        shutil.copytree(base / 'hypr', stage / 'hypr')
        autopath = stage / 'hypr/config/autostart.lua'
        auto = '\n'.join(line for line in auto.splitlines()
                         if 'dbus-update-activation-environment' not in line and 'xhost ' not in line)
        auto = auto.replace('~/.config/quickshell/mannco', '~/.config/mannco-tty2/quickshell/mannco')
        autopath.write_text(auto + '\n')
        binds = stage / 'hypr/config/binds.lua'
        text = binds.read_text().replace('~/.config/quickshell/mannco', '~/.config/mannco-tty2/quickshell/mannco')
        text = re.sub(r'local launchPrefix = "uwsm app -- "', 'local launchPrefix = ""', text)
        binds.write_text(text)
        for lua in (stage / 'hypr').rglob('*.lua'):
            subprocess.run(['luac', '-p', str(lua)], check=True)
        yield [
            {'path': dest / 'hypr', 'source': stage / 'hypr'},
            {'path': dest / 'quickshell/mannco', 'source': ROOT / 'shell'},
            {'path': dest / 'mannco/hypr.lua', 'source': ROOT / 'hypr/mannco.lua'},
            {'path': dest / 'mannco/source-checkout', 'text': str(ROOT) + '\n'},
        ]


def system_plan(target):
    config = target / 'etc/greetd/config.toml'
    user = tomllib.loads(config.read_text())['default_session']['user']
    if not re.fullmatch(r'[a-z_][a-z0-9_-]*', user):
        raise ValueError('Unsupported greeter username')
    text = f'''[terminal]
vt = 2
switch = false

[general]
source_profile = false
runfile = "/run/mannco-tty2-greetd.run"
service = "mannco-tty2"

[default_session]
command = "/usr/local/libexec/mannco-tty2-greeter-session"
user = "{user}"
service = "mannco-tty2-greeter"
'''
    tomllib.loads(text)
    return [
        {'path': target / 'usr/local/libexec/mannco-tty2-session', 'source': ROOT / 'boot/tty2-session'},
        {'path': target / 'usr/local/libexec/mannco-tty2-greeter-session', 'source': ROOT / 'boot/tty2-greeter-session'},
        {'path': target / 'usr/local/libexec/mannco-tty2-greeter-client', 'source': ROOT / 'boot/tty2-greeter-client'},
        {'path': target / 'usr/local/share/mannco-tty2/shell', 'source': ROOT / 'shell'},
        {'path': target / 'etc/pam.d/mannco-tty2', 'text': '''#%PAM-1.0
# Graphical greetd workers may have no PAM_TTY. Allow ordinary user accounts.
auth       requisite  pam_succeed_if.so uid >= 1000 quiet
auth       include    system-local-login
account    include    system-local-login
password   include    system-local-login
session    include    system-local-login
'''},
        {'path': target / 'etc/pam.d/mannco-tty2-greeter', 'text': f'''#%PAM-1.0
auth       requisite  pam_succeed_if.so user = {user} quiet
auth       include    system-local-login
account    include    system-local-login
session    include    system-local-login
'''},
        {'path': target / 'etc/tmpfiles.d/mannco-tty2.conf', 'text': f'd /run/mannco-tty2-teams 0755 {user} {user} -\n'},
        {'path': target / 'etc/greetd/mannco-tty2.toml', 'text': text},
        {'path': target / 'etc/systemd/system/mannco-tty2.service', 'source': ROOT / 'boot/mannco-tty2.service'},
    ]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('phase', choices=['user', 'system'])
    parser.add_argument('--apply', action='store_true')
    parser.add_argument('--root', type=Path, default=Path('/'))
    parser.add_argument('--theme', choices=['mannco', 'overwatch'], default='mannco')
    args = parser.parse_args()
    chosen_user_plan = user_plan
    chosen_system_plan = system_plan
    if args.theme == 'overwatch':
        import importlib.util
        spec = importlib.util.spec_from_file_location('overwatch_tty2', ROOT / 'boot/overwatch-tty2.py')
        theme = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(theme)
        chosen_user_plan, chosen_system_plan = theme.user_plan, theme.system_plan
    if args.phase == 'user':
        if os.geteuid() == 0:
            raise ValueError('Run the user phase as your normal desktop user')
        for plan in chosen_user_plan():
            manage.Transaction(args.apply, state=Path.home() / ('.local/state/' + args.theme + '-tty2')).batch(plan)
    else:
        target = args.root.resolve()
        if target == Path('/'):
            for tool in ['greetd', 'noctalia-greeter-compositor', 'dbus-run-session', 'start-hyprland', 'qs', 'luac']:
                if not shutil.which(tool):
                    raise ValueError('Missing dependency: ' + tool)
            if args.theme == 'overwatch' and not shutil.which('noctalia-greeter'):
                raise ValueError('Missing dependency: noctalia-greeter')
            if args.apply and os.geteuid() != 0:
                raise ValueError('System phase requires sudo')
            if args.apply:
                sessions = subprocess.check_output(['loginctl', 'list-sessions', '--no-legend'], text=True)
                for line in sessions.splitlines():
                    session_id = line.split()[0]
                    tty = subprocess.check_output(['loginctl', 'show-session', session_id,
                                                   '-p', 'TTY', '--value'], text=True).strip()
                    if tty == 'tty2':
                        uid = subprocess.check_output(['loginctl', 'show-session', session_id,
                                                       '-p', 'User', '--value'], text=True).strip()
                        greeter = tomllib.loads((target / 'etc/greetd/config.toml').read_text())['default_session']['user']
                        if uid != str(pwd.getpwnam(greeter).pw_uid):
                            raise ValueError('tty2 has an active user login; log out of tty2 before installing')
        manage.Transaction(args.apply, state=target / 'var/lib/mannco-tty2-install').batch(chosen_system_plan(target))
        if args.apply and target == Path('/'):
            if args.theme == 'overwatch':
                theme.prepare_ownership(target)
            subprocess.run(['systemd-tmpfiles', '--create', '/etc/tmpfiles.d/' + args.theme + '-tty2.conf'], check=True)
            subprocess.run(['systemctl', 'daemon-reload'], check=True)
            subprocess.run(['systemctl', 'enable', 'mannco-tty2.service'], check=True)
            subprocess.run(['systemctl', 'restart', 'mannco-tty2.service'], check=True)
            subprocess.run(['systemctl', 'is-active', 'mannco-tty2.service'], check=True)


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        sys.exit(str(error))
