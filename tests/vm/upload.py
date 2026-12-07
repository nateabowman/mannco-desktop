"""Transfer bounded chunks so serial input cannot overrun the guest TTY."""
import base64,json,subprocess,sys,uuid
from pathlib import Path
src=Path(sys.argv[2]);dest=sys.argv[3];work=Path(sys.argv[1]);data=src.read_bytes()
request=work/("upload-"+uuid.uuid4().hex+".json")
try:
 for start in range(0,max(1,len(data)),32768):
  block=base64.b64encode(data[start:start+32768]).decode()
  if start==0:req={"write":dest,"data":block}
  else:req={"exec":["python3","-c","import base64,sys;open(sys.argv[1],\"ab\").write(base64.b64decode(sys.argv[2]))",dest,block],"timeout":20}
  request.write_text(json.dumps(req))
  r=subprocess.run([sys.executable,str(Path(__file__).with_name("request.py")),str(work),"@"+str(request)],check=True,capture_output=True,text=True)
  result=json.loads(r.stdout)
  if result.get("code")!=0:raise RuntimeError(result)
 print("Uploaded",src,"to",dest)
finally:request.unlink(missing_ok=True)
