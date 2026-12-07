# Desktop update with KDE retained

Prepared on 2026-10-11. **Host deployment is blocked by this session's read-only access outside the project.** The attempted user install did not alter the installed shell, Hyprland theme include or source-checkout file; all three still match their existing ownership manifest. The host's greetd configuration still launches KDE through agreety.

Run as the normal desktop user:

```bash
./deploy-to-desktop.sh
```

The script preflights existing Mann Co. Hyprland wiring and the guarded system plan. It updates user desktop files and the system greeter, backing up the known KDE-only login configuration. It preserves KDE settings, installed Plasma, boot themes and the current running session. No services restart and no logout or reboot occurs. After a restart, the greeter defaults to Mann Co. Desktop and also offers KDE Plasma. Plasma uses the same installed command as the current KDE login, without Mann Co. team persistence. Mann Co. keeps its authenticated RED/BLU flow. Unknown modified owned files still stop deployment.

The offline disposable VM passed 52 Python tests with three local-asset tests skipped, the QML runtime harness and 16 greetd protocol cases. The three asset tests passed locally; local private BlueZ D-Bus testing was blocked by sandbox socket restrictions and passed in the VM. The new KDE cases cover successful launch requests, authentication failure, cancellation, launch failure, frozen selection during authentication and unavailable Plasma. Installer tests verify preservation/restoration of the current KDE configuration and refusal of unknown login commands/autologin. Shell syntax passed. Mann Co. and KDE selected-state previews were rendered and inspected. Evidence: [validation log](deploy-validation.log), [source record](deployment-preparation.json), [Mann Co. preview](final-preview/greeter.png), [KDE preview](final-preview/greeter-kde.png).

These new protocol checks do not claim a live KDE login on the laptop. Earlier real PAM/UWSM acceptance and complete desktop VM coverage remain in [VM verification](VM-VERIFICATION.md). This greeter/session update supersedes the earlier greeter hash in that report's source record. The current preparation hashes are recorded separately.
