"""Kernel input device for guest-only global shortcut checks."""
import fcntl,os,struct,time,subprocess
from pathlib import Path
class Keyboard:
 def __init__(self):
  if not Path('/dev/uinput').exists():subprocess.run(['modprobe','uinput'],check=True)
  self.fd=os.open('/dev/uinput',os.O_WRONLY|os.O_NONBLOCK)
  fcntl.ioctl(self.fd,0x40045564,1)
  for code in range(1,256):fcntl.ioctl(self.fd,0x40045565,code)
  os.write(self.fd,struct.pack('80sHHHHI',b'Mannco VM test keyboard',3,1,1,1,0)+bytes(1024))
  fcntl.ioctl(self.fd,0x5501);time.sleep(1)
 def emit(self,code,value):
  os.write(self.fd,struct.pack('llHHi',0,0,1,code,value));os.write(self.fd,struct.pack('llHHi',0,0,0,0,0));time.sleep(.05)
 def shortcut(self,key):
  code={'v':47,'period':52,'x':45,'space':57,'Tab':15,'c':46,'Escape':1}[key]
  self.emit(125,1);self.emit(code,1);self.emit(code,0);self.emit(125,0)
 def close(self):fcntl.ioctl(self.fd,0x5502);os.close(self.fd)
 def key(self,name,modifiers=()):
  names={'Return':28,'Escape':1,'F10':68,'Tab':15,'Down':108,'Up':103,'Left':105,'Right':106,'Home':102,'End':107,'a':30,'s':31,'Print':99,'VolumeUp':115,'VolumeDown':114,'VolumeMute':113,'MicMute':248,'Play':164,'Next':163,'Previous':165,'BrightnessUp':225,'BrightnessDown':224}
  mods={'ctrl':29,'shift':42,'logo':125}
  for mod in modifiers:self.emit(mods[mod],1)
  self.emit(names[name],1);self.emit(names[name],0)
  for mod in reversed(modifiers):self.emit(mods[mod],0)
 def type(self,text):
  letters=dict(zip('abcdefghijklmnopqrstuvwxyz',[30,48,46,32,18,33,34,35,23,36,37,38,50,49,24,25,16,19,31,20,22,47,17,45,21,44]))
  numbers=dict(zip('1234567890',range(2,12)))
  plain={**letters,**numbers,' ':57,'=':13,'-':12,'.':52,'/':53,':':39}
  shifted={'+':13,'*':9,'(':10,')':11,'>':52,'_':12,':':39,'!':2,'^':7,'%':6}
  for char in text:
   shift=char.isupper() or char in shifted
   code=shifted.get(char,plain.get(char.lower()))
   if code is None:raise ValueError('Unsupported physical test character '+char)
   if shift:self.emit(42,1)
   self.emit(code,1);self.emit(code,0)
   if shift:self.emit(42,0)

class Mouse:
 """Real evdev pointer events, including the compositor input serial."""
 def __init__(self):
  if not Path('/dev/uinput').exists():subprocess.run(['modprobe','uinput'],check=True)
  self.fd=os.open('/dev/uinput',os.O_WRONLY|os.O_NONBLOCK)
  for event in [1,2]:fcntl.ioctl(self.fd,0x40045564,event)
  for code in [0x110,0x111]:fcntl.ioctl(self.fd,0x40045565,code)
  for code in [0,1]:fcntl.ioctl(self.fd,0x40045566,code)
  os.write(self.fd,struct.pack('80sHHHHI',b'Mannco VM test pointer',3,2,1,1,0)+bytes(1024));fcntl.ioctl(self.fd,0x5501);time.sleep(1)
 def event(self,event,code,value):os.write(self.fd,struct.pack('llHHi',0,0,event,code,value))
 def sync(self):self.event(0,0,0);time.sleep(.1)
 def move(self,x,y,env):
  import json
  for _ in range(12):
   pos=json.loads(subprocess.check_output(['hyprctl','cursorpos','-j'],env=env,text=True));dx=int(x-pos['x']);dy=int(y-pos['y'])
   if abs(dx)<=2 and abs(dy)<=2:return
   self.event(2,0,dx);self.event(2,1,dy);self.sync()
  raise RuntimeError('Could not position guest pointer')
 def click(self,right=False):
  key=0x111 if right else 0x110;self.event(1,key,1);self.sync();self.event(1,key,0);self.sync()
 def close(self):fcntl.ioctl(self.fd,0x5502);os.close(self.fd)
