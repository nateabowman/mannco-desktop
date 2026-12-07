import QtQuick
import QtQuick.Controls as Controls
import Quickshell
import Quickshell.Hyprland
import Quickshell.Wayland
import Quickshell.Widgets
import qs.core
import qs.services
Board {
    id: win
    panelName: "switcher"
    title: "Windows and workspaces"
    scrollable: false
    property int current: 0
    property int destination: 1
    readonly property var selected: Windows.list[current] || null
    function focusWindow() { if (selected && Windows.act("focus",selected.address)) Shell.close() }
    onKeyPressed: event => {
        if (event.key === Qt.Key_Down) { current = Math.min(current+grid.columns,Windows.list.length-1); event.accepted = true }
        else if (event.key === Qt.Key_Up) { current = Math.max(0,current-grid.columns); event.accepted = true }
        else if (event.key === Qt.Key_Right) { current=Math.min(current+1,Windows.list.length-1); event.accepted=true }
        else if (event.key === Qt.Key_Left) { current=Math.max(0,current-1); event.accepted=true }
        else if (event.key === Qt.Key_Return) { focusWindow(); event.accepted=true }
        else if (event.key === Qt.Key_M && selected) { Windows.act("workspace",selected.address,String(destination)); event.accepted=true }
    }
    onShownChanged: if (shown) current=0
    toolbar: Component { Column { id: navigation; spacing: 8
        readonly property bool small: width < 760 * Theme.textScale || win.height < 560 * Theme.textScale
        Flow { width: parent.width; spacing: 8; visible: navigation.small
            Controls.ComboBox {
                implicitWidth: 150*Theme.textScale; implicitHeight: Theme.controlHeight; model: Array.from({length:10},(_,i)=>"Workspace "+(i+1))
                currentIndex: Hyprland.focusedWorkspace ? Math.max(0,Hyprland.focusedWorkspace.id-1) : 0
                onActivated: Windows.dispatch("hl.dsp.focus({ workspace = " + (currentIndex+1) + " })")
                Accessible.name: "Switch workspace"
                palette.button: Theme.surfaceRaised; palette.buttonText: Theme.text; palette.text: Theme.text; palette.base: Theme.surface
            }
            Controls.ComboBox {
                implicitWidth: 150*Theme.textScale; implicitHeight: Theme.controlHeight; model: Array.from({length:10},(_,i)=>"Move to "+(i+1))
                currentIndex: win.destination-1; onActivated: win.destination=currentIndex+1; Accessible.name: "Destination workspace"
                palette.button: Theme.surfaceRaised; palette.buttonText: Theme.text; palette.text: Theme.text; palette.base: Theme.surface
            }
        }
        Flow { width: parent.width; spacing: 4; visible: !navigation.small
            Repeater { model: 10; Button { required property int index; text: String(index+1); checked: Hyprland.focusedWorkspace && Hyprland.focusedWorkspace.id === index+1; Accessible.name: "Switch workspace " + (index+1); onClicked: Windows.dispatch("hl.dsp.focus({ workspace = " + (index+1) + " })") } }
        }
        Flow { width: parent.width; spacing: 4; visible: !navigation.small
            Label { text: "Move to"; height: Theme.controlHeight; verticalAlignment: Text.AlignVCenter }
            Repeater { model: 10; Button { required property int index; text: String(index+1); checked: win.destination === index+1; Accessible.name: "Destination workspace " + (index+1); onClicked: win.destination=index+1 } }
        }
        Text { width: parent.width; text: win.selected ? win.selected.title : "No open windows"; color: Theme.text; elide: Text.ElideRight; font.pixelSize: Theme.bodySize }
        Flickable { width: parent.width; height: Theme.controlHeight; contentWidth: actions.implicitWidth; clip: true; boundsBehavior: Flickable.StopAtBounds; flickableDirection: Flickable.HorizontalFlick
          Row { id: actions; spacing: 4
            Button { text: "Open window"; enabled: !!win.selected; onClicked: win.focusWindow() }
            Button { text: win.selected && win.selected.minimized ? "Restore" : "Minimize"; enabled: !!win.selected; onClicked: Windows.act(win.selected.minimized ? "restore" : "minimize",win.selected.address) }
            Button { text: "Maximize / restore"; enabled: !!win.selected; onClicked: Windows.act("maximize",win.selected.address) }
            Button { text: "Move to workspace " + win.destination; enabled: !!win.selected; onClicked: Windows.act("workspace",win.selected.address,String(win.destination)) }
            Button { text: "Close window"; destructive: true; enabled: !!win.selected; onClicked: Windows.act("close",win.selected.address) }
          }
        }
    } }
    GridView {
        id: grid
        width: parent.width; height: Math.max(60,win.contentAreaHeight)
        readonly property int columns: Math.max(1,Math.floor(width/(260*Theme.textScale)))
        cellWidth: width/columns; cellHeight: win.contentAreaHeight < 180*Theme.textScale ? Theme.controlHeight+16 : 200*Theme.textScale
        model: win.shown ? Windows.list : []
        currentIndex: win.current; clip: true; cacheBuffer: 0
        onCurrentIndexChanged: positionViewAtIndex(currentIndex,GridView.Contain)
        Controls.ScrollBar.vertical: Controls.ScrollBar { policy: Controls.ScrollBar.AsNeeded }
        delegate: Item {
            id: card
            required property var modelData
            required property int index
            width: grid.cellWidth-10; height: grid.cellHeight-10
            readonly property bool inView: y+height >= grid.contentY && y < grid.contentY+grid.height
            Rectangle { anchors.fill: parent; color: Theme.surfaceRaised; border.width: index === win.current ? 2 : 1; border.color: index === win.current ? Theme.focusRing : Theme.border; radius: 3 }
            ScreencopyView {
                anchors { top: parent.top; left: parent.left; right: parent.right; bottom: caption.top; margins: 8 }
                readonly property var toplevel: Hyprland.toplevels.values.find(t => "0x"+t.address === card.modelData.address)
                captureSource: win.shown && card.inView && visible && toplevel ? toplevel.wayland : null
                visible: win.contentAreaHeight >= 180*Theme.textScale
                live: win.shown && card.inView && visible
                constraintSize: Qt.size(width,height)
            }
            Button { id: caption; anchors { bottom: parent.bottom; left: parent.left; right: parent.right; margins: 8 } text: card.modelData.title + " / " + (card.modelData.minimized ? "Minimized" : "Workspace " + card.modelData.ws); checked: win.current === card.index; onClicked: win.current=card.index }
            TapHandler { onTapped: win.current=card.index }
        }
    }
}
