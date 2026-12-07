import QtQuick
import Quickshell
import Quickshell.Hyprland
import qs.core
import qs.services
Board {
    id: board
    panelName: "control"
    title: "Settings"
    toolbar: Component {
        Flow {
            spacing: 4
            Button { text: "Audio"; onClicked: board.reveal(audioSection) }
            Button { text: "Screen"; onClicked: board.reveal(screenSection) }
            Button { text: "Wi-Fi"; onClicked: board.reveal(wifiSection) }
            Button { text: "Bluetooth"; onClicked: board.reveal(btSection) }
            Button { text: "Power"; onClicked: board.reveal(powerSection) }
            Button { text: "Theme"; onClicked: board.reveal(themeSection) }
            Button { text: "Idle"; onClicked: board.reveal(idleSection) }
            Button { text: "Media"; onClicked: board.reveal(mediaSection) }
        }
    }
    Connections { target: BluetoothService; function onPromptKindChanged() { if (BluetoothService.promptKind.length) Qt.callLater(() => board.reveal(btPrompt)) } }
    onShownChanged: { Network.active = shown; if (shown) { Power.refresh(); Qt.callLater(() => board.reveal(audioSection)) } else { wifiSecret.text = ""; btPin.text = ""; if (BluetoothService.pending && BluetoothService.action === "pair") BluetoothService.cancel() } }
    StatusView { width: parent.width; visible: Operations.state !== "idle"; message: Operations.label + ": " + (Operations.pending ? "Working…" : Operations.message); failure: Operations.state === "failure" }
    Label { id: audioSection; text: "Audio output / microphone" }
    Repeater { model: Audio.outputs.concat(Audio.inputs)
        Column { required property var modelData; width: parent.width; spacing: 6
            Button { width: parent.width; text: (Audio.isDefault(modelData) ? "Default " : "Use ") + (modelData.isSink ? "output: " : "microphone: ") + (modelData.description || modelData.name); checked: Audio.isDefault(modelData); onClicked: Audio.select(modelData) }
            Row { spacing: 6
                Button { text: modelData.audio && modelData.audio.muted ? "Unmute" : "Mute"; enabled: !!modelData.audio; onClicked: Audio.mute(modelData) }
                Slider { width: Math.max(120,board.width > 500 ? 280 : 140); accessibleName: "Device volume"; enabled: !!modelData.audio; value: modelData.audio ? modelData.audio.volume : 0; onMoved: v => Audio.volume(modelData,v) }
            }
        }
    }
    StatusView { width: parent.width; visible: !Audio.ready; message: "PipeWire unavailable"; failure: true }
    Label { id: screenSection; text: "Brightness" }
    Repeater { model: Power.brightnessDevices
        Column { required property var modelData; width: parent.width; Label { text: modelData.name }
            Slider { width: parent.width; accessibleName: "Brightness"; value: modelData.value; onMoved: v => { Power.selectedDevice = modelData.name; Power.brightness(v) } }
        }
    }
    StatusView { width: parent.width; visible: !Power.brightnessDevices.length; message: "No supported brightness device" }
    Label { text: "Display scaling (applies until next login)" }
    Repeater { model: Hyprland.monitors.values
        Column { required property var modelData; width: parent.width; Label { text: modelData.name }
            Flow { width: parent.width; spacing: 6
                Repeater { model: [1,1.25,1.5,1.6,2]
                    Button { required property real modelData; property var monitor: parent.parent.modelData; text: String(modelData) + "×"; checked: Math.abs(monitor.scale - modelData) < 0.01; onClicked: Operations.run("Display scale",["hyprctl","eval","hl.monitor({ output = " + JSON.stringify(monitor.name) + ", mode = \"preferred\", position = " + JSON.stringify(monitor.x + "x" + monitor.y) + ", scale = " + modelData + " })"]) }
                }
            }
        }
    }
    Label { id: wifiSection; text: "Wi-Fi" }
    Flow { width: parent.width; spacing: 8
        Button { text: Network.wifiOn ? "Disable Wi-Fi" : "Enable Wi-Fi"; enabled: !Network.pending; onClicked: Network.run({action:"radio",enabled:!Network.wifiOn}) }
        Button { text: "Scan"; enabled: !Network.pending; onClicked: Network.run({action:"scan"}) }
    }
    StatusView { width: parent.width; message: Network.pending ? "NetworkManager working…" : Network.message; failure: Network.state === "failure" }
    Field { id: wifiSecret; width: parent.width; placeholder: "Wi-Fi password (cleared after use)"; secret: true }
    Repeater { model: Network.networks
        Column { required property var modelData; width: parent.width; spacing: 6
            Button { text: modelData.ssid + " / " + modelData.signal + "%" + (modelData.inUse ? " / Connected" : " / Connect"); width: parent.width; checked: modelData.inUse; enabled: !Network.pending && !modelData.inUse
                onClicked: { Network.run({action:"connect",ssid:modelData.ssid,device:modelData.device,security:modelData.security,password:wifiSecret.text}); wifiSecret.text = "" }
            }
            Button { visible: modelData.inUse; text: "Disconnect from " + modelData.ssid; enabled: !Network.pending; destructive: true; onClicked: Network.run({action:"disconnect",device:modelData.device}) }
        }
    }
    Label { id: btSection; text: "Bluetooth" }
    Flow { width: parent.width; spacing: 8
        Button { text: BluetoothService.adapter && BluetoothService.adapter.enabled ? "Disable Bluetooth" : "Enable Bluetooth"; enabled: !!BluetoothService.adapter && !BluetoothService.pending; onClicked: BluetoothService.run("power") }
        Button { text: BluetoothService.adapter && BluetoothService.adapter.discovering ? "Stop discovery" : "Discover devices"; enabled: !!BluetoothService.adapter && BluetoothService.adapter.enabled && !BluetoothService.pending; onClicked: BluetoothService.run("discover") }
    }
    StatusView { width: parent.width; message: BluetoothService.message || (BluetoothService.adapter ? "Adapter available" : "No adapter"); failure: BluetoothService.state === "failure" }
    Column {
        id: btPrompt
        width: parent.width; spacing: 6; visible: BluetoothService.promptKind.length > 0
        StatusView { width: parent.width; message: "Pair " + BluetoothService.pairingName; detail: BluetoothService.promptKind === "display" ? "Type " + BluetoothService.promptValue + " on the Bluetooth device and press Enter." : BluetoothService.promptKind === "confirm" ? "Confirm that " + BluetoothService.promptValue + " matches the code on your device." : "Enter or approve the PIN requested by your device." }
        Field { id: btPin; width: parent.width; placeholder: "Bluetooth PIN"; visible: ["pin","passkey"].indexOf(BluetoothService.promptKind)>=0; onAccepted: { BluetoothService.respond(true,text); text = "" } }
        Flow { width: parent.width; spacing: 6
            Button { text: "Confirm pairing"; visible: BluetoothService.promptKind !== "display"; onClicked: { BluetoothService.respond(true,btPin.text); btPin.text = "" } }
            Button { text: "Cancel pairing"; onClicked: BluetoothService.cancel() }
        }
    }
    Button { visible: BluetoothService.pending; text: "Cancel Bluetooth operation"; onClicked: BluetoothService.cancel() }
    Repeater { model: BluetoothService.devices
        Flow { required property var modelData; width: parent.width; spacing: 6
            Button { text: modelData.name + (modelData.connected ? " / Disconnect" : " / Connect"); enabled: !BluetoothService.pending && modelData.paired; onClicked: BluetoothService.run(modelData.connected ? "disconnect" : "connect",modelData) }
            Button { text: "Pair " + modelData.name; visible: !modelData.paired; enabled: !BluetoothService.pending; onClicked: BluetoothService.run("pair",modelData) }
        }
    }
    Label { id: powerSection; text: "Power profile" }
    Flow { width: parent.width; spacing: 6; Repeater { model: Power.profiles; Button { required property string modelData; text: modelData; checked: Power.profile === modelData; onClicked: Power.setProfile(modelData) } } }
    StatusView { width: parent.width; visible: !Power.profiles.length; message: "Power profile service unavailable" }
    Label { id: themeSection; text: "Theme / accessibility" }
    Flow { width: parent.width; spacing: 6
        Label { text: "Team: " + Team.team + " / selected at first login after reboot"; height: Theme.controlHeight; verticalAlignment: Text.AlignVCenter }
        Button { text: Assets.stealth ? "Work mode: on" : "Work mode: off"; onClicked: Assets.stealth = !Assets.stealth }
    }
    Flow { width: parent.width; spacing: 6; Repeater { model: ["full","reduced","disabled"]; Button { required property string modelData; text: "Motion: " + modelData; checked: Preferences.motion.mode === modelData; onClicked: Preferences.set("motion","mode",modelData) } } }
    Label { text: "Text size " + Math.round(Theme.textScale*100) + "%" }
    Slider { width: parent.width; accessibleName: "Text scale"; displayText: Math.round(Theme.textScale*100)+"%"; value: (Theme.textScale-1)*2; onMoved: v => Preferences.set("appearance","textScale",Math.round((1+v/2)*20)/20) }
    Label { id: idleSection; text: "Idle and notifications" }
    Flow { width: parent.width; spacing: 6
        Button { text: Preferences.idle.enabled ? "Idle lock: on" : "Idle lock: off"; onClicked: Preferences.set("idle","enabled",!Preferences.idle.enabled) }
        Button { text: Shell.caffeine ? "Stay awake: on" : "Stay awake: off"; onClicked: Shell.caffeine = !Shell.caffeine }
        Button { text: Notifs.dnd ? "DND: on" : "DND: off"; onClicked: Notifs.dnd = !Notifs.dnd }
        Button { text: Preferences.notifications.criticalBypass ? "Critical bypass: on" : "Critical bypass: off"; onClicked: Preferences.set("notifications","criticalBypass",!Preferences.notifications.criticalBypass) }
    }
    Button { text: Preferences.sound.level === 0 ? "Shell audio: silent" : "Shell audio: enabled"; onClicked: Preferences.set("sound","level",Preferences.sound.level === 0 ? 1 : 0) }
    Label {
        readonly property int seconds: Preferences.idle.lockAfter
        text: "Idle lock after " + (seconds % 60 === 0 ? seconds / 60 + (seconds === 60 ? " minute" : " minutes") : seconds + " seconds")
    }
    Flow { width: parent.width; spacing: 6; Repeater { model: [5,15,30]; Button { required property int modelData; text: modelData + " minutes"; onClicked: Preferences.idlePreset(modelData) } } }
    RadioCard { id: mediaSection; width: parent.width }
    Button { text: "System monitor"; onClicked: Shell.toggle("engineer") }
    Button { text: "Preferences / import / export / reset"; onClicked: Shell.toggle("diagnostics") }
}
