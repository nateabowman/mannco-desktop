#!/usr/bin/env bash
set -euo pipefail
repo=$(dirname "$(readlink -f "$0")")
case "${1:-}" in
 "")
   python3 "$repo/manage.py" install
   python3 "$repo/manage.py" plan
   printf '%s\n' 'System phase: Mann Co. login screen, Plymouth splash, Limine appearance and initramfs rebuild.' 'Run this script with --apply to install and activate the complete laptop interface.'
   ;;
 --apply)
   if [[ $(id -u) == 0 ]]; then
     printf '%s\n' 'Run as your normal desktop user; the script uses sudo only for the system phase.' >&2
     exit 1
   fi
   python3 "$repo/manage.py" plan
   python3 "$repo/manage.py" install --apply
   sudo python3 "$repo/boot/system-install.py" install --activate --rebuild --apply
   if ! python3 "$repo/manage.py" activate --apply; then
     printf '%s\n' 'Desktop activation failed. Restoring the previous login and boot themes.' >&2
     sudo python3 "$repo/boot/system-install.py" remove --rebuild --apply
     exit 1
   fi
   printf '%s\n' 'TF2 / MANN CO. is active. Login and boot visuals will appear at the next normal login and boot.'
   ;;
 *) printf '%s\n' 'Usage: finalize.sh [--apply]' >&2; exit 2 ;;
esac
