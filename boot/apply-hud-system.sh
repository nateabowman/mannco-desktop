#!/usr/bin/env bash
set -euo pipefail
export PYTHONDONTWRITEBYTECODE=1
if [[ $(id -u) != 0 ]]; then echo 'Run this script through sudo.' >&2; exit 1; fi
repo=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
user=${SUDO_USER:?Run this script with sudo from your desktop account}
user_home=$(getent passwd "$user" | cut -d: -f6)
backup=$(cat "$repo/docs/hud-backup.txt")
mkdir -p "$backup/system-before"
exec > >(tee -a "$backup/system-install.log") 2>&1
trap 'task_exit_status=$?; printf "exit_status=%s\n" "$task_exit_status" > "$backup/system-exit-status"' EXIT
printf 'Starting HUD system installation: %s\n' "$(date --iso-8601=seconds)"
# The supported Limine updater regenerates kernel images and their checksums.
# Retain a complete boot partition snapshot before its first invocation.
if [[ ! -e $backup/boot-snapshot-complete ]]; then
    cp -a --parents /boot "$backup/system-before/"
    printf 'Boot partition snapshot complete.\n' > "$backup/boot-snapshot-complete"
fi
for path in /var/lib/mannco-install /usr/share/mannco /usr/share/plymouth/themes/mannco /boot/mannco /etc/greetd/config.toml /etc/plymouth/plymouthd.conf /boot/limine.conf /boot/limine/limine.conf /boot/limine/limine.cfg /etc/tmpfiles.d/mannco-teams.conf; do
    if [[ -e $path ]]; then cp -a --parents "$path" "$backup/system-before/"; fi
done
python3 "$repo/boot/system-install.py" install --activate --apply --rebuild \
    --assets "$user_home/.local/share/mannco/tf2-local/current" \
    --visuals "$user_home/.local/share/mannco/hud-boot" --seed-user "$user"
printf 'System update installed; greeter remains running.\n' | tee "$backup/system-applied.txt"
