import QtQuick
import Quickshell
import Quickshell.Wayland
import qs.core
import qs.services
PanelWindow {
    id: win
    property string label: ""
    visible: label !== "" && !Shell.locked
    anchors { bottom: true; right: true }
    margins { bottom: 60; right: 20 }
    implicitWidth: Math.min(440, screen ? screen.width-40 : 440); implicitHeight: 110
    screen: Shell.osdScreen
    exclusionMode: ExclusionMode.Ignore
    color: Theme.base
    WlrLayershell.layer: WlrLayer.Overlay
    WlrLayershell.keyboardFocus: WlrKeyboardFocus.None
    WlrLayershell.namespace: "mannco-issued"
    Rectangle { anchors.fill: parent; anchors.margins: 5; color: "transparent"; border.color: Theme.accent; border.width: 4
        Column { anchors.centerIn: parent; width: parent.width-24; spacing: 4
            Text { text: Theme.t("ISSUED", "Launch requested"); font.family: Theme.label; font.pixelSize: 30; color: Theme.text }
            Text { text: win.label; width: parent.width; elide: Text.ElideRight; color: Theme.text; font.pixelSize: 13 }
        }
    }
    Timer { id: stamp; interval: 1100; onTriggered: win.label = "" }
    Connections { target: Shell; function onIssued(label) { win.label = label; stamp.restart() } }
}
