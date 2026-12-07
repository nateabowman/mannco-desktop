import QtQuick
import qs.core
import "FocusVisibility.js" as FocusVisibility

FocusScope {
    id: root
    property string text: ""
    property bool checked: false
    property bool destructive: false
    signal clicked()
    activeFocusOnTab: true
    implicitWidth: Math.max(Theme.controlHeight,caption.implicitWidth + 24)
    implicitHeight: Theme.controlHeight
    onActiveFocusChanged: if (activeFocus) FocusVisibility.reveal(root)
    Accessible.role: Accessible.Button
    Accessible.name: text
    Accessible.onPressAction: if (enabled) clicked()
    Keys.onPressed: event => {
        if (event.key === Qt.Key_Return || event.key === Qt.Key_Enter || event.key === Qt.Key_Space) {
            if (enabled) clicked()
            event.accepted = true
        }
    }
    Rectangle {
        anchors.fill: parent
        radius: 0
        color: root.checked ? Theme.selectionFill : pointer.pressed ? Theme.accent : hover.hovered ? Theme.base : Theme.surfaceRaised
        border.width: root.activeFocus ? 2 : 1
        border.color: root.activeFocus ? Theme.focusRing : root.destructive ? Theme.error : Theme.border
        opacity: root.enabled ? 1 : 0.45
        Behavior on color { ColorAnimation { duration: Theme.feedbackDuration } }
    }
    Text {
        id: caption
        anchors.centerIn: parent
        text: root.text
        width: Math.max(0,root.width - 20)
        horizontalAlignment: Text.AlignHCenter
        elide: Text.ElideRight
        color: root.checked ? Theme.textPrimary : root.destructive ? Theme.error : Theme.textPrimary
        font.family: Theme.plainFont
        font.pixelSize: Theme.bodySize
        textFormat: Text.PlainText
    }
    HoverHandler { id: hover; cursorShape: Qt.PointingHandCursor }
    TapHandler { id: pointer; onTapped: { if (root.enabled) { root.forceActiveFocus(); root.clicked() } } }
}
