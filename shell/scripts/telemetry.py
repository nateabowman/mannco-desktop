#!/usr/bin/env python3
"""Read-only samples. Unsupported fields remain null, never synthetic zeroes."""
import json, shutil, subprocess, time
from pathlib import Path

def command(args):
    try: return subprocess.run(args, capture_output=True, text=True, timeout=2, check=True).stdout.strip()
    except (OSError, subprocess.SubprocessError): return None

def cpu_totals(text):
    v=list(map(int,text.splitlines()[0].split()[1:])); return sum(v[:8]),v[3]+v[4]
def memory(text):
    v={x.split(':')[0]:int(x.split()[1]) for x in text.splitlines() if ':' in x}
    return round(100*(1-v['MemAvailable']/v['MemTotal']))
def sample(previous=None):
    out={"timestamp":time.time(),"cpu":None,"mem":None,"gpu":None,"temperature":None,"storage":None,"network":[],"battery":None}
    try:
        now=cpu_totals(Path('/proc/stat').read_text()); out['cpu']=round(100*(1-(now[1]-previous[1])/(now[0]-previous[0]))) if previous and now[0]>previous[0] else None
    except (OSError,ValueError,ZeroDivisionError):now=None
    try:out['mem']=memory(Path('/proc/meminfo').read_text())
    except (OSError,ValueError,KeyError):pass
    try:
        disk=shutil.disk_usage(Path.home());out['storage']={'used':disk.used,'total':disk.total,'percent':round(100*disk.used/disk.total)}
    except OSError:pass
    gpu=command(['nvidia-smi','--query-gpu=utilization.gpu','--format=csv,noheader,nounits'])
    if gpu:
        try:out['gpu']=int(gpu.splitlines()[0])
        except ValueError:pass
    if out['gpu'] is None:
        for p in Path('/sys/class/drm').glob('card*/device/gpu_busy_percent'):
            try:out['gpu']=int(p.read_text());break
            except (OSError,ValueError):pass
    for p in Path('/sys/class/thermal').glob('thermal_zone*/temp'):
        try:
            value=float(p.read_text())/1000
            if 0<value<150:out['temperature']=max(out['temperature'] or value,value)
        except (OSError,ValueError):pass
    for p in Path('/sys/class/power_supply').glob('*/capacity'):
        try:out['battery']=int(p.read_text())
        except (OSError,ValueError):pass
    net=command(['nmcli','-t','-f','TYPE,STATE,CONNECTION','device'])
    if net:out['network']=[x for x in net.splitlines() if ':connected:' in x]
    return out,now
if __name__=='__main__':
    previous=None
    while True:
        out,previous=sample(previous);print(json.dumps(out),flush=True);time.sleep(2)
