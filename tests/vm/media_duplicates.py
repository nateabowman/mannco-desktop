"""Select same-name MPRIS instances through the real settings card."""
import json, os, subprocess, time
from pathlib import Path
if 'rdinit=/mc-init' not in Path('/proc/cmdline').read_text():
    raise RuntimeError('Disposable guest required')
ROOT=Path('/home/demo/.config/quickshell/mannco'); OUT=Path('/results/media-duplicates'); OUT.mkdir(exist_ok=True)
e={'PATH':'/usr/bin','HOME':'/home/demo','USER':'demo','LANG':'C.UTF-8','XDG_RUNTIME_DIR':'/run/user/1000','DBUS_SESSION_BUS_ADDRESS':'unix:path=/run/user/1000/bus','QT_QUICK_BACKEND':'software','LP_NUM_THREADS':'1'}
e['HYPRLAND_INSTANCE_SIGNATURE']=next(Path('/run/user/1000/hypr').glob('*/.socket.sock')).parent.name
e['WAYLAND_DISPLAY']=next(x.name for x in Path('/run/user/1000').glob('wayland-*') if not x.name.endswith('.lock'))
def run(a):
    p=subprocess.run(a,env={**e,'QT_QPA_PLATFORM':'offscreen'},user=1000,group=1000,capture_output=True,text=True,timeout=40)
    if p.returncode: raise RuntimeError(p.stdout+p.stderr)
    return p.stdout
def ipc(target,*a):return run(['qs','-p',str(ROOT),'ipc','--any-display','call',target,*a])
def state():return json.loads(ipc('guest-radio','state'))
def wait(fn,seconds=75):
    end=time.monotonic()+seconds
    while time.monotonic()<end:
        try:
            if fn():return True
        except (RuntimeError,ValueError,subprocess.TimeoutExpired):pass
        time.sleep(.3)
    return False
checks=[]
def check(ok,label):
    checks.append({'function':label,'passed':bool(ok)});(OUT/'checks.json').write_text(json.dumps(checks,indent=2));print('PASS' if ok else 'FAIL',label,flush=True)
    if not ok:raise AssertionError(label)
s=ROOT/'shell.qml'; source=s.read_text()
if 'target:"guest-radio"' not in source:
    source=source.replace('import QtQuick','import QtQuick\nimport QtTest',1).replace('Control { }','Control {id:guestRadioControl}',1)
    source=source.replace('ShellRoot {','''ShellRoot {
 TestCase {id:radioPointer;name:"Radio pointer";when:false}
 function radioButton(item,value) {
  if (typeof item.clicked === "function" && (item.modelData && item.modelData.dbusName === value || item.text === value)) return item
  var children=item.children||[]
  for(var i=0;i<children.length;i++){var found=radioButton(children[i],value);if(found)return found}
  return null
 }
 IpcHandler {target:"guest-radio"
  function state():string{return JSON.stringify({count:Radio.players.length,selected:Radio.selected,bus:Radio.player?Radio.player.dbusName:"",title:Radio.title,playing:Radio.playing})}
  function click(value:string):bool {
   radioPointer.waitForPolish(guestRadioControl.contentItem,5000);radioPointer.waitForRendering(guestRadioControl.contentItem,5000)
   var b=radioButton(guestRadioControl.contentItem,value);if(!b||!b.enabled)return false
   var p=b.mapToItem(guestRadioControl.contentItem,b.width/2,b.height/2)
   radioPointer.mouseClick(guestRadioControl.contentItem,p.x,p.y,Qt.LeftButton)
   return true
  }
  function fit(value:string):bool {var b=radioButton(guestRadioControl.contentItem,value);return !!b && b.width<=b.parent.width && b.text.indexOf(" / ")>=0}
 }
''',1);s.write_text(source)
check(wait(lambda:state()['count']==0),'duplicate-player test shell ready')
ipc('mannco','preference','idle','enabled','false')
procs=[]
try:
    for name in ['One','Two']:
        procs.append(subprocess.Popen(['python3','/opt/mannco/tests/fake-mpris.py'],env={**e,'MANNCO_FIXTURE_NAME':'Duplicate'+name,'MANNCO_FIXTURE_IDENTITY':'Identical player','MANNCO_FIXTURE_TITLE':'Duplicate '+name+' '+('long title '*18)},user=1000,group=1000,stdout=(OUT/('player-'+name+'.log')).open('w'),stderr=subprocess.STDOUT))
    check(wait(lambda:state()['count']==2),'two same-name players discovered')
    ipc('mannco','close');ipc('mannco','toggle','control');time.sleep(1)
    check(ipc('guest-radio','click','Media').strip()=='true','media section reached by pointer');time.sleep(1)
    for name in ['Two','One']:
        bus='org.mpris.MediaPlayer2.Duplicate'+name
        check(ipc('guest-radio','fit',bus).strip()=='true','long duplicate label fits card '+name)
        check(ipc('guest-radio','click',bus).strip()=='true','player selector clicked '+name)
        check(wait(lambda:state()['bus']==bus and state()['selected']==bus),'same-name instance selected '+name)
        check(ipc('guest-radio','click','Play').strip()=='true','play button clicked '+name)
        check(wait(lambda:state()['playing']),'selected instance playing '+name)
        check(ipc('guest-radio','click','Next').strip()=='true','next button clicked '+name)
        check(wait(lambda:'Next' in (OUT/('player-'+name+'.log')).read_text()),'transport reaches selected instance '+name)
        check(ipc('guest-radio','click','Pause').strip()=='true','pause button clicked '+name)
        check(wait(lambda:not state()['playing']),'selected instance paused '+name)
    check((OUT/'player-One.log').read_text().count('Next')==1 and (OUT/'player-Two.log').read_text().count('Next')==1,'each transport targets only its selected instance')
    subprocess.run(['grim','-l','2',str(OUT/'card.png')],env=e,check=True,timeout=90)
    procs[0].terminate();procs[0].wait(timeout=10)
    check(wait(lambda:state()['count']==1 and state()['bus']=='org.mpris.MediaPlayer2.DuplicateTwo'),'removed selection falls back to remaining player')
    ipc('mannco','close')
    (OUT/'complete.json').write_text(json.dumps({'passed':True,'checks':len(checks)}))
finally:
    for p in procs:
        if p.poll() is None:p.terminate()
    for p in procs:p.wait(timeout=10)
