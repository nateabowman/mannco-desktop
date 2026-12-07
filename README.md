# MANN CO. DESKTOP

## Mann Co. on tty2 alongside KDE

To switch tty2 back to the installed **Overwatch** desktop and native themed login, run `./switch-tty2-to-overwatch.sh` as your normal user from KDE. This uses `~/.config/overwatch-tty2`, the installed Overwatch shell and Hyprland modules, and its original login palette and artwork. It replaces the tty2 greeter command, restarts that greeter, and retains KDE on tty1. The existing `mannco-tty2.service` name remains the shared controller for tty2. Log out of any active user desktop on tty2 before switching.

Run `./install-tty2.sh` from a normal host terminal as your desktop user. It installs a private desktop configuration under `~/.config/mannco-tty2`, then uses sudo to enable `mannco-tty2.service`. Press **Ctrl+Alt+F2**, authenticate at the graphical Mann Co. login as your desktop user, and choose RED or BLU; **Ctrl+Alt+F1** returns to KDE. The tty2 login waits until you switch to it, including after reboot. Installation refuses to replace an active user session on tty2, but can restart its greeter to apply repairs.

The dedicated `mannco-tty2` PAM service includes the system's normal local password, account and session checks and accepts ordinary user accounts (UID 1000 or higher). It omits the root console-only `pam_securetty` check, which reported a missing PAM tty on this machine. It does not modify the tty1 PAM service. The greeter uses separate runtime and team-state directories and launches the tty2 session wrapper after authentication.

The greeter uses ordinary xdg-shell windows, which the installed Noctalia greeter compositor supports. Desktop panels use layer-shell, which that minimal compositor does not expose. The offscreen greeter preview retains the production window type. Client errors are recorded in `/tmp/mannco-tty2-greeter-961/state/greeter-client.log` for this machine's greeter UID; reading them requires sudo.

This path uses a private D-Bus session and launches Hyprland directly, since a simultaneous KDE session shares the user systemd manager used by UWSM. Its shortcuts launch applications directly. The existing tty1 login and desktop configuration are retained. System files have hash guards and backups in `/var/lib/mannco-tty2-install`; user files use `~/.local/state/mannco-tty2`. Run `python3 boot/install-tty2.py user` and `python3 boot/install-tty2.py system` for a dry-run. Live installation and physical VT switching still require verification on the host.

To return tty2 to its normal console after logging out of its desktop:

```bash
sudo systemctl disable --now mannco-tty2.service
sudo systemctl start getty@tty2.service
```

Fresh offline VM testing and fixes from this run are recorded in [VM verification](docs/VM-VERIFICATION.md). Those fixes are in this checkout and have not been deployed to the host.

To update the existing Mann Co. installation while retaining KDE Plasma at login, run this as your normal desktop user:

```bash
./deploy-to-desktop.sh
```

This updates the desktop and login files with backups. It keeps the existing Hyprland startup, KDE settings and boot themes, and leaves the current session running. After a restart, the greeter defaults to Mann Co. Desktop and also offers KDE Plasma when installed. KDE authentication launches Plasma directly; Mann Co. authentication retains the RED/BLU choice. The known KDE-only agreety configuration is backed up for restoration. Other edited owned files still block the update.

TF2 / Mann Co. desktop for this CachyOS laptop, Lua Hyprland, and Quickshell 0.3.1. The complete installer replaces the detected WARDOGS or OVERWATCH startup and shortcuts, applies matching GTK, Qt, KDE and Kitty colors, and installs Mann Co. login and boot visuals.

Installed on 2026-10-10; the HUD update is documented in [HUD verification](docs/HUD-VERIFICATION.md). The usability update passed 106 nested desktop workflow checks, 30 Python tests, and 9 live laptop checks. Live audio and brightness changes were restored; window operations were checked on a disposable window. Results are in [desktop workflows](docs/screenshots/workflows.json) and [live checks](docs/live-usability-checks.json). To install on another matching setup, run as your normal desktop user:

```bash
./finalize.sh --apply
```

The complete installer uses sudo for system files and the initramfs rebuild. It activates Mann Co. in the current Hyprland session and at future logins. The login screen defaults to Mann Co. and offers KDE Plasma when installed. Previous configuration is backed up for recovery; a failed desktop start restores it. Login and boot visuals appear after a restart. No automatic reboot or logout is performed. Run `./finalize.sh` without arguments to review the plan.

The desktop includes per-monitor bars and task strips, application search, window overview with previews and workspace moves, system telemetry, device settings, notifications, MPRIS media, a calendar, employee clock-in, a greetd greeter, PAM session-lock surfaces, and Plymouth/Limine assets. Charcoal HUD surfaces, cream text, thin outlines, loadout cards, TF2 typography and artwork, and visible keyboard focus form the visual system. Original SVG artwork and bundled licensed fonts work when game assets are missing. RED or BLU is selected after authentication on the first login of each boot. The choice stays fixed across locks, shell restarts, and further logins until reboot. The active team is read-only in Settings; old palette preferences remain stored for compatibility. Work mode simplifies labels and backgrounds. Audio defaults to silent; reduced and disabled motion are available.

The latest isolated VM run passed real PAM authentication, greetd/UWSM session handoff, suspend/resume, reboot and shutdown. Physical devices and firmware boot remain unverified in that run. See the coverage and limits in [VM verification](docs/VM-VERIFICATION.md); older results remain in [verification history](docs/VERIFICATION.md).

## Inspect and verify

```bash
cd /path/to/mannco-desktop
python3 manage.py diagnostics
./install.sh                         # dry-run; no writes
python3 tests/validate.py            # private XDG, offscreen, fake greetd
python3 tests/preview.py             # isolated nested compositor + screenshots
python3 tests/preview-offscreen.py   # render login, launcher and settings without the host compositor
```

The preview temporarily opens a nested compositor window. Its shell uses private D-Bus, private XDG directories, blocked hardware/power commands, and a fake MPRIS player. It sends real Qt mouse events through launcher, settings, taskbar, overview, and power-confirmation controls, then checks the resulting state and window geometry. It also runs notification, launch, workspace, hotplug, and lock-surface workflows. It never replaces the host shell. Test-only mouse/IPC helpers and lock release exist only in a temporary copy, not production. Screenshot results are in [docs/screenshots](docs/screenshots).

## User installation and explicit activation

```bash
./install.sh --apply                 # install shell files, retain current desktop
python3 manage.py activate           # preview detected wiring changes
python3 manage.py activate --apply   # explicitly switch desktops
```

Installation copies the shell to `$XDG_CONFIG_HOME/quickshell/mannco`, Lua integration and a source-checkout pointer to `$XDG_CONFIG_HOME/mannco`. Defaults are `~/.config`. Activation adapts the detected WARDOGS, OVERWATCH or existing Mann Co. autostart and shortcuts. It removes the previous theme, force-floating and titlebar includes so Hyprland resumes tiling, removes unsupported old commands, and applies application colors. Unrelated application settings remain intact. Unknown wiring or other active bars/notification daemons prevents activation. Previous Quickshell instances are stopped during activation; a failed start restores the owned configuration and restarts the detected previous desktop.

Timestamped backups and hashes live in `$XDG_STATE_HOME/mannco/ownership.json` and `backups/`. The installer refuses to overwrite later edits to files it owns. Keep this checkout for updates and recovery. Installation is not an automatic login switch.

## Control interface

```bash
~/.config/quickshell/mannco/scripts/mannctl status
~/.config/quickshell/mannco/scripts/mannctl launcher
~/.config/quickshell/mannco/scripts/mannctl overview
~/.config/quickshell/mannco/scripts/mannctl engineer
~/.config/quickshell/mannco/scripts/mannctl settings
~/.config/quickshell/mannco/scripts/mannctl notifications
~/.config/quickshell/mannco/scripts/mannctl session
~/.config/quickshell/mannco/scripts/mannctl close
~/.config/quickshell/mannco/scripts/mannctl work on
~/.config/quickshell/mannco/scripts/mannctl palette RED
```

`mannctl` also supports start, stop, lock, media, volume/microphone controls, brightness, diagnostics, activation and rollback. The IPC target is `mannco`, surfaces start with `mannco-`, and state/config/data use `mannco` directories. Start refuses to compete with WARDOGS or OVERWATCH. The top bar includes battery status, a system tray, active-window controls, and separate Session and clock buttons. Clipboard capture runs with the shell, and the emoji picker contains 394 bundled entries. A manual lock should first be tested in an isolated session with a known working PAM configuration.

Catalog navigation: type to search; Up/Down select; Enter launches; Escape closes; Tab reaches controls; Ctrl+F favorites the selected app; Menu or Shift+F10 opens its context controls. Normal app names remain visible. Categories, favorites, and recents influence the catalog. A short passive ISSUED card acknowledges a launch request; confirmed window creation is separate feedback. Singleton applications and unusual desktop IDs may not emit a matching window event.

Settings have fixed section shortcuts and a visible scrollbar. They include audio devices and volume, microphone mute, brightness devices, Wi-Fi scanning/connection, Bluetooth discovery/connection/pairing, power profiles, display scale, theme, text scale, motion, idle presets, DND and critical bypass. Selected buttons and slider values are visible. Saved Wi-Fi credentials are reused; disconnection is an explicit separate button. Bluetooth pairing uses the shell's PIN/confirmation agent; its protocol was tested against a private BlueZ fixture, while physical device pairing remains unverified. Enterprise Wi-Fi needs an external NetworkManager editor. Display scale applies until the next login and preserves monitor position. Command failures appear as visible feedback instead of disappearing. Media controls existing MPRIS players; no soundtrack is bundled.

## Preferences, removal, recovery

Preferences are versioned, validated JSON at `$XDG_CONFIG_HOME/mannco/preferences.json`, atomically saved with a last-good copy. The preferences board provides reset, import, export, save status and retry. No credentials are saved there. Idle timeouts are ordered dim → lock → screen off → suspend on battery. Suspend waits for a secure Wayland lock and cancels if confirmation does not arrive. Logout, reboot and shutdown require an explicit confirmation button.

```bash
python3 manage.py rollback           # preview restoration
python3 manage.py rollback --apply   # restore original desktop wiring and application colors
./uninstall.sh                      # preview removal
./uninstall.sh --apply               # restore owned files; keep preferences/data
./uninstall.sh --apply --purge       # explicitly remove preferences/local assets
```

Rollback/removal retain later user edits and report those paths. Restoration stops before killing the shell if later edits prevent complete recovery of activation files. Inspect `ownership.json` and timestamped backups before manually reconciling those files. Backups are retained even with purge. From a TTY, restore the detected previous desktop with:

```bash
cd /path/to/mannco-desktop
python3 manage.py rollback --apply
sudo python3 boot/system-install.py remove --rebuild --apply  # also restore login and boot themes
```

Do not kill a production lock process to unlock: a conformant compositor stays locked if the locker crashes. Use successful PAM authentication or session recovery from a separate TTY.

## System themes and optional local assets

System installation is separate and defaults to dry-run:

```bash
python3 boot/system-install.py install
python3 boot/system-install.py install --root /path/to/mounted-test-vm --activate --apply
python3 boot/system-install.py remove --root /path/to/mounted-test-vm --apply
```

System files have their own manifest under `/var/lib/mannco-install`. The system installer prepares the greeter client/session wrapper, Plymouth theme, and Limine background. `--activate` updates greetd's default-session command, Plymouth selection, and Limine visual options, preserving boot entries and kernel command lines. The laptop's installed DRM greeter compositor runs the Mann Co. UI and exits when its client exits. The greeter supports username entry, the single UWSM-managed desktop, echoed or hidden authentication prompts, errors and cancellation. `--rebuild` uses the installed `limine-mkinitcpio` helper on CachyOS; plain `mkinitcpio -P` is used only when real presets exist. Explicit kernel build errors trigger rollback even if the Limine helper returns zero. Missing dependencies or Limine configuration are detected before any system writes. The installer never restarts greetd. The configured greetd command was observed on this laptop. The latest VM run verified real PAM and UWSM login handoff; firmware boot visuals remain unverified.

```bash
python3 shell/scripts/extract-tf2.py                # discover Steam libraries
python3 shell/scripts/extract-tf2.py --tf '/path/Team Fortress 2/tf'
# For conversion, use a virtual environment with shell/scripts/import-requirements.txt installed.
/path/to/import-venv/bin/python shell/scripts/extract-tf2.py --tf '/path/Team Fortress 2/tf' --apply
```

The curated importer reads fonts, HUD/loadout materials, team logos and character artwork, three map backgrounds, and three button sounds. It verifies VPK CRCs, converts VTF through pinned srctools 2.7.0 and Pillow 12.0.0, records provenance and transformations, and atomically swaps `$XDG_DATA_HOME/mannco/tf2-local/current`. A failed import retains the previous pack. Runtime SHA-256 validation excludes corrupt roles and uses original fallbacks. Use the local import virtual environment for `--apply`. Extracted content stays on your machine. Enabling shell audio can use the extracted click; an original synthesized click is the fallback. Work mode stays silent. No Valve assets are committed or distributed. This is an unofficial fan project.

See [dependencies and attribution](docs/DEPENDENCIES.md), [adaptation audit](docs/AUDIT.md), and [verification](docs/VERIFICATION.md).

## Authentic HUD update

The wallpaper sequence starts at 2Fort, then Upward, Gravel Pit, and team artwork at 30-minute boundaries. A boot-scoped epoch synchronizes outputs and survives shell restarts; minute clock events correct the phase after suspend. Work mode uses a quiet charcoal background. Legacy wallpaper settings migrate once to rotation; other preferences remain intact. Existing wallpaper/palette IPC names stay available and report the fixed boot behavior instead of changing it.

Only cosmetic UID, boot ID, team and rotation epoch are stored in `/run/mannco-teams`. A tmpfiles rule creates the directory owned by the configured greeter. Login preserves the existing greetd authentication protocol, then offers keyboard-accessible choices. Same-boot cached choices launch directly. State writes precede launch and failures offer retry; `Greetd.launch` passes `MANNCO_TEAM` in its supported environment list. The desktop reads boot state as authoritative.

The current machine’s prepared root update is `sudo boot/apply-hud-system.sh`. It backs up existing system files, installs root-readable local assets and neutral pre-rendered boot visuals, seeds RED, and rebuilds initramfs without restarting greetd. The HUD desktop is now installed and running in RED. Root login and boot assets are installed and both kernel images rebuilt successfully. Only Mann Co was restarted; application windows remained open. Real login and physical boot acceptance require the next normal login/reboot. See `docs/HUD-VERIFICATION.md` for installed screenshots and results.
