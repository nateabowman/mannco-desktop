import QtQuick
import Quickshell
import qs.core
import qs.services
Board {
    panelName: "clock"
    title: "Date and time"
    SystemClock { id: clock; precision: SystemClock.Seconds }
    Label { text: Qt.formatDateTime(clock.date,"dddd, MMMM d, yyyy") }
    Label { text: Qt.formatDateTime(clock.date,"HH:mm:ss t") }
    Label { text: "Today" }
    Grid {
        id: calendar
        width: parent.width
        columns: 7; spacing: 4 * Theme.textScale
        readonly property real cellWidth: (width - 6 * spacing) / 7
        Repeater {
            model: ["Mon","Tue","Wed","Thu","Fri","Sat","Sun"]
            Label { required property string modelData; width: calendar.cellWidth; text: width < 32 * Theme.textScale ? modelData[0] : modelData; horizontalAlignment: Text.AlignHCenter; font.pixelSize: Theme.secondarySize }
        }
        Repeater {
            model: 42
            Rectangle {
                required property int index
                readonly property int firstDay: (new Date(clock.date.getFullYear(),clock.date.getMonth(),1).getDay() + 6) % 7
                readonly property int day: index - firstDay + 1
                readonly property int days: new Date(clock.date.getFullYear(),clock.date.getMonth()+1,0).getDate()
                width: calendar.cellWidth; height: Theme.controlHeight
                color: day === clock.date.getDate() ? Theme.teal : "transparent"
                Text { anchors.centerIn: parent; text: parent.day > 0 && parent.day <= parent.days ? parent.day : ""; color: parent.day === clock.date.getDate() ? Theme.base : Theme.textPrimary; font.pixelSize: Theme.bodySize; font.family: Theme.plainFont }
            }
        }
    }
    Button { text: "Session and power options"; onClicked: Shell.toggle("session") }
}
