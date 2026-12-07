import QtQuick
import Quickshell
import Quickshell.Widgets
import Quickshell.Services.SystemTray
import qs.core
import qs.services

Row {
    id: root
    required property var window
    spacing: 6
    Repeater {
        model: SystemTray.items
        delegate: FocusScope {
            id: icon
            required property var modelData
            anchors.verticalCenter: parent.verticalCenter
            implicitWidth: Theme.controlHeight; implicitHeight: Theme.controlHeight
            IconImage { anchors.centerIn: parent; implicitSize: 18; source: icon.modelData.icon }
            Rectangle { anchors.fill: parent; color: "transparent"; border.color: Theme.focusRing; border.width: 2; visible: icon.activeFocus }
            activeFocusOnTab: true
            Accessible.role: Accessible.Button
            Accessible.name: modelData.tooltipTitle || modelData.title || modelData.id || "Tray item"
            function open(menu) {
                if (!menu && !modelData.onlyMenu) modelData.activate()
                else if (modelData.hasMenu) {
                    var p = icon.mapToItem(null, 0, icon.height + 6)
                    modelData.display(root.window, p.x, p.y)
                }
            }
            Keys.onReturnPressed: open(false)
            Keys.onSpacePressed: open(false)
            Keys.onMenuPressed: open(true)
            readonly property string about: (modelData.tooltipTitle || modelData.title || modelData.id || "Tray item")
                + (modelData.tooltipDescription ? "\n" + modelData.tooltipDescription.replace(/<[^>]+>/g, "") : "")
                + "\n" + Theme.t("LEFT CLICK: OPEN   RIGHT CLICK: MENU", "Left click: open, right click: menu")
            HoverHandler {
                cursorShape: Qt.PointingHandCursor
                onHoveredChanged: hovered ? Shell.tip(icon.about, icon, root.window.screen) : Shell.untip(icon.about)
            }
            TapHandler {
                acceptedButtons: Qt.LeftButton | Qt.RightButton
                onTapped: (point, button) => { icon.forceActiveFocus(); icon.open(button === Qt.RightButton) }
            }
        }
    }
}
