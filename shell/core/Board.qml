import QtQuick
import QtQuick.Controls as Controls
import Quickshell
import Quickshell.Wayland
import qs.core
import qs.services
PanelWindow {
    id: win
    signal keyPressed(var event)
    property string panelName: ""
    property string title: ""
    property real panelWidth: panelName === "control" ? 800 : panelName === "switcher" ? 1100 : panelName === "notifications" ? 480 : panelName === "clock" ? 420 : 700
    property real panelHeight: panelName === "control" ? 680 : panelName === "switcher" ? 720 : panelName === "notifications" ? 620 : panelName === "clock" ? 480 : 680
    property bool scrollable: true
    readonly property real contentAreaHeight: scroll.height
    property Component toolbar: null
    function reveal(item) { var y = item.mapToItem(scroll.contentItem,0,0).y; scroll.contentY = Math.max(0,Math.min(y-12,scroll.contentHeight-scroll.height)) }
    default property alias contents: column.data
    readonly property bool shown: Shell.open === panelName
    screen: Shell.panelScreen
    visible: life.retained
    anchors { top: true; bottom: true; left: true; right: true }
    exclusionMode: ExclusionMode.Ignore
    color: "transparent"
    WlrLayershell.layer: WlrLayer.Overlay
    WlrLayershell.namespace: "mannco-panel"
    WlrLayershell.keyboardFocus: life.interactive ? WlrKeyboardFocus.Exclusive : WlrKeyboardFocus.None
    PanelLifecycle { id: life; requested: win.shown && !Shell.locked }
    Connections { target: win; function onShownChanged() { if (win.shown) surface.forceActiveFocus() } }
    Rectangle { anchors.fill: parent; color: "#66000000"; opacity: life.progress; enabled: life.interactive; TapHandler { onTapped: point => { var p = point.position; if (p.x < surface.x || p.x > surface.x + surface.width || p.y < surface.y || p.y > surface.y + surface.height) Shell.close() } } }
    Rectangle {
        id: surface
        clip: true
        width: Math.min(panelWidth * Theme.textScale, win.width - 24)
        height: Math.min(panelHeight * Theme.textScale, win.height - 24)
        anchors.centerIn: parent
        color: Theme.surface; border.color: Theme.text; border.width: 1
        enabled: life.interactive; opacity: life.progress
        focus: true; Keys.onEscapePressed: Shell.close()
        Keys.onPressed: event => win.keyPressed(event)
        TapHandler {}
        BorderImage { anchors.fill: parent; source: Assets.role(Team.team+"-scoreboard") || Assets.role("scoreboard"); border { left: 24; right: 24; top: 24; bottom: 24 } opacity: 0.16; visible: !Theme.stealth }
        Row {
            id: header
            anchors { left: parent.left; right: parent.right; top: parent.top; margins: 20 }
            Text { width: parent.width - closer.width; text: win.title; color: Theme.text; font.family: Theme.label; font.pixelSize: 24 * Theme.textScale; wrapMode: Text.Wrap }
            Button { id: closer; text: "Close"; onClicked: Shell.close() }
        }
        Loader { id: tools; anchors { top: header.bottom; left: parent.left; right: parent.right; margins: 20; topMargin: 12 } sourceComponent: win.toolbar; height: item ? item.implicitHeight : 0 }
        Rectangle { id: rule; anchors { top: tools.bottom; left: parent.left; right: parent.right; margins: 20; topMargin: 12 } height: 2; color: Theme.accent }
        Flickable {
            id: scroll
            anchors { top: rule.bottom; left: parent.left; right: parent.right; bottom: parent.bottom; margins: 20; topMargin: 12 }
            contentHeight: column.implicitHeight; clip: true; interactive: win.scrollable
            boundsBehavior: Flickable.StopAtBounds
            Controls.ScrollBar.vertical: Controls.ScrollBar { policy: Controls.ScrollBar.AsNeeded; active: true }
            Column {
                id: column; width: parent.width - 14; spacing: 12
            }
        }
    }
}
