"""Real PipeWire/WirePlumber virtual devices in the logged-in guest session."""
import json,os,signal,subprocess,time
from pathlib import Path
if 'rdinit=/mc-init' not in Path('/proc/cmdline').read_text():raise RuntimeError('Guest required')
ROOT=Path('/home/demo/.config/quickshell/mannco');OUT=Path('/results/audio');OUT.mkdir(exist_ok=True);checks=[]
e={'PATH':'/usr/bin','HOME':'/home/demo','USER':'demo','LANG':'C.UTF-8','XDG_RUNTIME_DIR':'/run/user/1000','DBUS_SESSION_BUS_ADDRESS':'unix:path=/run/user/1000/bus','QT_QUICK_BACKEND':'software','LIBGL_ALWAYS_SOFTWARE':'1','LP_NUM_THREADS':'1','GSK_RENDERER':'cairo'}
e['HYPRLAND_INSTANCE_SIGNATURE']=next(Path('/run/user/1000/hypr').glob('*/.socket.sock')).parent.name
e['WAYLAND_DISPLAY']=next(x.name for x in Path('/run/user/1000').glob('wayland-*') if not x.name.endswith('.lock'))
def run(a):
 p=subprocess.run(a,env={**e,'QT_QPA_PLATFORM':'offscreen'},user=1000,group=1000,extra_groups=[44,109],capture_output=True,text=True,timeout=30)
 if p.returncode:raise RuntimeError(p.stdout+p.stderr)
 return p.stdout
# Start real guest audio services when this suite is invoked on a fresh session.
try:run(['pw-cli','info','0'])
except RuntimeError:
 subprocess.Popen(['pipewire'],env=e,user=1000,group=1000,stdout=(OUT/'pipewire.log').open('w'),stderr=subprocess.STDOUT)
 end=time.monotonic()+30
 while True:
  try:run(['pw-cli','info','0']);break
  except RuntimeError:
   if time.monotonic()>end:raise
   time.sleep(.5)
policy=False
for p in Path('/proc').glob('[0-9]*/cmdline'):
 try:
  if p.stat().st_uid==1000 and Path(p.read_bytes().split(bytes([0]))[0].decode()).name=='wireplumber':policy=True
 except (OSError,UnicodeError):pass
if not policy:
 subprocess.Popen(['wireplumber'],env=e,user=1000,group=1000,stdout=(OUT/'wireplumber.log').open('w'),stderr=subprocess.STDOUT)
 time.sleep(2)
nodes=run(['pw-cli','ls','Node'])
for name,kind in [('mannco_output','Audio/Sink'),('mannco_output_two','Audio/Sink'),('mannco_input','Audio/Source')]:
 if name not in nodes:run(['pw-cli','create-node','adapter','{ factory.name=support.null-audio-sink node.name='+name+' node.description="'+name+'" media.class='+kind+' object.linger=true audio.position=[FL FR] }'])
s=ROOT/'shell.qml';source=s.read_text()
if 'target:"guest-audio"' not in source:
 source=source.replace('ShellRoot {','''ShellRoot {
 IpcHandler {target:"guest-audio"
  function state():string {return JSON.stringify({ready:Audio.ready,outputs:Audio.outputs.map(n=>({id:n.id,name:n.name,volume:n.audio?n.audio.volume:-1,muted:n.audio?n.audio.muted:false,default:Audio.isDefault(n)})),inputs:Audio.inputs.map(n=>({id:n.id,name:n.name,volume:n.audio?n.audio.volume:-1,muted:n.audio?n.audio.muted:false,default:Audio.isDefault(n)}))})}
  function volume(kind:string,index:int,value:real):void {Audio.volume((kind==="output"?Audio.outputs:Audio.inputs)[index],value)}
  function mute(kind:string,index:int):void {Audio.mute((kind==="output"?Audio.outputs:Audio.inputs)[index])}
  function select(kind:string,index:int):void {Audio.select((kind==="output"?Audio.outputs:Audio.inputs)[index])}
 }
 Connections {target:Shell; function onIssued(text) {console.log("Guest issued",text)} }
''',1);s.write_text(source)
for p in Path('/proc').glob('[0-9]*/cmdline'):
 try:
  # Quickshell's crash/reload machinery can rewrite argv. Identify this
  # suite's earlier shell and crash dialog by their owned output file too.
  owned_log=os.readlink(p.parent/'fd/1')==str(OUT/'shell.log')
  if p.stat().st_uid==1000 and (owned_log or p.read_bytes().startswith(b'qs\0-c\0mannco\0')):os.kill(int(p.parent.name),signal.SIGTERM)
 except (OSError,PermissionError):pass
time.sleep(2);subprocess.Popen(['qs','-c','mannco'],env=e,user=1000,group=1000,extra_groups=[44,109],stdout=(OUT/'shell.log').open('w'),stderr=subprocess.STDOUT)
def ipc(target,*a):return run(['qs','-p',str(ROOT),'ipc','--any-display','call',target,*a])
def state():return json.loads(ipc('guest-audio','state'))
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
check(wait(lambda:state()['ready']),'real PipeWire connection')
check(wait(lambda:len(state()['outputs'])>=2),'two virtual output devices discovered')
check(wait(lambda:len(state()['inputs'])>=1),'virtual microphone discovered')
ipc('guest-audio','volume','output','0','0.35');check(wait(lambda:abs(state()['outputs'][0]['volume']-.35)<.01),'output volume reaches real server')
ipc('guest-audio','mute','output','0');check(wait(lambda:state()['outputs'][0]['muted']),'output mute')
ipc('guest-audio','volume','output','0','2');check(wait(lambda:not state()['outputs'][0]['muted'] and abs(state()['outputs'][0]['volume']-1)<.01),'volume clamps and unmutes')
ipc('guest-audio','volume','input','0','0.4');check(wait(lambda:abs(state()['inputs'][0]['volume']-.4)<.01),'microphone volume')
ipc('guest-audio','mute','input','0');check(wait(lambda:state()['inputs'][0]['muted']),'microphone mute')
ipc('guest-audio','select','output','1');check(wait(lambda:state()['outputs'][1]['default']),'select default output through WirePlumber')
before=state()['outputs'][1]['volume'];ipc('mannco','volumeDown');check(wait(lambda:abs(state()['outputs'][1]['volume']-max(0,before-.05))<.01),'global volume shortcut controls selected output')
ipc('mannco','volumeMute');check(wait(lambda:state()['outputs'][1]['muted']),'global output mute')
ipc('guest-audio','select','input','0');check(wait(lambda:state()['inputs'][0]['default']),'select default microphone')
ipc('mannco','micMute');check(wait(lambda:not state()['inputs'][0]['muted']),'global microphone mute')
(OUT/'complete.json').write_text(json.dumps({'passed':True,'checks':len(checks),'backend':'real PipeWire/WirePlumber; virtual devices'}))
