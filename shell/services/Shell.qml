pragma Singleton
import Quickshell
import Quickshell.Io
import Quickshell.Services.Pipewire
import Quickshell.Hyprland
import Quickshell.Services.Mpris
import QtQuick

// Shell-wide state and the IPC surface used by the Hyprland keybinds:
//   qs -c mannco ipc call mannco <function> [args]
Singleton {
    id: root

    property string windowGroup: ""
    property string windowAddress: ""
    property string open: ""          // which panel is showing; only one at a time
    // While the launcher is up both bars move above fullscreen windows, so the taskbar can be reached
    readonly property bool barsRaised: open === "launcher"
    property string osdLabel: ""
    property real osdValue: 0
    property bool osdMuted: false
    property bool osdVisible: false
    property bool scanlines: Preferences.appearance.atmosphere === "Cinematic"
    property bool locked: false
    property bool lockSecure: false
    property string detail: ""        // which hover card the bar is showing: cpu | mem | gpu
    property real detailX: 0
    property string detailMonitor: ""
    property string detailEdge: "top"
    property string tipText: ""
    // Plain-text hover explanation under the bar: tip("line1\nline2", item) / untip(text)
    function tip(text, item, origin, edge) {
        var s = origin || focusedScreen()
        detailMonitor = s ? s.name : ""
        detailEdge = edge || "top"
        tipText = text; detailX = item.mapToItem(null, 0, 0).x; detail = "tip"
    }
    function untip(text) { if (detail === "tip" && tipText === text) detail = "" }
    Connections { target: Assets; function onStealthChanged() { root.detail = "" } }
    signal sessionRequested(int index)      // 0 lock, 1 log out, 2 suspend, 3 reboot, 4 shut down
    property bool caffeine: false      // true = never dim, lock or sleep on idle
    property bool idleDim: false       // set by Idle while the pre-lock broadcast shows
    property real brightness: 0.5
    function setVolume(v) { if (sink && sink.audio) { sink.audio.muted = false; sink.audio.volume = Math.max(0, Math.min(1, v)) } }
    function setBrightness(v) {
        brightness = Math.max(0.02, Math.min(1, v))
        Power.brightness(brightness)
    }
    signal sfx(string name)
    function fx(name) { sfx(name) }
    signal lockRequested()
    signal lockTestRequested()
    signal denyPreviewRequested()     // shows the rejection on a trial lock without asking PAM
    signal unlocked()
    signal denied()
    signal flash()

    signal issued(string label)
    property var pendingLaunches: []
    Timer { interval: 1000; repeat: true; running: root.pendingLaunches.length > 0; onTriggered: {
        var expired = root.pendingLaunches.filter(x => Date.now()-x.time >= 12000)
        root.pendingLaunches = root.pendingLaunches.filter(x => Date.now()-x.time < 12000)
        if (expired.length) Operations.fail("Application launch",expired.map(x => x.name).join(", ") + ": no new window appeared. It may be running in the background; check its tray icon or existing windows.")
    } }
    property bool suspendPending: false
    Timer { interval: 10000; running: root.suspendPending; onTriggered: { root.suspendPending = false; Operations.state = "failure"; Operations.label = "Suspend"; Operations.message = "Lock was not confirmed; suspend cancelled" } }
    function launch(entry, action) {
        osdMonitor = panelMonitor || (focusedScreen() ? focusedScreen().name : "")
        pendingLaunches = pendingLaunches.filter(x => Date.now() - x.time < 12000).slice(-39).concat([{id:entry.id || entry.name, name:entry.name, time:Date.now()}])
        try { if (action) action.execute(); else entry.execute() }
        catch (error) { pendingLaunches = pendingLaunches.slice(0,-1); Operations.fail("Application launch",error.message); return }
        Search.launched(entry.id || entry.name)
        issued(entry.name + (action ? " / " + action.name : "") + " — launch requested")
    }
    function suspend() {
        if (locked && lockSecure) { Operations.run("Suspend",["systemctl","suspend"]); return }
        suspendPending = true; lockRequested()
    }
    function lockEstablished() {
        if (suspendPending) { suspendPending = false; Operations.run("Suspend", ["systemctl", "suspend"]) }
    }
    Connections {
        target: Hyprland
        function onRawEvent(event) {
            if (event.name !== "openwindow") return
            var parts = event.data.split(","), cls = (parts[2] || "").toLowerCase()
            var index = root.pendingLaunches.findIndex(x => Date.now()-x.time < 12000 && (x.id.toLowerCase().indexOf(cls) >= 0 || x.name.toLowerCase() === cls))
            if (index >= 0) { var request = root.pendingLaunches[index]; root.pendingLaunches = root.pendingLaunches.filter((x,i) => i !== index); root.showOsd(request.name + " — window created", 1, false) }
        }
    }
    Connections { target: Quickshell; function onScreensChanged() { if (!Quickshell.screens.some(s => s.name === root.panelMonitor)) root.close() } }
    property string panelMonitor: ""
    property string osdMonitor: ""
    function focusedScreen() {
        var name = Hyprland.focusedMonitor ? Hyprland.focusedMonitor.name : ""
        return Quickshell.screens.find(s => s.name === name) || Quickshell.screens[0] || null
    }
    function screenNamed(name) { return Quickshell.screens.find(s => s.name === name) || focusedScreen() }
    readonly property var panelScreen: screenNamed(panelMonitor)
    readonly property var osdScreen: screenNamed(osdMonitor)
    onOpenChanged: {
        if (open !== "" && panelMonitor === "") {
            var s = focusedScreen(); panelMonitor = s ? s.name : ""
        }
        if (open === "") detail = ""
    }
    function toggle(name, origin) {
        if (name === "settings") name = "control"
        if (name === "overview") name = "switcher"
        if (name === "maintenance") name = "engineer"
        if (locked) return
        if (open === name) { close(); return }
        var s = origin || focusedScreen()
        panelMonitor = s ? s.name : ""
        open = name
    }
    function close() { open = ""; panelMonitor = "" }

    function showOsd(label, value, isMuted) {
        var s = focusedScreen(); osdMonitor = s ? s.name : ""
        osdLabel = label; osdValue = value; osdMuted = isMuted
        osdVisible = true
        osdTimer.restart()
    }
    Timer { id: osdTimer; interval: 1500; onTriggered: root.osdVisible = false }

    readonly property var sink: Pipewire.defaultAudioSink
    readonly property var source: Pipewire.defaultAudioSource
    PwObjectTracker { objects: [root.sink, root.source] }

    function volumeStep(delta) {
        if (!sink || !sink.audio) { Operations.fail("Volume", "No audio output is available. Check PipeWire and your audio device."); return }
        sink.audio.muted = false
        sink.audio.volume = Math.max(0, Math.min(1, sink.audio.volume + delta))
        showOsd(Assets.stealth ? "Volume" : "AUDIO", sink.audio.volume, false)
        fx("step")
    }
    function volumeMute() {
        if (!sink || !sink.audio) { Operations.fail("Volume", "No audio output is available. Check PipeWire and your audio device."); return }
        sink.audio.muted = !sink.audio.muted
        showOsd(Assets.stealth ? "Volume" : "AUDIO", sink.audio.volume, sink.audio.muted)
    }
    function micMute() {
        if (!source || !source.audio) { Operations.fail("Microphone", "No microphone is available. Check PipeWire and your audio device."); return }
        source.audio.muted = !source.audio.muted
        showOsd(Assets.stealth ? "Mic" : "MICROPHONE", source.audio.volume, source.audio.muted)
    }

    Process {
        id: bright
        stdout: SplitParser {
            onRead: line => {
                var m = line.match(/,(\d+)%,/)
                if (m) { root.brightness = parseInt(m[1]) / 100; root.showOsd(Assets.stealth ? "Brightness" : "LUMINANCE", root.brightness, false); root.fx("step") }
            }
        }
    }
    function brightnessStep(arg) {
        Power.brightness(brightness + (arg.indexOf("+") >= 0 ? 0.05 : -0.05))
    }

    readonly property string screenshotTool: Qt.resolvedUrl("../scripts/screenshot.py").toString().replace("file://", "")
    Process {
        id: screenshotWorker
        property string errors: ""
        onStarted: errors = ""
        stderr: StdioCollector { onStreamFinished: screenshotWorker.errors = text.trim() }
        onExited: (code,status) => {
            if (code === 0 && status === 0) root.issued("Screenshot sent to Swash")
            else if (code !== 3 || status !== 0) Operations.fail("Screenshot", screenshotWorker.errors || "Screen capture failed")
        }
    }
    function run(cmd) { return Operations.run("Command",["sh", "-c", cmd]) }

    function screenshot(region) {
        if (screenshotWorker.running) return
        if (!region) flash()
        screenshotWorker.command = ["python3", screenshotTool].concat(region ? ["--region"] : [])
        screenshotWorker.running = true
    }

    function media(action) {
        Radio.transport(action)
    }

    function wallpaperStep(d) { showOsd("Wallpaper rotates automatically every 30 minutes",1,false) }

    IpcHandler {
        target: "mannco"
        function toggle(name: string): void { root.toggle(name) }
        function toggleOn(name: string, monitor: string): void { root.toggle(name, Quickshell.screens.find(s => s.name === monitor)) }
        function close(): void { root.close() }
        function volumeUp(): void { root.volumeStep(0.05) }
        function volumeDown(): void { root.volumeStep(-0.05) }
        function volumeMute(): void { root.volumeMute() }
        function micMute(): void { root.micMute() }
        function brightnessUp(): void { root.brightnessStep("5%+") }
        function brightnessDown(): void { root.brightnessStep("5%-") }
        function media(action: string): void { root.media(action) }
        function screenshotRegion(): void { root.screenshot(true) }
        function screenshotFull(): void { root.screenshot(false) }
        function lock(): void { root.lockRequested() }

        function scanlines(): void { root.scanlines = !root.scanlines; root.showOsd("SCANLINES", root.scanlines ? 1 : 0, !root.scanlines) }
        function sounds(): void {
            Assets.soundLevel = (Assets.soundLevel + 2) % 3       // all -> effects only -> silent
            root.showOsd(["FX SILENT", "FX ONLY", "FX + VOICE"][Assets.soundLevel], Assets.soundLevel / 2, Assets.soundLevel === 0)
        }
        function sfx(name: string): void { root.fx(name) }
        function detail(name: string): void { var s = root.focusedScreen(); root.detailMonitor = s ? s.name : ""; root.detailEdge = "top"; root.detailX = 900; root.detail = name }
        function stealth(on: bool): void { root.close(); Assets.stealth = on }
        function toggleStealth(): void { root.close(); Assets.stealth = !Assets.stealth }
        function caffeine(): void { root.caffeine = !root.caffeine; root.showOsd(Assets.stealth ? "Stay awake" : "STAY AWAKE", root.caffeine ? 1 : 0, !root.caffeine) }
        function wallpaperNext(): void { root.wallpaperStep(1) }
        function wallpaperPrev(): void { root.wallpaperStep(-1) }
        function clearNotifications(): void { Notifs.clearAll() }
        function radio(action: string): void { if (action === "next") Radio.next(); else if (action === "stop") Radio.stop(); else if (action === "previous") Radio.previous(); else Radio.toggle() }
        function dnd(on: bool): void { Notifs.dnd = on }
        function idlePreview(on: bool): void { root.idleDim = on && !root.locked }
        function backdrop(index: int, mode: string): void { root.wallpaperStep(0) }

        function flash(): void { root.flash() }
        function state(): string {
            return JSON.stringify({ wallpaper: Assets.wallpaper, backdropMode: Assets.backdropMode, soundLevel: Assets.soundLevel,
                stealth: Assets.stealth, scanlines: root.scanlines, caffeine: root.caffeine, dnd: Notifs.dnd, radio: Radio.playing, notificationPopups: Notifs.popups.length, notificationHistory: Notifs.history.values.length, open: root.open, locked: root.locked, secure: root.lockSecure, pendingLaunches: root.pendingLaunches.length, panelMonitor: root.panelMonitor, screens: Quickshell.screens.map(s => ({name:s.name,width:s.width,height:s.height})) })
        }
        function preferences(): string { return JSON.stringify(Preferences.values) }
        function preference(section: string, key: string, json: string): bool {
            if (section === "appearance" && key === "palette") { root.showOsd("Team: " + Team.team + " / choose again after reboot",1,false); return false }
            try { return Preferences.set(section, key, JSON.parse(json)) } catch (error) { return false }
        }
        function resetPreferences(section: string): void { Preferences.reset(section) }
        function importPreferences(path: string): void { Preferences.importFile(path) }
        function exportPreferences(path: string): void { Preferences.exportFile(path) }
        function diagnostics(): string { Preferences.diagnose(); return JSON.stringify({tools:Preferences.tools, status:Preferences.status, path:Preferences.path}) }
        function health(): string { return JSON.stringify({team:{value:Team.team,state:Team.state,error:Team.error},assets:Assets.health,windows:root.pendingLaunches.length,windowCount:Windows.list.length,operation:{state:Operations.state,label:Operations.label,message:Operations.message},audio:{ready:Audio.ready,outputs:Audio.outputs.map(n => ({name:n.description,volume:n.audio ? n.audio.volume : null,muted:n.audio ? n.audio.muted : null,default:Audio.isDefault(n)})),inputs:Audio.inputs.map(n => ({name:n.description,volume:n.audio ? n.audio.volume : null,muted:n.audio ? n.audio.muted : null,default:Audio.isDefault(n)}))},power:{brightness:Power.brightnessDevices,profile:Power.profile,profiles:Power.profiles},network:{state:Network.state,message:Network.message,wifiOn:Network.wifiOn,networks:Network.networks.length},bluetooth:{available:!!BluetoothService.adapter,enabled:BluetoothService.adapter ? BluetoothService.adapter.enabled : false,state:BluetoothService.state,message:BluetoothService.message,devices:BluetoothService.devices.length},clipboard:{available:Clipboard.available,capture:Clipboard.captureMessage,message:Clipboard.message},preferences:{ready:Preferences.ready,failure:Preferences.failure}}) }
        function retryPreferences(): void { Preferences.retry() }
        function reloadSounds(): void { Sounds.init() }
    }
}
