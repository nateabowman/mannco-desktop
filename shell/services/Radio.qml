pragma Singleton
import Quickshell
import Quickshell.Services.Mpris
Singleton {
    id: root
    property string selected: ""
    readonly property var players: Mpris.players.values
    readonly property var player: players.find(p => p.dbusName === selected) || players.find(p => p.identity === selected) || players.find(p => p.isPlaying) || players[0] || null
    readonly property bool playing: player ? player.isPlaying : false
    readonly property string title: player ? player.trackTitle || player.identity : "No media player"
    readonly property var tracks: players
    function transport(action) {
        if (!player) { Operations.fail("Media", "No media player is available. Open a player first."); return }
        if (action === "toggle" && player.canTogglePlaying) player.togglePlaying()
        else if (action === "stop" && player.canPause) player.pause()
        else if (action === "next" && player.canGoNext) player.next()
        else if (action === "previous" && player.canGoPrevious) player.previous()
        else Operations.fail("Media", "This player does not support that control.")
    }
    function toggle() { transport("toggle") }
    function stop() { transport("stop") }
    function next() { transport("next") }
    function previous() { transport("previous") }
}
