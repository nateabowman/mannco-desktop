import QtQuick
import Quickshell
import Quickshell.Wayland
import qs.core
import qs.services

// Right-hand panel listing every notice still on record.
PanelWindow {
    id: win
    readonly property bool shown: Shell.open === "notifications"
    visible: lifecycle.retained
    screen: Shell.panelScreen
    PanelLifecycle { id: lifecycle; requested: win.shown && !Shell.locked }
    anchors { top: true; bottom: true; left: true; right: true }
    exclusionMode: ExclusionMode.Ignore
    color: "transparent"
    WlrLayershell.layer: WlrLayer.Overlay
    WlrLayershell.namespace: "mannco-panel"
    WlrLayershell.keyboardFocus: lifecycle.interactive ? WlrKeyboardFocus.Exclusive : WlrKeyboardFocus.None
    onShownChanged: if (shown) { burst.fire(); panel.forceActiveFocus() }

    Rectangle {
        anchors.fill: parent
        enabled: lifecycle.interactive
        opacity: lifecycle.progress
        color: Qt.rgba(0.02, 0.03, 0.04, 0.28)
        TapHandler { onTapped: point => { var p = point.position; if (p.x < panel.x || p.x > panel.x + panel.width || p.y < panel.y || p.y > panel.y + panel.height) Shell.close() } }
    }

    Item {
        id: panel
        width: Math.min(440 * Theme.textScale, Math.max(240, win.width - 20))
        // pinned to the right edge; the slide-in only offsets it, so it can never rest in the wrong place
        anchors { top: parent.top; bottom: parent.bottom; right: parent.right; topMargin: 10; bottomMargin: 10; rightMargin: 10 }
        enabled: lifecycle.interactive
        opacity: lifecycle.progress
        transform: Translate { x: Theme.fullMotion ? 1 * (panel.width + 20) * (1 - lifecycle.progress) : 0 }
        focus: true
        Keys.onEscapePressed: Shell.close()

        Chamfer { anchors.fill: parent; cut: 14; tr: false; br: false; fillColor: Theme.panelSolid }
        Backdrop { role: "panel_history"; anchors { left: parent.left; right: parent.right; top: parent.top; margins: 1; leftMargin: 15 } height: 150 }
        StaticBurst { id: burst; anchors.fill: parent; anchors.margins: 1; anchors.leftMargin: 15 }
        TapHandler { }

        Column {
            id: head
            anchors { left: parent.left; right: parent.right; top: parent.top; margins: 20 }
            spacing: 8
            Text { text: Theme.t("DISPATCH LOG", "Notifications"); color: Theme.white; font.family: Theme.label; font.pixelSize: Math.round(16 * Theme.textScale) }
            DecodeText { target: Notifs.history.values.length + " notifications"; color: Theme.muted }
            Flow {
                width: parent.width; spacing: 8
                Button { text: "Do not disturb"; checked: Notifs.dnd; onClicked: Notifs.dnd = !Notifs.dnd }
                Button { text: "Clear all"; onClicked: Notifs.clearAll() }
            }
        }

        ListView {
            id: list
            anchors { left: parent.left; right: parent.right; top: head.bottom; bottom: parent.bottom; margins: 20; topMargin: 10 }
            clip: true
            spacing: 8
            model: Notifs.history
            verticalLayoutDirection: ListView.TopToBottom
            delegate: NotifCard { required property var modelData; n: modelData; popup: false; width: list.width }
        }
        Image {
            anchors.centerIn: list
            anchors.verticalCenterOffset: -60
            visible: list.count === 0 && !Theme.stealth && status === Image.Ready
            width: 150; height: 150
            source: Assets.ui("spray")
            fillMode: Image.PreserveAspectFit
            opacity: 0.35
        }
        Label {
            anchors.centerIn: list
            visible: list.count === 0
            text: Theme.t("NO NOTICES", "No notifications")
            color: Theme.faint
        }
    }
}
