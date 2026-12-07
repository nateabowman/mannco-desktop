"""Remaining shortcuts, taskbar settings, file search, sound and network failures."""
import json,os,subprocess,time
from pathlib import Path
from input import Keyboard
if 'rdinit=/mc-init' not in Path('/proc/cmdline').read_text():raise RuntimeError('Disposable guest required')
ROOT=Path('/home/demo/.config/quickshell/mannco');OUT=Path('/results/extras');OUT.mkdir(exist_ok=True);checks=[];procs=[]
PHASE=os.environ.get('MANNCO_VM_PHASE','full')
if PHASE=='network' and (OUT/'checks.json').exists():checks=[x for x in json.loads((OUT/'checks.json').read_text()) if x['passed']]
e={'PATH':'/usr/bin','HOME':'/home/demo','USER':'demo','LANG':'C.UTF-8','XDG_RUNTIME_DIR':'/run/user/1000','DBUS_SESSION_BUS_ADDRESS':'unix:path=/run/user/1000/bus','QT_QUICK_BACKEND':'software','LP_NUM_THREADS':'1'}
e['HYPRLAND_INSTANCE_SIGNATURE']=next(Path('/run/user/1000/hypr').glob('*/.socket.sock')).parent.name
e['WAYLAND_DISPLAY']=next(x.name for x in Path('/run/user/1000').glob('wayland-*') if not x.name.endswith('.lock'))
def run(a,timeout=30):
 p=subprocess.run(a,env={**e,'QT_QPA_PLATFORM':'offscreen'},user=1000,group=1000,capture_output=True,text=True,timeout=timeout)
 if p.returncode:raise RuntimeError(p.stdout+p.stderr)
 return p.stdout
def ipc(target,*a):return run(['qs','-p',str(ROOT),'ipc','--any-display','call',target,*a])
def wait(fn,seconds=60):
 end=time.monotonic()+seconds
 while time.monotonic()<end:
  try:
   if fn():return True
  except (RuntimeError,ValueError,subprocess.TimeoutExpired):pass
  time.sleep(.3)
 return False
def check(ok,label):
 checks.append({'function':label,'passed':bool(ok)});(OUT/'checks.json').write_text(json.dumps(checks,indent=2));print('PASS' if ok else 'FAIL',label,flush=True)
 if not ok:raise AssertionError(label)
def pref(section,key,value):return ipc('mannco','preference',section,key,json.dumps(value))
s=ROOT/'shell.qml';source=s.read_text()
if 'target:"guest-extras"' not in source:
 source=source.replace('ShellRoot {','''ShellRoot {
 id:guestRoot
 property var guestTaskbars: ({})
 IpcHandler {target:"guest-extras"
  function state():string {return JSON.stringify({media:{count:Radio.players.length,selected:Radio.selected,title:Radio.title,playing:Radio.playing},search:{paths:Search.files,pending:Search.pending,error:Search.error},sound:Sounds.lastPlayed,network:{state:Network.state,message:Network.message},bars:Object.values(guestRoot.guestTaskbars).map(b=>({top:b.anchors.top,bottom:b.anchors.bottom,hiding:b.hiding,height:b.height,visible:b.visible}))})}
  function select(value:string):void {Radio.selected=value}
  function query(value:string):void {Search.setQuery(value)}
  function sound():void {Shell.fx("click")}
  function network(action:string):void {Network.run({action:action})}
  function cancelNetwork():void {Network.cancel()}
  function retryNetwork():void {Network.retry()}
 }
''',1).replace('Taskbar { screen: perScreen.modelData }','Taskbar {id:guestTaskbar;screen:perScreen.modelData;Component.onCompleted:guestRoot.guestTaskbars[screen.name]=guestTaskbar}')
 s.write_text(source)
# A same-event-loop retry exercises callbacks from the cancelled old process.
if 'function raceRetry' not in source:
 source=source.replace('function cancelNetwork():void {Network.cancel()}', 'function cancelNetwork():void {Network.cancel()}\n  function raceRetry():void {Network.run({action:"scan"});Network.cancel();Network.retry()}')
 s.write_text(source)
def state():return json.loads(ipc('guest-extras','state'))
def shell():return json.loads(ipc('mannco','state'))
def health():return json.loads(ipc('mannco','health'))
def output():return next(x for x in health()['audio']['outputs'] if x['default'])
def microphone():return next(x for x in health()['audio']['inputs'] if x['default'])
check(wait(lambda:health()['preferences']['ready'] and state()['bars']),'extras shell ready')
check(not shell()['locked'],'extras start authenticated')
pref('idle','enabled',False);run(['hyprctl','eval','dofile("/opt/mannco/hypr/mannco.lua")'])
k=Keyboard()
network_helper=ROOT/'scripts/network.py'
network_original=Path('/opt/mannco/shell/scripts/network.py').read_text()
# Keep scan pending long enough to cancel on a software-rendered guest. This
# applies only to the private test copy, and is restored even after a failure.
network_helper.write_text(network_original.replace('import ', 'import time; time.sleep(5) # disposable VM cancellation fixture\nimport ',1))
try:
 if PHASE != 'network':
  ipc('mannco','close')
  # Real hardware-key bindings reach the selected real PipeWire devices.
  ipc('guest-audio','volume','output','1','0.4');k.key('VolumeUp');check(wait(lambda:abs(output()['volume']-.45)<.01),'XF86 volume-up key controls default output')
  k.key('VolumeDown');check(wait(lambda:abs(output()['volume']-.4)<.01),'XF86 volume-down key controls default output')
  muted=output()['muted'];k.key('VolumeMute');check(wait(lambda:output()['muted']!=muted),'XF86 output mute key')
  muted=microphone()['muted'];k.key('MicMute');check(wait(lambda:microphone()['muted']!=muted),'XF86 microphone mute key')
  for key in ['BrightnessUp','BrightnessDown']:
   k.key(key);check(wait(lambda:health()['operation']['state']=='failure' and health()['operation']['label']=='Brightness'),'XF86 '+key+' reports unsupported device')
  for name in ['One','Two']:
   procs.append(subprocess.Popen(['python3','/opt/mannco/tests/fake-mpris.py'],env={**e,'MANNCO_FIXTURE_NAME':'Shortcut'+name,'MANNCO_FIXTURE_IDENTITY':'Shortcut '+name,'MANNCO_FIXTURE_TITLE':'Player '+name},user=1000,group=1000,stdout=(OUT/('media-'+name+'.log')).open('w'),stderr=subprocess.STDOUT))
  check(wait(lambda:state()['media']['count']==2),'shortcut media fixtures discovered')
  ipc('guest-extras','select','Shortcut Two');k.key('Play');check(wait(lambda:state()['media']['playing'] and state()['media']['title']=='Player Two'),'XF86 play controls selected player')
  k.key('Next');k.key('Previous')
  check(wait(lambda:'Next' in (OUT/'media-Two.log').read_text() and 'Previous' in (OUT/'media-Two.log').read_text()),'XF86 next and previous reach selected player')
  check('Next' not in (OUT/'media-One.log').read_text() and 'Playing' not in (OUT/'media-One.log').read_text(),'media shortcuts preserve other player')
  k.key('Play');check(wait(lambda:not state()['media']['playing']),'XF86 play pauses selected player')
  old=shell()['stealth'];k.emit(125,1);k.emit(48,1);k.emit(48,0);k.emit(125,0);check(wait(lambda:shell()['stealth']!=old),'Super B toggles work mode');ipc('mannco','stealth','false')
  old=shell()['caffeine']
  k.emit(125,1);k.emit(42,1);k.emit(46,1);k.emit(46,0);k.emit(42,0);k.emit(125,0);check(wait(lambda:shell()['caffeine']!=old),'Super Shift C toggles stay awake');ipc('mannco','caffeine')
  pref('panels','taskbarPosition','top');check(wait(lambda:state()['bars'][0]['top'] and not state()['bars'][0]['bottom']),'taskbar moves to top')
  pref('panels','taskbarPosition','bottom');check(wait(lambda:state()['bars'][0]['bottom']),'taskbar moves to bottom')
  pref('panels','autoHide',True);check(wait(lambda:state()['bars'][0]['hiding'] and state()['bars'][0]['height']==3),'taskbar auto-hide shrinks surface')
  pref('panels','autoHide',False);check(wait(lambda:not state()['bars'][0]['hiding'] and state()['bars'][0]['height']>3),'taskbar auto-hide disable restores surface')
  for policy in ['primary','current','all']:
   pref('panels','monitorPolicy',policy);check(wait(lambda:state()['bars'][0]['visible']),'taskbar monitor policy '+policy+' on primary output')
  fixture=Path('/home/demo/needle-mannco-search.txt');fixture.write_text('Disposable file search fixture');os.chown(fixture,1000,1000)
  # Import the array setting through the supported preferences-file interface;
  # this qs CLI treats bracketed arguments as argument lists.
  candidate=json.loads(ipc('mannco','preferences'));candidate['launcher']['folders']=['/home/demo'];candidate['launcher']['fileSearch']=False
  config=Path('/home/demo/search-prefs.json');config.write_text(json.dumps(candidate));os.chown(config,1000,1000)
  ipc('mannco','importPreferences',str(config));check(wait(lambda:json.loads(ipc('mannco','preferences'))['launcher']['folders']==['/home/demo']),'file search folder preferences imported')
  ipc('guest-extras','query','needle-mannco');time.sleep(1);check(not state()['search']['paths'],'file search stays disabled until opted in')
  pref('launcher','fileSearch',True);ipc('guest-extras','query','needle-mannco');check(wait(lambda:str(fixture) in state()['search']['paths']),'opted-in file search finds actual guest file')
  ipc('guest-extras','query','no-match-disposable-123');check(wait(lambda:not state()['search']['pending'] and not state()['search']['paths']),'query change clears stale file results');pref('launcher','fileSearch',False)
  pref('sound','level',0);before=state()['sound'];ipc('guest-extras','sound');check(state()['sound']==before,'silent mode suppresses sound')
  pref('sound','level',1);ipc('guest-extras','sound');check(wait(lambda:state()['sound']>before),'enabled sound dispatches click')
  run(['pw-play','--volume','0.175',str(ROOT/'assets/click.wav')]);check(True,'real PipeWire accepts bundled click')
  ipc('mannco','stealth','true');before=state()['sound'];ipc('guest-extras','sound');check(state()['sound']==before,'work mode suppresses sound');ipc('mannco','stealth','false');pref('sound','level',0)
 for action in ['query','scan']:
  ipc('guest-extras','network',action);check(wait(lambda:state()['network']['state']=='failure' and state()['network']['message']),'NetworkManager '+action+' failure is visible')
 ipc('guest-extras','network','scan');check(wait(lambda:state()['network']['state']=='pending'),'network worker begins cancellable request');ipc('guest-extras','cancelNetwork');time.sleep(1);check(state()['network']['state']=='cancelled','NetworkManager cancellation is visible')
 ipc('guest-extras','retryNetwork');check(wait(lambda:state()['network']['state']=='failure'),'NetworkManager retry completes with visible failure')
 ipc('guest-extras','raceRetry');time.sleep(1);check(state()['network']['state']=='pending','retry retains new request after old cancellation callbacks')
 check(wait(lambda:state()['network']['state']=='failure'),'retried request reports its own completed result')
 (OUT/'complete.json').write_text(json.dumps({'passed':True,'checks':len(checks),'hardware':'virtual PipeWire; no physical wireless adapter'}))
finally:
 network_helper.write_text(network_original)
 k.close()
 for p in procs:
  if p.poll() is None:p.terminate()
 for p in procs:p.wait(timeout=10)
