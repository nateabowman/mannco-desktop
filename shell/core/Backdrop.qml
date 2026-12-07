import QtQuick
import qs.core
import qs.services
Item {
    property string role: ""
    property real strength: 0.2
    visible: !Theme.stealth
    clip: true
    Image { anchors.fill: parent; source: Assets.role("loadout-header"); fillMode: Image.PreserveAspectCrop; opacity: 0.08 }
    Rectangle { anchors { left: parent.left; right: parent.right; bottom: parent.bottom } height: 4; color: Theme.accent }
}
