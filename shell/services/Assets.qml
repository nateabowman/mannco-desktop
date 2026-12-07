pragma Singleton
import Quickshell
import QtQuick
import Quickshell.Io
Singleton {
    id: root
    property alias wallpaper: saved.wallpaper
    property alias soundLevel: saved.soundLevel
    property alias stealth: saved.stealth
    property alias backdropMode: saved.backdropMode
    property var health: ({ok:false,assets:{}})
    readonly property var wallpapers: ["2fort","upward","gravelpit",Team.team+"-art"]
    property int phase: 0
    function rotate() { phase = Team.rotationStart ? Math.max(0,Math.floor((Date.now()-Team.rotationStart)/1800000))%4 : 0; boundary.interval = Team.rotationStart ? Math.max(1000,1800000-((Date.now()-Team.rotationStart)%1800000)) : 1800000; boundary.restart() }
    SystemClock { id: wallClock; precision: SystemClock.Minutes; onDateChanged: root.rotate() }
    Timer { id: boundary; onTriggered: root.rotate() }
    Connections { target: Team; function onStateChanged() { root.rotate() } }
    Process { running: true; command: ["python3",Qt.resolvedUrl("../scripts/asset-health.py").toString().replace("file://","")]; stdout: StdioCollector { onStreamFinished: { try { root.health=JSON.parse(text) } catch(e) {} } } }
    function role(name, fallback) { return health.assets[name] || (fallback ? Qt.resolvedUrl(fallback).toString() : "") }
    readonly property string wallpaperSource: role(wallpapers[phase],"../assets/factory.svg")
    function wallpaperFor(name) { return role(name,"../assets/factory.svg") }
    function ui(name) { return role(name,"../assets/paper.svg") }
    QtObject {
        id: saved
        property int wallpaper: Preferences.appearance.wallpaper
        property int soundLevel: Preferences.sound.level
        property bool stealth: Preferences.appearance.stealth
        property string backdropMode: Preferences.appearance.backdropMode
        onWallpaperChanged: Preferences.set("appearance","wallpaper",wallpaper)
        onSoundLevelChanged: Preferences.set("sound","level",soundLevel)
        onStealthChanged: Preferences.set("appearance","stealth",stealth)
        onBackdropModeChanged: Preferences.set("appearance","backdropMode",backdropMode)
    }
    Connections { target: Preferences; function onValuesChanged() { saved.wallpaper = Preferences.appearance.wallpaper; saved.soundLevel = Preferences.sound.level; saved.stealth = Preferences.appearance.stealth; saved.backdropMode = Preferences.appearance.backdropMode } }
}
