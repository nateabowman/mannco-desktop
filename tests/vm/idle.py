"""Real Wayland idle inhibition, caffeine, dim/lock/DPMS and PAM wake in a VM."""
import json,os,subprocess,time
from pathlib import Path
from input import Keyboard
if 'rdinit=/mc-init' not in Path('/proc/cmdline').read_text():raise RuntimeError('Disposable guest required')
ROOT=Path('/home/demo/.config/quickshell/mannco');OUT=Path('/results/idle');OUT.mkdir(exist_ok=True);checks=[]
e={'PATH':'/usr/bin','HOME':'/home/demo','USER':'demo','LANG':'C.UTF-8','XDG_RUNTIME_DIR':'/run/user/1000','DBUS_SESSION_BUS_ADDRESS':'unix:path=/run/user/1000/bus','QT_QUICK_BACKEND':'software','LP_NUM_THREADS':'1','LIBGL_ALWAYS_SOFTWARE':'1'}
e['HYPRLAND_INSTANCE_SIGNATURE']=next(Path('/run/user/1000/hypr').glob('*/.socket.sock')).parent.name
e['WAYLAND_DISPLAY']=next(x.name for x in Path('/run/user/1000').glob('wayland-*') if not x.name.endswith('.lock'))
def run(a):
 p=subprocess.run(a,env={**e,'QT_QPA_PLATFORM':'offscreen'},user=1000,group=1000,capture_output=True,text=True,timeout=30)
 if p.returncode:raise RuntimeError(p.stdout+p.stderr)
 return p.stdout
def ipc(target,*a):return run(['qs','-p',str(ROOT),'ipc','--any-display','call',target,*a])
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
s=ROOT/'shell.qml';source=s.read_text()
if 'target:"guest-idle"' not in source:
 source=source.replace('ShellRoot {','ShellRoot {\n IpcHandler {target:"guest-idle"; function state():string {return JSON.stringify({dim:Shell.idleDim,locked:Shell.locked,secure:Shell.lockSecure,caffeine:Shell.caffeine})}}',1);s.write_text(source)
def state():return json.loads(ipc('guest-idle','state'))
def dpms():return all(x['dpmsStatus'] for x in json.loads(run(['hyprctl','monitors','-j'])))
check(wait(lambda:json.loads(ipc('mannco','health'))['preferences']['ready']),'idle suite shell ready')
check(wait(lambda:not state()['locked']),'idle suite begins unlocked')
k=Keyboard();inhibitor=None
try:
 ipc('mannco','preference','idle','enabled','false')
 for key,value in [('dimAfter',30),('lockAfter',45),('offAfter',60),('sleepAfter',75)]:ipc('mannco','preference','idle',key,str(value))
 saved=json.loads(ipc('mannco','preferences'))['idle']
 check(all(saved[key]==value for key,value in [('dimAfter',30),('lockAfter',45),('offAfter',60),('sleepAfter',75)]),'idle intervals accepted and ordered')
 ipc('mannco','caffeine');ipc('mannco','preference','idle','enabled','true');k.key('Escape')
 end=time.monotonic()+70
 while time.monotonic()<end:
  check_state=state()
  if check_state['dim'] or check_state['locked'] or not dpms():raise AssertionError('caffeine failed to inhibit idle')
  time.sleep(2)
 check(state()['caffeine'] and not state()['dim'] and not state()['locked'] and dpms(),'caffeine suppresses dim lock and display sleep')
 app=Path('/home/demo/idle-inhibitor.qml');app.write_text('import QtQuick\nimport Quickshell\nimport Quickshell.Wayland\nFloatingWindow {id:win;visible:true;title:"Mannco real idle inhibitor";implicitWidth:400;implicitHeight:180;color:"#efe4ce";IdleInhibitor {window:win;enabled:true} Text {anchors.centerIn:parent;text:"REAL WAYLAND IDLE INHIBITOR";color:"#302c28"}}\n');os.chown(app,1000,1000)
 inhibitor=subprocess.Popen(['qs','-p',str(app)],env={**e,'QT_QPA_PLATFORM':'wayland'},user=1000,group=1000,stdout=(OUT/'inhibitor.log').open('w'),stderr=subprocess.STDOUT)
 check(wait(lambda:any(x['title']=='Mannco real idle inhibitor' for x in json.loads(run(['hyprctl','clients','-j'])))),'real inhibitor application is mapped')
 ipc('mannco','caffeine');k.key('Escape')
 end=time.monotonic()+70
 while time.monotonic()<end:
  s=state()
  if s['dim'] or s['locked'] or not dpms():raise AssertionError('Wayland idle inhibitor was ignored')
  time.sleep(2)
 check(not state()['caffeine'] and not state()['locked'] and not state()['dim'] and dpms(),'Wayland inhibitor suppresses dim lock and display sleep')
 inhibitor.terminate();inhibitor.wait(timeout=10);inhibitor=None;k.key('Escape')
 check(wait(lambda:state()['dim'] and not state()['locked'],42),'idle dim precedes lock')
 check(wait(lambda:state()['locked'] and state()['secure'],35),'idle establishes secure Wayland lock')
 check(not state()['dim'],'secure lock clears pre-lock dim')
 check(wait(lambda:not dpms(),35),'idle turns virtual output off')
 k.key('Return');check(wait(dpms,20),'physical guest input wakes output')
 check(state()['locked'] and state()['secure'],'wake preserves secure lock')
 time.sleep(3);k.type('Wardogs-Disposable-Guest-Only');k.key('Return')
 check(wait(lambda:not state()['locked'] and not state()['secure'],35),'wake unlocks through real PAM')
 ipc('mannco','preference','idle','enabled','false')
 (OUT/'complete.json').write_text(json.dumps({'passed':True,'checks':len(checks),'backend':'real Wayland idle notifier/inhibitor, virtual DPMS, pam_unix'}))
finally:
 if inhibitor is not None:inhibitor.terminate()
 k.close()
