# Verification results — 2026-10-10

Fresh VM acceptance and fixes are recorded in [VM-VERIFICATION.md](VM-VERIFICATION.md). The deployment and older nested-session results below are historical.

Finalization checks on 2026-10-10 passed: **23 Python tests**, the production QML offscreen runtime harness, shell/Lua syntax checks, and four real Quickshell Greetd client flows against a fake socket (success, failure, cancel, multiple prompts).

New checks cover WARDOGS and OVERWATCH migration, repeat activation, application-setting preservation and restoration, startup failure recovery, later-edit protection, compensation for a partial file-write failure, missing boot-config preflight, clipboard copy success/failure, and executing the selected desktop action.

The login, launcher and settings were rendered and reviewed through an offscreen window adapter. Screenshots are in [final-preview](final-preview). Device-unavailable messages in these images are expected: their helpers, session/system D-Bus and hardware access are disabled. These renders do not establish production Wayland, hardware or PAM acceptance.

The installer plan detects WARDOGS in the laptop's current configuration. **Installation was attempted and blocked** at `$HOME/.config/quickshell/mannco` with `Read-only file system`. No user or system theme files were installed, no desktop switch occurred, and sudo/initramfs commands were never reached. Automatic approval review also rejected an elevated compositor-access request because sandbox approvals are disabled for this session. Run `finalize.sh --apply` from the laptop's normal terminal to complete deployment.

The following results are retained from the 2026-10-06 nested-session run. They predate the finalization changes and are not a fresh live-session result.

Implementation is present; full security, hardware, and boot acceptance is **not complete**. OVERWATCH remains active. No production user installation, activation, boot installation, suspend, logout, reboot, or shutdown was performed.

## Passed

- 17 Python tests: preference restart/privacy/recovery/migration/rejection/import/export/reset/failed writes, dry-run behavior, timestamped restoration, preserving later edits, mocked user activation/rollback/removal, fake-root system-theme round trip preserving boot entries, telemetry parsing/unavailable fields, NetworkManager escaping/failures, window argument validation, local-only allowlisted VPK extraction/CRC, and dark-text contrast ≥4.5:1 on both paper tokens.
- Production QML loads in an offscreen adapter. Runtime checks cover stable window snapshots, search prefix/subsequence ranking, neutral and silent defaults, validated text scaling, opening/closing/interrupted panel lifecycles, immediate input release, full/reduced/disabled motion, explicit logout/reboot/shutdown confirmation, and completed preference saves. The production lock component is compiled without engaging the host lock.
- The real Quickshell Greetd client passes success, failure, cancellation and multiple secret/visible prompts against a fake greetd socket. Successful tests verify the requested session command. These results do **not** establish real authentication or session handoff.
- 25 workflows pass in an isolated nested Hyprland compositor: notification delivery/replacement/action/dismissal/expiry/history limit/DND/critical bypass/locked privacy, fake-player MPRIS discovery/play/volume/seek/next/previous, keyboard catalog launch and separate window confirmation, workspace movement, monitor addition/removal and invoking-monitor targeting, secure session-lock surfaces for all three palettes, and multiple-output lock coverage. These use a private D-Bus and private XDG directories. Test-only lock release is injected into a temporary copy.
- Screenshot matrix covers desktop, catalog, settings, Engineer, overview, notifications, preferences, session menu, greeter and lock in neutral/RED/BLU, plus employee clock-in, issued feedback, live window preview, notification popup, work mode, reduced/disabled motion, 125%/150% text, 200% compositor scale with 640×400 logical space, mixed monitor scale and a second lock output. Images were reviewed and fixes made for catalog clipping, notification history bounds and feedback label overlap.
- Shell/Lua syntax and Python compilation checks pass. Both installers' dry runs enumerate separate owned files. User and system transactions also pass against private/fake filesystem roots and mocked system actions.
- A read-only hardware sample returns actual CPU, memory, home filesystem, temperature and battery values. GPU and network availability vary with access/service support; unsupported values remain null. The nested preview intentionally blocks telemetry/device commands, so its maintenance panel demonstrates unavailable/stale presentation.

Artifacts: [validation log](validation.log), [nested workflow results](screenshots/workflows.json), [screenshot contact sheet](screenshots/contact-sheet.png), [all screenshots](screenshots), and [hardware sample](hardware-sample.json). The compositor's own debug startup banner appears in some nested screenshots; it is not a shell notification.

## Still unverified

| Workflow | Required acceptance environment |
| --- | --- |
| Real PAM success/failure/multiple prompts and authentication cancellation | Isolated real user session with known PAM credentials/configuration |
| Actual greetd user session handoff and greeter-compositor shutdown | Disposable Linux VM with greetd and a dedicated greeter account |
| Suspend/wake/idle inhibition/DPMS sequencing | Isolated session or disposable VM; physical suspend separately |
| Logout, reboot, shutdown execution | Disposable VM; confirmation UI was checked but commands were not executed |
| Plymouth boot progress, disk-unlock prompts, initramfs inclusion | Disposable Linux VM using its real boot/initramfs tools |
| Limine boot visuals and wallpaper partition path | Disposable VM with matching Limine version/partition layout |
| Real Wi-Fi, Bluetooth pairing/PIN agents, brightness, audio routing and profiles | Physical hardware/service session; mock failures and state parsing were checked |
| Physical mixed-DPI monitor disconnect/reconnect | Real multi-monitor hardware; nested output hotplug passed |
| Real TF2 archive contents/local sound playback | Explicit opt-in installation path; extraction was tested using original fixture bytes |
| Full keyboard/accessibility audit of every device and dialog control | Isolated interactive session; catalog keyboard launch and focus lifecycle passed |

Expected isolated-test warnings include unavailable PipeWire/BlueZ/system portal and offscreen window-mask support. Hardware-control failures are observable in the settings board rather than suppressed. No test output is treated as proof of real PAM security or successful boot integration.
