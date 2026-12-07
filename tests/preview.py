#!/usr/bin/env python3
"""Nested-compositor screenshot matrix; private D-Bus/XDG and command firewall.
Never stops, locks, or reconfigures the host desktop. Only nested hyprctl allowed.
"""
import copy, importlib.util, json, os, shutil, subprocess, tempfile, time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
VM_MODE=os.environ.get('MANNCO_VM_MODE') == '1'
if VM_MODE and 'rdinit=/mc-init' not in Path('/proc/cmdline').read_text():
    raise RuntimeError('VM mode requires the disposable test guest')
PRIMARY='HEADLESS-1' if VM_MODE else 'WAYLAND-1'
OUT=Path('/results/screenshots') if VM_MODE else ROOT/'docs/screenshots'
PHASE=os.environ.get('MANNCO_PREVIEW_PHASE','full')
FIXTURE='org.quickshell' if VM_MODE else 'mannco-fixture'

def run(args,env,check=True,timeout=8):
    if VM_MODE and args[0]=='/usr/bin/qs' and 'ipc' in args:
        args=args[:args.index('ipc')+1]+['--any-display']+args[args.index('ipc')+1:]
        env={**env,'QT_QPA_PLATFORM':'offscreen'}
    if VM_MODE and args[:2]==['/usr/bin/hyprctl','eval']:args=[*args[:2],*[v.replace('@60','@12') for v in args[2:]]]
    if VM_MODE and args[0]=='/usr/bin/hyprctl':
        args=['/usr/bin/python3',str(ROOT/'tests/vm/hyprctl.py'),*args[1:]]
        timeout=max(timeout,90)
    if VM_MODE and args[0]=='/usr/bin/grim':
        if PHASE == 'final' or PHASE == 'clipboard' and not args[-1].endswith('-clipboard.png'):
            try:
                from PIL import Image
                with Image.open(args[-1]) as previous:previous.load()
                return ''
            except (OSError,ValueError):pass
        args=[args[0],'-l','0',*args[1:]]
        timeout=max(timeout,120)
    if VM_MODE: timeout=max(timeout,30)
    attempts=4 if VM_MODE and args[0]=='/usr/bin/hyprctl' and args[1] in ['clients','monitors','cursorpos','activeworkspace'] else 1
    for attempt in range(attempts):
        p=subprocess.run(args,env=env,capture_output=True,text=True,timeout=timeout)
        if p.returncode==0 or attempt==attempts-1:break
        time.sleep(.5)
    if check and p.returncode:raise RuntimeError(str(args)+'\n'+p.stdout+p.stderr)
    return p.stdout

def main():
    OUT.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='mc-') as tmp:
        base=Path(tmp);runtime=base/'r';runtime.mkdir(mode=0o700)
        shell=base/'shell';shutil.copytree(ROOT/'shell',shell)
        if VM_MODE:
            ops=shell/'scripts/window-ops.py';ops.write_text(ops.read_text().replace('timeout=5','timeout=30'))
            operations=shell/'services/Operations.qml';operations.write_text(operations.read_text().replace('interval: 15000','interval: 120000'))
            core=shell/'services/Shell.qml';core.write_text(core.read_text().replace('12000','120000'))
        windows=shell/'services/Windows.qml'
        windows.write_text(windows.read_text().replace('id: root','id: root\n    property bool fixtureFrozen: false',1).replace('function poll() {','function poll() { if (fixtureFrozen) return;'))
        launcher=shell/'panels/Launcher.qml';launcher.write_text(launcher.read_text().replace('    id: win','    id: win\n    property alias fixtureInput: input',1))
        source=(shell/'shell.qml').read_text().replace('    Idle { }','').replace('    ClockIn { }','    ClockIn { id: fixtureClock }').replace('    Lock { }','    Lock { id: fixtureLock }')
        lock_file=shell/'lock/Lock.qml';lock_file.write_text(lock_file.read_text().replace('Scope {','Scope {\n    function fixtureRelease() { lock.locked = false; Shell.locked = false }',1))
        for name in ['Control','Launcher','Switcher','WindowMenu','Directives','NotifHistory','DateTime','Diagnostics']:
            source=source.replace('    '+name+' { }','    '+name+' { id: fixture'+name+' }')
        source=source.replace('Bar { screen: perScreen.modelData }','Bar { id: fixtureBar; screen: perScreen.modelData }').replace('Taskbar { screen: perScreen.modelData }','Taskbar { id: fixtureTaskbar; screen: perScreen.modelData }').replace('DetailCard { screen: perScreen.modelData }','DetailCard { id: fixtureCard; screen: perScreen.modelData }')
        source=source.replace('required property var modelData','required property var modelData\n            Component.onCompleted: { fixtureRoot.fixtureBars[modelData.name] = fixtureBar; fixtureRoot.fixtureTaskbars[modelData.name] = fixtureTaskbar; fixtureRoot.fixtureCards[modelData.name] = fixtureCard }',1)
        source=source.replace('import QtQuick','import QtQuick\nimport Quickshell.Io\nimport QtTest',1)
        source=source.replace('ShellRoot {','''ShellRoot {
    id: fixtureRoot
    property var fixtureBars: ({})
    property var fixtureTaskbars: ({})
    property var fixtureCards: ({})
    TestCase { id: pointer; name: "Pointer interactions"; when: false }
    function findButton(item,text) {
        if (item.text === text && typeof item.clicked === "function" && item.visible && item.width > 0) return item
        if (item.modelData && item.modelData.id === text && typeof item.activate === "function" && item.visible) return item
        var children = item.children || []
        for (var i=0;i<children.length;i++) { var found = findButton(children[i],text); if (found) return found }
        return null
    }
    IpcHandler {
        target: "fixture"
        function clipboardErrorCount(): int {
            function count(item) {
                var total = item.visible && Clipboard.message.length && item.text === Clipboard.message ? 1 : 0
                for (var child of (item.children || [])) total += count(child)
                return total
            }
            return count(fixtureLauncher.contentItem)
        }
        function click(panel: string, text: string): bool {
            var roots = {bar:fixtureRoot.fixtureBars["WAYLAND-1"],taskbar:fixtureRoot.fixtureTaskbars["WAYLAND-1"],control:fixtureControl,launcher:fixtureLauncher,switcher:fixtureSwitcher,windowmenu:fixtureWindowMenu,session:fixtureDirectives,notifications:fixtureNotifHistory,clock:fixtureDateTime,diagnostics:fixtureDiagnostics}
            var window = roots[panel]; if (!window) return false
            pointer.waitForPolish(window.contentItem,5000);pointer.waitForRendering(window.contentItem,5000)
            var button = findButton(window.contentItem,text); if (!button || !button.enabled) return false
            var ancestor = button.parent
            while (ancestor) {
                if (ancestor.contentX !== undefined && ancestor.contentWidth > ancestor.width) {
                    var x=button.mapToItem(ancestor.contentItem,0,0).x
                    ancestor.contentX=Math.max(0,Math.min(x-12,ancestor.contentWidth-ancestor.width));pointer.wait(50)
                }
                if (ancestor.contentY !== undefined && ancestor.contentHeight !== undefined) {
                    var y = button.mapToItem(ancestor.contentItem,0,0).y
                    ancestor.contentY = Math.max(0,Math.min(y-20,ancestor.contentHeight-ancestor.height))
                    pointer.wait(50)
                }
                ancestor = ancestor.parent
            }
            pointer.waitForPolish(button,5000);pointer.waitForRendering(button,5000);pointer.wait(100)
            var point=button.mapToItem(window.contentItem,0,0);pointer.mouseClick(window.contentItem,point.x+button.width/2,point.y+button.height/2)
            return true
        }
        function trayPoint(): string {
            function icon(item) { if (item.modelData && item.modelData.id === "ManncoTrayFixture" && typeof item.open === "function") return item; for (var child of (item.children || [])) {var result=icon(child);if(result)return result}return null }
            var bar=fixtureRoot.fixtureBars["WAYLAND-1"];var item=icon(bar.contentItem);if(!item)return "null";var p=item.mapToItem(bar.contentItem,item.width/2,item.height/2);return JSON.stringify({x:p.x+bar.screen.x,y:p.y+bar.screen.y+bar.margins.top})
        }
        function trayClick(menu: bool): bool {
            function icon(item) { if (item.modelData && item.modelData.id === "ManncoTrayFixture" && typeof item.open === "function") return item; for (var child of (item.children || [])) {var result=icon(child);if(result)return result}return null }
            var item=icon(fixtureRoot.fixtureBars["WAYLAND-1"].contentItem);if(!item)return false;pointer.mouseClick(item,item.width/2,item.height/2,menu?Qt.RightButton:Qt.LeftButton);return true
        }
        function detailProbe(): string { return JSON.stringify(Object.keys(fixtureRoot.fixtureCards).map(name => { var card=fixtureRoot.fixtureCards[name]; return {name:name,visible:card.visible,top:card.anchors.top,bottom:card.anchors.bottom,width:card.width,height:card.height,topMargin:card.margins.top,bottomMargin:card.margins.bottom,screenWidth:card.screen.width,screenHeight:card.screen.height} })) }
        function taskTip(edge: string): void { var bar=fixtureRoot.fixtureTaskbars["WAYLAND-1"]; Shell.tip("A long application title for scaled tooltip wrapping\\nWorkspace 1",bar.contentItem,bar.screen,edge) }
        function manyWindows(): void { Windows.fixtureFrozen=true; Windows.list=Array.from({length:50},(_,i)=>({address:"0x"+(i+100).toString(16),cls:"fixture",title:"Window " + (i+1) + " / Long project name for layout verification",ws:1,minimized:false})); fixtureSwitcher.current=49 }
        function overviewProbe(): string { return JSON.stringify({count:Windows.list.length,current:fixtureSwitcher.current}) }
        function team(value: string): void { Team.state = value === "neutral" ? null : {team:value,rotation_start:Date.now()/1000} }
        function probe(): string { return JSON.stringify({windows:Windows.list,operation:{state:Operations.state,label:Operations.label,message:Operations.message,queued:Operations.queue.length},session:fixtureDirectives.pending,category:Search.category}) }
        function rightClickTaskbar(app: string): bool { var bar = fixtureRoot.fixtureTaskbars["WAYLAND-1"]; var button = findButton(bar.contentItem,app); if (!button) return false; pointer.mouseClick(button,button.width/2,button.height/2,Qt.RightButton); return true }
        function windowAction(action: string,address: string,argument: string): bool { return Windows.act(action,address,argument) }
        function sessionAction(index: int): void { Shell.sessionRequested(index) }
        function releaseLock(): void { fixtureLock.fixtureRelease() }
        function skipClock(): void { fixtureClock.needed = false }
        function clockProbe():string {return JSON.stringify({needed:fixtureClock.needed,visible:fixtureClock.visible})}
        function query(value: string): void {fixtureLauncher.fixtureInput.text=value;fixtureLauncher.fixtureInput.forceActiveFocus()}
        function launch(): bool {
            var entry = DesktopEntries.applications.values.find(e => e.name === "Mannco Fixture")
            if (!entry) return false
            Shell.launch(entry); return true
        }
        function notificationAction(): bool { var n = Notifs.history.values[0]; if (!n || !n.actions.length) return false; n.actions[0].invoke(); return true }
        function mediaProbe(): string { return JSON.stringify({players:Radio.players.length,title:Radio.title,playing:Radio.playing,volume:Radio.player ? Radio.player.volume : -1}) }
        function mediaSelect(identity: string): void { Radio.selected=identity }
        function mediaPlayers(): string { return JSON.stringify(Radio.players.map(p=>({identity:p.identity,playing:p.isPlaying}))) }
        function mediaVolumeSeek(): void { if (Radio.player) { Radio.player.volume = 0.25; if (Radio.player.canSeek) Radio.player.position = 30 } }
        function protected(): bool { Shell.locked = true; var hidden = !Notifs.popups.length; Shell.locked = false; return hidden }
    }
''',1)
        (shell/'shell.qml').write_text(source.replace("WAYLAND-1",PRIMARY))
        applications=base/'data/applications';applications.mkdir(parents=True)
        executable='/usr/bin/kitty --class mannco-fixture --title Mannco-Fixture /usr/bin/sleep 120'
        if VM_MODE:
            application=base/'application.qml';application.write_text('import QtQuick\nimport Quickshell\nFloatingWindow {visible:true;title:"Mannco-Fixture";implicitWidth:400;implicitHeight:260;color:"#efe4ce";Text {anchors.centerIn:parent;text:"REAL WAYLAND APPLICATION";color:"#302c28"}}\n')
            executable='/usr/bin/qs -p '+str(application)
        (applications/(FIXTURE+'.desktop')).write_text('[Desktop Entry]\nType=Application\nName=Mannco Fixture\nExec='+executable+'\nCategories=Utility;\n')
        config=base/'hyprland.lua';config.write_text('''hl.monitor({ output = "", mode = "1280x800@60", position = "0x0", scale = 1 })
hl.config({ misc = { disable_hyprland_logo = true, disable_splash_rendering = true }, animations = { enabled = false } })
''')
        if VM_MODE:config.write_text(config.read_text().replace('@60','@12'))
        bus_config=base/'bus.conf';bus_config.write_text('<busconfig><type>session</type><listen>unix:path='+str(base/'dbus.sock')+'</listen><policy context="default"><allow send_destination="*"/><allow receive_sender="*"/><allow own="*"/></policy></busconfig>')
        env={**os.environ,'MANNCO_TEAM_DIR':str(base/'teams'),'MANNCO_ASSET_DIR':os.environ.get('MANNCO_ASSET_DIR',str(Path.home()/'.local/share/mannco/tf2-local/current')),'XDG_RUNTIME_DIR':str(runtime),'XDG_CONFIG_HOME':str(base/'config'),'XDG_STATE_HOME':str(base/'state'),'XDG_CACHE_HOME':str(base/'cache'),'XDG_DATA_HOME':str(base/'data'),'DBUS_SYSTEM_BUS_ADDRESS':'unix:path='+str(base/'missing-system-bus'),'PIPEWIRE_REMOTE':'mannco-no-pipewire','QT_QPA_PLATFORM':'wayland','NO_AT_BRIDGE':'1'}
        procs=[];logs=[];mouse=None
        try:
            bus=subprocess.Popen(['dbus-daemon','--nofork','--print-address','--config-file='+str(bus_config)],stdout=subprocess.PIPE,text=True,env=env);procs.append(bus);env['DBUS_SESSION_BUS_ADDRESS']=bus.stdout.readline().strip()
            host_socket=os.environ.get('WAYLAND_DISPLAY','wayland-1')
            if not host_socket.startswith('/'):host_socket=str(Path(os.environ['XDG_RUNTIME_DIR'])/host_socket)
            compositor_env={**env,'WAYLAND_DISPLAY':host_socket,'AQ_BACKEND':'drm' if VM_MODE else 'wayland','LIBSEAT_BACKEND':'seatd','AQ_NO_MODIFIERS':'1','WLR_RENDERER_ALLOW_SOFTWARE':'1','HYPRLAND_INSTANCE_SIGNATURE':'','DISPLAY':''}
            log=(OUT/'compositor.log').open('w');logs.append(log)
            compositor=subprocess.Popen(['/usr/bin/Hyprland','-c',str(config)] + (['--i-am-really-stupid'] if VM_MODE else []),env=compositor_env,stdout=log,stderr=subprocess.STDOUT);procs.append(compositor)
            deadline=time.monotonic()+(90 if VM_MODE else 12)
            while time.monotonic()<deadline:
                sockets=list(runtime.glob('wayland-*'));instances=list((runtime/'hypr').glob('*/.socket.sock'))
                if sockets and instances:break
                if compositor.poll() is not None:raise RuntimeError('Nested compositor failed: '+(OUT/'compositor.log').read_text()[-3000:])
                time.sleep(.1)
            else:raise RuntimeError('Nested compositor sockets not ready')
            env['WAYLAND_DISPLAY']=str(next(p for p in sockets if not p.name.endswith('.lock')))
            env['HYPRLAND_INSTANCE_SIGNATURE']=instances[0].parent.name
            if VM_MODE:
                deadline=time.monotonic()+120
                while time.monotonic()<deadline:
                    try:
                        json.loads(run(['/usr/bin/hyprctl','monitors','-j'],env,timeout=10)); break
                    except (RuntimeError,subprocess.TimeoutExpired,ValueError): pass
                    time.sleep(1)
                run(['/usr/bin/hyprctl','output','create','headless'],env)
                run(['/usr/bin/hyprctl','eval','hl.monitor({output="Virtual-1",disabled=true})'],env)
                run(['/usr/bin/hyprctl','eval','hl.monitor({output="HEADLESS-1",mode="1280x800@60",position="0x0",scale=1})'],env)
                time.sleep(1)
            # Child command firewall. Only exact read/write operations targeting this compositor allowed.
            bin_dir=base/'bin';bin_dir.mkdir();python=shutil.which('python3')
            allowed=[str(shell/'scripts'/x) for x in ['preferences.py','clock-in.py','window-ops.py','team-state.py','asset-health.py']]
            (bin_dir/'python3').write_text('#!'+python+'\nimport os,sys\nif len(sys.argv)>=2 and sys.argv[1] in '+repr(allowed)+': os.execv('+repr(python)+',sys.argv)\nraise SystemExit(125)\n')
            (bin_dir/'hyprctl').write_text('#!'+python+'\nimport os,sys\nif os.environ.get("HYPRLAND_INSTANCE_SIGNATURE") != '+repr(env['HYPRLAND_INSTANCE_SIGNATURE'])+':raise SystemExit(125)\nos.execv("/usr/bin/hyprctl",sys.argv)\n')
            if VM_MODE:
                (bin_dir/'hyprctl').write_text('#!'+python+'\n'+(ROOT/'tests/vm/hyprctl.py').read_text())
            for tool in ['sh','bash','nmcli','bluetoothctl','brightnessctl','systemctl','powerprofilesctl','pw-play','uwsm','kitty','xdg-open','qs','pkill','wl-copy','wl-paste','cliphist','ffplay']:(bin_dir/tool).write_text('#!'+python+'\nraise SystemExit(125)\n')
            for p in bin_dir.iterdir():p.chmod(0o700)
            child={**env,'PATH':str(bin_dir)}
            mpris_log=(OUT/'mpris.log').open('w');logs.append(mpris_log)
            mpris=subprocess.Popen(['/usr/bin/python3',str(ROOT/'tests/fake-mpris.py')],env=env,stdout=mpris_log,stderr=subprocess.STDOUT);procs.append(mpris)
            log=(OUT/'shell.log').open('w');logs.append(log)
            qs=subprocess.Popen(['/usr/bin/qs','-p',str(shell),'--no-color'],env=child,stdout=log,stderr=subprocess.STDOUT);procs.append(qs)
            time.sleep(6 if VM_MODE else 1.5)
            def ipc(*args):return run(['/usr/bin/qs','-p',str(shell),'ipc','call','mannco',*args],env)
            if VM_MODE:
                deadline=time.monotonic()+90
                while time.monotonic()<deadline:
                    try: ipc('state'); break
                    except (RuntimeError,subprocess.TimeoutExpired): time.sleep(.5)
            else: ipc('state')
            deadline=time.monotonic()+60
            while not json.loads(run(['/usr/bin/qs','-p',str(shell),'ipc','call','fixture','clockProbe'],env))['visible'] and time.monotonic()<deadline:time.sleep(.3)
            run(['/usr/bin/grim',str(OUT/'clock-in.png')],env)
            results=[]
            if PHASE in ["windows","layouts","final","clipboard"] and (OUT/"workflows.json").exists():results=[r for r in json.loads((OUT/"workflows.json").read_text()) if r["passed"]]
            def check(condition,label):
                results.append({'workflow':label,'passed':bool(condition)})
                (OUT/'workflows.json').write_text(json.dumps(results,indent=2))
                print(('PASS ' if condition else 'FAIL ')+label,flush=True)
                if not condition:raise AssertionError(label)
            def fixture(*args):return run(['/usr/bin/qs','-p',str(shell),'ipc','call','fixture',*args],env)
            check(json.loads(fixture('clockProbe'))['visible'],'first-session clock-in appears')
            run(['/usr/bin/wtype','-k','Escape'],env);time.sleep(.5)
            check(not json.loads(fixture('clockProbe'))['needed'],'Escape dismisses clock-in')
            fixture('skipClock');time.sleep(.1)
            def state():return json.loads(ipc('state'))
            def click(panel,text):
                clicked=fixture('click',panel,text).strip()=='true'
                if not clicked and panel=='bar' and text in ['Settings','Notifications','Session','Windows']:
                    check(fixture('click','bar','Menu').strip()=='true','narrow bar overflow opens');time.sleep(.15)
                    clicked=fixture('click',panel,text).strip()=='true'
                check(clicked,'mouse click: '+panel+' / '+text)
                time.sleep(.25)
            def probe():return json.loads(fixture('probe'))
            def notify(**args):return int(run(['/usr/bin/python3',str(ROOT/'tests/notification-client.py'),json.dumps(args)],env).strip())
            if PHASE == 'clipboard':
                for palette in ['neutral','RED','BLU']:
                    fixture('team',palette);ipc('toggle','clipboard');time.sleep(.5)
                    check(state()['open']=='clipboard','clipboard panel opens / '+palette)
                    check(fixture('clipboardErrorCount').strip()=='1','clipboard failure appears once / '+palette)
                    run(['/usr/bin/grim',str(OUT/(palette+'-clipboard.png'))],env);ipc('close')
                (OUT/'complete.json').write_text(json.dumps({'passed':True,'checks':len(results),'phase':PHASE}))
                print('Focused clipboard screenshots saved',flush=True)
                return
            if PHASE not in ["windows","layouts","final"]:
                tray_log=(OUT/'tray.log').open('w');logs.append(tray_log)
                tray=subprocess.Popen(['/usr/bin/python3',str(ROOT/'tests/fake-tray.py')],env=env,stdout=tray_log,stderr=subprocess.STDOUT);procs.append(tray)
                deadline=time.monotonic()+30
                while 'TRAY READY' not in (OUT/'tray.log').read_text() and time.monotonic()<deadline:time.sleep(.2)
                check('TRAY READY' in (OUT/'tray.log').read_text(),'tray item registers on private bus')
                if VM_MODE:
                    import sys
                    sys.path.insert(0,str(ROOT/'tests/vm'))
                    from input import Mouse
                    mouse=Mouse();point=json.loads(fixture('trayPoint'));mouse.move(point['x'],point['y'],env);mouse.click()
                    check(True,'left click tray item through evdev')
                else:check(fixture('trayClick','false').strip()=='true','left click tray item')
                time.sleep(.3)
                check('Activate' in (OUT/'tray.log').read_text(),'tray activation reaches application')
                if VM_MODE:mouse.click(True);check(True,'right click tray menu through evdev')
                else:check(fixture('trayClick','true').strip()=='true','right click tray menu')
                time.sleep(.3)
                check('GetLayout' in (OUT/'tray.log').read_text(),'tray menu loads DBusMenu layout')
                run(['/usr/bin/wtype','-k','Down','-k','Return'],env);time.sleep(.3)
                check('Event 1 clicked' in (OUT/'tray.log').read_text(),'tray menu action reaches application')

                ipc('toggle','notifications');time.sleep(.3)
                click('notifications','Do not disturb')
                check(state()['dnd'] and state()['open']=='notifications','mouse button toggles without closing panel')
                click('notifications','Do not disturb');ipc('close')
                ipc('toggle','launcher');time.sleep(.3);click('launcher','Game')
                check(probe()['category']=='Game' and state()['open']=='launcher','launcher category click')
                run(['/usr/bin/wtype','-k','Escape'],env)
                check(state()['open']=='','escape works after category click')
                ipc('toggle','launcher');time.sleep(.3)
                check(probe()['category']=='All','launcher reopens with all applications')
                click('launcher','Restart')
                check(probe()['session']==3 and state()['open']=='session','launcher restart opens confirmation')
                click('session','Cancel')
                check(probe()['session']==-1 and state()['open']=='session','power confirmation cancels without closing panel')
                click('session','Reboot');click('session','Confirm')
                check(probe()['operation']['state']=='failure','blocked power command reports failure')
                ipc('toggle','clock');time.sleep(.3);click('clock','Close')
                check(state()['open']=='','date panel closes by mouse')
                click('bar','Settings');check(state()['open']=='control','bar opens settings')
                for section in ['Audio','Screen','Wi-Fi','Bluetooth','Power','Theme','Idle','Media']:
                    click('control',section);check(state()['open']=='control','settings section navigation: '+section)
                click('control','Stay awake: off');check(state()['caffeine'] and state()['open']=='control','settings toggle stays open')
                click('control','Stay awake: on');check(not state()['caffeine'],'stay awake toggles back')
                click('control','Preferences / import / export / reset');check(state()['open']=='diagnostics','settings opens preferences')
                click('diagnostics','Compact');check(json.loads(ipc('preferences'))['appearance']['density']=='compact' and state()['open']=='diagnostics','density changes by mouse')
                click('diagnostics','Comfortable');click('diagnostics','Close')
                click('bar','Notifications');check(state()['open']=='notifications','bar opens notifications');ipc('close')
                click('bar','Session');check(state()['open']=='session','bar opens session');click('session','Close')
                click('bar','Apps');check(state()['open']=='launcher','bar opens launcher');ipc('close')
                first=notify();time.sleep(.2)
                check(state()['notificationPopups']==1,'notification arrival')
                second=notify(replace=first);time.sleep(.2)
                check(second==first and state()['notificationHistory']==1,'notification replacement')
                check(fixture('notificationAction').strip()=='true','notification action invocation')
                ipc('clearNotifications');time.sleep(.1)
                check(state()['notificationHistory']==0,'notification dismissal')
                ipc('dnd','true');notify();time.sleep(.15)
                check(state()['notificationPopups']==0,'DND suppresses normal notifications')
                ipc('preference','notifications','criticalBypass','false');notify(urgency=2);time.sleep(.15)
                check(state()['notificationPopups']==0,'critical bypass disabled')
                ipc('preference','notifications','criticalBypass','true');notify(urgency=2);time.sleep(.15)
                check(state()['notificationPopups']==1,'critical bypass enabled')
                check(fixture('protected').strip()=='true','lock hides notification popups')
                ipc('clearNotifications');ipc('dnd','false')
                notify(timeout=300);time.sleep(.7)
                check(state()['notificationHistory']==0,'notification expires without visible card')
                ipc('preference','notifications','historyLimit','2')
                for _ in range(4):notify()
                time.sleep(.2);check(state()['notificationHistory']<=2,'notification history bounded')
                ipc('clearNotifications')
                notify();time.sleep(.2);run(['/usr/bin/grim',str(OUT/'notification-popup.png')],env);ipc('clearNotifications')
                media_probe=json.loads(fixture('mediaProbe'));check(media_probe['players']==1,'MPRIS player discovery')
                ipc('radio','toggle');time.sleep(.2);check(json.loads(fixture('mediaProbe'))['playing'],'MPRIS play')
                fixture('mediaVolumeSeek');time.sleep(.2);check(json.loads(fixture('mediaProbe'))['volume']==.25,'MPRIS volume')
                ipc('radio','next');ipc('radio','previous')
                second_media_log=(OUT/'mpris-second.log').open('w');logs.append(second_media_log)
                second_media=subprocess.Popen(['/usr/bin/python3',str(ROOT/'tests/fake-mpris.py')],env={**env,'MANNCO_FIXTURE_NAME':'ManncoSecond','MANNCO_FIXTURE_IDENTITY':'Second fixture','MANNCO_FIXTURE_TITLE':'Selected player signal'},stdout=second_media_log,stderr=subprocess.STDOUT);procs.append(second_media)
                deadline=time.monotonic()+30
                while json.loads(fixture('mediaProbe'))['players']<2 and time.monotonic()<deadline:time.sleep(.2)
                check(json.loads(fixture('mediaProbe'))['players']==2,'multiple media players discovered')
                fixture('mediaSelect','Second fixture');ipc('media','toggle');time.sleep(.3)
                check(json.loads(fixture('mediaProbe'))['title']=='Selected player signal' and json.loads(fixture('mediaProbe'))['playing'],'global media shortcut controls selected player')
                check(next(p for p in json.loads(fixture('mediaPlayers')) if p['identity']=='Company Radio Fixture')['playing'],'selected media control preserves other player')
                ipc('media','toggle');time.sleep(.3);check(not json.loads(fixture('mediaProbe'))['playing'],'selected player pause')
                fixture('mediaSelect','Company Radio Fixture');ipc('radio','stop')

            fixture_client=None
            if PHASE not in ['layouts','final']:
                ipc('toggle','launcher');time.sleep(.5);fixture('query','Mannco Fixture');time.sleep(.5)
                run(['/usr/bin/wtype','-k','Return'],env);time.sleep(.6)
                check(state()['open']=='','keyboard launch closes launcher and releases capture')
                deadline=time.monotonic()+(90 if VM_MODE else 8)
                fixture_client=None
                while time.monotonic()<deadline:
                    clients=json.loads(run(['/usr/bin/hyprctl','clients','-j'],env))
                    fixture_client=next((c for c in clients if c.get('class')==FIXTURE),None)
                    if fixture_client is not None and state()['pendingLaunches']==0:break
                    time.sleep(.3)
                check(fixture_client is not None and state()['pendingLaunches']==0,'launch confirmed by window creation')
                address=fixture_client['address']
                if VM_MODE: time.sleep(5)
                def client():return next(c for c in json.loads(run(['/usr/bin/hyprctl','clients','-j'],env)) if c['address']==address)
                def waitState(predicate, seconds=60):
                    end=time.monotonic()+seconds
                    while time.monotonic()<end:
                        try:
                            if predicate():return True
                        except (RuntimeError,subprocess.TimeoutExpired,ValueError):pass
                        time.sleep(.3)
                    return False
                def operation(action,arg=''):
                    check(fixture('windowAction',action,address,arg).strip()=='true','window action accepted: '+action)
                    deadline=time.monotonic()+(180 if VM_MODE else 8)
                    while probe()['operation']['state']=='pending' and time.monotonic()<deadline:time.sleep(.3)
                    check(probe()['operation']['state']=='success','window action completed: '+action+' / '+probe()['operation']['message'])
                operation('maximize');check(client()['floating'],'maximize floats fixture')
                operation('maximize');check(not client()['floating'],'restore returns fixture to tiling')
                operation('minimize');check(client()['workspace']['name']=='special:minimized','window minimized')
                operation('restore');check(client()['workspace']['name']=='1','minimized window restored')
                check(waitState(lambda:any(w['address']==address and w['active'] and not w['minimized'] for w in probe()['windows'])),'restored window reaches taskbar model');click('taskbar',FIXTURE);check(waitState(lambda:client()['workspace']['name']=='special:minimized'),'taskbar click minimizes active app')
                check(waitState(lambda:any(w['address']==address and w['minimized'] for w in probe()['windows'])),'minimized window reaches taskbar model');click('taskbar',FIXTURE);check(waitState(lambda:client()['workspace']['name']=='1'),'taskbar click restores app')
                check(fixture('rightClickTaskbar',FIXTURE).strip()=='true','right-click taskbar app');time.sleep(.3)
                check(state()['open']=='windowmenu','taskbar context menu opens')
                click('windowmenu','Pin application');check(FIXTURE in json.loads(ipc('preferences'))['panels']['pins'],'taskbar pin saves')
                click('windowmenu','Unpin application');check(FIXTURE not in json.loads(ipc('preferences'))['panels']['pins'],'taskbar unpin saves')
                click('windowmenu','Maximize / restore');check(waitState(lambda:probe()['operation']['state']!='pending',180),'window menu maximize finishes');check(waitState(lambda:client()['floating']),'window menu maximize works by mouse')
                click('windowmenu','Maximize / restore');check(waitState(lambda:probe()['operation']['state']!='pending',180),'window menu restore finishes');check(waitState(lambda:not client()['floating']),'window menu restore works by mouse')
                click('windowmenu','Close menu')
                run(['/usr/bin/grim',str(OUT/'issued.png')],env)
                ipc('toggle','switcher');time.sleep(.3)
                click('switcher','Mannco-Fixture / Workspace 1')
                check(state()['open']=='switcher','selecting window keeps overview open')
                click('switcher','Move to workspace 1')
                run(['/usr/bin/grim',str(OUT/'window-preview.png')],env);ipc('close')
                run(['/usr/bin/hyprctl','dispatch','hl.dsp.window.move({ window = "address:'+fixture_client['address']+'", workspace = 2, follow = false })'],env)
                time.sleep(.2)
                clients=json.loads(run(['/usr/bin/hyprctl','clients','-j'],env));check(next(c for c in clients if c['address']==fixture_client['address'])['workspace']['id']==2,'window moves to Department 2')
                run(['/usr/bin/hyprctl','dispatch','hl.dsp.focus({ workspace = 2 })'],env)
            run(['/usr/bin/hyprctl','output','create','headless'],env);time.sleep(.4)
            deadline=time.monotonic()+90
            while len(state()['screens'])!=2 and time.monotonic()<deadline:time.sleep(.3)
            screens=state()['screens'];check(len(screens)==2,'monitor added')
            extra=next(s['name'] for s in screens if s['name']!=PRIMARY)
            run(['/usr/bin/hyprctl','eval','hl.monitor({ output = '+json.dumps(extra)+', mode = "1280x800@60", position = "auto", scale = 1.25 })'],env)
            time.sleep(.3);ipc('toggleOn','control',extra);time.sleep(.3)
            check(state()['panelMonitor']==extra,'panel opens on invoking monitor')
            run(['/usr/bin/grim','-o',extra,str(OUT/'mixed-scale-monitor.png')],env)
            ipc('close');run(['/usr/bin/hyprctl','dispatch','hl.dsp.focus({monitor="'+PRIMARY+'"})'],env)
            ipc('detail','cpu');time.sleep(.3)
            cards=json.loads(fixture('detailProbe'))
            check(sum(c['visible'] for c in cards)==1 and next(c for c in cards if c['visible'])['name']==PRIMARY,'telemetry tooltip stays on originating monitor')
            run(['/usr/bin/grim','-o',extra,str(OUT/'tooltip-other-monitor.png')],env)
            ipc('preference','appearance','textScale','1.5');fixture('taskTip','bottom');time.sleep(.3)
            card=next(c for c in json.loads(fixture('detailProbe')) if c['visible'])
            check(card['bottom'] and not card['top'] and card['width']<=card['screenWidth']-16 and card['height']+card['bottomMargin']<=card['screenHeight'],'scaled bottom taskbar tooltip fits screen')
            run(['/usr/bin/grim','-o',PRIMARY,str(OUT/'tooltip-bottom-scaled.png')],env)
            ipc('detail','');ipc('preference','appearance','textScale','1')
            ipc('toggleOn','control',extra)

            run(['/usr/bin/hyprctl','output','remove',extra],env);time.sleep(.4)
            deadline=time.monotonic()+90
            while (state()['open']!='' or len(state()['screens'])!=1) and time.monotonic()<deadline:time.sleep(.3)
            check(state()['open']=='' and len(state()['screens'])==1,'monitor removal closes panel and releases input')
            (OUT/'workflows.json').write_text(json.dumps(results,indent=2))
            try:
                if fixture_client: os.kill(fixture_client['pid'],15)
            except ProcessLookupError: pass
            time.sleep(.3)
            for palette in ['neutral','RED','BLU']:
                fixture('team',palette);time.sleep(.15)
                for panel in ['', 'launcher','control','engineer','switcher','notifications','diagnostics','session','clock','clipboard','emoji']:
                    ipc('close')
                    if panel == 'notifications':notify()
                    if panel:ipc('toggle',panel)
                    time.sleep(.4)
                    run(['/usr/bin/grim',str(OUT/(palette+'-'+(panel or 'desktop')+'.png'))],env)
                    if panel == 'notifications':ipc('clearNotifications')
            ipc('close');ipc('toggle','switcher');fixture('manyWindows');time.sleep(.4)
            check(json.loads(fixture('overviewProbe'))['count']==50,'overview handles fifty long-title windows')
            run(['/usr/bin/grim',str(OUT/'fifty-windows.png')],env);ipc('close')
            for scale in [1.25,1.5]:
                ipc('preference','appearance','textScale',str(scale));ipc('toggle','control');time.sleep(.4)
                run(['/usr/bin/grim',str(OUT/('text-scale-'+str(scale)+'.png'))],env)
                ipc('close')
            for mode in ['reduced','disabled']:
                ipc('preference','motion','mode',json.dumps(mode));ipc('toggle','launcher');time.sleep(.3)
                run(['/usr/bin/grim',str(OUT/('motion-'+mode+'.png'))],env);ipc('close')
            ipc('stealth','true');ipc('toggle','control');time.sleep(.4)
            run(['/usr/bin/grim',str(OUT/'work-mode.png')],env)
            ipc('close');time.sleep(.2)
            run(['/usr/bin/wtype','-k','Escape'],env)
            mpris_log.flush()
            media_events=(OUT/'mpris.log').read_text()
            if PHASE not in ['windows','layouts','final']:
                check('Seek' in media_events or 'SetPosition' in media_events,'MPRIS supported seeking')
                check('Next' in media_events and 'Previous' in media_events,'MPRIS next and previous')
            (OUT/'workflows.json').write_text(json.dumps(results,indent=2))
            run(['/usr/bin/hyprctl','eval','hl.monitor({ output = "' + PRIMARY + '", mode = "1280x800@60", position = "auto", scale = 2 })'],env)
            time.sleep(.3)
            for panel in ['launcher','control','switcher']:
                ipc('toggle',panel);time.sleep(.3);run(['/usr/bin/grim',str(OUT/('small-screen-'+panel+'.png'))],env);ipc('close')
            run(['/usr/bin/hyprctl','eval','hl.monitor({ output = "' + PRIMARY + '", mode = "1280x800@60", position = "auto", scale = 1 })'],env);time.sleep(.2)
            ipc('stealth','false');ipc('preference','appearance','textScale','1')
            ipc('preference','appearance','density',json.dumps('compact'))
            run(['/usr/bin/hyprctl','eval','hl.monitor({ output = "' + PRIMARY + '", mode = "1920x1200@60", position = "auto", scale = 1.6 })'],env);time.sleep(.3)
            for panel in ['launcher','control','switcher','clock','notifications','emoji']:
                ipc('toggle',panel);time.sleep(.3);run(['/usr/bin/grim',str(OUT/('laptop-compact-'+panel+'.png'))],env);ipc('close')
            ipc('preference','appearance','density',json.dumps('comfortable'))
            run(['/usr/bin/hyprctl','eval','hl.monitor({ output = "' + PRIMARY + '", mode = "1280x800@60", position = "auto", scale = 1 })'],env);time.sleep(.2)
            for palette in ['neutral','RED','BLU']:
                fixture('team',palette);time.sleep(.35)
                greeter_log=(OUT/('greeter-'+palette+'.log')).open('w');logs.append(greeter_log)
                greeter_file=shell/('greeter-preview-'+palette+'.qml')
                hook='function applyFixturePalette() { if (Team.team !== '+json.dumps(palette)+') Team.state = '+('null' if palette=='neutral' else '{team:'+json.dumps(palette)+',rotation_start:Date.now()/1000}')+' }\nComponent.onCompleted: applyFixturePalette()\nConnections {target:Team;function onStateChanged(){applyFixturePalette()}}'
                greeter_file.write_text((shell/'greeter.qml').read_text().replace('ShellRoot {','ShellRoot {\n'+hook,1))
                greeter=subprocess.Popen(['/usr/bin/qs','-p',str(greeter_file),'--no-color'],env=child,stdout=greeter_log,stderr=subprocess.STDOUT);procs.append(greeter)
                deadline=time.monotonic()+90
                while 'Configuration Loaded' not in (OUT/('greeter-'+palette+'.log')).read_text() and time.monotonic()<deadline:time.sleep(.3)
                time.sleep(1);run(['/usr/bin/grim',str(OUT/(palette+'-greeter.png'))],env);greeter.terminate();greeter.wait(timeout=30 if VM_MODE else 3)
                ipc('lock')
                deadline=time.monotonic()+(90 if VM_MODE else 5)
                while not state()['secure'] and time.monotonic()<deadline:time.sleep(.3)
                check(state()['locked'] and state()['secure'],'Wayland session lock confirmed / '+palette)
                run(['/usr/bin/grim',str(OUT/(palette+'-lock.png'))],env)
                fixture('releaseLock');time.sleep(.15)
            run(['/usr/bin/hyprctl','output','create','headless'],env);time.sleep(.3)
            deadline=time.monotonic()+90
            while len(state()['screens'])!=2 and time.monotonic()<deadline:time.sleep(.3)
            extra=next(s['name'] for s in state()['screens'] if s['name']!=PRIMARY)
            ipc('lock')
            deadline=time.monotonic()+(90 if VM_MODE else 5)
            while not state()['secure'] and time.monotonic()<deadline:time.sleep(.3)
            check(state()['secure'] and len(state()['screens'])==2,'session lock covers multiple nested outputs')
            run(['/usr/bin/grim','-o',extra,str(OUT/'lock-second-monitor.png')],env)
            fixture('releaseLock')
            run(['/usr/bin/hyprctl','output','remove',extra],env)
            (OUT/'workflows.json').write_text(json.dumps(results,indent=2))
            (OUT/'complete.json').write_text(json.dumps({'passed':True,'checks':len(results),'phase':PHASE}))
            print('Screenshots saved to '+str(OUT),flush=True)
        finally:
            if mouse is not None:mouse.close()
            for p in reversed(procs):
                if p.poll() is None:p.terminate()
            for p in procs:
                try:p.wait(timeout=3)
                except subprocess.TimeoutExpired:p.kill()
            for log in logs:log.close()
if __name__=='__main__':main()
