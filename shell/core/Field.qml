import QtQuick
import qs.core
import "FocusVisibility.js" as FocusVisibility

FocusScope {
    id: root
    property alias text: input.text
    property bool secret: false
    property bool echoResponse: false
    property string placeholder: ""
    property string label: placeholder
    signal accepted()
    implicitWidth: 260
    implicitHeight: Theme.controlHeight
    activeFocusOnTab: true
    onActiveFocusChanged: if (activeFocus) { input.forceActiveFocus(); FocusVisibility.reveal(root) }
    Rectangle {
        anchors.fill: parent
        color: Theme.surfaceRaised
        border.width: input.activeFocus ? 2 : 1
        border.color: input.activeFocus ? Theme.focusRing : Theme.border
        radius: 0
    }
    Text {
        anchors { left: parent.left; leftMargin: 10; verticalCenter: parent.verticalCenter }
        text: root.placeholder
        color: Theme.textSecondary
        font.family: Theme.plainFont; font.pixelSize: Theme.bodySize
        visible: !input.text.length && !input.activeFocus
        textFormat: Text.PlainText
    }
    TextInput {
        id: input
        echoMode: root.secret && !root.echoResponse ? TextInput.Password : TextInput.Normal
        anchors { left: parent.left; right: parent.right; margins: 10; verticalCenter: parent.verticalCenter }
        clip: true
        color: Theme.textPrimary
        font.family: Theme.plainFont; font.pixelSize: Theme.bodySize
        selectionColor: Theme.interaction
        selectedTextColor: Theme.base
        Accessible.name: root.label
        onAccepted: root.accepted()
    }
}
