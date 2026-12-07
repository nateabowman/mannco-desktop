"""Full/region capture, real Swash lifetime and region cancellation in the VM."""
import json,os,subprocess,time
from pathlib import Path
from input import Mouse,Keyboard
if 'rdinit=/mc-init' not in Path('/proc/cmdline').read_text():raise RuntimeError('Guest required')
OUT=Path('/results/capture');OUT.mkdir(exist_ok=True);os.chown(OUT,1000,1000);checks=[]
e={'PATH':'/usr/bin','HOME':'/home/demo','USER':'demo','LANG':'C.UTF-8','XDG_RUNTIME_DIR':'/run/user/1000','DBUS_SESSION_BUS_ADDRESS':'unix:path=/run/user/1000/bus','QT_QPA_PLATFORM':'offscreen'}
e['HYPRLAND_INSTANCE_SIGNATURE']=next(Path('/run/user/1000/hypr').glob('*/.socket.sock')).parent.name
e['WAYLAND_DISPLAY']=next(x.name for x in Path('/run/user/1000').glob('wayland-*') if not x.name.endswith('.lock'))
def run(a):
 p=subprocess.run(a,env=e,user=1000,group=1000,capture_output=True,text=True,timeout=30)
 if p.returncode:raise RuntimeError(p.stdout+p.stderr)
 return p.stdout
def ipc(*a):return run(['qs','-p','/home/demo/.config/quickshell/mannco','ipc','--any-display','call','mannco',*a])
def clients():return json.loads(run(['hyprctl','clients','-j']))
def editors():return [x for x in clients() if 'swash' in x['class'].lower()]
def layers():return json.loads(run(['hyprctl','layers','-j']))
def selecting():return 'slurp' in json.dumps(layers()).lower() or 'selection' in json.dumps(layers()).lower()
def wait(fn,seconds=90):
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
def closeEditors():
 for x in editors():run(['hyprctl','dispatch','hl.dsp.window.close({window="address:'+x['address']+'"})'])
 check(wait(lambda:not editors()),'editor closes normally')
check(wait(lambda:json.loads(ipc('health'))['preferences']['ready']),'preferences ready before capture')
ipc('preference','idle','enabled','false')
check(not json.loads(ipc('preferences'))['idle']['enabled'],'idle disabled for capture acceptance')
run(['hyprctl','dispatch','hl.dsp.dpms({action="on"})'])
check(not json.loads(ipc('state'))['locked'],'capture session is authenticated and unlocked')
closeEditors();ipc('close')
run(['hyprctl','eval','dofile("/opt/mannco/hypr/mannco.lua")'])
keyboard=Keyboard()
prior=Path('/results/audio/shell.log').read_text().count('Screenshot sent to Swash')
keyboard.key('Print')
check(wait(lambda:editors()),'full capture opens actual Swash editor')
check(wait(lambda:Path('/results/audio/shell.log').read_text().count('Screenshot sent to Swash')>prior),'capture worker returns while editor stays open')
time.sleep(20);check(bool(editors()),'editor survives beyond ordinary command deadline')
run(['grim','-l','0',str(OUT/'full-editor.png')]);closeEditors()
mouse=Mouse()
try:
 keyboard.key('s',('logo','shift'));check(wait(selecting),'region shortcut opens selection surface')
 mouse.move(300,200,e);mouse.event(1,0x110,1);mouse.sync();mouse.move(650,450,e);mouse.event(1,0x110,0);mouse.sync()
 check(wait(lambda:editors()),'selected region opens editor');run(['grim','-l','0',str(OUT/'region-editor.png')]);closeEditors()
 ipc('screenshotRegion');check(wait(selecting),'second region selection opens');run(['wtype','-k','Escape']);check(wait(lambda:not selecting()),'Escape cancels region selection');time.sleep(1);check(not editors(),'cancellation does not launch editor')
finally:mouse.close();keyboard.close()
(OUT/'complete.json').write_text(json.dumps({'passed':True,'checks':len(checks),'editor':'real Swash; real grim/slurp and evdev drag'}))
