//@ pragma UseQApplication
import QtQuick
import Quickshell
import Quickshell.Wayland
import Quickshell.Services.Greetd
import qs.core
import qs.services
import Quickshell.Io
ShellRoot {
    id: root
    property string status: Greetd.available ? "Enter your username to clock in" : "Greetd socket unavailable"
    property string username: ""
    readonly property bool kdeAvailable: Quickshell.env("MANNCO_KDE_AVAILABLE") === "1"
    property string selectedDesktop: "mannco"
    readonly property var session: Quickshell.env("MANNCO_TTY2") === "1" ? ["/usr/local/libexec/mannco-tty2-session"] : selectedDesktop === "kde" ? ["/usr/lib/plasma-dbus-run-session-if-needed","/usr/bin/startplasma-wayland"] : ["uwsm","start","-e","-D","Hyprland","hyprland.desktop"]
    property bool authenticating: false
    property bool choosing: false
    property bool teamPending: false
    property bool launching: false
    property string selectedTeam: "RED"
    property string teamAction: ""
    property int teamGeneration: 0
    property var pendingTeamRequest: null
    function selectDesktop(desktop) {
        if (authenticating || (desktop !== "mannco" && !(desktop === "kde" && kdeAvailable))) return
        selectedDesktop=desktop
    }
    function launchKde() {
        if (launching || !authenticating || !kdeAvailable) return
        launching=true; status="Starting KDE Plasma…"
        Greetd.launch(root.session,[])
    }
    function teamRequest(action,team) { if (teamPending || launching) return; teamPending=true; teamAction=action; teamGeneration++; pendingTeamRequest={id:teamGeneration,action:action,user:username,team:team || "RED"}; if (teamWorker.running) teamWorker.write(JSON.stringify(pendingTeamRequest)+"\n"); else teamWorker.running=true }
    function selectTeam(team) { if (!choosing || teamPending || launching) return; selectedTeam=team; teamRequest("choose",team) }
    function launchTeam(state) { if (launching || !authenticating) return; choosing=false; launching=true; status="Starting " + state.team + " session…"; Greetd.launch(root.session,["MANNCO_TEAM="+state.team]) }
    Process {
        id: teamWorker; running: true; stdinEnabled: true
        onStarted: if (root.pendingTeamRequest) write(JSON.stringify(root.pendingTeamRequest)+"\n")
        onExited: (code,status) => { root.teamPending=false; if (root.authenticating && !root.launching && root.selectedDesktop === "mannco") { root.choosing=true; root.status="Team state helper stopped. Choose a team to retry." } }
        command: ["python3",Qt.resolvedUrl("scripts/team-state.py").toString().replace("file://", "")]
        stdout: SplitParser { onRead: line => {
            try {
                var reply=JSON.parse(line); if (reply.id !== root.teamGeneration) return; root.teamPending=false; root.pendingTeamRequest=null
                if (!root.authenticating) return
                if (!reply.ok) { root.choosing=true; root.status="Team state could not be saved: " + reply.error + ". Choose a team to retry." }
                else if (reply.state) root.launchTeam(reply.state)
                else { root.choosing=true; root.status="Choose your team for this boot" }
            } catch(e) { root.teamPending=false; root.choosing=true; root.status=String(e) }
        } }
    }
    property bool responseRequired: false
    property bool echo: false
    function start(user) { teamGeneration++; teamPending=false; username = user; if (user.trim() && Greetd.available) { authenticating = true; Greetd.createSession(user.trim()) } }
    function cancel() { teamGeneration++; teamPending=false; pendingTeamRequest=null; Greetd.cancelSession(); choosing=false; launching=false; authenticating = false; responseRequired = false; status = "Authentication cancelled" }
    Connections {
        target: Greetd
        function onAuthMessage(message,error,required,echoResponse) { root.status = message; root.responseRequired = required; root.echo = echoResponse }
        function onAuthFailure(message) { root.status = message; root.authenticating = false; root.responseRequired = false; root.choosing=false; root.launching=false }
        function onError(error) { root.status = error; root.authenticating = false; root.responseRequired = false; root.choosing=false; root.launching=false }
        function onReadyToLaunch() { root.responseRequired = false; if (root.selectedDesktop === "kde") root.launchKde(); else root.teamRequest("read") }
    }
    Variants { model: Quickshell.screens
        // Noctalia's greeter compositor exposes xdg-shell, not layer-shell.
        // It sizes each application window to an output and gives it focus.
        FloatingWindow {
            required property var modelData
            screen: modelData
            visible: true
            implicitWidth: modelData ? modelData.width : 1280
            implicitHeight: modelData ? modelData.height : 800
            title: "Mann Co. / Clock-in"
            color: Theme.base
            Item {
            id: greeterContent
            anchors.fill: parent
            Rectangle { anchors.fill: parent; color: Theme.base; z: -1 }
            Image { anchors.centerIn: parent; width: Math.min(900,parent.width-60); height: Math.min(450,parent.height-60); source: Assets.role("mannco","../assets/equipment.svg"); fillMode: Image.PreserveAspectFit; opacity: 0.07 }
            Rectangle { anchors.centerIn: parent; width: Math.min(600,parent.width-24); height: Math.min(540,parent.height-24); color: Theme.base; border.color: Theme.accent; border.width: 1
                Flickable { anchors.fill: parent; anchors.margins: 24; contentHeight: body.implicitHeight; clip: true
                    Column { id: body; width: parent.width; spacing: 14
                        Text { text: "MANN CO. / CLOCK-IN"; color: Theme.text; font.family: Theme.label; font.pixelSize: 32; width: parent.width; wrapMode: Text.Wrap }
                        Flow { width: parent.width; spacing: 8; visible: !root.choosing && root.kdeAvailable
                            Button { text: "Mann Co. Desktop"; checked: root.selectedDesktop === "mannco"; enabled: !root.authenticating; onClicked: root.selectDesktop("mannco") }
                            Button { text: "KDE Plasma"; checked: root.selectedDesktop === "kde"; enabled: !root.authenticating; onClicked: root.selectDesktop("kde") }
                        }
                        Text { visible: !root.choosing; text: "Username"; color: Theme.text; font.family: Theme.plainFont; font.pixelSize: Theme.bodySize }
                        Field { id: user; visible: !root.choosing; width: parent.width; placeholder: "Employee / username"; enabled: !root.authenticating; onAccepted: root.start(text); Component.onCompleted: forceActiveFocus() }
                        Text { text: root.selectedDesktop === "kde" ? "KDE PLASMA / WAYLAND" : "MANN CO. DESKTOP"; color: Theme.muted; font.family: Theme.mono; font.pixelSize: 14 }
                        Text { text: root.status; width: parent.width; wrapMode: Text.Wrap; color: Theme.text; textFormat: Text.PlainText }
                        Field { id: answer; width: parent.width; secret: true; echoResponse: root.echo; visible: root.responseRequired; placeholder: root.status; onAccepted: { var value = text; text = ""; root.responseRequired = false; Greetd.respond(value) } }
                        Flow { width: parent.width; spacing: 12; visible: root.choosing
                            Repeater { model: ["RED","BLU"]
                                Column { required property string modelData; spacing: 8
                                    Image { width: 160; height: 80; source: Assets.role(modelData+"-logo"); fillMode: Image.PreserveAspectFit }
                                    Button { text: "Join " + parent.modelData; implicitWidth: 180; implicitHeight: 48; enabled: !root.teamPending && !root.launching; onClicked: root.selectTeam(parent.modelData) }
                                }
                            }
                        }
                        Flow { width: parent.width; spacing: 8
                            Button { text: "Clock in"; visible: !root.choosing; enabled: !root.authenticating && Greetd.available; onClicked: root.start(user.text) }
                            Button { text: "Cancel"; onClicked: { answer.text = ""; root.cancel() } }
                        }
                    }
                }
            }
            Connections { target: Greetd; function onAuthMessage(message,error,required,echoResponse) { answer.text = ""; if (required) answer.forceActiveFocus() } function onAuthFailure(message) { answer.text = "" } function onError(error) { answer.text = "" } function onReadyToLaunch() { answer.text = "" } }
            }
        }
    }
}
