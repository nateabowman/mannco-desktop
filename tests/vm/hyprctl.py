"""Same Hyprland socket protocol, with a longer read deadline for QEMU TCG."""
import os,socket,sys
from pathlib import Path
if 'rdinit=/mc-init' not in Path('/proc/cmdline').read_text():raise RuntimeError('Guest required')
args=sys.argv[1:];flags=''
if '-j' in args:args.remove('-j');flags='j'
if not args or args[0] not in ['clients','monitors','activeworkspace','dispatch','eval','cursorpos','layers','output']:
 os.execv('/usr/bin/hyprctl',['hyprctl',*sys.argv[1:]])
path=Path(os.environ['XDG_RUNTIME_DIR'])/'hypr'/os.environ['HYPRLAND_INSTANCE_SIGNATURE']/'.socket.sock'
try:
 with socket.socket(socket.AF_UNIX,socket.SOCK_STREAM) as stream:
  stream.settimeout(60);stream.connect(str(path));stream.sendall((flags+'/'+' '.join(args)).encode());result=[]
  while True:
   block=stream.recv(65536)
   if not block:break
   result.append(block)
 print(b''.join(result).decode(),end='')
except OSError as error:print(str(error),file=sys.stderr);raise SystemExit(2)
