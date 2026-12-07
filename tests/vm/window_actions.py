"""Real lightweight application/window actions after the guest UWSM login suite."""
import json,os,subprocess,time
from pathlib import Path
if 'rdinit=/mc-init' not in Path('/proc/cmdline').read_text():raise RuntimeError('Disposable guest required')
ROOT=Path('/home/demo/.config/quickshell/mannco');OUT=Path('/results/windows');OUT.mkdir(exist_ok=True);checks=[]
e={"PATH":"/usr/bin","LANG":"C.UTF-8","LP_NUM_THREADS":"1","HOME":"/home/demo","USER":"demo","XDG_RUNTIME_DIR":"/run/user/1000","DBUS_SESSION_BUS_ADDRESS":"unix:path=/run/user/1000/bus","QT_QPA_PLATFORM":"offscreen","QT_QUICK_BACKEND":"software","LIBGL_ALWAYS_SOFTWARE":"1"}
e['HYPRLAND_INSTANCE_SIGNATURE']=next(Path(e['XDG_RUNTIME_DIR']+'/hypr').glob('*/.socket.sock')).parent.name
e['WAYLAND_DISPLAY']=next(x.name for x in Path(e['XDG_RUNTIME_DIR']).glob('wayland-*') if not x.name.endswith('.lock'))
def run(a,timeout=30):
 p=subprocess.run(a,env=e,user=1000,group=1000,extra_groups=[44,109],capture_output=True,text=True,timeout=timeout)
 if p.returncode:raise RuntimeError(p.stdout+p.stderr)
 return p.stdout
s=ROOT/'shell.qml';source=s.read_text().replace('import QtQuick','import QtQuick\nimport Quickshell.Io',1).replace('ShellRoot {','ShellRoot {\n IpcHandler {target:"guest-windows"; function act(action:string,address:string,arg:string):bool {return Windows.act(action,address,arg)} }',1);
if 'target:"guest-windows"' not in s.read_text():s.write_text(source)
# Same production helpers, with only time budgets adapted to software emulation.
f=ROOT/'scripts/window-ops.py';f.write_text(f.read_text().replace('timeout=5','timeout=30'))
f=ROOT/'services/Operations.qml';f.write_text(f.read_text().replace('interval: 15000','interval: 120000'))
time.sleep(3)
app=Path('/home/demo/window-fixture.qml');app.write_text('import QtQuick\nimport Quickshell\nFloatingWindow {visible:true; title:"Mannco acceptance window"; implicitWidth:400; implicitHeight:260; color:"#efe4ce"; Text {anchors.centerIn:parent; text:"REAL WAYLAND WINDOW"; color:"#302c28"}}\n');os.chown(app,1000,1000)
log=(OUT/'application.log').open('w');child=None
def ipc(target,*a):return run(['qs','-p',str(ROOT),'ipc','--any-display','call',target,*a])
def clients():
 end=time.monotonic()+60
 while True:
  try:return json.loads(run(['hyprctl','clients','-j']))
  except (RuntimeError,subprocess.TimeoutExpired):
   if time.monotonic()>end:raise
   time.sleep(.5)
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
if not any(x['title']=='Mannco acceptance window' for x in clients()):child=subprocess.Popen(['qs','-p',str(app)],env={**e,'QT_QPA_PLATFORM':'wayland'},user=1000,group=1000,stdout=log,stderr=subprocess.STDOUT)
check(wait(lambda:any(x['title']=='Mannco acceptance window' for x in clients())),'real non-root Qt application window')
address=next(x['address'] for x in clients() if x['title']=='Mannco acceptance window')
time.sleep(3)
for action,arg in [('maximize',''),('maximize',''),('minimize',''),('restore',''),('workspace','2'),('workspace','1'),*[("snap",x) for x in ['left','right','tl','tr','bl','br','center']],('focus','')]:
 check(ipc('guest-windows','act',action,address,arg).strip()=='true','accepted '+action+' '+arg)
 check(wait(lambda:json.loads(ipc('mannco','health'))['operation']['state']=='success',150),'completed '+action+' '+arg)
 client=next(x for x in clients() if x['address']==address)
 if action=='snap':check(client['floating'] and all(v>0 for v in client['size']),'snap geometry '+arg)
 if action=='minimize':check(client['workspace']['name']=='special:minimized','minimized workspace')
 if action=='restore':check(client['workspace']['name']=='1','restored workspace')
ipc('guest-windows','act','close',address,'');check(wait(lambda:not any(x['address']==address for x in clients())),'close removes actual window')
(OUT/'complete.json').write_text(json.dumps({'passed':True,'checks':len(checks),'application':'real non-root Quickshell FloatingWindow'}))
