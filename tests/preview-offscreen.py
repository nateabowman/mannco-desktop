#!/usr/bin/env python3
"""Render selected production panels with an offscreen window adapter.

Private XDG and D-Bus; no host compositor, hardware, power or authentication.
"""
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'docs/final-preview'
ADAPTER='''import QtQuick
import Quickshell
FloatingWindow {
    id: fixture
    implicitWidth: 1280; implicitHeight: 800
    property FixtureAnchors anchors: FixtureAnchors {}
    property FixtureMargins margins: FixtureMargins {}
    property int exclusionMode: 0
    property int exclusiveZone: 0
    property bool aboveWindows: true
    property string captureId: ""
    default property alias capturedData: captureRoot.data
    data: [Item {
        id: captureRoot
        width: fixture.width; height: fixture.height
        Rectangle { anchors.fill: parent; color: fixture.color; z: -1000 }
    }, Timer {
        interval: 900; running: fixture.visible && fixture.captureId === Quickshell.env("MANNCO_CAPTURE")
        onTriggered: {
            captureRoot.grabToImage(function(result) {
                if (result.saveToFile(Quickshell.env("MANNCO_IMAGE"))) console.log("CAPTURE PASS")
                else console.log("CAPTURE FAIL")
                Qt.quit()
            })
        }
    }]
}
'''

def main():
    OUT.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='mannco-render-') as folder:
        base=Path(folder);shell=base/'shell';shutil.copytree(ROOT/'shell',shell)
        names={'greeter.qml':'greeter','Launcher.qml':'launcher'}
        for file in shell.rglob('*.qml'):
            content=file.read_text()
            if file.name == 'greeter.qml':
                # Preserve the real xdg-shell window for this compatibility check.
                content=content.replace('FloatingWindow {', '''FloatingWindow {
    id: capturedGreeter
    Timer { interval: 900; running: true; onTriggered: {
        greeterContent.grabToImage(function(result) {
            if (result.saveToFile(Quickshell.env("MANNCO_IMAGE"))) console.log("CAPTURE PASS")
            else console.log("CAPTURE FAIL")
            Qt.quit()
        })
    }
    }
''',1)
                file.write_text(content)
                continue
            if 'PanelWindow {' not in content:continue
            (file.parent/'FixturePanelWindow.qml').write_text(ADAPTER)
            (file.parent/'FixtureAnchors.qml').write_text('import QtQuick\nQtObject { property bool top: false; property bool bottom: false; property bool left: false; property bool right: false }\n')
            (file.parent/'FixtureMargins.qml').write_text('import QtQuick\nQtObject { property real top: 0; property real bottom: 0; property real left: 0; property real right: 0 }\n')
            content=content.replace('PanelWindow {','FixturePanelWindow {')
            if file.name in names:content=content.replace('FixturePanelWindow {','FixturePanelWindow {\n    captureId: "'+names[file.name]+'"',1)
            if file.name=='Board.qml':content=content.replace('FixturePanelWindow {','FixturePanelWindow {\n    captureId: panelName',1)
            content=re.sub(r'^\s*WlrLayershell\.[^\n]+','',content,flags=re.M)
            file.write_text(content)
        source=(shell/'shell.qml').read_text().replace('    Idle { }','').replace('    Lock { }','').replace('    ClockIn { }','')
        source=source.replace('ShellRoot {','''ShellRoot {
    Timer { interval: 300; running: true; onTriggered: Shell.toggle(Quickshell.env("MANNCO_CAPTURE")) }
''',1)
        (shell/'shell.qml').write_text(source)
        commands=base/'bin';commands.mkdir();python=shutil.which('python3')
        preferences=shell/'scripts/preferences.py'
        (commands/'python3').write_text('#!'+python+'\nimport os,sys\nif len(sys.argv)==2 and sys.argv[1] in '+repr([str(shell/'scripts'/x) for x in ['preferences.py','team-state.py','asset-health.py']])+':os.execv('+repr(python)+',sys.argv)\nraise SystemExit(125)\n')
        for tool in ['sh','bash','hyprctl','nmcli','bluetoothctl','brightnessctl','wpctl','wl-copy','wl-paste','cliphist','grim','slurp','swash','powerprofilesctl','pw-play','qs','systemctl','kitty','uwsm','pkill','xdg-open']:
            (commands/tool).write_text('#!'+python+'\nraise SystemExit(125)\n')
        for file in commands.iterdir():file.chmod(0o700)
        runtime=base/'runtime';runtime.mkdir(mode=0o700)
        env={**os.environ,'MANNCO_ASSET_DIR':str(Path.home()/'.local/share/mannco/tf2-local/current'),'MANNCO_TEAM_DIR':str(base/'teams'),'XDG_CONFIG_HOME':str(base/'config'),'XDG_DATA_HOME':str(base/'data'),'XDG_STATE_HOME':str(base/'state'),'XDG_RUNTIME_DIR':str(runtime),'QT_QPA_PLATFORM':'offscreen','QT_QUICK_BACKEND':'software','DBUS_SESSION_BUS_ADDRESS':'unix:path='+str(base/'missing-session'),'DBUS_SYSTEM_BUS_ADDRESS':'unix:path='+str(base/'missing-system'),'PIPEWIRE_REMOTE':'mannco-no-pipewire','PATH':str(commands),'NO_AT_BRIDGE':'1','HYPRLAND_INSTANCE_SIGNATURE':'','WAYLAND_DISPLAY':'mannco-offscreen-no-display','DISPLAY':''}
        for label,panel in [('greeter','greeter'),('greeter-kde','greeter'),('launcher','launcher'),('control','control'),('fallback-control','control'),('greeter-picker','greeter')]:
            file=shell/('greeter.qml' if panel=='greeter' else 'shell.qml')
            if label=='greeter-picker':
                file=shell/'picker.qml';file.write_text((shell/'greeter.qml').read_text().replace('ShellRoot {','ShellRoot {\n    Component.onCompleted: { root.choosing=true; root.authenticating=true; root.status="Choose your team for this boot" }',1))
            if label=='greeter-kde':
                file=shell/'kde.qml';file.write_text((shell/'greeter.qml').read_text().replace('ShellRoot {','ShellRoot {\n    Component.onCompleted: root.selectDesktop("kde")',1))
            output=OUT/(label+'.png')
            try:
                result=subprocess.run(['/usr/bin/qs','-p',str(file),'--no-color'],env={**env,'MANNCO_KDE_AVAILABLE':'1','MANNCO_ASSET_DIR':str(base/'missing-assets') if label.startswith('fallback') else env['MANNCO_ASSET_DIR'],'MANNCO_CAPTURE':panel,'MANNCO_IMAGE':str(output),'GREETD_SOCK':str(base/'unavailable.sock')},capture_output=True,text=True,timeout=8)
            except subprocess.TimeoutExpired as error:
                log=(error.stdout or b'').decode()+(error.stderr or b'').decode()
                (OUT/(label+'.log')).write_text(log)
                raise RuntimeError(log) from error
            log=result.stdout+result.stderr;(OUT/(label+'.log')).write_text(log)
            if result.returncode or 'CAPTURE PASS' not in log:raise RuntimeError(log)
            print('Rendered',output)

if __name__=='__main__':main()
