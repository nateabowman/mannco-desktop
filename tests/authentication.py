"""Real Quickshell Greetd client against a fake socket. No PAM/session acceptance."""
import json, os, socket, struct, subprocess, threading, pwd, time
from pathlib import Path
VM_MODE = 'rdinit=/mc-init' in Path('/proc/cmdline').read_text()

class FakeGreetd:
    def __init__(self,path,mode):
        self.mode=mode.removeprefix('kde-');self.requests=[];self.error=None;self.step=0
        self.socket=socket.socket(socket.AF_UNIX);self.socket.bind(str(path));self.socket.listen();self.socket.settimeout(30 if VM_MODE else 8)
        self.thread=threading.Thread(target=self.serve,daemon=True);self.thread.start()
    def serve(self):
        try:
            conn,_=self.socket.accept();conn.settimeout(30 if VM_MODE else 8)
            with conn:
                def read(n):
                    data=b''
                    while len(data)<n:
                        part=conn.recv(n-len(data))
                        if not part:raise EOFError()
                        data+=part
                    return data
                while True:
                    try:length=struct.unpack('<I',read(4))[0]
                    except EOFError:break
                    request=json.loads(read(length));self.requests.append(request);kind=request['type']
                    if kind=='create_session':
                        response={'type':'auth_message','auth_message_type':'secret','auth_message':'Password:'}
                    elif kind=='post_auth_message_response':
                        if self.mode=='failure':response={'type':'error','error_type':'auth_error','description':'Fixture authentication failed'}
                        elif self.mode=='multi' and self.step==0:
                            self.step+=1;response={'type':'auth_message','auth_message_type':'visible','auth_message':'Employee code:'}
                        else:response={'type':'success'}
                    elif kind=='start_session' and self.mode=='launch-failure':response={'type':'error','error_type':'error','description':'Fixture launch failed'}
                    elif kind in ('cancel_session','start_session'):response={'type':'success'}
                    else:raise ValueError('Unexpected request '+kind)
                    raw=json.dumps(response).encode();conn.sendall(struct.pack('<I',len(raw))+raw)
        except Exception as error:self.error=error
        finally:self.socket.close()

def verify(shell,base,env):
    original=(shell/'greeter.qml').read_text()
    for mode in ['success','tty2-success','failure','cancel','multi','double','picker-cancel','write-failure','cached','launch-failure','cancel-during-write','kde-success','kde-failure','kde-cancel','kde-launch-failure','kde-frozen','kde-unavailable']:
        path=base/('g-'+mode+'.sock');server=FakeGreetd(path,mode)
        directory=base/('teams-'+mode)
        if mode=='write-failure':directory.write_text('not a directory')
        else:directory.mkdir()
        user=pwd.getpwuid(os.getuid()).pw_name
        if mode=='cached':
            (directory/(str(os.getuid())+'.json')).write_text(json.dumps({'uid':os.getuid(),'boot_id':Path('/proc/sys/kernel/random/boot_id').read_text().strip(),'team':'BLU','rotation_start':time.time()}))
        hook='''
    property int fixturePrompts: 0
    Timer { interval: 60; running: true; onTriggered: { if ("MODE".indexOf("kde-") === 0) root.selectDesktop("kde"); root.start("USER") } }
    Timer { interval: 4000; running: true; onTriggered: { console.log("GREETER FIXTURE TIMEOUT"); Qt.quit() } }
    Timer { interval: 30; running: true; repeat: true; onTriggered: {
        if (!root.choosing || root.teamPending) return
        if ("MODE" === "picker-cancel") { root.cancel(); console.log("GREETER FIXTURE PASS picker-cancel"); Qt.quit() }
        else if ("MODE" === "write-failure" && root.status.indexOf("could not be saved") >= 0) { console.log("GREETER FIXTURE PASS write-failure"); Qt.quit() }
        else { root.selectTeam("RED"); if ("MODE" === "double") root.selectTeam("BLU"); if ("MODE" === "cancel-during-write") { root.cancel(); console.log("GREETER FIXTURE PASS cancel-during-write"); Qt.quit() } }
    } }
    Connections {
        target: Greetd
        function onAuthMessage(message,error,required,echoResponse) {
            if (!required) return
            root.fixturePrompts++
            if ("MODE" === "kde-frozen") root.selectDesktop("mannco")
            console.log("FIXTURE PROMPT " + message + " ECHO " + echoResponse)
            Qt.callLater(function() {
                if ("MODE" === "cancel" || "MODE" === "kde-cancel") { root.cancel(); console.log("GREETER FIXTURE PASS MODE"); Qt.quit() }
                else Greetd.respond(root.fixturePrompts === 1 ? "fixture-password" : "fixture-code")
            })
        }
        function onAuthFailure(message) { if ("MODE" === "failure" || "MODE" === "kde-failure") { console.log("GREETER FIXTURE PASS MODE"); Qt.quit() } }
        function onError(error) { if ("MODE" === "launch-failure" || "MODE" === "kde-launch-failure") { console.log("GREETER FIXTURE PASS MODE"); Qt.quit() } }
        function onLaunched() { console.log("GREETER FIXTURE PASS MODE") }
    }
'''.replace('MODE',mode).replace('USER',user)
        if VM_MODE:hook=hook.replace('interval: 4000','interval: 30000')
        file=shell/('fixture-'+mode+'.qml');file.write_text(original.replace('ShellRoot {','ShellRoot {\n'+hook,1))
        # QEMU TCG startup is substantially slower than a native Qt process.
        deadline = 45 if VM_MODE else 6
        result=subprocess.run(['/usr/bin/qs','-p',str(file),'--no-color'],env={**env,'GREETD_SOCK':str(path),'MANNCO_TEAM_DIR':str(directory),'MANNCO_TTY2':'1' if mode=='tty2-success' else '0','MANNCO_KDE_AVAILABLE':'0' if mode in ('kde-unavailable','tty2-success') else '1'},capture_output=True,text=True,timeout=deadline)
        server.thread.join(timeout=1)
        output=result.stdout+result.stderr
        if 'GREETER FIXTURE PASS '+mode not in output:raise RuntimeError(output)
        starts=[x for x in server.requests if x['type']=='start_session'];responses=[x for x in server.requests if x['type']=='post_auth_message_response']
        if mode=='tty2-success':
            assert len(starts)==1 and starts[0]['cmd']==['/usr/local/libexec/mannco-tty2-session'],server.requests
            assert starts[0]['env']==['MANNCO_TEAM=RED'],starts
        if mode in ('success','multi','double','cached','launch-failure','kde-unavailable'):
            assert len(starts)==1 and starts[0]['cmd']==['uwsm','start','-e','-D','Hyprland','hyprland.desktop'],server.requests
            assert len(responses)==(2 if mode=='multi' else 1)
            assert starts[0]['env']==['MANNCO_TEAM='+('BLU' if mode=='cached' else 'RED')],starts
        if mode in ('kde-success','kde-launch-failure','kde-frozen'):
            assert len(starts)==1 and starts[0]['cmd']==['/usr/lib/plasma-dbus-run-session-if-needed','/usr/bin/startplasma-wayland'],server.requests
            assert len(responses)==1 and starts[0]['env']==[],server.requests
            assert not list(directory.glob('*.json')), 'KDE must bypass team persistence'
        if mode in ('cancel','picker-cancel','cancel-during-write','kde-cancel'):assert any(x['type']=='cancel_session' for x in server.requests) and not starts
        if mode in ('failure','write-failure','kde-failure'):assert not starts
        print('Greetd fake socket:',mode,'PASS')
