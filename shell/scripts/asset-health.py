#!/usr/bin/env python3
import hashlib,json,os
from pathlib import Path

def health(folder):
    try:
        manifest=json.loads((folder/'PROVENANCE.json').read_text());assets={};bad=[]
        for item in manifest['assets']:
            file=folder/item['output']
            if not file.is_relative_to(folder) or '..' in Path(item['output']).parts:raise ValueError('Invalid asset path')
            if file.exists() and hashlib.sha256(file.read_bytes()).hexdigest()==item['sha256']:assets[item['role']]='file://'+str(file)
            else:bad.append(item['role'])
        return {'ok':not bad,'assets':assets,'corrupt':bad,'missing':manifest['missing'],'build':manifest['steam_build']}
    except (OSError,ValueError,KeyError) as e:return {'ok':False,'assets':{},'error':str(e)}
if __name__=='__main__':
    folder=Path(os.environ.get('MANNCO_ASSET_DIR',str(Path(os.environ.get('XDG_DATA_HOME',Path.home()/'.local/share'))/'mannco/tf2-local/current')))
    print(json.dumps(health(folder)))
