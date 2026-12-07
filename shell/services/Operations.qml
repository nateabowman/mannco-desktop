pragma Singleton
import QtQuick
import Quickshell
import Quickshell.Io

Singleton {
    id: root
    property string state: "idle"
    property string label: ""
    property string message: ""
    property var lastArguments: []
    property var queue: []
    property bool timedOut: false
    readonly property bool pending: state === "pending"
    signal completed(string label, bool success)
    function run(name, args) {
        if (!args.length) return false
        if (pending || worker.running) {
            // Keep the last slider value; preserve the order of deliberate clicks.
            if (name === "Brightness") queue = queue.filter(job => job.name !== name)
            if (queue.length >= 32) return false
            queue = queue.concat([{name:name,args:args.slice()}])
            return true
        }
        label = name; lastArguments = args.slice(); state = "pending"; message = ""
        timedOut = false
        worker.command = args
        worker.running = true
        timeout.restart()
        return true
    }
    function pump() {
        if (pending || worker.running || !queue.length) return
        var job = queue[0]; queue = queue.slice(1)
        run(job.name,job.args)
    }
    function fail(name, detail) { label = name; state = "failure"; message = detail; completed(name,false) }
    function retry() { return run(label,lastArguments) }
    function cancel() { queue = []; if (worker.running) { worker.running = false; state = "cancelled"; message = "Cancelled" } }
    Timer { id: timeout; interval: 15000; onTriggered: { root.timedOut = true; if (worker.running) worker.signal(9); else { root.fail(root.label,"Could not start the command. Check that its application is installed."); root.pump() } } }
    Process {
        id: worker
        property string output: ""
        property string errors: ""
        onStarted: { output = ""; errors = "" }
        stdout: StdioCollector { onStreamFinished: worker.output = text.trim() }
        stderr: StdioCollector { onStreamFinished: worker.errors = text.trim() }
        onExited: (code,status) => {
            timeout.stop()
            if (root.state === "cancelled") return
            root.state = !root.timedOut && code === 0 && status === 0 ? "success" : "failure"
            root.message = root.timedOut ? "The command timed out. Try again." : worker.errors || (root.state === "failure" ? worker.output : "") || (root.state === "success" ? "Completed" : "Command failed ("+code+")")
            root.completed(root.label,root.state === "success")
            Qt.callLater(root.pump)
        }
    }
}
