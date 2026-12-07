#!/usr/bin/env bash
set -euo pipefail
repo=$(dirname "$(readlink -f "$0")")
if [[ $(id -u) == 0 ]]; then
    printf 'Run this as your normal desktop user; sudo is used for login files only.\n' >&2
    exit 1
fi
# This update uses the existing Mann Co. Hyprland wiring and leaves KDE settings
# and the current login/session running. Refuse unknown wiring before any write.
python3 - "$repo" <<'PY'
import sys
from pathlib import Path
sys.path.insert(0,sys.argv[1])
import manage
auto=manage.CONFIG/'hypr/config/autostart.lua'
main=manage.CONFIG/'hypr/hyprland.lua'
if manage.detected_shell(auto.read_text())!='mannco' or '/mannco/hypr.lua' not in main.read_text():
    raise SystemExit('Existing Mann Co. Hyprland wiring required; no files changed.')
PY
python3 "$repo/manage.py" install
# System preflight precedes user updates. Both installers back up owned files
# and refuse unrelated edits; only the known KDE-only login may be adopted.
sudo python3 "$repo/boot/system-install.py" install --desktop-only --activate --adopt-kde-login
python3 "$repo/manage.py" install --apply
sudo python3 "$repo/boot/system-install.py" install --desktop-only --activate --adopt-kde-login --apply
printf 'Desktop files deployed. After your next restart, choose Mann Co. Desktop or KDE Plasma at login. Your current session was left running.\n'
