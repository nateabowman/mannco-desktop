import QtQuick
import qs.core
import qs.services
Board {
    id: win
    panelName: "session"
    title: "Session and power"
    property int pending: -1
    onShownChanged: pending = -1
    function choose(index) {
        if (index === 0) { Shell.close(); Shell.lockRequested() }
        else if (index === 2) { Shell.close(); Shell.suspend() }
        else pending = index
    }
    Connections { target: Shell; function onSessionRequested(index) { Shell.toggle("session"); win.choose(index) } }
    Repeater { model: ["Lock", "Log out", "Suspend", "Reboot", "Shut down"]
        Button { required property string modelData; required property int index; text: modelData; width: parent.width; destructive: index === 1 || index > 2; onClicked: win.choose(index) }
    }
    StatusView { width: parent.width; visible: win.pending >= 0; message: "Confirm " + (["Lock","log out","Suspend","reboot","shutdown"][win.pending] || "") + "? Save your work first." }
    Flow { width: parent.width; spacing: 8; visible: win.pending >= 0
        Button { text: "Confirm"; destructive: true; onClicked: { var index = win.pending; Shell.close(); if (index === 1) Operations.run("Log out",["hyprctl","dispatch","hl.dsp.exit()"]); else if (index === 3) Operations.run("Reboot",["systemctl","reboot"]); else if (index === 4) Operations.run("Shutdown",["systemctl","poweroff"]) } }
        Button { text: "Cancel"; onClicked: win.pending = -1 }
    }
}
