import QtQuick
import Quickshell
import Quickshell.Wayland
import qs.core
import qs.services
PanelWindow {
    id: win
    screen: Shell.osdScreen
    PanelLifecycle { id: life; requested: Shell.osdVisible && !Shell.locked }
    visible: life.retained
    anchors.bottom: true
    margins.bottom: 70
    implicitWidth: Math.min(500,screen ? screen.width-24 : 500)
    implicitHeight: 80
    exclusionMode: ExclusionMode.Ignore
    color: "transparent"
    WlrLayershell.layer: WlrLayer.Overlay
    WlrLayershell.keyboardFocus: WlrKeyboardFocus.None
    WlrLayershell.namespace: "mannco-osd"
    Rectangle {
        anchors.fill: parent; color: Theme.base; border.color: Theme.accent; border.width: 3; opacity: life.progress
        Text { anchors { left: parent.left; right: parent.right; top: parent.top; margins: 12 } text: Shell.osdLabel; color: Theme.text; elide: Text.ElideRight; font.family: Theme.plainFont; font.pixelSize: 14 * Theme.textScale }
        Rectangle { anchors { left: parent.left; right: parent.right; bottom: parent.bottom; margins: 12 } height: 10; color: Theme.fill
            Rectangle { width: parent.width * Math.max(0,Math.min(1,Shell.osdValue)); height: parent.height; color: Shell.osdMuted ? Theme.muted : Theme.accent }
        }
    }
}
