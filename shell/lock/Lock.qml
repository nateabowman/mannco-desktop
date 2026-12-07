import QtQuick
import Quickshell
import Quickshell.Wayland
import Quickshell.Services.Pam
import qs.core
import qs.services
Scope {
    id: root
    property string status: "Enter to begin authentication"
    property bool waiting: false
    function engage() { Shell.close(); Shell.locked = true; status = "Enter to begin authentication"; lock.locked = true }
    function submit(text) {
        if (pam.responseRequired) pam.respond(text)
        else if (!pam.active) pam.start()
    }
    Connections { target: Shell; function onLockRequested() { root.engage() } }
    PamContext {
        id: pam
        config: "login"
        onPamMessage: root.status = message
        onCompleted: result => {
            if (result === PamResult.Success) { lock.locked = false; Shell.locked = false; Shell.unlocked(); root.status = "Unlocked" }
            else root.status = "Authentication failed. Enter to retry."
        }
        onError: root.status = "PAM error. Enter to retry."
    }
    WlSessionLock {
        id: lock
        onSecureChanged: { Shell.lockSecure = secure; if (secure) Shell.lockEstablished() }
        WlSessionLockSurface {
            id: surface
            color: Theme.base
            SystemClock { id: clock; precision: SystemClock.Seconds }
            Image { anchors.fill: parent; source: Assets.wallpaperSource; fillMode: Image.PreserveAspectCrop; opacity: Theme.stealth ? 0 : 0.2 }
            Rectangle {
                anchors.centerIn: parent; width: Math.min(620,parent.width-24); height: Math.min(400,parent.height-24)
                color: Theme.base; border.width: 1; border.color: Theme.accent
                Column {
                    anchors { fill: parent; margins: 24 } spacing: 14
                    Text { text: Theme.t("EMPLOYEE ACCESS", "Locked"); color: Theme.text; font.family: Theme.label; font.pixelSize: 32 }
                    Text { text: Qt.formatDateTime(clock.date,"HH:mm"); color: Theme.text; font.family: Theme.numeralFont; font.pixelSize: 44 }
                    Text { text: root.status; color: pam.messageIsError ? Theme.error : Theme.text; width: parent.width; wrapMode: Text.Wrap }
                    Field { id: response; width: parent.width; secret: true; echoResponse: pam.responseVisible; enabled: !pam.active || pam.responseRequired; placeholder: pam.responseRequired ? pam.message : "Press Enter to authenticate"; onAccepted: { var value = text; text = ""; root.submit(value) } Component.onCompleted: forceActiveFocus(); Keys.onEscapePressed: { text = ""; pam.abort(); root.status = "Authentication cancelled. Enter to retry." } }
                    Button { text: "Authenticate"; enabled: !pam.active || pam.responseRequired; onClicked: { var value = response.text; response.text = ""; root.submit(value) } }
                }
            }
            Connections { target: pam; function onPamMessage() { response.text = ""; if (pam.responseRequired) response.forceActiveFocus() } function onCompleted(result) { response.text = "" } function onError(error) { response.text = "" } }
        }
    }
}
