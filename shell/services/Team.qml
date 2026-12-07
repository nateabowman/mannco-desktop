pragma Singleton
import Quickshell
import Quickshell.Io
import QtQuick
Singleton {
    id: root
    property var state: null
    property string error: ""
    property bool ready: false
    readonly property string team: state ? state.team : "neutral"
    readonly property double rotationStart: state ? state.rotation_start * 1000 : 0
    Process {
        running: true
        command: ["python3",Qt.resolvedUrl("../scripts/team-state.py").toString().replace("file://", "")]
        stdinEnabled: true
        onExited: (code,status) => { if (code !== 0) { root.ready=true; root.error="Team state helper unavailable ("+code+")" } }
        onStarted: write(JSON.stringify({action:"read"})+"\n")
        stdout: SplitParser { onRead: line => { try { var reply=JSON.parse(line); root.ready=true; root.state=reply.state || null; root.error=reply.ok ? (root.state ? "" : "No boot team selected") : reply.error } catch(e) { root.error=String(e) } } }
    }
}
