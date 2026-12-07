pragma Singleton
import QtQuick
import Quickshell
import Quickshell.Io
import Quickshell.Bluetooth

Singleton {
    id: root
    readonly property var adapter: Bluetooth.defaultAdapter
    readonly property var devices: adapter ? adapter.devices.values : []
    property string state: "idle"
    property string message: ""
    property string action: ""
    property string address: ""
    property bool desired: false
    property double deadline: 0
    property string promptKind: ""
    property string promptValue: ""
    property string pairingName: ""
    readonly property bool pending: state === "pending"
    function run(operation,device) {
        if (pending) return
        if (!adapter) { state = "failure"; message = "No Bluetooth adapter. Check BlueZ and hardware."; return }
        action = operation; address = device ? device.address : ""; state = "pending"; deadline = Date.now()+20000
        message = "Working…"
        if (operation === "power") { desired = !adapter.enabled; adapter.enabled = desired }
        else if (operation === "discover") { desired = !adapter.discovering; adapter.discovering = desired }
        else if (device && operation === "pair") {
            promptKind = ""; promptValue = ""; pairingName = device.name; deadline = Date.now()+95000
            pair.command = ["python3",Qt.resolvedUrl("../scripts/bluetooth-pair.py").toString().replace("file://",""),device.dbusPath]
            pair.running = true
            message = "Pairing with " + device.name + "…"
        }
        else if (device && operation === "connect") device.connect()
        else if (device && operation === "disconnect") device.disconnect()
        else if (device && operation === "forget") device.forget()
        else { state = "failure"; message = "Device no longer exists" }
    }
    function cancel() { if (pair.running) pair.write(JSON.stringify({cancel:true})+"\n"); else { var device = devices.find(d => d.address===address); if (device && device.pairing) device.cancelPair(); state = "cancelled"; message = "Cancelled" }; promptKind = "" }
    function respond(accept,value) { if (pair.running) pair.write(JSON.stringify({accept:accept,value:value || ""})+"\n") }
    function retry() { run(action,devices.find(d => d.address===address)) }
    Timer {
        interval: 200; repeat: true; running: root.pending
        onTriggered: {
            var device = root.devices.find(d => d.address===root.address)
            var success = root.adapter && ((root.action === "power" && root.adapter.enabled === root.desired) || (root.action === "discover" && root.adapter.discovering === root.desired))
            if (root.action === "forget") success = !device
            if (device) success = success || (root.action === "pair" && device.paired && !pair.running) || (root.action === "connect" && device.connected) || (root.action === "disconnect" && !device.connected)
            if (success) { root.state = "success"; root.message = "Completed" }
            else if (Date.now() >= root.deadline || !root.adapter) { root.state = "failure"; root.message = "Bluetooth operation timed out or adapter disappeared. Retry or use the native Bluetooth manager." }
        }
    }
    Process {
        id: pair
        stdinEnabled: true
        property bool responded: false
        onStarted: responded = false
        stdout: SplitParser { onRead: line => {
            try {
                var event = JSON.parse(line)
                if (event.event === "prompt") { root.promptKind = event.kind; root.promptValue = event.value }
                else if (event.event === "result") { pair.responded = true; root.promptKind = ""; root.state = event.ok ? "success" : "failure"; root.message = event.message }
                else if (event.event === "error") root.message = event.message
            } catch (error) { root.message = "Invalid pairing response" }
        } }
        stderr: StdioCollector { onStreamFinished: if (text.length) root.message = "Bluetooth pairing: " + text.trim() }
        onExited: (code,status) => { root.promptKind = ""; if (!responded) { root.state = "failure"; root.message = "Pairing helper stopped. Check python-dbus and python-gobject." } }
    }
}
