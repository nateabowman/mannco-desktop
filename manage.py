#!/usr/bin/env python3
"""Manifest-owned, hash-guarded installation. Dry-run is the default."""
import argparse, copy, hashlib, json, os, re, shutil, subprocess, sys, tempfile, time
from pathlib import Path
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'shell/scripts'))
from preferences import atomic_write
CONFIG=Path(os.environ.get('XDG_CONFIG_HOME',Path.home()/'.config'))
STATE=Path(os.environ.get('XDG_STATE_HOME',Path.home()/'.local/state'))/'mannco'
DATA=Path(os.environ.get('XDG_DATA_HOME',Path.home()/'.local/share'))
SHELLS={'overwatch':'owctl', 'wardogs':'wdctl', 'mannco':'mannctl'}
COMPETITORS=['waybar','mako','dunst','noctalia','plasmashell']

def digest(path):
    if not path.exists():return None
    if path.is_dir():
        return hashlib.sha256(b''.join(str(p.relative_to(path)).encode()+p.read_bytes() for p in sorted(path.rglob('*')) if p.is_file() and '__pycache__' not in p.relative_to(path).parts)).hexdigest()
    return hashlib.sha256(path.read_bytes()).hexdigest()

def dependencies():
    return {x:bool(shutil.which(x)) for x in ['qs','Hyprland','hyprctl','python3','nmcli','bluetoothctl','brightnessctl','powerprofilesctl','dbus-run-session','grim','wtype']}

class Transaction:
    def __init__(self,apply=False,state=None):
        self.state=Path(state) if state is not None else STATE
        self.apply=apply; self.path=self.state/'ownership.json'
        self.manifest=json.loads(self.path.read_text()) if self.path.exists() else {'version':1,'entries':[]}
        self.backup=self.state/'backups'/(time.strftime('%Y%m%d-%H%M%S')+'-'+str(time.time_ns()))
    def check(self,path):
        path=Path(path)
        if path.is_symlink():raise ValueError('Refusing symlink: '+str(path))
        previous=next((e for e in self.manifest['entries'] if e['path']==str(path)),None)
        if previous and digest(path)!=previous['hash']:raise ValueError('User edits detected: '+str(path))
    def put(self,path,source=None,text=None,role=None):
        path=Path(path); print(('WRITE ' if self.apply else 'WOULD WRITE ')+str(path))
        self.check(path)
        previous=next((e for e in self.manifest['entries'] if e['path']==str(path)),None)
        if not self.apply:return
        # Preserve the original version across updates.
        record=previous or {'path':str(path),'backup':None}
        if not previous and path.exists():
            self.backup.mkdir(parents=True,exist_ok=True,mode=0o700)
            saved=self.backup/str(len(self.manifest['entries']))
            shutil.copytree(path,saved) if path.is_dir() else shutil.copy2(path,saved)
            record['backup']=str(saved)
        path.parent.mkdir(parents=True,exist_ok=True)
        if source:
            if path.exists():shutil.rmtree(path) if path.is_dir() else path.unlink()
            shutil.copytree(source,path,ignore=shutil.ignore_patterns('__pycache__')) if source.is_dir() else shutil.copy2(source,path)
        else:
            temp=path.with_name('.'+path.name+'.mannco-new');temp.write_text(text);os.replace(temp,path)
        record['hash']=digest(path)
        if role:record['role']=role
        if not previous:self.manifest['entries'].append(record)
        atomic_write(self.path,self.manifest)
    def batch(self,changes):
        # Validate the entire plan before the first write, then compensate any
        # failed write using a snapshot of this invocation (including updates).
        for item in changes:self.check(item['path'])
        if not self.apply:
            for item in changes:self.put(**item)
            return
        original=copy.deepcopy(self.manifest);had_manifest=self.path.exists()
        with tempfile.TemporaryDirectory(prefix='mannco-transaction-') as tmp:
            snapshots=[]
            for index,item in enumerate(changes):
                path=Path(item['path']);saved=Path(tmp)/str(index)
                if path.exists():
                    shutil.copytree(path,saved) if path.is_dir() else shutil.copy2(path,saved)
                snapshots.append((path,saved))
            try:
                for item in changes:self.put(**item)
            except Exception:
                for path,saved in reversed(snapshots):
                    if path.exists():shutil.rmtree(path) if path.is_dir() else path.unlink()
                    if saved.exists():
                        path.parent.mkdir(parents=True,exist_ok=True)
                        shutil.copytree(saved,path) if saved.is_dir() else shutil.copy2(saved,path)
                self.manifest=original
                if had_manifest:atomic_write(self.path,original)
                else:self.path.unlink(missing_ok=True)
                raise
    def restore(self,activation_only=False):
        retained=[]
        for item in reversed(self.manifest['entries']):
            path=Path(item['path'])
            if activation_only and not is_activation(item):retained.append(item);continue
            if digest(path)!=item['hash']:
                print('KEEP edited file: '+str(path));retained.append(item);continue
            print(('RESTORE ' if self.apply else 'WOULD RESTORE ')+str(path))
            if not self.apply:retained.append(item);continue
            if path.exists():shutil.rmtree(path) if path.is_dir() else path.unlink()
            if item['backup']:
                saved=Path(item['backup']);shutil.copytree(saved,path) if saved.is_dir() else shutil.copy2(saved,path)
        if self.apply:self.manifest['entries']=list(reversed(retained));atomic_write(self.path,self.manifest)

def command(args):
    result=subprocess.run(args,capture_output=True,text=True,timeout=15)
    if result.returncode:raise ValueError(result.stderr or result.stdout or 'Command failed')
    return result.stdout

def is_activation(item):
    return item.get('role')=='activation' or '/hypr/' in item['path']

def detected_shell(text):
    found=[name for name,ctl in SHELLS.items() if 'quickshell/'+name+'/scripts/'+ctl+' start' in text]
    if len(found)!=1:raise ValueError('Expected one known shell autostart (WARDOGS, OVERWATCH or MANN CO.)')
    return found[0]

def activation_plan():
    from appearance import changes as application_changes
    main=CONFIG/'hypr/hyprland.lua';auto=CONFIG/'hypr/config/autostart.lua';binds=CONFIG/'hypr/config/binds.lua'
    text=main.read_text();autotext=auto.read_text();previous=detected_shell(autotext)
    old='quickshell/'+previous+'/scripts/'+SHELLS[previous]
    new='quickshell/mannco/scripts/mannctl'
    bindtext=binds.read_text()
    if old not in bindtext:raise ValueError('Unknown shell binding wiring; activation refused')
    text=re.sub(r'^\s*require\([\"\'](?:config\.(?:overwatch|stacking|titlebars)|(?:wardogs|overwatch)\.look)[\"\']\)\s*$', '',text,flags=re.M)
    text=re.sub(r'(?m)^-- (?:WARDOGS and its built-in work mode|MANN CO\. owned activation).*\n?', '',text)
    text=re.sub(r'(?m)^dofile\(.*?/mannco/hypr\.lua.*\)\s*$', '',text)
    text=text.rstrip()+'\n\n-- MANN CO. owned activation\ndofile((os.getenv("XDG_CONFIG_HOME") or (os.getenv("HOME") .. "/.config")) .. "/mannco/hypr.lua")\n'
    autotext=autotext.replace(old+' start',new+' start')
    autotext='\n'.join(line for line in autotext.splitlines() if 'scripts/owkbd' not in line)+'\n'
    bindtext=bindtext.replace(old,new)
    # Drop commands absent from this desktop instead of retaining dead shortcuts.
    unsupported=['swap','lock-test','scanlines','sounds','calendar','recording start','recording stop','wallpaper','wallpaper-prev']
    lines=[]
    for line in bindtext.splitlines():
        if any(re.search(r'shellCall\s*\.\.\s*'+re.escape(json.dumps(action)),line) for action in unsupported):continue
        line=re.sub(r'(shellCall\s*\.\.\s*)"stealth"',r'\1"work toggle"',line)
        line=re.sub(r'(shellCall\s*\.\.\s*)"diagnostics"',r'\1"diagnostics-panel"',line)
        line=line.replace('-- WARDOGS and built-in stealth','-- MANN CO.').replace('-- OVERWATCH daily-use panel shortcuts (managed by OVERWATCH)','-- MANN CO. daily-use panel shortcuts').replace('---- OVERWATCH ----','---- MANN CO. ----')
        lines.append(line)
    plan=[{'path':main,'text':text,'role':'activation'}, {'path':auto,'text':autotext,'role':'activation'}, {'path':binds,'text':'\n'.join(lines)+'\n','role':'activation'}]
    plan+=application_changes(CONFIG,DATA)
    # User overrides also disable matching system-wide XDG autostarts.
    for folder in [Path('/etc/xdg/autostart'),CONFIG/'autostart']:
        for path in folder.glob('*.desktop'):
            original=path.read_text()
            if not re.search(r'(?m)^Exec=.*(?:quickshell/(?:overwatch|wardogs)|\b(?:waybar|mako|dunst|noctalia-shell)\b)',original):continue
            from appearance import ini
            target=CONFIG/'autostart'/path.name
            item={'path':target,'text':ini(original,{'Desktop Entry':{'Hidden':'true'}}),'role':'activation'}
            plan=[p for p in plan if p['path']!=target]+[item]
    for item in plan:
        if item['path'].suffix=='.lua':
            with tempfile.NamedTemporaryFile(mode='w',suffix='.lua') as fixture:
                fixture.write(item['text']);fixture.flush()
                command(['luac','-p',fixture.name])
    return previous,plan

def restart_previous():
    shell=detected_shell((CONFIG/'hypr/config/autostart.lua').read_text())
    command(['hyprctl','reload','config-only'])
    command([str(CONFIG/'quickshell'/shell/'scripts'/SHELLS[shell]),'start'])

def stop_previous():
    for shell in ['overwatch','wardogs']:
        active=subprocess.run(['qs','-c',shell,'ipc','call','shell','state'],capture_output=True,text=True,timeout=5)
        if active.returncode==0:command(['qs','-c',shell,'kill'])

def main():
    parser=argparse.ArgumentParser();parser.add_argument('action',choices=['install','remove','activate','rollback','diagnostics','plan']);parser.add_argument('--apply',action='store_true');parser.add_argument('--purge',action='store_true');args=parser.parse_args()
    if args.action=='diagnostics':print(json.dumps(dependencies(),indent=2));return
    if args.action=='plan':
        previous,plan=activation_plan()
        print('Replace '+previous.upper()+' with MANN CO. at startup, update shortcuts and application colors.')
        Transaction(False).batch(plan)
        return
    t=Transaction(args.apply)
    if args.action=='install':
        if args.apply and not all(dependencies()[x] for x in ['qs','Hyprland','python3']):raise ValueError('Missing required dependencies')
        t.batch([
            {'path':CONFIG/'quickshell/mannco','source':ROOT/'shell'},
            {'path':CONFIG/'mannco/hypr.lua','source':ROOT/'hypr/mannco.lua'},
            {'path':CONFIG/'mannco/source-checkout','text':str(ROOT)+'\n'},
        ])
        print(('Installed' if args.apply else 'Installation preview complete')+'; activation is a separate command.')
    elif args.action in ('remove','rollback'):
        had_activation=any(is_activation(item) for item in t.manifest['entries'])
        if args.apply:
            for item in t.manifest['entries']:
                if is_activation(item) and digest(Path(item['path']))!=item['hash']:
                    raise ValueError('Later edits prevent safe restoration: '+item['path'])
            subprocess.run(['qs','-c','mannco','kill'],capture_output=True)
        t.restore(args.action=='rollback')
        if args.apply and had_activation and (CONFIG/'hypr/config/autostart.lua').exists():restart_previous()
        if args.purge:
            if t.manifest['entries']:raise ValueError('Resolve edited owned files before purge')
            if args.apply:
                shutil.rmtree(CONFIG/'mannco',ignore_errors=True)
                shutil.rmtree(Path(os.environ.get('XDG_DATA_HOME',Path.home()/'.local/share'))/'mannco',ignore_errors=True)
            print('Purge requested. Timestamped backups retained in '+str(STATE))
    elif args.action=='activate':
        if not (CONFIG/'quickshell/mannco/shell.qml').exists():raise ValueError('Install before activation')
        previous,plan=activation_plan()
        if args.apply:
            # Check the session before changing any persistent configuration.
            command(['hyprctl','-j','monitors'])
            for name in COMPETITORS:
                if subprocess.run(['pgrep','-x',name],capture_output=True).returncode==0:
                    raise ValueError('Competing desktop process must be stopped first: '+name)
        t.batch(plan)
        if args.apply:
            try:
                stop_previous()
                command(['hyprctl','reload','config-only'])
                errors=command(['hyprctl','configerrors']).strip()
                if errors and errors not in ['ok','[]','no errors']:raise ValueError('Hyprland configuration errors: '+errors)
                command(['qs','-c','mannco','-n','-d'])
                time.sleep(2)
                command(['qs','-c','mannco','ipc','call','mannco','state'])
            except Exception:
                subprocess.run(['qs','-c','mannco','kill'],capture_output=True)
                t.restore(True)
                restart_previous()
                raise
            print('MANN CO. is the active desktop and sole configured shell. Application colors are installed; restart open apps to load them.')
if __name__=='__main__':
    try:main()
    except (OSError,ValueError,subprocess.SubprocessError) as error:print(str(error),file=sys.stderr);raise SystemExit(1)
