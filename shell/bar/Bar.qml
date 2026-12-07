import QtQuick
import Quickshell
import Quickshell.Wayland
import Quickshell.Hyprland
import Quickshell.Services.UPower
import qs.core
import qs.services
PanelWindow {
    id: bar
    anchors { top: true; left: true; right: true }
    implicitHeight: Theme.barHeight + (overflow ? overflowChoices.implicitHeight+16 : 0)
    exclusiveZone: Theme.barHeight
    color: Theme.base
    property bool overflow: false
    readonly property bool narrow: width < 1000 * Theme.textScale
    readonly property int battery: UPower.displayDevice && UPower.displayDevice.isPresent ? Math.round(UPower.displayDevice.percentage * 100) : -1
    WlrLayershell.namespace: "mannco-bar"
    WlrLayershell.layer: WlrLayer.Top
    SystemClock { id: clock; precision: SystemClock.Seconds }
    Rectangle { anchors { left: parent.left; right: parent.right; bottom: parent.bottom } height: 4; color: Theme.accent }
    Rectangle { visible: bar.overflow; anchors { right: parent.right; top: parent.top; topMargin: Theme.barHeight } width: Math.min(340,bar.width); height: overflowChoices.implicitHeight+16; color: Theme.surface; border.color: Theme.border
        Column { id: overflowChoices; anchors { left: parent.left; right: parent.right; top: parent.top; margins: 8 } spacing: 4
            Repeater { model: [{name:"Windows",panel:"overview"},{name:"Settings",panel:"control"},{name:"Notifications",panel:"notifications"},{name:"Session",panel:"session"}]
                Button { required property var modelData; width: parent.width; text: modelData.name; onClicked: { bar.overflow=false; Shell.toggle(modelData.panel,bar.screen) } }
            }
        }
    }
    Row { id: left; anchors { left: parent.left; leftMargin: 6; top: parent.top; topMargin: 5 } spacing: 4
        Button { text: "Apps"; implicitHeight: Theme.controlHeight; onClicked: Shell.toggle("launcher",bar.screen) }
        Repeater { model: bar.narrow ? 0 : 6
            Button { required property int index; text: String(index+1); implicitWidth: Theme.controlHeight; implicitHeight: Theme.controlHeight; checked: Hyprland.focusedWorkspace && Hyprland.focusedWorkspace.id === index+1; Accessible.name: "Workspace " + (index+1); onClicked: Windows.dispatch("hl.dsp.focus({ workspace = " + (index+1) + " })") }
        }
        Button { visible: !bar.narrow; text: "Windows"; implicitHeight: Theme.controlHeight; onClicked: Shell.toggle("overview",bar.screen) }
    }
    Row { id: right; anchors { right: parent.right; rightMargin: 6; top: parent.top; topMargin: 5 } spacing: 4
        Button { visible: bar.narrow; text: "Menu"; onClicked: bar.overflow=!bar.overflow }
        Flickable { visible: tray.implicitWidth > 0; width: Math.min(tray.implicitWidth,bar.width > 850 ? 160 : 60); height: Theme.barHeight-10; contentWidth: tray.implicitWidth; contentHeight: height; clip: true; flickableDirection: Flickable.HorizontalFlick; boundsBehavior: Flickable.StopAtBounds
            Tray { id: tray; window: bar; anchors { top: parent.top; topMargin: 5 } }
        }
        Button { visible: bar.battery >= 0 && bar.width > 600; text: "Battery " + bar.battery + "%"; implicitHeight: Theme.controlHeight; Accessible.name: "Battery " + bar.battery + " percent"; onClicked: Shell.toggle("engineer",bar.screen) }
        Button { visible: bar.width > 1800; text: "CPU " + Sys.reading("cpu","%"); implicitHeight: Theme.controlHeight; onClicked: Shell.toggle("engineer",bar.screen) }
        Button { visible: !bar.narrow; text: "Notifications"; implicitHeight: Theme.controlHeight; onClicked: Shell.toggle("notifications",bar.screen) }
        Button { visible: !bar.narrow; text: "Settings"; implicitHeight: Theme.controlHeight; onClicked: Shell.toggle("control",bar.screen) }
        Button { visible: !bar.narrow; text: "Session"; implicitHeight: Theme.controlHeight; onClicked: Shell.toggle("session",bar.screen) }
        Button { text: Qt.formatDateTime(clock.date,"HH:mm"); implicitHeight: Theme.controlHeight; onClicked: Shell.toggle("clock",bar.screen) }
    }
    Row {
        anchors { left: left.right; right: right.left; leftMargin: 12; rightMargin: 12; top: parent.top; topMargin: 5 }
        spacing: 4
        visible: width > 220 && Windows.active !== null
        Button { width: Math.max(40,parent.width - 3 * Theme.controlHeight - 12); text: Windows.active ? Windows.active.title : ""; implicitHeight: Theme.controlHeight; Accessible.name: "Active window menu"; onClicked: { if (Windows.active) { Shell.windowGroup = Windows.active.cls.toLowerCase(); Shell.toggle("windowmenu",bar.screen) } } }
        Button { text: "−"; implicitWidth: Theme.controlHeight; implicitHeight: Theme.controlHeight; Accessible.name: "Minimize active window"; onClicked: Windows.act("minimize",Windows.active.address) }
        Button { text: "□"; implicitWidth: Theme.controlHeight; implicitHeight: Theme.controlHeight; Accessible.name: "Maximize or restore active window"; onClicked: Windows.act("maximize",Windows.active.address) }
        Button { text: "×"; implicitWidth: Theme.controlHeight; implicitHeight: Theme.controlHeight; Accessible.name: "Close active window"; destructive: true; onClicked: Windows.act("close",Windows.active.address) }
    }
}
