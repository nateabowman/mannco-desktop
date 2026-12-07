pragma Singleton
import Quickshell
import Quickshell.Io
import QtQuick
Singleton {
    id: root
    property var sample: ({})
    property double received: 0
    property double now: Date.now()
    readonly property bool stale: !received || now - received > 8000
    readonly property int cpu: sample.cpu === null || sample.cpu === undefined ? -1 : sample.cpu
    readonly property int mem: sample.mem === null || sample.mem === undefined ? -1 : sample.mem
    readonly property int gpu: sample.gpu === null || sample.gpu === undefined ? -1 : sample.gpu
    readonly property string netType: sample.network && sample.network.length ? "connected" : "none"
    readonly property string netName: sample.network ? sample.network.join(", ") : ""
    readonly property string shownNet: netName
    property var cpuHist: []
    property var memHist: []
    function alias(kind, name, index) { return name }
    function reading(key, suffix) { return stale ? "Stale / unavailable" : sample[key] === null || sample[key] === undefined ? "Unavailable" : sample[key] + (suffix || "") }
    Timer { interval: 1000; running: true; repeat: true; onTriggered: root.now = Date.now() }
    Process {
        running: true
        command: ["python3", Qt.resolvedUrl("../scripts/telemetry.py").toString().replace("file://", "")]
        stdout: SplitParser { onRead: line => { try { root.sample = JSON.parse(line); root.received = Date.now(); root.cpuHist = root.cpuHist.slice(-29).concat([Math.max(0,root.cpu)]); root.memHist = root.memHist.slice(-29).concat([Math.max(0,root.mem)]) } catch(e) {} } }
    }
}
