#!/usr/bin/env bash
set -euo pipefail
repo=$(dirname "$(readlink -f "$0")")
[[ $(id -u) != 0 ]] || { echo 'Run as your desktop user.' >&2; exit 1; }
python3 "$repo/boot/install-tty2.py" user --theme overwatch
python3 "$repo/boot/install-tty2.py" system --theme overwatch
python3 "$repo/boot/install-tty2.py" user --theme overwatch --apply
sudo python3 "$repo/boot/install-tty2.py" system --theme overwatch --apply
printf 'Overwatch login and desktop are configured for tty2. Press Ctrl+Alt+F2.\n'
