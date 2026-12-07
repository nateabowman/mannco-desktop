"""Overwatch plans for the existing, backed-up tty2 installer."""
from pathlib import Path
import os
import pwd
import re
import shutil
import subprocess
import tempfile
import tomllib

ROOT = Path(__file__).resolve().parents[1]


def prepare_ownership(target):
    """Set file ownership before tmpfiles traverses its greeter-owned parent."""
    user = tomllib.loads((target / 'etc/greetd/config.toml').read_text())['default_session']['user']
    owner = pwd.getpwnam(user)
    directory = target / 'var/lib/overwatch-tty2-greeter'
    if directory.is_symlink():
        raise ValueError('Refusing symlink: ' + str(directory))
    fd = os.open(directory / 'greeter.toml', os.O_RDONLY | os.O_NOFOLLOW)
    try:
        os.fchown(fd, owner.pw_uid, owner.pw_gid)
    finally:
        os.close(fd)
    os.chown(directory, owner.pw_uid, owner.pw_gid, follow_symlinks=False)


def user_plan():
    base = Path.home() / '.config'
    dest = base / 'overwatch-tty2'
    shell = base / 'quickshell/overwatch'
    if not (shell / 'shell.qml').is_file():
        raise ValueError('The installed Overwatch shell was not found')
    with tempfile.TemporaryDirectory(prefix='overwatch-tty2-') as folder:
        stage = Path(folder)
        shutil.copytree(base / 'hypr', stage / 'hypr')
        shutil.copytree(shell, stage / 'shell', ignore=shutil.ignore_patterns('__pycache__'))
        main = stage / 'hypr/hyprland.lua'
        text = main.read_text()
        text = re.sub(r'(?m)^-- MANN CO\. owned activation\n?', '', text)
        text = re.sub(r'(?m)^dofile\(.*?/mannco/hypr\.lua.*\)\s*$', '', text)
        if not re.search(r'require\(["\']overwatch["\']\)', text):
            text = text.rstrip() + '\n\nrequire("overwatch")\n'
        main.write_text(text)
        (stage / 'hypr/config/autostart.lua').write_text('-- Overwatch starts through overwatch.autostart.\n')
        for lua in (stage / 'hypr').rglob('*.lua'):
            text = lua.read_text()
            if lua == stage / 'hypr/config/binds.lua':
                # Restore the original Overwatch panel bindings through its module.
                text = '\n'.join(line for line in text.splitlines() if 'shellCall' not in line) + '\n'
            text = text.replace('~/.config/quickshell/mannco/scripts/mannctl', '~/.config/overwatch-tty2/quickshell/overwatch/scripts/owctl')
            text = text.replace('~/.config/quickshell/overwatch', '~/.config/overwatch-tty2/quickshell/overwatch')
            text = text.replace('/.config/quickshell/overwatch', '/.config/overwatch-tty2/quickshell/overwatch')
            text = text.replace('local launchPrefix = "uwsm app -- "', 'local launchPrefix = ""')
            lua.write_text(text)
            subprocess.run(['luac', '-p', str(lua)], check=True)
        ctl = stage / 'shell/scripts/owctl'
        text = ctl.read_text()
        # The installed controller routes to WARDOGS when its marker exists.
        text = text.replace('if [ -f "${XDG_STATE_HOME:-$HOME/.local/state}/wardogs/live-routing" ]; then',
                            'if [ "${OVERWATCH_TTY2:-0}" != 1 ] && [ -f "${XDG_STATE_HOME:-$HOME/.local/state}/wardogs/live-routing" ]; then')
        text = text.replace('mode=$(cat "$state" 2>/dev/null || echo overwatch)',
                            'mode=$(cat "$state" 2>/dev/null || echo overwatch)\n[ "${OVERWATCH_TTY2:-0}" != 1 ] || mode=overwatch')
        text = '\n'.join(line for line in text.splitlines() if 'systemctl --user' not in line) + '\n'
        ctl.write_text(text)
        subprocess.run(['bash', '-n', str(ctl)], check=True)
        yield [
            {'path': dest / 'hypr', 'source': stage / 'hypr'},
            {'path': dest / 'quickshell/overwatch', 'source': stage / 'shell'},
        ]


def system_plan(target):
    user = tomllib.loads((target / 'etc/greetd/config.toml').read_text())['default_session']['user']
    if not re.fullmatch(r'[a-z_][a-z0-9_-]*', user):
        raise ValueError('Unsupported greeter username')
    theme = Path.home() / '.config/quickshell/overwatch/boot/greeter.toml'
    # sudo's HOME is root; resolve the known installed user's source explicitly.
    if not theme.is_file():
        import os, pwd
        normal = os.environ.get('SUDO_USER')
        if not normal:
            raise ValueError('Run the system phase using sudo from your desktop account')
        theme = Path(pwd.getpwnam(normal).pw_dir) / '.config/quickshell/overwatch/boot/greeter.toml'
    text = theme.read_text().replace('default = "Hyprland (uwsm-managed)"', 'default = "OVERWATCH (tty2)"')
    tomllib.loads(text)
    config = f'''[terminal]
vt = 2
switch = false
[general]
source_profile = false
runfile = "/run/mannco-tty2-greetd.run"
service = "mannco-tty2"
[default_session]
command = "/usr/local/libexec/overwatch-tty2-greeter-session"
user = "{user}"
service = "mannco-tty2-greeter"
'''
    # Keep the working tty2 authentication stack and the same owned service.
    import importlib.util
    spec = importlib.util.spec_from_file_location('tty2_base', ROOT / 'boot/install-tty2.py')
    base = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(base)
    pam = [p for p in base.system_plan(target) if '/etc/pam.d/' in str(p['path'])]
    unit = (ROOT / 'boot/mannco-tty2.service').read_text().replace('Mann Co. Desktop login', 'OVERWATCH Desktop login')
    return pam + [
        {'path': target / 'usr/local/libexec/overwatch-tty2-session', 'source': ROOT / 'boot/overwatch-tty2-session'},
        {'path': target / 'usr/local/libexec/overwatch-tty2-greeter-session', 'source': ROOT / 'boot/overwatch-tty2-greeter-session'},
        {'path': target / 'usr/share/wayland-sessions/overwatch-tty2.desktop', 'text': '''[Desktop Entry]
Name=OVERWATCH (tty2)
Comment=Half-Life 2 Combine desktop on tty2
Exec=/usr/local/libexec/overwatch-tty2-session
TryExec=/usr/local/libexec/overwatch-tty2-session
DesktopNames=Hyprland
Type=Application
'''},
        {'path': target / 'var/lib/overwatch-tty2-greeter/greeter.toml', 'text': text},
        {'path': target / 'etc/tmpfiles.d/overwatch-tty2.conf', 'text': f'd /var/lib/overwatch-tty2-greeter 0755 {user} {user} -\nz /var/lib/overwatch-tty2-greeter/greeter.toml 0644 {user} {user} -\n'},
        {'path': target / 'etc/greetd/mannco-tty2.toml', 'text': config},
        {'path': target / 'etc/systemd/system/mannco-tty2.service', 'text': unit},
    ]
