#!/usr/bin/env python3
"""Safe validation: private XDG, private D-Bus, offscreen and a command firewall.

No live shell, notifications, lock, network, power or compositor changes. This
checks code loading and fixtures, not physical-monitor or PAM acceptance.
"""
import json
import os
import re
from pathlib import Path
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]

def run(command, **kwargs):
    result = subprocess.run(command, text=True, capture_output=True, **kwargs)
    if result.returncode:
        raise RuntimeError(result.stdout + result.stderr)
    return result.stdout + result.stderr


def main():
    print(run(['python3','-m','unittest','discover','-s','tests','-v'],cwd=ROOT))
    for path in [ROOT/'install.sh',ROOT/'uninstall.sh',ROOT/'finalize.sh',ROOT/'deploy-to-desktop.sh',ROOT/'boot/greeter-session',ROOT/'boot/greeter-client', *[ROOT/'shell/scripts'/n for n in ['mannctl','mannwin']]]:
        run(['bash','-n',str(path)])
    for path in (ROOT/'hypr').glob('*.lua'):
        run(['luac','-p',str(path)])
    with tempfile.TemporaryDirectory(prefix='mannco-validation-') as folder:
        base = Path(folder)
        shell = base/'shell'
        shutil.copytree(ROOT/'shell',shell)
        # Offscreen has no layer-shell backend. Substitute only the window
        # adapter; lifecycle and presentation bodies remain the production code.
        adapter = """import QtQuick
import Quickshell
FloatingWindow {
    implicitWidth: 800; implicitHeight: 600
    property FixtureAnchors anchors: FixtureAnchors {}
    property FixtureMargins margins: FixtureMargins {}
    property int exclusionMode: 0
    property int exclusiveZone: 0
    property bool aboveWindows: true
}
"""
        for file in list(shell.rglob('*.qml')):
            content = file.read_text()
            if 'PanelWindow {' in content:
                (file.parent/'FixturePanelWindow.qml').write_text(adapter)
                (file.parent/'FixtureAnchors.qml').write_text('import QtQuick\nQtObject { property bool top: false; property bool bottom: false; property bool left: false; property bool right: false }\n')
                (file.parent/'FixtureMargins.qml').write_text('import QtQuick\nQtObject { property real top: 0; property real bottom: 0; property real left: 0; property real right: 0 }\n')
                content = content.replace('PanelWindow {', 'FixturePanelWindow {')
                content = re.sub(r'^\s*WlrLayershell\.[^\n]+', '', content, flags=re.M)
                file.write_text(content)
        commands = base/'bin'; commands.mkdir()
        (commands/'dbus-daemon').symlink_to(shutil.which('dbus-daemon'))
        bus_config = base/'bus.conf'
        bus_config.write_text('<busconfig><type>session</type><listen>unix:tmpdir=/tmp</listen><policy context="default"><allow send_destination="*"/><allow receive_sender="*"/><allow own="*"/></policy></busconfig>')
        runtime = base/'runtime'; runtime.mkdir(mode=0o700)
        real_python = shutil.which('python3')
        # Every possible external system operation is unavailable in this PATH.
        # Only the preference worker can invoke a real interpreter.
        (commands/'python3').write_text('#!'+real_python+'\nimport os,sys\nfrom pathlib import Path\nif len(sys.argv)==2 and str(Path(sys.argv[1]).resolve()) in '+repr([str(shell/'scripts'/x) for x in ['preferences.py','team-state.py','asset-health.py']])+':\n os.execv('+repr(real_python)+',["python3",sys.argv[1]])\nraise SystemExit(125)\n')
        tools = ['sh','bash','hyprctl','nmcli','bluetoothctl','brightnessctl','wpctl','wl-copy','wl-paste',
                 'cliphist','grim','slurp','swash','wf-recorder','powerprofilesctl','pw-play','qs','systemctl',
                 'kitty','uwsm','setsid','pkill','jq','find','fd']
        for name in tools:
            (commands/name).write_text('#!'+real_python+'\nimport sys\nprint("Fixture: external operations disabled",file=sys.stderr)\nraise SystemExit(125)\n')
        for path in commands.iterdir():
            if not path.is_symlink(): path.chmod(0o700)
        # Load all presentation components, but never instantiate idle or session lock.
        source = (shell/'shell.qml').read_text()
        source = source.replace('    Component.onCompleted: Sounds.init()','    Component.onCompleted: Sounds.init()')
        source = source.replace('    Idle { }','').replace('    Lock { }','    Component { id: lockCompile; Lock { } }')
        source = source.replace('import qs.services','import qs.services\nimport qs.core\nimport "services/WindowModel.js" as WindowModel')
        source = source.replace('    Launcher { }','    Launcher { id: launcherPanel }').replace('    Control { }','    Control { id: controlPanel }')
        source = source.replace('    NotifHistory { }','    NotifHistory { id: notificationPanel }').replace('    Directives { }','    Directives { id: sessionPanel }')
        source = source.replace('ShellRoot {','''ShellRoot {
    id: harness
    property int step: 0
    property bool failed: false
    function focusControl(item, key) {
        if ((item.text === key && typeof item.clicked === "function") || item.accessibleName === key || item.placeholder === key) {
            item.forceActiveFocus()
            var ancestor = item.parent
            while (ancestor) {
                if (ancestor.contentY !== undefined && ancestor.contentItem && ancestor.contentHeight > ancestor.height) {
                    var y = item.mapToItem(ancestor.contentItem,0,0).y
                    return y >= ancestor.contentY - 1 && y + item.height <= ancestor.contentY + ancestor.height + 1
                }
                ancestor = ancestor.parent
            }
            return true
        }
        for (var child of (item.children || [])) { var result = focusControl(child,key); if (result !== null) return result }
        return null
    }
    function check(value, label) {
        console.log("CHECK " + label + " " + (value ? "PASS" : "FAIL"))
        if (!value) failed = true
    }
    PanelLifecycle { id: life }
    function verifyWindows() {
        function client(address, focus, workspace) { return {address:address, class:"terminal", title:address, mapped:true, workspace:{name:workspace || "1"}, focusHistoryID:focus, monitor:1} }
        var first = WindowModel.snapshot([client("0x1",0),client("0x2",1)],[],"")
        var reordered = WindowModel.snapshot([client("0x2",0),client("0x1",1)],first.order,"")
        harness.check(reordered.order.join() === "0x1,0x2" && reordered.active.address === "0x2", "stable window order and focus")
        var minimized = WindowModel.snapshot([client("0x1",0,"special:minimized"),client("0x2",1)],first.order,"")
        harness.check(minimized.list[0].minimized && minimized.active === null, "minimized window is not active")
        var closed = WindowModel.snapshot([client("0x2",0)],first.order,"")
        harness.check(closed.order.join() === "0x2" && !closed.byAddress["0x1"], "closed windows removed")
        var hidden = WindowModel.snapshot([client("0x1",0),client("0x12",1)],[],"0x12")
        harness.check(hidden.order.join() === "0x1", "hidden addresses match exactly")
        harness.check(first.signature === WindowModel.snapshot([client("0x1",0),client("0x2",1)],first.order,"").signature, "unchanged window signature")
        var emptyWorkspace = WindowModel.snapshot([client("0x1",0,"1")],[],"","2")
        harness.check(emptyWorkspace.active === null && !emptyWorkspace.list[0].active, "empty workspace has no stale active window controls")
        var pinned = client("0x1",0,"1"); pinned.pinned = true
        harness.check(WindowModel.snapshot([pinned],[],"","2").active !== null, "pinned focused window remains active across workspaces")
    }
    Timer {
        interval: 40; running: true; repeat: true
        onTriggered: {
            if (!Preferences.ready && harness.step === 0) return
            harness.step++
            switch (harness.step) {
            case 1:
                harness.verifyWindows()
                Windows.act("snap", "0x1", "left")
                harness.check(Operations.lastArguments.slice(-3).join("|") === "snap|left|0x1", "snap forwards layout before window address")
                Operations.cancel()
                Team.state={team:"RED",rotation_start:Date.now()/1000-1801}
                Assets.rotate(); harness.check(Assets.phase === 1,"30 minute rotation boundary")
                Assets.rotate(); harness.check(Assets.phase === 1,"rotation phase retained through service refresh")
                Team.state={team:"BLU",rotation_start:Date.now()/1000-7201}
                Assets.rotate(); harness.check(Assets.phase === 0,"rotation wraps after two hours")
                Team.state=null; Assets.rotate()
                var actionCalls = 0
                Shell.launch({id:"fixture-action",name:"Fixture",execute:function(){ actionCalls = -100 }}, {name:"New window",execute:function(){ actionCalls++ }})
                harness.check(actionCalls === 1, "desktop actions execute the selected action")
                Shell.pendingLaunches = []
                Shell.launch({id:"failure",name:"Failure",execute:function(){throw new Error("fixture failure")}})
                harness.check(Shell.pendingLaunches.length === 0 && Operations.state === "failure", "failed launch clears its pending request")
                Shell.volumeStep(0.05)
                harness.check(Operations.state === "failure" && Operations.label === "Volume", "missing audio output reports failure")
                Shell.micMute()
                harness.check(Operations.state === "failure" && Operations.label === "Microphone", "missing microphone reports failure")
                Power.brightness(0.5)
                harness.check(Operations.state === "failure" && Operations.label === "Brightness", "missing brightness device reports failure")
                Radio.toggle()
                harness.check(Operations.state === "failure" && Operations.label === "Media", "missing media player reports failure")
                harness.check(Search.score("Terminal","term") > Search.score("Other terminal","term"), "search prefix ranking")
                harness.check(Search.score("Firefox","ff") >= 0 && Search.score("Terminal","zzz") < 0, "search subsequence and exclusion")
                harness.check(Preferences.appearance.palette === "neutral" && Preferences.sound.level === 0, "neutral and silent defaults")
                harness.check(Preferences.appearance.atmosphere === "Operational", "operational default")
                harness.check(Preferences.set("appearance", "textScale", 1.5), "text scaling")
                harness.check(!Preferences.set("appearance", "textScale", 2), "invalid scale rejection")
                life.requested = true
                Shell.toggle("launcher")
                break
            case 2:
                if (life.progress < 0.25) { harness.step--; return }
                harness.check(life.retained && life.interactive && (life.phase === "opening" || life.phase === "open"), "opening lifecycle")
                harness.check(launcherPanel.visible, "launcher opens")
                life.requested = false
                Shell.close()
                // Check input release and reverse immediately. A late timer
                // tick under software rendering may arrive after the fade.
                harness.check(life.retained && !life.interactive && life.phase === "closing", "closing retains surface and releases input")
                life.requested = true
                Shell.toggle("control")
                break
            case 4:
                harness.check(life.progress > 0 && life.progress <= 1 && life.interactive && life.retained, "interrupted close reopens")
                harness.check(controlPanel.visible, "control opens")
                harness.check(harness.focusControl(controlPanel.contentItem,"Preferences / import / export / reset") === true, "keyboard focus reveals offscreen button")
                harness.check(harness.focusControl(controlPanel.contentItem,"Text scale") === true, "keyboard focus reveals offscreen slider")
                harness.check(harness.focusControl(controlPanel.contentItem,"Wi-Fi password (cleared after use)") === true, "keyboard focus reveals offscreen field")
                Shell.toggle("notifications")
                break
            case 5:
                harness.check(notificationPanel.visible, "notifications opens")
                Shell.toggle("session")
                break
            case 6:
                harness.check(sessionPanel.visible, "session opens without action")
                sessionPanel.choose(1)
                harness.check(sessionPanel.pending === 1, "logout awaits explicit confirmation")
                sessionPanel.choose(3)
                harness.check(sessionPanel.pending === 3, "reboot awaits explicit confirmation")
                sessionPanel.choose(4)
                harness.check(sessionPanel.pending === 4, "shutdown awaits explicit confirmation")
                Shell.close()
                life.requested = false
                break
            case 13:
                harness.check(life.phase === "closed" && !life.retained, "closing completes")
                Preferences.set("motion", "mode", "disabled")
                life.requested = true
                break
            case 14:
                harness.check(life.progress === 1 && life.phase === "open", "disabled motion opens immediately")
                life.requested = false
                break
            case 15:
                harness.check(life.progress === 0 && !life.retained, "disabled motion closes immediately")
                Preferences.set("motion", "mode", "reduced")
                life.requested = true
                break
            case 18:
                harness.check(life.phase === "open", "reduced motion opens")
                life.requested = false
                break
            case 21:
                harness.check(life.phase === "closed", "reduced motion closes")
                Preferences.flush()
                break
            case 30:
                harness.check(!Preferences.pending && !Preferences.dirty, "preference save completed")
                console.log(harness.failed ? "HARNESS FAIL" : "HARNESS PASS")
                Qt.quit()
                break
            }
        }
    }
''')
        (shell/'shell.qml').write_text(source)
        env = {**os.environ, 'PATH':str(commands), 'QT_QPA_PLATFORM':'offscreen',
               'XDG_CONFIG_HOME':str(base/'config'),'XDG_STATE_HOME':str(base/'state'),
               'XDG_RUNTIME_DIR':str(runtime),'HYPRLAND_INSTANCE_SIGNATURE':'',
               'WAYLAND_DISPLAY':'mannco-validation-no-display', 'QT_QUICK_BACKEND':'software','DISPLAY':'','NO_AT_BRIDGE':'1'}
        output = run([shutil.which('dbus-run-session'),'--config-file='+str(bus_config),'--',shutil.which('qs'),'-p',str(shell),'--no-color'],env=env,timeout=60 if 'rdinit=/mc-init' in Path('/proc/cmdline').read_text() else 12)
        print(output)
        if 'HARNESS PASS' not in output or 'HARNESS FAIL' in output or 'Failed to load configuration' in output:
            raise RuntimeError('Runtime harness did not pass')
        import authentication
        authentication.verify(shell,base,env)
        saved = json.loads((base/'config/mannco/preferences.json').read_text())
        assert saved['appearance']['textScale'] == 1.5
        assert saved['motion']['mode'] == 'reduced'
    print('Safe validation passed (live desktop acceptance remains separate).')


if __name__ == '__main__':
    import contextlib, sys, traceback
    class Tee:
        def __init__(self, stream, file): self.stream, self.file = stream, file
        def write(self, text): self.stream.write(text); self.file.write(text)
        def flush(self): self.stream.flush(); self.file.flush()
    with (ROOT/'docs/validation.log').open('w') as file:
        with contextlib.redirect_stdout(Tee(sys.stdout,file)),contextlib.redirect_stderr(Tee(sys.stderr,file)):
            main()
