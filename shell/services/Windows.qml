pragma Singleton
import Quickshell
import Quickshell.Io
import Quickshell.Hyprland
import QtQuick
import "WindowModel.js" as WindowModel

// Every open window, for the taskbar and the window controls in the top bar.
Singleton {
    id: root
    property var list: []        // { address, cls, title, ws, minimized, focus, active }
    property var active: null
    // The same windows for views: addresses in the order the windows first appeared (it never
    // reshuffles, unlike Hyprland's own list, which is in stacking order) and a lookup by address.
    // All of these are only reassigned when something changed, so views are not rebuilt per poll.
    property var order: []
    property var byAddress: ({})
    readonly property var blank: ({ address: "", cls: "", title: "", ws: "", minimized: false, focus: -1, active: false })
    property string sig: ""
    // Title bars from the hyprbars plugin: height (0 = plugin not loaded) and the
    // classes that get none. Written by ~/.config/hypr/config/titlebars.lua.
    property int barHeight: 0
    property var nobar: /^$/
    function barFor(cls) { return barHeight > 0 && cls && !nobar.test(cls) ? barHeight : 0 }
    FileView {
        path: (Quickshell.env("XDG_STATE_HOME") || Quickshell.env("HOME") + "/.local/state") + "/mannco/titlebars"
        watchChanges: true
        printErrors: false
        onFileChanged: reload()
        onLoaded: root.barHeight = parseInt(text()) || 0
        onLoadFailed: root.barHeight = 0
    }
    FileView {
        path: Qt.resolvedUrl("../nobar.txt").toString().replace("file://", "")
        onLoaded: root.nobar = new RegExp(text().trim())
    }
    // Optional private runtime filter for isolated fixture windows.
    property string hidden: ""
    FileView {
        path: Quickshell.env("XDG_RUNTIME_DIR") + "/mannco-hidden"
        blockLoading: true
        watchChanges: true
        printErrors: false
        onFileChanged: reload()
        onLoaded: { root.hidden = text(); root.poll() }
        onLoadFailed: { root.hidden = ""; root.poll() }
    }
    readonly property string tool: Qt.resolvedUrl("../scripts/window-ops.py").toString().replace("file://", "")

    function act(cmd, address, argument) {
        if (["minimize", "restore", "toggle", "focus", "maximize", "snap", "close", "workspace"].indexOf(cmd) < 0) return
        if (address && !/^0x[0-9a-fA-F]{1,16}$/.test(address)) return
        var args = ["python3", tool, cmd]
        if (cmd === "snap") args.push(String(argument))
        if (address) args.push(address)
        if (cmd !== "snap" && argument) args.push(String(argument))
        return Operations.run("Window: " + cmd, args)
    }
    function dispatch(lua) { return Operations.run("Switch workspace", ["hyprctl", "dispatch", lua]) }
    Connections { target: Operations; function onCompleted(label,success) { if (label.startsWith("Window:") || label === "Switch workspace") root.poll() } }

    Process {
        id: query
        command: ["hyprctl", "clients", "-j"]
        stdout: StdioCollector {
            onStreamFinished: {
            try {
                var next = WindowModel.snapshot(JSON.parse(text), root.order, root.hidden, Hyprland.focusedWorkspace ? Hyprland.focusedWorkspace.name : "")
                if (next.signature === root.sig) return
                root.sig = next.signature
                root.byAddress = next.byAddress
                if (next.order.join() !== root.order.join()) root.order = next.order
                root.list = next.list
                root.active = next.active
            } catch (e) { console.warn("Window list could not be refreshed: " + e.message) }
            }
        }
    }
    function poll() { if (!query.running) query.running = true; else again.start() }
    Timer { id: again; interval: 120; onTriggered: root.poll() }
    Timer { id: soon; interval: 60; onTriggered: root.poll() }
    Timer { id: titles; interval: 700; onTriggered: root.poll() }
    Timer { interval: 3000; running: true; repeat: true; onTriggered: root.poll() }
    Connections {
        target: Hyprland
        function onRawEvent(event) {
            var n = event.name
            if (n === "windowtitlev2") { if (!titles.running) titles.start(); return }
            if (n === "minimized") {
                var p = event.data.split(",")
                if (p[1] === "1") root.act("minimize", "0x" + p[0])
            }
            if (n === "activewindowv2" || n === "openwindow" || n === "closewindow" || n === "movewindowv2"
                || n === "fullscreen" || n === "workspacev2" || n === "minimized") soon.restart()
        }
    }
    Component.onCompleted: poll()
}
