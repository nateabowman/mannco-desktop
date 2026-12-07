import QtQuick
import Quickshell
import Quickshell.Wayland
import qs.services
import qs.core
PanelWindow {
    anchors { top: true; bottom: true; left: true; right: true }
    exclusionMode: ExclusionMode.Ignore
    WlrLayershell.layer: WlrLayer.Background
    WlrLayershell.namespace: "mannco-wallpaper"
    color: Theme.base
    Image { anchors.fill: parent; source: Assets.wallpaperSource; fillMode: Image.PreserveAspectCrop; visible: !Theme.stealth && Assets.phase !== 3; opacity: 0.85 }
    Image { anchors.centerIn: parent; width: Math.min(400,parent.width-60); height: Math.min(600,parent.height-100); source: Assets.wallpaperSource; fillMode: Image.PreserveAspectFit; visible: !Theme.stealth && Assets.phase === 3 }
    Rectangle { anchors.fill: parent; color: "#20000000" }
    Row { anchors { bottom: parent.bottom; left: parent.left; margins: 72 } spacing: 20; visible: !Theme.stealth
        Image { width: 72; height: 72; source: Assets.role(Team.team+"-logo"); fillMode: Image.PreserveAspectFit }
        Column { spacing: 4
            Text { text: "MANN CO."; font.family: Theme.label; font.pixelSize: 40; color: Theme.text; style: Text.Outline; styleColor: Theme.base }
            Text { text: Team.team + " / " + ["2FORT","UPWARD","GRAVEL PIT","LOADOUT"][Assets.phase]; font.family: Theme.secondaryFont; font.pixelSize: 20; color: Theme.text; style: Text.Outline; styleColor: Theme.base }
        }
    }
}
