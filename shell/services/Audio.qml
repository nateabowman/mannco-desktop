pragma Singleton
import QtQuick
import Quickshell
import Quickshell.Services.Pipewire

Singleton {
    readonly property bool ready: Pipewire.ready
    readonly property var outputs: Pipewire.nodes.values.filter(n => n.isSink && !n.isStream && (n.type & PwNodeType.Audio))
    readonly property var inputs: Pipewire.nodes.values.filter(n => !n.isSink && !n.isStream && (n.type & PwNodeType.Audio))
    readonly property var streams: Pipewire.nodes.values.filter(n => n.isStream && (n.type & PwNodeType.Audio))
    function isDefault(node) { return node === (node.isSink ? Pipewire.defaultAudioSink : Pipewire.defaultAudioSource) }
    PwObjectTracker { objects: Pipewire.nodes.values.filter(n => n.type & PwNodeType.Audio) }
    function select(node) {
        if (!node || Pipewire.nodes.values.indexOf(node)<0) return
        if (node.isSink) Pipewire.preferredDefaultAudioSink = node
        else Pipewire.preferredDefaultAudioSource = node
    }
    function volume(node,value) { if (node && node.audio) { node.audio.muted = false; node.audio.volume = Math.max(0,Math.min(1,value)) } }
    function mute(node) { if (node && node.audio) node.audio.muted = !node.audio.muted }
}
