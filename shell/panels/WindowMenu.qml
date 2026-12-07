import QtQuick
import Quickshell
import Quickshell.Wayland
import Quickshell.Hyprland
import Quickshell.Widgets
import qs.core
import qs.services
PanelWindow {
    id: win
    readonly property bool shown: Shell.open === "windowmenu"
    screen: Shell.panelScreen
    anchors { top: true; bottom: true; left: true; right: true }
    color: "transparent"; exclusionMode: ExclusionMode.Ignore
    visible: life.retained
    WlrLayershell.layer: WlrLayer.Overlay
    WlrLayershell.keyboardFocus: life.interactive ? WlrKeyboardFocus.Exclusive : WlrKeyboardFocus.None
    WlrLayershell.namespace: "mannco-windowmenu"
    PanelLifecycle { id: life; requested: win.shown && !Shell.locked }
    readonly property var windows: Windows.list.filter(w => w.cls.toLowerCase() === Shell.windowGroup)
    Rectangle { anchors.fill: parent; color: "#44000000"; opacity: life.progress; enabled: life.interactive; TapHandler { onTapped: point => { var p = point.position; if (p.x < surface.x || p.x > surface.x + surface.width || p.y < surface.y || p.y > surface.y + surface.height) Shell.close() } } }
    Rectangle {
        id: surface
        width: Math.min(640,win.width-24); height: Math.min(body.implicitHeight+40,win.height-24)
        anchors.centerIn: parent; color: Theme.surface; border.color: Theme.border; opacity: life.progress; enabled: life.interactive
        focus: true; Keys.onEscapePressed: Shell.close(); TapHandler {}
        Flickable {
            anchors.fill: parent; anchors.margins: 20; clip: true; contentHeight: body.implicitHeight
            Column {
                id: body; width: parent.width; spacing: 8
                Text { text: Shell.windowGroup; font.pixelSize: Theme.bodySize; color: Theme.textPrimary }
                Button {
                    text: Preferences.panels.pins.indexOf(Shell.windowGroup)>=0 ? "Unpin application" : "Pin application"
                    onClicked: { var pins = Preferences.panels.pins.slice(); var index = pins.indexOf(Shell.windowGroup); if (index>=0) pins.splice(index,1); else pins.push(Shell.windowGroup); Preferences.set("panels","pins",pins) }
                }
                Repeater {
                    model: win.windows
                    Column {
                        required property var modelData
                        width: body.width; spacing: 6
                        Button { width: parent.width; text: modelData.title + (modelData.minimized ? " · minimized" : ""); onClicked: { Shell.windowAddress = modelData.address; Windows.act("focus",modelData.address); Shell.close() } }
                        ScreencopyView {
                            width: parent.width; height: 120
                            readonly property var toplevel: Hyprland.toplevels.values.find(t => "0x"+t.address===modelData.address)
                            captureSource: win.shown && toplevel ? toplevel.wayland : null
                            live: win.shown
                            constraintSize: Qt.size(width,height)
                        }
                        Flow {
                            width: parent.width; spacing: 6
                            Button { text: modelData.minimized ? "Restore" : "Minimize"; onClicked: Windows.act(modelData.minimized ? "restore" : "minimize",modelData.address) }
                            Button { text: "Maximize / restore"; onClicked: Windows.act("maximize",modelData.address) }
                            Button { text: "Move to workspace 1"; onClicked: Windows.act("workspace",modelData.address,"1") }
                            Button { text: "Close window"; destructive: true; onClicked: Windows.act("close",modelData.address) }
                        }
                    }
                }
                StatusView { width: parent.width; visible: !win.windows.length; message: "Application is pinned but has no windows" }
                Button { text: "Close menu"; onClicked: Shell.close() }
            }
        }
    }
}
