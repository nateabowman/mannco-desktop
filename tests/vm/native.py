"""Native guest checks, including real clipboard and PAM. Never run on the host."""
import json,os,subprocess,time,shutil,traceback,importlib.util,copy,tempfile
from pathlib import Path
if 'rdinit=/mc-init' not in Path('/proc/cmdline').read_text():raise RuntimeError('Disposable guest required')
ROOT=Path('/opt/mannco');OUT=Path('/results/native');OUT.mkdir(parents=True,exist_ok=True)
checks=[];procs=[]
for marker in ['complete.json','failed']:(OUT/marker).unlink(missing_ok=True)
def check(ok,label,detail=''):
 checks.append({'function':label,'passed':bool(ok),'detail':detail});(OUT/'checks.json').write_text(json.dumps(checks,indent=2));print('PASS' if ok else 'FAIL',label,detail,flush=True)
 if not ok:raise AssertionError(label)
def wait(fn,seconds=30):
 end=time.monotonic()+seconds
 while time.monotonic()<end:
  try:
   value=fn()
   if value:return value
  except (RuntimeError,ValueError,KeyError,subprocess.TimeoutExpired):pass
  time.sleep(.2)
 return None
def command(args,env,timeout=20,allow=False):
 if args[0]=='qs' and 'ipc' in args:
  args=args[:args.index('ipc')+1]+['--any-display']+args[args.index('ipc')+1:];env={**env,'QT_QPA_PLATFORM':'offscreen'}
 if args[0]=='wl-copy':
  with tempfile.TemporaryFile(mode='w+t') as error:
   r=subprocess.run(args,env=env,stdout=subprocess.PIPE,stderr=error,text=True,timeout=timeout);error.seek(0);r.stderr=error.read()
 else:r=subprocess.run(args,env=env,capture_output=True,text=True,timeout=timeout)
 if r.returncode and not allow:raise RuntimeError(str(args)+r.stdout+r.stderr)
 return r.stdout
base=Path('/tmp/mc-native');shutil.rmtree(base,ignore_errors=True);base.mkdir();runtime=base/'runtime';runtime.mkdir(mode=0o700)
shell=base/'shell';shutil.copytree(ROOT/'shell',shell)
# Software-emulated window resizing can block longer than a native CPU.
ops=shell/'scripts/window-ops.py';ops.write_text(ops.read_text().replace('timeout=5','timeout=30'))
operations=shell/'services/Operations.qml';operations.write_text(operations.read_text().replace('interval: 15000','interval: 120000'))
s=(shell/'shell.qml').read_text().replace('import QtQuick','import QtQuick\nimport QtTest\nimport Quickshell.Io',1)
for name in ['Launcher','Control','Diagnostics','ClockIn','Directives','Switcher','DateTime','Lock','Feedback','NotifHistory']:
 s=s.replace('    '+name+' { }','    '+name+' { id: test'+name+' }')
s=s.replace('ShellRoot {','''ShellRoot {
 TestCase {id:pointer;when:false}
 Connections { target:Shell; function onSessionRequested(index) {console.log("Guest session action",index)} function onLockRequested() {console.log("Guest lock requested; idle enabled",Preferences.idle.enabled)} }
 function find(item,key) {
  if ((item.text===key || item.accessibleName===key || item.placeholder===key) && item.visible && item.width>0 && (typeof item.clicked==="function" || typeof item.moved==="function" || typeof item.accepted==="function")) return item
  for (var child of (item.children || [])) {var found=find(child,key);if(found)return found}
  return null
 }
 function reveal(item) {var p=item.parent;while(p){if(p.contentY!==undefined && p.contentItem){var y=item.mapToItem(p.contentItem,0,0).y;p.contentY=Math.max(0,Math.min(y-12,p.contentHeight-p.height))}p=p.parent}}
 IpcHandler {target:"native"
  function probe():string {return JSON.stringify({clock:testClockIn.needed,inputFocus:testLauncher.fixtureInput.activeFocus,inputText:testLauncher.fixtureInput.text,status:testLock.status,prompt:testLock.authPrompt,busy:testLock.authBusy,operation:{state:Operations.state,label:Operations.label,message:Operations.message},feedback:{showing:testFeedback.showing,failed:testFeedback.failed},clipboard:{entries:Clipboard.entries,pending:Clipboard.pending,message:Clipboard.message,preview:Clipboard.preview},launcher:{results:testLauncher.results.map(x=>({name:x.name,id:x.id,copy:x.copy,command:x.command})),context:!!testLauncher.contextItem,review:testLauncher.commandReview},search:{error:Search.error,pending:Search.pending},idleDim:Shell.idleDim})}
  function welcome():void {testClockIn.needed=false}
  function lockSubmit(value:string):void {testLock.submit(value)}
  function lockCancel():void {testLock.abortAuth()}
  function click(panel:string,key:string):bool {var panels={launcher:testLauncher,control:testControl,diagnostics:testDiagnostics,session:testDirectives,clock:testDateTime,switcher:testSwitcher,notifications:testNotifHistory};if(!pointer.waitForPolish(panels[panel].contentItem,5000))return false;pointer.waitForRendering(panels[panel].contentItem,5000);var item=find(panels[panel].contentItem,key);if(!item || !item.enabled)return false;reveal(item);pointer.waitForPolish(item,5000);pointer.waitForRendering(item,5000);pointer.wait(100);var point=item.mapToItem(panels[panel].contentItem,0,0);console.log('Guest click',key,point.x,point.y,item.width,item.height);pointer.mouseClick(panels[panel].contentItem,point.x+item.width/2,point.y+item.height/2);return true}
  function field(panel:string,key:string,value:string):bool {var panels={launcher:testLauncher,control:testControl,diagnostics:testDiagnostics};var item=find(panels[panel].contentItem,key);if(!item)return false;item.text=value;return true}
  function focus(panel:string,key:string):string {var panels={control:testControl,diagnostics:testDiagnostics};var item=find(panels[panel].contentItem,key);if(!item)return "missing";item.forceActiveFocus();pointer.wait(100);var parent=item.parent;while(parent){if(parent.contentY!==undefined && parent.contentItem){var p=item.mapToItem(parent.contentItem,0,0);if(p.y<parent.contentY-1 || p.y+item.height>parent.contentY+parent.height+1)return "hidden"}parent=parent.parent}return item.activeFocus?"visible":"unfocused"}
  function clip(action:string,id:string):void {Clipboard.request(action,id,action==="clear")}
  function query(value:string):void {testLauncher.fixtureInput.text=value;testLauncher.fixtureInput.forceActiveFocus()}
  function failingLaunch():void {Shell.launch({id:"broken",name:"Broken application",execute:function(){throw new Error("fixture launch failure")}})}
  function windowAction(action:string,address:string,arg:string):bool {return Windows.act(action,address,arg)}
 }
''',1);(shell/'shell.qml').write_text(s)
launcher=shell/'panels/Launcher.qml';launcher.write_text(launcher.read_text().replace('    id: win','    id: win\n    property alias fixtureInput: input',1))
p=shell/'lock/Lock.qml';s=p.read_text().replace('    property bool waiting: false','    property bool waiting: false\n    readonly property bool authPrompt: pam.responseRequired\n    readonly property bool authBusy: pam.active\n    function abortAuth() { pam.abort(); status="Authentication cancelled. Enter to retry." }');p.write_text(s)
env={**os.environ,'XDG_RUNTIME_DIR':str(runtime),'XDG_CONFIG_HOME':str(base/'config'),'XDG_STATE_HOME':str(base/'state'),'XDG_DATA_HOME':str(base/'data'),'XDG_CACHE_HOME':str(base/'cache'),'AQ_BACKEND':'drm','LIBSEAT_BACKEND':'seatd','AQ_NO_MODIFIERS':'1','MANNCO_TEAM_DIR':str(base/'teams'),'LP_NUM_THREADS':'2'}
spec=importlib.util.spec_from_file_location('guestprefs',ROOT/'shell/scripts/preferences.py');prefs=importlib.util.module_from_spec(spec);spec.loader.exec_module(prefs)
initial={'version':prefs.VERSION,**copy.deepcopy(prefs.DEFAULTS)};initial['idle']['enabled']=False;initial['motion']['mode']='disabled'
profile=base/'config/mannco';profile.mkdir(parents=True);(profile/'preferences.json').write_text(json.dumps(initial))
config=base/'hyprland.lua';config.write_text('hl.monitor({output="",mode="1280x800@30",position="0x0",scale=1})\nhl.config({animations={enabled=false},misc={disable_hyprland_logo=true,disable_splash_rendering=true}})\n')
def spawn(args,log,e=env):
 f=(OUT/log).open('w');p=subprocess.Popen(args,env=e,stdout=f,stderr=subprocess.STDOUT,stdin=subprocess.DEVNULL);procs.append(p);return p
try:
 bus=subprocess.Popen(['dbus-daemon','--session','--nofork','--print-address'],env=env,stdout=subprocess.PIPE,text=True);procs.append(bus);env['DBUS_SESSION_BUS_ADDRESS']=bus.stdout.readline().strip()
 compositor=spawn(['Hyprland','-c',str(config),'--i-am-really-stupid'],'compositor.log')
 def socket_ready():
  if compositor.poll() is not None:raise ChildProcessError('Compositor exited: '+(OUT/'compositor.log').read_text()[-1000:])
  return next(iter(runtime.glob('hypr/*/.socket.sock')),None)
 socket=wait(socket_ready,90);check(socket,'compositor starts')
 env['HYPRLAND_INSTANCE_SIGNATURE']=socket.parent.name
 check(wait(lambda:command(['hyprctl','monitors','-j'],env),90),'compositor responds')
 command(['hyprctl','output','create','headless'],env);command(['hyprctl','eval','hl.monitor({output="Virtual-1",disabled=true})'],env);command(['hyprctl','eval','hl.monitor({output="HEADLESS-1",mode="1280x800@30",position="0x0",scale=1})'],env);command(['hyprctl','dispatch','hl.dsp.focus({monitor="HEADLESS-1"})'],env)
 env['WAYLAND_DISPLAY']=next(p.name for p in runtime.glob('wayland-*') if not p.name.endswith('.lock'))
 # Install shell controls into the private guest profile so Lua shortcuts use them.
 installed=base/'config/quickshell/mannco';installed.parent.mkdir(parents=True);shutil.copytree(shell,installed);shell=installed
 command(['hyprctl','eval','dofile("/opt/mannco/hypr/mannco.lua")'],env)
 apps=base/'data/applications';apps.mkdir(parents=True,exist_ok=True)
 (apps/'mannco-native-fixture.desktop').write_text('[Desktop Entry]\nType=Application\nName=Mannco Native Fixture\nExec=/usr/bin/kitty --class mannco-native-fixture --title Native-Fixture /usr/bin/sleep 600\nCategories=Utility;\nActions=New;\n[Desktop Action New]\nName=New fixture window\nExec=/usr/bin/kitty --class mannco-native-fixture --title Native-Action /usr/bin/sleep 600\n')
 spawn(['qs','-p',str(shell),'--no-color'],'shell.log')
 (OUT/'environment.json').write_text(json.dumps(env))
 def ipc(*args):return command(['qs','-p',str(shell),'ipc','call','mannco',*args],env)
 def native(*args):return command(['qs','-p',str(shell),'ipc','call','native',*args],env)
 def state():return json.loads(ipc('state'))
 def probe():return json.loads(native('probe'))
 def click(panel,key):check(wait(lambda:native('click',panel,key).strip()=='true',10),'click '+panel+' / '+key);time.sleep(.3)
 def keys(*args):
  time.sleep(.3)
  if len(args)==1:native('query',args[0])
  else:command(['wtype',*args],env)
 from input import Keyboard
 keyboard=Keyboard()
 def screenshot(name):
  if os.environ.get('MANNCO_VM_CAPTURE','1')!='1':return
  command(['grim','-l','0','-o','HEADLESS-1',str(OUT/(name+'.png'))],env,timeout=30)
 check(wait(lambda:state(),90),'production shell starts');check(wait(lambda:json.loads(ipc('health'))['preferences']['ready']),'preferences ready');native('welcome');ipc('preference','idle','enabled','false');ipc('preference','motion','mode','"disabled"')
 mode=os.environ.get('MANNCO_VM_POWER_MODE','')
 if mode:
  if mode=='suspend':
   Path('/sys/class/rtc/rtc0/wakealarm').write_text('0');Path('/sys/class/rtc/rtc0/wakealarm').write_text('+10')
  ipc('toggle','session');click('session',{'reboot':'Reboot','shutdown':'Shut down','suspend':'Suspend'}[mode])
  if mode=='suspend':
   check(wait(lambda:state()['secure']),'suspend establishes secure lock')
   check(wait(lambda:probe()['operation']['state'] in ['success','failure'],60),'suspend returns')
   check(probe()['operation']['state']=='success','actual systemctl suspend / resume',probe()['operation']['message'])
   check(state()['secure'],'resume stays securely locked')
  else:
   check(state()['open']=='session','power action waits for confirmation')
   with open('/dev/console','w') as console:console.write('MANNCO_POWER_CONFIRM '+mode+'\n')
   click('session','Confirm');time.sleep(20)
   check(False,'guest must stop after '+mode,probe()['operation']['message'])
  raise SystemExit(0)
 if os.environ.get('MANNCO_VM_PHASE') not in ['workflows','apps','clipboard']:
  check(len(state()['screens'])==1,'one bar and taskbar output');screenshot('desktop')
  for key,panel in [('v','clipboard'),('period','emoji'),('x','control'),('space','launcher'),('Tab','switcher'),('c','notifications'),('Escape','session')]:
   ipc('close');keyboard.shortcut(key);check(wait(lambda:state()['open']==panel),'shortcut '+key+' opens '+panel);keys('-k','Escape');check(wait(lambda:state()['open']=='',60),'Escape closes '+panel)
  for panel in ['launcher','control','engineer','switcher','clock','notifications','diagnostics','session','clipboard','emoji']:
   ipc('toggle',panel);check(state()['open']==panel,'open '+panel);screenshot(panel);ipc('close')
  # Focus must scroll the selected control into view, for buttons, fields, sliders.
  ipc('toggle','control')
  for key in ['Shell audio: silent','Text scale','Wi-Fi password (cleared after use)','Preferences / import / export / reset']:
   check(native('focus','control',key).strip()=='visible','keyboard focus reveals '+key)
  click('control','Idle lock: off');click('control','Idle lock: on')
  for key in ['Stay awake: off','Stay awake: on','DND: off','DND: on','Critical bypass: on','Critical bypass: off','Shell audio: silent','Shell audio: enabled','5 minutes','15 minutes','30 minutes','Motion: reduced','Motion: full','Motion: disabled']:
   click('control',key)
  ipc('preference','idle','enabled','false')
  for method in ['volumeUp','volumeDown','volumeMute','micMute','brightnessUp','brightnessDown','media']:
   ipc(method,*(['toggle'] if method=='media' else []));check(wait(lambda:probe()['operation']['state']=='failure' and probe()['feedback']['showing']),'unavailable feedback '+method)
  native('failingLaunch');check(state()['pendingLaunches']==0,'failed launch leaves no pending request')
 if os.environ.get('MANNCO_VM_PHASE')=='controls':
  (OUT/'complete.json').write_text(json.dumps({'passed':True,'checks':len(checks),'phase':'controls'}));raise SystemExit(0)
 if os.environ.get('MANNCO_VM_PHASE') not in ['apps','clipboard']:
  ipc('close');ipc('toggle','launcher');keys('= (2+3)*4');check(wait(lambda:probe()['launcher']['results'] and probe()['launcher']['results'][0]['copy']=='20'),'calculator arithmetic');keys('-k','Return');check(wait(lambda:state()['open']=='',60),'calculator result copied');check(command(['wl-paste','--no-newline'],env).strip()=='20','real calculator clipboard')
  ipc('toggle','emoji');keys('grinning');check(wait(lambda:probe()['launcher']['results']),'emoji search');keys('-k','Return');check(wait(lambda:state()['open']=='',60),'emoji copies and closes');check(command(['wl-paste','--no-newline'],env).strip()=='😀','real emoji clipboard')
 if os.environ.get('MANNCO_VM_PHASE')!='clipboard':
  ipc('toggle','launcher');keys('Mannco Native Fixture');check(wait(lambda:probe()['launcher']['results'] and probe()['launcher']['results'][0]['id']=='mannco-native-fixture'),'application search')
  keys('-M','shift','-k','F10','-m','shift');check(wait(lambda:probe()['launcher']['context']),'keyboard application menu');screenshot('application-context');click('launcher','Favorite');click('launcher','Unfavorite');click('launcher','New fixture window')
  def clients():return json.loads(command(['hyprctl','clients','-j'],env))
  client=wait(lambda:next((x for x in clients() if x.get('class')=='mannco-native-fixture'),None),30);check(client,'desktop action opens a real window');address=client['address']
  command(['hyprctl','monitors','-j'],env);time.sleep(5)
  def current():return next(x for x in clients() if x['address']==address)
  for action,arg in [('maximize',''),('maximize',''),('minimize',''),('restore',''),('workspace','2'),('workspace','1'),*[("snap",x) for x in ['left','right','tl','tr','bl','br','center']],('focus','')]:
   check(native('windowAction',action,address,arg).strip()=='true','window action accepted '+action+' '+arg);check(wait(lambda:probe()['operation']['state']=='success',180),'window action completed '+action+' '+arg)
   if action=='snap':check(current()['floating'] and all(x>0 for x in current()['size']),'snap geometry '+arg)
  native('windowAction','close',address,'');check(wait(lambda:not any(x['address']==address for x in clients())),'close window')
 # Clipboard capture, preview, pin, deletion, clear confirmation and restart.
 command(['wl-copy','native clipboard test'],env);time.sleep(1);ipc('toggle','clipboard');check(wait(lambda:any('native clipboard test' in x['name'] for x in probe()['clipboard']['entries'])),'clipboard capture');entries=probe()['clipboard']['entries'];item=next(x for x in entries if 'native clipboard test' in x['name']);native('clip','preview',item['id']);check(wait(lambda:probe()['clipboard']['preview']['text']=='native clipboard test'),'clipboard text preview');native('clip','pin',item['id']);check(wait(lambda:any(x.get('pinned') for x in probe()['clipboard']['entries'])),'clipboard pin');native('clip','clear','');check(wait(lambda:not any(not x.get('pinned') for x in probe()['clipboard']['entries'])),'clear preserves pins');pin=next(x for x in probe()['clipboard']['entries'] if x.get('pinned'));native('clip','delete',pin['id']);check(wait(lambda:not probe()['clipboard']['entries']),'delete pin')
 ipc('close');ipc('toggle','launcher');keys('> touch /tmp/mannco-reviewed-command');keys('-k','Return');check(wait(lambda:bool(probe()['launcher']['review'])),'command requires review');check(not Path('/tmp/mannco-reviewed-command').exists(),'command waits for confirmation');click('launcher','Execute command');check(wait(lambda:Path('/tmp/mannco-reviewed-command').exists()),'confirmed command executes')
 ipc('toggle','diagnostics');native('field','diagnostics','/absolute/path/preferences.json',str(base/'export.json'));click('diagnostics','Export');check(wait(lambda:(base/'export.json').exists()),'export preferences');click('diagnostics','Compact');check(json.loads(ipc('preferences'))['appearance']['density']=='compact','compact density');click('diagnostics','Import');click('diagnostics','Replace preferences');check(wait(lambda:json.loads(ipc('preferences'))['appearance']['density']=='comfortable'),'import preferences');click('diagnostics','Refresh tools');click('diagnostics','Retry save');click('diagnostics','motion');check(wait(lambda:json.loads(ipc('preferences'))['motion']['mode']=='full'),'reset preference section');ipc('preference','motion','mode','"disabled"');ipc('close')
 # Session lock: real pam_unix validates the existing disposable account.
 ipc('lock');check(wait(lambda:state()['secure']),'Wayland lock secured');screenshot('lock')
 native('lockSubmit','');check(wait(lambda:probe()['prompt']),'real PAM password challenge');native('lockCancel');check(wait(lambda:not probe()['busy'] and state()['secure']),'PAM cancellation keeps secure lock')
 native('lockSubmit','');check(wait(lambda:probe()['prompt']),'PAM retry challenge');native('lockSubmit','incorrect-disposable-password');check(wait(lambda:'failed' in probe()['status'].lower() and state()['secure'],20),'wrong password denied while locked');screenshot('lock-denied')
 native('lockSubmit','');check(wait(lambda:probe()['prompt']),'PAM second retry');native('lockSubmit','Wardogs-Disposable-Guest-Only');check(wait(lambda:not state()['locked'] and not state()['secure']),'correct password unlocks through real PAM')
 # Execute actual logout, with a click through its confirmation UI.
 ipc('toggle','session');click('session','Log out');check(state()['open']=='session','logout awaits confirmation');click('session','Cancel');check(compositor.poll() is None,'cancel leaves session running');click('session','Log out');click('session','Confirm');check(wait(lambda:compositor.poll() is not None),'confirmed logout exits compositor')
 (OUT/'complete.json').write_text(json.dumps({'passed':True,'checks':len(checks),'authentication':'real pam_unix; no unlock bypass'}))
except Exception:
 traceback.print_exc()
 (OUT/'failed').touch()
finally:
 if 'keyboard' in locals():keyboard.close()
 for p in ([] if os.environ.get('MANNCO_VM_DEBUG') else reversed(procs)):
  if p.poll() is None:
   p.terminate()
   try:p.wait(timeout=10)
   except subprocess.TimeoutExpired:p.kill();p.wait()
