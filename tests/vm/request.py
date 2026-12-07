"""Submit a command or transfer a file through the VM's serial console."""
import base64,json,sys,time,uuid
from pathlib import Path
work=Path(sys.argv[1]);req=json.loads(Path(sys.argv[2][1:]).read_text() if sys.argv[2].startswith('@') else sys.argv[2]);req['id']=uuid.uuid4().hex
p=work/'requests'/(req['id']+'.json');tmp=p.with_suffix('.tmp');tmp.write_text(json.dumps(req));tmp.rename(p)
out=work/'responses'/(req['id']+'.json');end=time.monotonic()+req.get('timeout',180)+30
while not out.exists():
 if time.monotonic()>end:raise TimeoutError(req['id'])
 time.sleep(.2)
r=json.loads(out.read_text())
if 'read' in req and len(sys.argv)>3:Path(sys.argv[3]).write_bytes(base64.b64decode(r['data']));print('Saved',sys.argv[3])
else:print(json.dumps(r,indent=2))
