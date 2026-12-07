"""Offline QEMU runner: a disposable initramfs, no host shares or networking.
Usage: python3 tests/vm/driver.py /path/to/baseline/vm /tmp/mannco-vm
Queue JSON requests in work/requests/*.json; responses land in work/responses.
"""
import os,subprocess,sys,shutil,threading,time,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
base=Path(sys.argv[1]);work=Path(sys.argv[2]);work.mkdir(parents=True,exist_ok=True)
stage=work/'overlay';stage.mkdir(exist_ok=True)
shutil.rmtree(stage/'opt/mannco',ignore_errors=True)
shutil.copytree(ROOT,stage/'opt/mannco',ignore=shutil.ignore_patterns('docs','__pycache__','.git','.agents','.codex','.aws'),dirs_exist_ok=True)
(stage/'opt/mannco/docs').mkdir(exist_ok=True)
# Add optional command binaries with only missing libraries; keep baseline glibc.
seen=set()
def copy(path):
 p=Path(path)
 if not p.exists() or str(p) in seen:return
 seen.add(str(p));dest=stage/str(p).lstrip('/')
 if p.is_dir():
  for c in p.iterdir():copy(c)
  return
 if (base/'root'/str(p).lstrip('/')).exists():return
 dest.parent.mkdir(parents=True,exist_ok=True)
 if p.is_symlink():
  dest.unlink(missing_ok=True);dest.symlink_to(os.readlink(p));copy(p.resolve());return
 shutil.copy2(p,dest)
 if p.read_bytes()[:4]==b'\x7fELF':
  import re
  for lib in re.findall(r'(?:=>\s*)?(/[^\s()]+)',subprocess.run(['ldd',str(p)],capture_output=True,text=True).stdout):copy(lib)
for name in ['wtype','cliphist','slurp','swash','pipewire','wireplumber','pw-cli','pw-play','wpctl','noctalia-greeter-compositor','uwsm','plymouth','plymouthd']:
 path=shutil.which(name)
 if path:copy(path)
for path in ['/usr/lib/pipewire-0.3','/usr/share/pipewire','/usr/share/glib-2.0/schemas/gschemas.compiled','/usr/lib/spa-0.2','/usr/lib/wireplumber-0.5','/usr/share/wireplumber','/usr/lib/python3.14/site-packages/dbus','/usr/lib/python3.14/site-packages/_dbus_bindings.cpython-314-x86_64-linux-gnu.so','/usr/lib/python3.14/site-packages/_dbus_glib_bindings.cpython-314-x86_64-linux-gnu.so','/usr/lib/python3.14/site-packages/gi','/usr/lib/python3.14/site-packages/PIL','/usr/lib/girepository-1.0','/usr/share/uwsm','/usr/lib/uwsm','/usr/lib/python3.14/site-packages/xdg','/usr/lib/security/pam_systemd.so','/usr/lib/libacl.so.1','/usr/lib/libxxhash.so.0']:
 copy(path)
for path in Path('/usr/lib/systemd/user').glob('wayland*'):copy(path)
init=stage/'mc-init'
init.write_text('''#!/bin/bash
export PATH=/usr/bin HOME=/root
mount -t devtmpfs devtmpfs /dev
mount -t proc proc /proc
mount -t sysfs sysfs /sys
mount -t tmpfs tmpfs /run
mount -t tmpfs tmpfs /tmp
mkdir -p /dev/shm /run/user/0 /results
mount /dev/vda /results
mount -t tmpfs tmpfs /dev/shm
chmod 700 /run/user/0
modprobe virtio_gpu
modprobe evdev
modprobe uinput
export XDG_RUNTIME_DIR=/run/user/0 LIBGL_ALWAYS_SOFTWARE=1 QT_QUICK_BACKEND=software QT_QPA_PLATFORMTHEME=generic NO_AT_BRIDGE=1
stty -echo -icanon
python3 /opt/mannco/tests/vm/controller.py
poweroff -f
''');init.chmod(0o755)
if '--systemd' in sys.argv:
 init.write_text(init.read_text().replace('python3 /opt/mannco/tests/vm/controller.py\npoweroff -f','exec /usr/lib/systemd/systemd'))
 unitdir=stage/'etc/systemd/system';unitdir.mkdir(parents=True,exist_ok=True)
 (unitdir/'dbus.service').write_text('[Unit]\nDescription=Guest system D-Bus\nDefaultDependencies=no\nRequires=dbus.socket\nAfter=dbus.socket\nBefore=basic.target\n[Service]\nType=simple\nSockets=dbus.socket\nExecStart=/usr/bin/dbus-daemon --system --address=systemd: --nofork --nopidfile --systemd-activation\n')
 (unitdir/'default.target').write_text('[Unit]\nDescription=Mannco disposable VM\nWants=mannco-controller.service systemd-udevd.service dbus.service systemd-logind.service\nAllowIsolate=yes\n')
 (unitdir/'mannco-controller.service').write_text('[Unit]\nDescription=Guest test serial controller\nDefaultDependencies=no\nAfter=systemd-udevd.service dbus.service\n[Service]\nExecStart=/opt/mannco/tests/vm/controller-run\nStandardInput=tty-force\nStandardOutput=tty\nTTYPath=/dev/ttyS0\nEnvironment=HOME=/root PATH=/usr/bin XDG_RUNTIME_DIR=/run/user/0 LIBGL_ALWAYS_SOFTWARE=1 QT_QUICK_BACKEND=software QT_QPA_PLATFORMTHEME=generic NO_AT_BRIDGE=1\n')
 runner=stage/'opt/mannco/tests/vm/controller-run';runner.write_text('#!/bin/bash\nmkdir -p /run/user/0 /results\nchmod 700 /run/user/0\nstty -echo -icanon\nexec python3 /opt/mannco/tests/vm/controller.py\n');runner.chmod(0o755)
# Concatenate a fresh cpio archive to the decompressed baseline archive.
# Use baseline guest tools from explicitly supplied cached packages when present.
for package in sorted((work/'packages').glob('*.pkg.tar.zst')):
 import tarfile
 with tarfile.open(package) as archive:
  members=[m for m in archive if not m.name.startswith('.') and not m.name.startswith(('usr/share/man/','usr/share/doc/'))]
  archive.extractall(stage,members=members,filter='data')
raw=work/'initramfs.cpio'
with raw.open('wb') as f:subprocess.run(['zstd','-dc',str(base/'initramfs.cpio.zst')],stdout=f,check=True)
with raw.open('ab') as f:
 find=subprocess.Popen(['find','.','-print0'],cwd=stage,stdout=subprocess.PIPE)
 subprocess.run(['cpio','--null','-o','--format=newc','--owner=0:0'],cwd=stage,stdin=find.stdout,stdout=f,check=True);find.wait()
requests=work/'requests';responses=work/'responses';requests.mkdir(exist_ok=True);responses.mkdir(exist_ok=True)
disk=work/'results.img'
if not disk.exists():
 with disk.open('wb') as f:f.truncate(512*1024*1024)
 subprocess.run(['mkfs.ext4','-q','-F',str(disk)],check=True)
args=['qemu-system-x86_64','-accel','tcg','-cpu','max','-m','6144','-smp','4','-kernel',str(base/'vmlinuz'),'-initrd',str(raw),'-append','console=ttyS0 rdinit=/mc-init loglevel=3','-drive','file='+str(disk)+',format=raw,if=virtio','-device','virtio-vga','-display','none','-monitor','none','-serial','stdio','-nic','none','-no-reboot']
proc=subprocess.Popen(args,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,bufsize=1)
(work/'pid').write_text(str(proc.pid))
def reader():
 with (work/'serial.log').open('w') as log:
  for line in proc.stdout:
   log.write(line);log.flush()
   if 'MANNCO_VM_READY' in line:(work/'ready').touch();print('VM ready',flush=True)
   if 'MANNCO_RESULT ' in line:
    
    try:result=json.loads(line.split('MANNCO_RESULT ',1)[1])
    except json.JSONDecodeError:
     print('Malformed serial result; inspect serial.log',flush=True);continue
    (responses/(str(result['id'])+'.json')).write_text(json.dumps(result));print('Result',result['id'],result.get('code',result.get('error')),flush=True)
thread=threading.Thread(target=reader,daemon=True);thread.start()
try:
 while proc.poll() is None:
  if (work/'stop').exists():break
  for p in sorted(requests.glob('*.json')):
   req=json.loads(p.read_text());proc.stdin.write(json.dumps(req)+'\n');proc.stdin.flush();p.unlink()
  time.sleep(.1)
finally:
 if proc.poll() is None:proc.terminate()
 thread.join(5)
 try:proc.wait(timeout=10)
 except subprocess.TimeoutExpired:proc.kill();proc.wait()
 serial=(work/'serial.log').read_text(errors='replace')
 result={'qemu_exit_code':proc.returncode}
 for mode,marker in [('reboot','reboot: Restarting system'),('shutdown','reboot: Power down')]:
  if 'MANNCO_POWER_CONFIRM '+mode in serial:
   result['desktop_power_action']=mode;result['kernel_completed']=marker in serial and proc.returncode==0
 (work/'exit.json').write_text(json.dumps(result,indent=2))
