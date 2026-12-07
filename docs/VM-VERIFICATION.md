# Disposable VM verification — 2026-10-10

This run tested the desktop in offline QEMU guests and fixed defects in this checkout. The host desktop was not replaced, locked, suspended, rebooted or shut down. The changes from this run have not been deployed to the host.

All final checks listed below passed. The visual review covered 62 screenshots; three clipboard panels were recaptured after the final duplicate-feedback fix. This is broad desktop acceptance, with the hardware and firmware limits listed below.

## Fixes

- Added clipboard, emoji, screenshot, brightness and media key bindings.
- Fixed clipboard copies hanging when the clipboard daemon retained its error pipe, and recovery after malformed requests.
- Fixed snap actions being rejected and passing their layout/address arguments in the wrong order.
- Made global media controls use the selected player and report unavailable controls. Selection now distinguishes players with identical display names by their D-Bus service; long duplicate labels fit the media card.
- Made favorite/unfavorite labels follow saved state immediately.
- Removed duplicate failure text from empty clipboard panels.
- Made keyboard focus reveal buttons, sliders and fields inside scrolling panels.
- Corrected idle-duration labels to show exact seconds and singular/plural minutes.
- Kept hover cards on their originating monitor, placed taskbar cards above the bottom strip, respected text scaling, and removed a tooltip binding loop.
- Fixed the greeter's fallback emblem path.
- Made failed application launches clear their pending state and made unsupported volume, microphone and brightness actions show failure feedback.
- Preserved network cancellation feedback and prevented callbacks from a cancelled worker from overwriting a retry.
- Separated screenshot capture from the editor's lifetime, handled capture failures and cancellation, and prevented Slurp from waiting on the shell worker's open input pipe.

## Coverage and evidence

Counts are assertions within each suite, not counts of unique functions. Overlapping suites are not added into a headline total. Preview phases retain earlier passing assertions; that file represents combined coverage, not a single uninterrupted run.

| Area | Observed acceptance | Evidence |
| --- | --- | --- |
| Validation | 53 Python tests: 50 passed in the guest; three asset conversion/import tests skipped there and passed locally. QML runtime, shell/Lua syntax and ten real Quickshell login-client cases against a protocol fixture passed. | [Guest validation](vm/validation.log), [local asset tests](vm/local-asset-validation.log) |
| Navigation and settings | 63 assertions: real global shortcuts, panel open/Escape, keyboard focus scrolling, idle/DND/audio/motion controls, unavailable-device feedback, calculator and actual emoji clipboard copies. | [Control checks](vm/native-controls-checks.json) |
| Applications | Search, keyboard context menu, favorite/unfavorite, desktop action and an actual Kitty window passed. Window acceptance was then repeated separately after a TCG IPC timeout. | [Application checks](vm/application-checks.json), [diagnostic context](vm/diagnostics/native-diagnostic.log) |
| Clipboard, preferences and commands | 38 assertions: real clipboard capture/preview/pin/delete/clear, command review and execution, preference import/export/reset/retry, PAM and actual confirmed logout. | [Workflow checks](vm/native-clipboard-checks.json) |
| Authentication | Seven additional checks used real `pam_unix`: secure lock, cancellation, wrong password, retry and correct-password unlock. No authentication bypass. Multiple-prompt behavior was checked with the login protocol fixture. | [PAM checks](vm/security-checks.json) |
| Login and session handoff | 15 assertions: guest system installation, UID 971 greeter, real greetd/PAM, team-choice flow, production UWSM session command, UID 1000 desktop, greeter exit, logout/relogin and same-boot team retention. This guest chose BLU. | [Login checks](vm/greeter-checks.json), [login log](vm/greeter.log) |
| Window operations | 39 assertions on a real non-root application: maximize/restore, minimize/restore, workspaces, all seven snap layouts, focus and close. Taskbar click/menu actions were also tested in the preview. | [Window checks](vm/window-checks.json) |
| Audio | 13 assertions on real PipeWire/WirePlumber with two virtual outputs and a virtual microphone: volume, clamping, mute, device selection and global controls. | [Audio checks](vm/audio-checks.json) |
| Remaining controls | 37 distinct assertions: kernel volume/microphone/brightness/media keys, work-mode and caffeine shortcuts, taskbar placement/visibility policies, opt-in file search, sound suppression/dispatch, unavailable networking, cancellation and immediate retry. Earlier passes are retained across the focused network reruns. | [Additional checks](vm/extras-checks.json), [final network run](vm/network-retry.log), [earlier diagnostic](vm/diagnostics/extras-before-network-fix.log) |
| Same-name media instances | 23 assertions with two same-name MPRIS protocol fixtures: actual pointer selection, play/pause/next on each instance, long labels and fallback when the selected instance exits. | [Media selection checks](vm/media-duplicate-checks.json), [trace](vm/media-duplicates.log), [card image](vm/review/media-duplicate.png) |
| Screenshots | 14 assertions: Print and Super Shift S through kernel input, real full/region capture into Swash, editor survival beyond the command deadline, close, and Escape cancellation. | [Capture checks](vm/capture-checks.json), [capture log](vm/capture.log), [editor image](vm/screenshot-editor.png) |
| Idle | 13 assertions: caffeine and a real Wayland inhibitor suppress dim/lock/display sleep; normal idle dims, secures the lock, turns off the virtual output, wakes on kernel input and unlocks through PAM. | [Idle checks](vm/idle-checks.json) |
| Suspend | Eight assertions: confirmation/cancellation, secure lock before suspend, actual guest suspend, RTC wake and secure lock afterward. | [Suspend checks](vm/power-suspend-checks.json) |
| Reboot and shutdown | Six UI assertions each, followed by actual guest system actions. Serial logs reached the kernel's restart/power-down messages; both owned QEMU processes exited successfully. | [Reboot](vm/power-reboot-checks.json), [reboot kernel log](vm/power-reboot-serial.log), [shutdown](vm/power-shutdown-checks.json), [shutdown kernel log](vm/power-shutdown-serial.log) |
| Notifications, tray and media | Private service fixtures exercised notification delivery/replacement/actions/dismissal/expiry/history/DND/privacy, real pointer activation and DBusMenu actions, and MPRIS discovery/transport/volume/seek/selection. | [Combined preview checks](vm/preview-checks.json), [final matrix log](vm/preview-final.log), [media trace](vm/media-protocol.log) |
| Visual matrix | 62 screenshots inspected across neutral/RED/BLU, all main panels, greeter and secure lock; mixed-scale hotplug, a second locked output, 200% small-screen layouts, compact 1920×1200 at 1.6×, 125%/150% text, reduced/disabled motion, work mode, long tooltips and fifty long-title windows. The clipboard error appears once in each palette. | [Image index](vm/visuals/README.md), [screenshot archive](vm/visuals/screenshots.zip), [matrix completion](vm/preview-complete.json), [clipboard recheck](vm/preview-clipboard.log) |
| Bluetooth and networking | Python tests exercised the pairing agent through a private BlueZ D-Bus fixture, PIN/confirmation rejection and validation, NetworkManager parsing/failure handling and saved-network reuse. These are service/logic tests, not physical wireless acceptance. | [Guest validation](vm/validation.log) |

## Environment and test adaptations

Guests used four emulated CPUs, 6 GiB RAM, virtual graphics and separate result disks, without networking or host shares. KVM was unavailable, so they ran under QEMU TCG. Software Qt rendering, 12 Hz outputs, private command/startup deadlines and a test-only Hyprland socket adapter allowed the slow renderer to complete. The standalone regular-user window suite used the installed `hyprctl` binary. Production operation deadlines were not extended.

Optional optimized host binaries/libraries faulted under TCG. Standard Arch builds of ACL, wlroots, GTK/libadwaita/Graphene, WirePlumber and Slurp corrected guest dependencies. This is distinct from the source defects listed above. Earlier dependency, timing and synthetic-input failures are retained in [diagnostics](vm/diagnostics).

Native/PAM/login/power suites used actual guest services and credentials. The visual preview used isolated service fixtures, a command firewall and a test-only lock release. Its lock surfaces are visual/protocol evidence; authentication acceptance comes from the native suites. Unavailable-device and clipboard-worker messages in the preview images reflect its command firewall, not failed native acceptance. The cyan cursor is a fixture pointer. VM images use the bundled fallback artwork/fonts. Local TF2 pack conversion was tested separately; no extracted game content is included in the saved screenshot artifacts.

Reproduction scripts and constraints are in [tests/vm](../tests/vm/README.md). The changed production files are recorded with SHA-256 hashes in [source fixes](vm/source-fixes.json). The [visual review record](vm/visual-review.json) identifies the inspected images. Both remaining owned VMs [exited cleanly](vm/vm-cleanup.json) after export.

## Still unverified

The subsequent KDE-preserving deployment preparation adds a desktop choice to the greeter. Its installer and login protocol checks are recorded in [deployment preparation](DEPLOYMENT-PREPARATION.md); those changes remain undeployed because host configuration is read-only in this session.

Physical Wi-Fi association, Bluetooth pairing with an external device, panel brightness, battery/power profiles, audible playback and real audio hardware routing still need hardware checks. Virtual display scaling/hotplug does not establish physical mixed-DPI monitor behavior. Guest suspend does not establish laptop firmware suspend/resume.

These guests booted the kernel directly. They did not boot through Limine/Plymouth or test firmware menu visuals, initramfs boot progress or disk-unlock prompts. Installer preflight/transactions and theme assets were tested, but a firmware-boot test remains open. Consequently, this report does **not** claim that every hardware and boot function has been verified.
