import QtQuick
import Quickshell
import Quickshell.Services.Notifications
import qs.core
import qs.services

// One dispatch notice. Used by both the popup stack and the history panel.
Item {
    id: card
    required property var n
    property bool popup: true
    readonly property bool critical: n && n.urgency === NotificationUrgency.Critical
    readonly property color tone: critical ? Theme.red : Theme.teal
    implicitHeight: body.implicitHeight + 22

    Chamfer {
        anchors.fill: parent
        cut: 10; tl: false; br: false
        fillColor: Theme.panelSolid
        strokeColor: card.critical ? Theme.red : Theme.line
    }
    Image {
        anchors.fill: parent; anchors.margins: 1; anchors.rightMargin: 11
        visible: card.critical && status === Image.Ready && !Theme.stealth
        source: card.critical ? Assets.ui("panel_alert") : ""
        fillMode: Image.PreserveAspectCrop
        opacity: 0.26
    }
    Rectangle { x: 1; y: 1; width: 3; height: parent.height - 12; color: card.tone }

    Column {
        id: body
        anchors { left: parent.left; right: parent.right; top: parent.top; leftMargin: 16; rightMargin: 14; topMargin: 10 }
        spacing: 3

        Item {
            width: parent.width; height: Theme.controlHeight
            Label {
                text: Theme.stealth ? ((card.n && card.n.appName) || "Notification") : (card.critical ? "PRIORITY ALERT // " : "DISPATCH // ") + ((card.n && card.n.appName) || "UNKNOWN").toUpperCase()
                color: card.tone
                width: parent.width - 40
                elide: Text.ElideRight
            }
            Button { anchors.right: parent.right; text: "×"; implicitWidth: 34; Accessible.name: "Dismiss notification"; onClicked: if (card.n) card.n.dismiss() }
        }
        DecodeText {
            width: parent.width
            target: card.n ? card.n.summary : ""
            color: Theme.white
            font.family: Theme.label; font.pixelSize: Math.round(16 * Theme.textScale); font.weight: Font.DemiBold
            elide: Text.ElideRight
        }
        Text {
            width: parent.width
            visible: text.length > 0
            text: card.n ? card.n.body : ""
            color: Theme.text
            wrapMode: Text.Wrap
            maximumLineCount: card.popup ? 3 : 6
            elide: Text.ElideRight
            textFormat: Text.PlainText
            font.family: Theme.mono; font.pixelSize: Math.round(12 * Theme.textScale)
        }
        Flow {
            width: parent.width
            spacing: 6
            visible: !!card.n && card.n.actions.length > 0
            Repeater {
                model: card.n ? card.n.actions : []
                delegate: Button {
                    required property var modelData
                    text: modelData.text
                    onClicked: modelData.invoke()
                }
            }
        }
    }

    TapHandler { acceptedButtons: Qt.RightButton; onTapped: card.n.dismiss() }

    HoverHandler { id: hold }

    NumberAnimation on opacity { from: 0; to: 1; duration: Theme.surfaceDuration }
}
