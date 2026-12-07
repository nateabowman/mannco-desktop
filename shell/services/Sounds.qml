pragma Singleton
import Quickshell
import Quickshell.Io
import QtQuick
Singleton {
    id: root
    property double lastPlayed: 0
    readonly property string localDir: (Quickshell.env("XDG_DATA_HOME") || Quickshell.env("HOME") + "/.local/share") + "/mannco/tf2-local/"
    property bool localClick: false
    function init() {}
    function play(name, volume) {
        if (Assets.stealth || Preferences.sound.level === 0 || Date.now() - lastPlayed < 120) return
        if (["select","click","step"].indexOf(name) < 0) return
        lastPlayed = Date.now()
        var path = Assets.role("buttonclick","../assets/click.wav").replace("file://", "")
        Quickshell.execDetached(["pw-play","--volume",String(Preferences.sound.volume * 0.25),path])
    }
    Connections { target: Shell; function onSfx(name) { root.play(name,0.25) } }
}
