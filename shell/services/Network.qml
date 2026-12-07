pragma Singleton
import QtQuick
import Quickshell
import Quickshell.Io

Singleton {
    id: root
    property bool active: false
    property bool wifiOn: false
    property var networks: []
    property var saved: []
    property string state: "idle"
    property string message: ""
    property var job: null
    property var lastRequest: null
    readonly property bool pending: state === "pending"
    function run(request) {
        if (pending) return false
        state = "pending"; message = ""; lastRequest = request.action === "connect" ? {action:"query"} : request
        job = task.createObject(root,{request:request})
        job.running = true
        return true
    }
    function refresh() { if (!pending) run({action:"query"}) }
    function cancel() { if (job) { state = "cancelled"; message = "Cancelled"; job.running = false } }
    function retry() { if (lastRequest) run(lastRequest) }
    onActiveChanged: if (active) refresh()
    Timer { interval: 10000; running: root.active; repeat: true; onTriggered: root.refresh() }
    Component {
        id: task
        Process {
            id: process
            property var request
            property bool responded: false
            command: ["python3",Qt.resolvedUrl("../scripts/network.py").toString().replace("file://","")]
            stdinEnabled: true
            onStarted: { write(JSON.stringify(request)+"\n"); request = {action:request.action} }
            stdout: StdioCollector {
                onStreamFinished: {
                    if (root.job !== process || root.state === "cancelled") return
                    try {
                        var result = JSON.parse(text)
                        process.responded = true
                        root.state = result.ok ? "success" : "failure"
                        root.message = result.message || "Updated"
                        if (result.networks) { root.networks = result.networks; root.saved = result.saved; root.wifiOn = result.wifiOn }
                    } catch (error) { root.state = "failure"; root.message = "Network worker failed. Check python3 and nmcli." }
                }
            }
            onExited: (code,status) => {
                var action = request.action
                if (root.job === process) {
                    if (!responded && root.state !== "cancelled") { root.state = "failure"; root.message = "Network worker stopped ("+code+")" }
                    root.job = null
                    if (responded && root.state === "success" && action !== "query") Qt.callLater(root.refresh)
                }
                destroy()
            }
        }
    }
}
