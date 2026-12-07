import QtQuick
import Quickshell
import Quickshell.Io
import Quickshell.Wayland
import qs.core
import qs.services
PanelWindow {
    id: win
    property bool needed: false
    visible: needed && !Shell.locked
    screen: Shell.panelScreen
    anchors { top: true; bottom: true; left: true; right: true }
    color: "#66000000"
    exclusionMode: ExclusionMode.Ignore
    WlrLayershell.namespace: "mannco-clock-in"
    WlrLayershell.layer: WlrLayer.Overlay
    WlrLayershell.keyboardFocus: needed ? WlrKeyboardFocus.Exclusive : WlrKeyboardFocus.None
    Process { running: true; command: ["python3", Qt.resolvedUrl("../scripts/clock-in.py").toString().replace("file://","")]; stdout: SplitParser { onRead: line => { win.needed = line === "new"; if (win.needed) skip.forceActiveFocus() } } }
    Rectangle { width: Math.min(560,parent.width-24); height: Math.min(360,parent.height-24); anchors.centerIn: parent; color: Theme.base; border.color: Theme.text; border.width: 4
        Column { anchors { fill: parent; margins: 24 } spacing: 14
            Text { text: Theme.t("EMPLOYEE CLOCK-IN", "Welcome"); font.family: Theme.label; font.pixelSize: 30; color: Theme.text; width: parent.width; wrapMode: Text.Wrap }
            Rectangle { width: parent.width; height: 4; color: Theme.accent }
            Text { text: "1. Open the equipment catalog.\n2. Choose a Department.\n3. Check the Engineer panel when needed."; color: Theme.text; font.pixelSize: 16; width: parent.width; wrapMode: Text.Wrap }
            Button { id: skip; text: Theme.t("CLOCK IN / SKIP", "Continue"); onClicked: win.needed = false; Keys.onEscapePressed: win.needed = false }
        }
    }
}
