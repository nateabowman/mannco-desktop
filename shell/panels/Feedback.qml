import QtQuick
import Quickshell
import Quickshell.Wayland
import qs.core
import qs.services

PanelWindow {
    id: win
    property bool showing: false
    property bool failed: false
    property string heading: ""
    property string detail: ""
    screen: Shell.panelScreen
    visible: showing && !Shell.locked
    anchors { bottom: true; right: true }
    margins { bottom: 56; right: 16 }
    implicitWidth: Math.min(480 * Theme.textScale,screen ? screen.width - 32 : 480)
    implicitHeight: body.implicitHeight + 24
    exclusionMode: ExclusionMode.Ignore
    color: Theme.base
    mask: Region {}
    WlrLayershell.layer: WlrLayer.Overlay
    WlrLayershell.keyboardFocus: WlrKeyboardFocus.None
    WlrLayershell.namespace: "mannco-feedback"
    Rectangle { anchors.fill: parent; color: "transparent"; border.width: 2; border.color: win.failed ? Theme.error : Theme.teal }
    Column {
        id: body
        anchors { left: parent.left; right: parent.right; top: parent.top; margins: 12 }
        spacing: 6
        Label { text: win.heading; color: win.failed ? Theme.error : Theme.textPrimary }
        Text { width: parent.width; text: win.detail; wrapMode: Text.WordWrap; maximumLineCount: 5; elide: Text.ElideRight; textFormat: Text.PlainText; color: Theme.textPrimary; font.family: Theme.plainFont; font.pixelSize: Theme.bodySize }
    }
    function show(label,message,failure) { heading = label; detail = message; failed = failure; showing = true; dismiss.interval = failure ? 10000 : 2500; dismiss.restart() }
    Timer { id: dismiss; onTriggered: win.showing = false }
    Connections { target: Operations; function onCompleted(label,success) { win.show(label,Operations.message,!success) } }
    Connections { target: Preferences; function onCompleted(action,success) { if (!success) win.show("Preferences",Preferences.status,true) } }
    Connections { target: Clipboard; function onFailed(message) { win.show("Clipboard",message,true) } }
}
