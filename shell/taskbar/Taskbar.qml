import QtQuick
import Quickshell
import Quickshell.Hyprland
import Quickshell.Wayland
import Quickshell.Widgets
import qs.core
import qs.services
import "../services/WindowGroups.js" as WindowGroups

PanelWindow {
    id: bar
    anchors { top: Preferences.panels.taskbarPosition === "top"; bottom: Preferences.panels.taskbarPosition === "bottom"; left: true; right: true }
    margins.top: anchors.top ? Theme.barHeight : 0
    implicitHeight: hiding ? 3 : Math.max(Preferences.panels.taskbarSize,Theme.controlHeight+8)
    property bool hovered: false
    readonly property bool hiding: Preferences.panels.autoHide && !hovered && !Shell.barsRaised && Shell.open !== "windowmenu"
    readonly property var monitor: Hyprland.monitors.values.find(m => screen && m.name === screen.name)
    visible: Preferences.panels.monitorPolicy !== "primary" || (screen && Quickshell.screens[0] && screen.name === Quickshell.screens[0].name)
    readonly property var groups: WindowGroups.group(Windows.list,Preferences.panels.pins,Preferences.panels.monitorPolicy === "current" && monitor ? monitor.id : null)
    color: Theme.panel
    WlrLayershell.namespace: "mannco-taskbar"
    WlrLayershell.layer: WlrLayer.Top
    exclusionMode: Preferences.panels.autoHide ? ExclusionMode.Ignore : ExclusionMode.Auto
    HoverHandler { onHoveredChanged: bar.hovered = hovered }
    Flickable {
        id: tasks
        anchors { fill: parent; margins: 4 }
        contentWidth: row.implicitWidth; contentHeight: height; clip: true
        flickableDirection: Flickable.HorizontalFlick; boundsBehavior: Flickable.StopAtBounds
      Row {
        id: row
        height: tasks.height
        spacing: 4; visible: !bar.hiding
        Button { text: "Overview"; implicitHeight: parent.height; onClicked: Shell.toggle("overview",bar.screen) }
        Repeater {
            model: bar.groups
            FocusScope {
                id: tab
                required property var modelData
                readonly property var entry: DesktopEntries.heuristicLookup(modelData.id)
                width: Math.max(40,Math.min(190,(bar.width-120)/Math.max(1,bar.groups.length)-4)); height: row.height
                onActiveFocusChanged: if (activeFocus) { if (x < tasks.contentX) tasks.contentX=x; else if (x+width > tasks.contentX+tasks.width) tasks.contentX=x+width-tasks.width }
                activeFocusOnTab: true
                Accessible.role: Accessible.Button
                Accessible.name: (entry ? entry.name : modelData.id) + ", " + modelData.windows.length + " windows"
                function openMenu() { Shell.windowGroup = modelData.id; Shell.windowAddress = modelData.windows.length ? modelData.windows[0].address : ""; Shell.toggle("windowmenu",bar.screen) }
                function activate() {
                    if (modelData.windows.length === 1) Windows.act("toggle",modelData.windows[0].address)
                    else if (modelData.windows.length>1) openMenu()
                    else if (entry) Shell.launch(entry)
                    else Operations.fail("Open application","No launcher was found for " + modelData.id + ". Right-click to unpin it.")
                }
                Keys.onReturnPressed: activate()
                Keys.onSpacePressed: activate()
                Keys.onMenuPressed: openMenu()
                Rectangle { anchors.fill: parent; radius: 0; color: tab.modelData.active ? Theme.fill : hover.hovered ? Theme.surfaceRaised : "transparent"; border.color: tab.activeFocus ? Theme.focusRing : Theme.border; border.width: tab.activeFocus ? 2 : 1; opacity: tab.modelData.minimized ? 0.6 : 1 }
                IconImage { id: icon; anchors { left: parent.left; leftMargin: 6; verticalCenter: parent.verticalCenter } implicitSize: 20; source: tab.entry && tab.entry.icon ? Quickshell.iconPath(tab.entry.icon,"application-x-executable") : Qt.resolvedUrl("../assets/equipment.svg") }
                Text { anchors { left: icon.right; leftMargin: 6; right: parent.right; rightMargin: 6; verticalCenter: parent.verticalCenter } visible: tab.width>80; text: (tab.entry ? tab.entry.name : tab.modelData.id) + (tab.modelData.windows.length>1 ? " ("+tab.modelData.windows.length+")" : ""); elide: Text.ElideRight; color: Theme.textPrimary; font.family: Theme.plainFont; font.pixelSize: Theme.secondarySize }
                Rectangle { anchors { bottom: parent.bottom; horizontalCenter: parent.horizontalCenter } height: 2; width: parent.width-12; color: tab.modelData.attention ? Theme.warning : tab.modelData.active ? Theme.interaction : Theme.textSecondary; visible: tab.modelData.windows.length>0 }
                HoverHandler { id: hover; cursorShape: Qt.PointingHandCursor; onHoveredChanged: if (hovered) Shell.tip((tab.entry ? tab.entry.name : tab.modelData.id)+"\nRight-click for windows, previews and pinning",tab,bar.screen,Preferences.panels.taskbarPosition === "bottom" ? "bottom" : "taskbar-top"); else Shell.untip((tab.entry ? tab.entry.name : tab.modelData.id)+"\nRight-click for windows, previews and pinning") }
                TapHandler { acceptedButtons: Qt.LeftButton | Qt.RightButton; onTapped: (point,button) => { tab.forceActiveFocus(); if (button === Qt.RightButton) tab.openMenu(); else tab.activate() } }
            }
        }
    }
    }
}
