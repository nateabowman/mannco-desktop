#!/usr/bin/env bash
set -euo pipefail
repo=$(dirname "$(readlink -f "$0")")
if [[ $(id -u) == 0 ]]; then
    echo 'Run as your normal desktop user; sudo is used for system files.' >&2
    exit 1
fi
python3 "$repo/boot/install-tty2.py" user
python3 "$repo/boot/install-tty2.py" system
python3 "$repo/boot/install-tty2.py" user --apply
sudo python3 "$repo/boot/install-tty2.py" system --apply
printf 'Mann Co. login is enabled on tty2. Press Ctrl+Alt+F2 and log in.\n'
