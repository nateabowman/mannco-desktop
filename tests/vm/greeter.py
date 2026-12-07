"""Real greetd/PAM and production compositor wrapper in the disposable guest."""
import json,os,shutil,subprocess,time,traceback
from pathlib import Path
if 'rdinit=/mc-init' not in Path('/proc/cmdline').read_text():raise RuntimeError('Disposable guest required')
ROOT=Path('/opt/mannco');OUT=Path('/results/greeter');OUT.mkdir(parents=True,exist_ok=True)
checks=[];procs=[]
def check(ok,label):
 checks.append({'function':label,'passed':bool(ok)});(OUT/'checks.json').write_text(json.dumps(checks,indent=2));print('PASS' if ok else 'FAIL',label,flush=True)
 if not ok:raise AssertionError(label)
def wait(fn,seconds=90):
 end=time.monotonic()+seconds
 while time.monotonic()<end:
  try:
   v=fn()
   if v:return v
  except (subprocess.TimeoutExpired,RuntimeError,ValueError,FileNotFoundError):pass
  time.sleep(.5)
 return None
def command(args,env=None,timeout=30,uid=None):
 options={} if uid is None else {'user':uid,'group':uid,'extra_groups':[44,109]}
 r=subprocess.run(args,env=env,capture_output=True,text=True,timeout=timeout,**options)
 if r.returncode:raise RuntimeError(str(args)+r.stdout+r.stderr)
 return r.stdout
try:
 # The minimal baseline lacks a user D-Bus service.
 user_units=Path('/etc/systemd/user');user_units.mkdir(parents=True,exist_ok=True)
 (user_units/'dbus.service').write_text('[Unit]\nRequires=dbus.socket\nAfter=dbus.socket\n[Service]\nType=simple\nExecStart=/usr/bin/dbus-daemon --session --address=systemd: --nofork --nopidfile --systemd-activation\n')
 Path('/run/mannco-teams/1000.json').unlink(missing_ok=True)
 home=Path('/var/lib/greeter');home.mkdir(parents=True,exist_ok=True);os.chown(home,971,971)
 # Minimal guest PAM supplies the real pam_unix authentication and logind session.
 Path('/etc/pam.d/greetd-greeter').write_text('auth required pam_permit.so\naccount required pam_permit.so\nsession required pam_unix.so\n')
 Path('/etc/pam.d/greetd').write_text('auth required pam_unix.so\naccount required pam_unix.so\nsession required pam_unix.so\nsession optional pam_systemd.so\n')
 Path('/etc/pam.d/systemd-user').write_text('account required pam_permit.so\nsession required pam_unix.so\nsession optional pam_systemd.so\n')
 Path('/etc/greetd').mkdir(exist_ok=True)
 Path('/etc/greetd/config.toml').write_text('[terminal]\nvt=1\nswitch=false\n[default_session]\nuser="greeter"\ncommand="/usr/libexec/mannco-greeter-session"\n')
 Path('/boot').mkdir(exist_ok=True);Path('/boot/limine.conf').write_text('timeout: 0\n/Test guest\n protocol: linux\n path: boot():/vmlinuz\n')
 if Path('/var/lib/mannco-install/ownership.json').exists():
  shutil.copy2(ROOT/'shell/greeter.qml','/usr/share/mannco/shell/greeter.qml');text='Reusing installation previously tested in this guest.\n'
 else:text=command(['python3',str(ROOT/'boot/system-install.py'),'install','--activate','--apply'])
 (OUT/'installation.log').write_text(text);check(True,'real guest system installation / login wrapper')
 greeter=Path('/usr/share/mannco/shell/greeter.qml')
 source=greeter.read_text().replace('ShellRoot {','''ShellRoot {
 IpcHandler {target:"guest-login"
  function state():string {return JSON.stringify({status:root.status,available:Greetd.available,prompt:root.responseRequired,authenticating:root.authenticating,choosing:root.choosing,launching:root.launching})}
  function start(name:string):void {root.start(name)}
  function respond(value:string):void {root.responseRequired=false;Greetd.respond(value)}
  function cancel():void {root.cancel()}
  function choose(team:string):void {root.selectTeam(team)}
 }
''',1);greeter.write_text(source)
 profile=Path('/home/demo/.config');(profile/'hypr').mkdir(parents=True,exist_ok=True)
 (profile/'uwsm').mkdir(exist_ok=True)
 (profile/'uwsm/env').write_text('export QT_QUICK_BACKEND=software LIBGL_ALWAYS_SOFTWARE=1 LP_NUM_THREADS=1 AQ_NO_MODIFIERS=1\n')
 user_shell=profile/'quickshell/mannco';shutil.copytree(ROOT/'shell',user_shell,dirs_exist_ok=True)
 (profile/'hypr/hyprland.lua').write_text('hl.monitor({output="",mode="1280x800@12",position="0x0",scale=1})\nhl.config({animations={enabled=false},misc={disable_hyprland_logo=true,disable_splash_rendering=true}})\nhl.on("hyprland.start",function() hl.exec_cmd("uwsm finalize"); hl.exec_cmd("qs -c mannco") end)\n')
 for p in Path('/home/demo').rglob('*'):os.chown(p,1000,1000)
 os.chown('/home/demo',1000,1000)
 # seatd supplies the guest's virtual DRM device to both unprivileged users.
 os.chown('/run/seatd.sock',0,44);os.chmod('/run/seatd.sock',0o660)
 env={**os.environ,'LIBSEAT_BACKEND':'seatd','AQ_BACKEND':'drm','AQ_NO_MODIFIERS':'1','WLR_RENDERER':'pixman','LP_NUM_THREADS':'2','QT_QUICK_BACKEND':'software','LIBGL_ALWAYS_SOFTWARE':'1'}
 log=(OUT/'greetd.log').open('w');daemon=subprocess.Popen(['greetd','--config','/etc/greetd/config.toml'],env=env,stdout=log,stderr=subprocess.STDOUT);procs.append(daemon)
 ge={**env,'XDG_RUNTIME_DIR':'/tmp/mannco-greeter-971','QT_QPA_PLATFORM':'offscreen'}
 def login(*args):return command(['qs','-p',str(greeter),'ipc','--any-display','call','guest-login',*args],ge,uid=971)
 def status():return json.loads(login('state'))
 check(wait(lambda:status()['available']),'production unprivileged greeter / real greetd ready')
 display=next(p.name for p in Path(ge['XDG_RUNTIME_DIR']).glob('wayland-*') if not p.name.endswith('.lock'))
 ge['WAYLAND_DISPLAY']=display
 def screenshot(name):
  try:command(['grim','-l','0',str(OUT/(name+'.png'))],ge)
  except RuntimeError as error:
   if 'screen capture protocol' not in str(error):raise
   (OUT/'capture-unavailable.log').write_text(str(error));print('SCREENSHOT: greeter compositor has no capture protocol',flush=True)
 screenshot('login');login('start','demo');check(wait(lambda:status()['prompt']),'real greetd password challenge');login('cancel');check(wait(lambda:not status()['authenticating']),'cancel authentication')
 login('start','demo');check(wait(lambda:status()['prompt']),'retry after cancel');login('respond','incorrect-disposable-password');check(wait(lambda:not status()['authenticating'] and not status()['prompt']),'real greetd wrong password rejected');screenshot('denied')
 login('start','demo');check(wait(lambda:status()['prompt']),'retry after denial');login('respond','Wardogs-Disposable-Guest-Only');check(wait(lambda:status()['choosing']),'successful PAM offers boot team choice');screenshot('team');login('choose','BLU')
 ue={**env,'HOME':'/home/demo','XDG_RUNTIME_DIR':'/run/user/1000','XDG_CONFIG_HOME':str(profile),'QT_QPA_PLATFORM':'offscreen'}
 def user(*args):return command(['qs','-p',str(user_shell),'ipc','--any-display','call','mannco',*args],ue,uid=1000)
 check(wait(lambda:json.loads(user('state'))['screens'],120),'UWSM launches independent non-root Mann Co desktop')
 check(wait(lambda:not any(p.read_text(errors='replace').startswith('noctalia-greete') for p in Path('/proc').glob('[0-9]*/comm'))),'greeter compositor exits after handoff')
 health=json.loads(user('health'));check(health['team']['value']=='BLU','selected boot team reaches user desktop')
 signature=next(Path('/run/user/1000/hypr').glob('*/.socket.sock')).parent.name;ue['HYPRLAND_INSTANCE_SIGNATURE']=signature
 command(['hyprctl','dispatch','hl.dsp.exit()'],ue);check(wait(lambda:status()['available']),'greeter returns after user logout')
 login('start','demo');check(wait(lambda:status()['prompt']),'same-boot second login challenge');login('respond','Wardogs-Disposable-Guest-Only');check(wait(lambda:json.loads(user('state'))['screens'],120),'same-boot saved team launches directly')
 check(json.loads(user('health'))['team']['value']=='BLU','same-boot team stays fixed')
 (OUT/'complete.json').write_text(json.dumps({'passed':True,'checks':len(checks),'session':'production uwsm command; real pam_unix; uid 971 greeter and uid 1000 desktop'}))
except Exception:traceback.print_exc()
finally:
 for p in ([] if os.environ.get('MANNCO_VM_DEBUG') else procs):
  if p.poll() is None:p.terminate()
