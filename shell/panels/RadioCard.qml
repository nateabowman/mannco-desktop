import QtQuick
import qs.core
import qs.services
Column {
    width: parent.width; spacing: 8
    Label { text: Theme.t("COMPANY RADIO", "Media") }
    Text { width: parent.width; text: Radio.title; wrapMode: Text.Wrap; color: Theme.text; font.pixelSize: Theme.bodySize }
    Flow { width: parent.width; spacing: 6
        Repeater { model: Radio.players; Button {
            required property var modelData
            text: modelData.identity + (Radio.players.filter(p => p.identity === modelData.identity).length > 1 ? " / " + (modelData.trackTitle || modelData.dbusName) : "")
            width: Math.min(implicitWidth, parent.width)
            checked: Radio.player === modelData
            onClicked: Radio.selected = modelData.dbusName
        } }
    }
    Flow { width: parent.width; spacing: 6
        Button { text: "Previous"; enabled: Radio.player && Radio.player.canGoPrevious; onClicked: Radio.previous() }
        Button { text: Radio.playing ? "Pause" : "Play"; enabled: Radio.player && Radio.player.canTogglePlaying; onClicked: Radio.toggle() }
        Button { text: "Next"; enabled: Radio.player && Radio.player.canGoNext; onClicked: Radio.next() }
    }
    Label { text: "Player volume" }
    Slider { width: parent.width; accessibleName: "Media volume"; enabled: Radio.player && Radio.player.volumeSupported; value: Radio.player ? Radio.player.volume : 0; onMoved: v => { if (Radio.player && Radio.player.volumeSupported) Radio.player.volume = v } }
    Label { text: "Playback position" }
    Slider { width: parent.width; accessibleName: "Media seek"; enabled: Radio.player && Radio.player.canSeek && Radio.player.length > 0; value: Radio.player && Radio.player.length > 0 ? Radio.player.position / Radio.player.length : 0; onMoved: v => { if (Radio.player && Radio.player.canSeek) Radio.player.position = v * Radio.player.length } }
}
