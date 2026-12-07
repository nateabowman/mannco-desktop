# Dependencies and attribution

Required: Quickshell 0.3.1, Lua-configured Hyprland, Python 3, Qt's Quickshell-provided QML modules, and a Wayland session. Python production helpers use the standard library. Bundled DejaVu Sans, DejaVu Sans Condensed Bold, and DejaVu Sans Mono load directly from assets; their unmodified license is in `shell/assets/fonts/LICENSE`.

Optional runtime tools/services:

| Surface | Dependency | Behavior when unavailable |
| --- | --- | --- |
| Audio/microphone | PipeWire service | Explicit unavailable status |
| Wi-Fi | NetworkManager, `nmcli` | Worker failure shown; native editor needed for enterprise Wi-Fi |
| Bluetooth | BlueZ, system Bluetooth agent for PIN/confirmation | Missing adapter/status or timeout shown |
| Brightness | `brightnessctl` and supported hardware | No supported device shown |
| Power profile | `powerprofilesctl` and its daemon | Profile service unavailable |
| Battery | UPower / sysfs power supply | Battery unavailable on unsupported systems |
| GPU | `nvidia-smi` or DRM gpu_busy_percent | GPU unavailable; never fabricated zero |
| Radio | A running MPRIS player | No player; disabled transport/seek controls |
| Optional click | `pw-play` | Silent by default; playback helper may be unavailable |
| Clipboard/emoji | `wl-copy`, `wl-paste`, `cliphist` | Worker status shown |
| Screenshots | `grim`, `slurp`, `swash` | Optional CLI route; tools must be installed |
| Greeter | greetd, dedicated greeter account, Hyprland | Socket unavailable when outside greetd |
| Lock | Wayland session-lock support and PAM `login` service | Requires isolated real-authentication testing |
| Boot | Plymouth script plugin, Limine | Separate system preparation; VM testing required |

Test tooling adds `dbus-run-session`, Python `dbus` and `gi` for the fake MPRIS service, `wtype`, `grim`, and `kitty` for the short-lived fixture window. Screenshots use the existing nested Wayland compositor support. The validation harness intentionally disconnects PipeWire/BlueZ and blocks external mutations, so those warning messages are expected.

Complete laptop installation additionally uses the installed `noctalia-greeter-compositor` as the DRM backend for the Mann Co. login UI, UWSM for the single desktop session, `luac` for wiring validation, and `mkinitcpio -P` to include the selected splash in initramfs images. The backend's child-launch and exit behavior was checked against the installed binary metadata and [its upstream implementation](https://github.com/noctalia-dev/noctalia-greeter/blob/main/src/compositor/noctalia_compositor.c); real login handoff remains untested here. The bundled 394-entry emoji fallback uses Unicode character names; provenance is in `shell/assets/emoji-PROVENANCE.txt`.

Code was independently adapted from `../overwatch-shell`, copyright 2026 Nate Bowman, under MIT. The original code notice remains in the repository license. No OVERWATCH game textures, shader presentation, fonts, audio, keyboard LED helpers, Noctalia greeter, force-floating policy, or asset download/build scripts are dependencies.

The paper grid, factory drawing, equipment icon, mechanical M emblem, click waveform, instruction card and stamp presentation were created for this project and are covered by the repository's MIT license. DejaVu fonts retain their own license. TF2/Mann Co. names and any optional locally extracted game content belong to Valve; this project is unaffiliated and distributes no Valve content. Desktop application icons are supplied by the user's installed icon theme.

Primary API references used: [Quickshell Greetd](https://quickshell.org/docs/v0.3.0/types/Quickshell.Services.Greetd/Greetd/), [Quickshell PAM](https://quickshell.org/docs/v0.3.0/types/Quickshell.Services.Pam/PamContext/), and [Limine configuration](https://github.com/limine-bootloader/limine/blob/v10.x/CONFIG.md). Installed QML type metadata was also checked for MPRIS, notifications and Wayland locks.
