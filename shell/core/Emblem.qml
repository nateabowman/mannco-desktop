import QtQuick
import qs.core
import qs.services
Item {
    id: root
    property color color: Theme.text
    implicitWidth: 24; implicitHeight: 24
    Image { anchors.fill: parent; source: Assets.role("mannco"); fillMode: Image.PreserveAspectFit }
    Rectangle { visible: !Assets.role("mannco"); anchors.fill: parent; color: "transparent"; border.color: root.color; border.width: 2 }
    Text { visible: !Assets.role("mannco"); anchors.centerIn: parent; text: "M"; color: root.color; font.family: Theme.label; font.bold: true; font.pixelSize: parent.height * 0.68 }
}
