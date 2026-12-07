"""Standalone real-PAM checks against the native guest shell; no unlock bypass."""
import json,os,subprocess,time
from pathlib import Path
if 'rdinit=/mc-init' not in Path('/proc/cmdline').read_text():raise RuntimeError('Disposable guest required')
env=json.loads(Path('/results/native/environment.json').read_text());env['QT_QPA_PLATFORM']='offscreen'
OUT=Path('/results/security');OUT.mkdir(exist_ok=True);checks=[]
def ipc(target,*args):
 p=subprocess.run(['qs','-p','/tmp/mc-native/config/quickshell/mannco','ipc','--any-display','call',target,*args],env=env,capture_output=True,text=True,timeout=30)
 if p.returncode:raise RuntimeError(p.stdout+p.stderr)
 return p.stdout
def state():return json.loads(ipc('mannco','state'))
def probe():return json.loads(ipc('native','probe'))
def wait(fn,seconds=30):
 end=time.monotonic()+seconds
 while time.monotonic()<end:
  if fn():return True
  time.sleep(.2)
 return False
def check(ok,label):
 checks.append({'function':label,'passed':bool(ok)});(OUT/'checks.json').write_text(json.dumps(checks,indent=2));print('PASS' if ok else 'FAIL',label,flush=True)
 if not ok:raise AssertionError(label)
if not state()['locked']:ipc('mannco','lock')
check(wait(lambda:state()['secure']),'secure Wayland lock')
ipc('native','lockSubmit','');check(wait(lambda:probe()['prompt']),'real PAM password prompt')
ipc('native','lockCancel');check(wait(lambda:not probe()['busy'] and state()['secure']),'cancel keeps secure lock')
ipc('native','lockSubmit','');check(wait(lambda:probe()['prompt']),'retry after cancel')
ipc('native','lockSubmit','incorrect-disposable-password');check(wait(lambda:'failed' in probe()['status'].lower() and state()['secure']),'wrong password rejected while secure')
ipc('native','lockSubmit','');check(wait(lambda:probe()['prompt']),'retry after rejection')
ipc('native','lockSubmit','Wardogs-Disposable-Guest-Only');check(wait(lambda:not state()['locked'] and not state()['secure']),'correct password unlocks through pam_unix')
(OUT/'complete.json').write_text(json.dumps({'passed':True,'checks':len(checks),'authentication':'real pam_unix; no unlock bypass'}))
