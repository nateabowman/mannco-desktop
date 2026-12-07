import base64,json,os,subprocess,sys,traceback
print('MANNCO_VM_READY',flush=True)
for line in sys.stdin:
 req={}
 try:
  req=json.loads(line)
  if 'write' in req:
   from pathlib import Path
   p=Path(req['write']);p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(base64.b64decode(req['data']));result={'code':0}
  elif 'read' in req:
   from pathlib import Path
   result={'code':0,'data':base64.b64encode(Path(req['read']).read_bytes()).decode()}
  elif 'exec' in req:
   p=subprocess.run(req['exec'],capture_output=True,timeout=req.get('timeout',180),env={**os.environ,**req.get('env',{})},cwd=req.get('cwd'))
   result={'code':p.returncode,'stdout':p.stdout.decode(errors='replace'),'stderr':p.stderr.decode(errors='replace')}
  result['id']=req['id'];print('MANNCO_RESULT '+json.dumps(result),flush=True)
 except Exception as e:print('MANNCO_RESULT '+json.dumps({'id':req.get('id'),'error':str(e)}),flush=True)
