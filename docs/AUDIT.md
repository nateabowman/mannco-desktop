# Adaptation audit

The source checkout had numerous preexisting modified and untracked files. It was read and copied selectively; no source file, Git index, or live OVERWATCH configuration was edited. New work lives only in `mannco-desktop` and temporary test directories.

| Pattern audited | Independent implementation |
| --- | --- |
| Preferences writer | Versioned JSON-line worker; one queued writer; validation, atomic replace/fsync, last-good recovery, observable save failure, import/export/reset |
| Panel lifecycle | Retained closing surfaces; keyboard capture follows requested state, not opacity; zero-duration disabled motion |
| Monitor targeting | Named invoking monitor, live screen lookup, removal closes panels; per-screen bars/task strips |
| Window events | Stable snapshots and validated Lua operations; launch requests recorded separately from openwindow confirmation; no global floating rule |
| Telemetry | New standard-library reader, null unsupported values and 8-second stale state; actual CPU/memory/filesystem/sysfs samples |
| Device operations | Serialized status worker, real PipeWire/BlueZ state, NetworkManager refresh, brightness/profile refresh, supported-device messages |
| Audio | Original optional click; silent default and silent work mode; local-only allowlisted extraction |
| Idle/security | Ordered timeouts, inhibitors, secure-lock acknowledgement before suspend, timeout cancels suspend; real PAM responses cleared after submission |
| Notifications | Application messages/actions retained; expiry independent of visible cards; replacement, DND/critical bypass, bounded history, hidden while locked |
| Radio | Replaced soundtrack/ffplay dependency with MPRIS selection/transport/volume/supported seeking |
| Greeter | Dedicated Quickshell Greetd client; original graphical compositor config/client wrapper; no Noctalia dependency |
| Installation | Separate user/system manifests, timestamped original backups, hash guards, dry-run default, detected OVERWATCH wiring restoration |
| Presentation | Original factory/paper/icon/control assets; bundled licensed fonts; dark text variants pass 4.5:1 contrast against both paper tokens |

Known implementation limits: desktop-ID matching cannot confirm every singleton or unusually named app; Bluetooth pairing prompts need a native agent; display-scale changes are applied for the current compositor session; idle suspend is only automatic on battery. Appearance preferences belong to each account: the system greeter has its own greeter-account preferences. Physical hardware state and real authentication are separate from mock/nested test results.
