pragma Singleton
import Quickshell
import Quickshell.Services.Notifications
import QtQuick

// Notification daemon. `popups` are the cards currently on screen;
// `server.trackedNotifications` is the full history until dismissed.
Singleton {
    id: root
    property var popups: []
    property var deadlines: ({})
    property bool dnd: Preferences.notifications.dnd
    onDndChanged: Preferences.set("notifications", "dnd", dnd)
    Connections { target: Preferences; function onValuesChanged() { root.dnd = Preferences.notifications.dnd; root.trimHistory() } }
    readonly property var history: server.trackedNotifications
    signal arrived(var n)

    function drop(n) { popups = popups.filter(p => p !== n); delete deadlines[n.id] }
    function trimHistory() {
        var all = server.trackedNotifications.values.slice()
        while (all.length > Preferences.notifications.historyLimit && all.length) all.shift().dismiss()
    }
    function clearAll() {
        var all = server.trackedNotifications.values.slice()
        popups = []
        for (var i = 0; i < all.length; i++) all[i].dismiss()
    }

    Timer {
        interval: 250; running: true; repeat: true
        onTriggered: {
            var now = Date.now()
            for (var n of server.trackedNotifications.values.slice()) {
                if (root.deadlines[n.id] && now >= root.deadlines[n.id]) { root.drop(n); n.expire() }
            }
        }
    }
    Connections { target: Shell; function onLockedChanged() { if (Shell.locked) root.popups = [] } }
    NotificationServer {
        id: server
        actionsSupported: true
        bodySupported: true
        bodyMarkupSupported: false
        imageSupported: true
        keepOnReload: true
        onNotification: n => {
            n.tracked = true
            root.drop(n)
            var timeout = n.expireTimeout < 0 ? 6000 : n.expireTimeout
            if (timeout > 0) root.deadlines[n.id] = Date.now() + timeout
            Qt.callLater(root.trimHistory)
            n.closed.connect(() => root.drop(n))
            if (!Shell.locked && (!root.dnd || (Preferences.notifications.criticalBypass && n.urgency === NotificationUrgency.Critical))) {
                root.popups = root.popups.concat([n]).slice(-5)
                root.arrived(n)
            }
        }
    }
}
