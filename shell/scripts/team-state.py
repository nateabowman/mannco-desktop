#!/usr/bin/env python3
"""Cosmetic boot state only. Greeter owns writes; desktop reads are unprivileged."""
import json, os, pwd, sys, time
from pathlib import Path
from preferences import atomic_write

def boot_id():return Path('/proc/sys/kernel/random/boot_id').read_text().strip()
def read_state(directory,uid,boot=None):
    try:
        value=json.loads((Path(directory)/f'{int(uid)}.json').read_text())
        if set(value) != {'uid','boot_id','team','rotation_start'}:return None
        if value['uid'] != int(uid) or value['boot_id'] != (boot or boot_id()) or value['team'] not in ('RED','BLU'):return None
        if type(value['rotation_start']) not in (int,float) or not 0 < value['rotation_start'] <= time.time()+5:return None
        return value
    except (OSError,ValueError,TypeError):return None

def choose(directory,uid,team,boot=None,now=None):
    if team not in ('RED','BLU'):raise ValueError('Choose RED or BLU')
    boot=boot or boot_id();previous=read_state(directory,uid,boot)
    if previous:return previous
    value={'uid':int(uid),'boot_id':boot,'team':team,'rotation_start':now or time.time()}
    atomic_write(Path(directory)/f'{int(uid)}.json',value)
    (Path(directory)/f'{int(uid)}.json').chmod(0o644)
    return value

def request(value):
    directory=os.environ.get('MANNCO_TEAM_DIR','/run/mannco-teams')
    uid=pwd.getpwnam(value['user']).pw_uid if value.get('user') else os.getuid()
    if value['action']=='read':state=read_state(directory,uid)
    elif value['action']=='choose':state=choose(directory,uid,value['team'])
    else:raise ValueError('Unknown team action')
    return {'ok':True,'state':state,'uid':uid,'id':value.get('id')}

def main():
    for line in sys.stdin:
        value={}
        try:
            value=json.loads(line);result=request(value)
        except (OSError,ValueError,KeyError) as e:result={'ok':False,'error':str(e),'id':value.get('id')}
        print(json.dumps(result),flush=True)
if __name__=='__main__':main()
