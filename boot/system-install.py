#!/usr/bin/env python3
"""Backed-up system theme transaction; never restart greetd or reboot."""
import argparse
import os
import pwd
import re
import shutil
import subprocess
import sys
import tomllib
import json
import tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import manage

LIMINE_HEADER='# Merge these visual options into the VM\'s Limine config; preserve boot entries.'
LIMINE_KEYS=('wallpaper','wallpaper_style','interface_branding','interface_branding_color',
             'term_background','term_foreground','term_palette')
KDE_LOGIN_COMMAND="/usr/bin/agreety --cmd '/usr/lib/plasma-dbus-run-session-if-needed /usr/bin/startplasma-wayland'"
# The previous installer recorded a whole-file hash rather than field ownership.
# Only this exact previously shipped appearance can migrate without that hash.
LEGACY_APPEARANCE={
    'wallpaper':['boot():/mannco/mannco.png'],'wallpaper_style':['stretched'],
    'interface_branding':['MANN CO. / EMPLOYEE STARTUP'],'interface_branding_color':['0'],
    'term_background':['00efe4ce'],'term_foreground':['302c28'],
    'term_palette':['302c28;a34e43;537d88;a8894f;537d88;a34e43;625849;efe4ce'],
}

def limine_values(text):
    return {key:[m.group(1).strip() for m in re.finditer(r'(?m)^'+re.escape(key)+r'\s*:\s*([^\n]*)$',text)]
            for key in LIMINE_KEYS}

def limine_body(text):
    """Remove owned global appearance lines, retaining boot entries verbatim."""
    lines=text.splitlines(keepends=True);removed=set()
    for index,line in enumerate(lines):
        if line.rstrip('\r\n')!=LIMINE_HEADER:continue
        block=lines[index+1:index+1+len(LIMINE_KEYS)]
        if len(block)==len(LIMINE_KEYS) and all(re.match(r'^'+re.escape(key)+r'\s*:',value)
                for key,value in zip(LIMINE_KEYS,block)):
            removed.add(index)
            after=index+1+len(LIMINE_KEYS)
            if after<len(lines) and not lines[after].strip():removed.add(after)
    return ''.join(line for index,line in enumerate(lines) if index not in removed
                   and not any(re.match(r'^'+re.escape(key)+r'\s*:',line) for key in LIMINE_KEYS))

class SystemTransaction(manage.Transaction):
    """Hash guard ordinary files; own only global appearance fields in Limine."""
    def __init__(self,apply,target,adopt_kde_login=False):
        super().__init__(apply,state=target/'var/lib/mannco-install')
        self.greeter_path=target/'etc/greetd/config.toml'
        self.adopt_kde_login=adopt_kde_login
        self.limine_paths={str(target/path) for path in
                          ('boot/limine.conf','boot/limine/limine.conf','boot/limine/limine.cfg')}

    def check(self,path):
        path=Path(path)
        previous=next((e for e in self.manifest['entries'] if e['path']==str(path)),None)
        if path==self.greeter_path and self.adopt_kde_login and previous and not path.is_symlink() and path.is_file():
            if manage.digest(path)!=previous['hash']:
                parsed=tomllib.loads(path.read_text())
                if 'initial_session' not in parsed and parsed.get('default_session',{}).get('command')==KDE_LOGIN_COMMAND:
                    return
        if str(path) in self.limine_paths and previous and not path.is_symlink() and path.is_file():
            if manage.digest(path)!=previous['hash']:
                expected=previous.get('limine_appearance',LEGACY_APPEARANCE)
                actual=limine_values(path.read_text())
                if actual==expected:return
                changed=[key for key in LIMINE_KEYS if actual[key]!=expected[key]]
                raise ValueError('User edits detected in Limine appearance: '+str(path)+' ('+', '.join(changed)+')')
        super().check(path)

    def put(self,path,source=None,text=None,role=None):
        path=Path(path)
        is_limine=str(path) in self.limine_paths
        previous=next((e for e in self.manifest['entries'] if e['path']==str(path)),None)
        if path==self.greeter_path and self.adopt_kde_login and previous and manage.digest(path)!=previous['hash']:
            self.check(path)
            print('Preserving current KDE login configuration for restoration: '+str(path))
            if self.apply:
                self.backup.mkdir(parents=True,exist_ok=True,mode=0o700)
                saved=self.backup/'kde-login-config.toml';shutil.copy2(path,saved)
                previous['before_kde_backup']=previous.get('backup')
                previous['backup']=str(saved);previous['hash']=manage.digest(path)
        if is_limine and previous and manage.digest(path)!=previous['hash']:
            self.check(path)
            print('Preserving changed Limine boot entries and non-appearance settings: '+str(path))
        super().put(path,source,text,role)
        if is_limine and self.apply:
            record=next(e for e in self.manifest['entries'] if e['path']==str(path))
            record['limine_appearance']=limine_values(path.read_text())
            record['role']='limine-appearance'
            manage.atomic_write(self.path,self.manifest)

    def restore(self,activation_only=False):
        retained=[]
        for item in reversed(self.manifest['entries']):
            path=Path(item['path']);is_limine=str(path) in self.limine_paths
            if activation_only and not manage.is_activation(item):retained.append(item);continue
            try:self.check(path)
            except ValueError:
                print('KEEP edited file: '+str(path));retained.append(item);continue
            print(('RESTORE ' if self.apply else 'WOULD RESTORE ')+str(path))
            if not self.apply:retained.append(item);continue
            if is_limine and item['backup']:
                original=Path(item['backup']).read_text();current=path.read_text()
                if limine_body(current)==limine_body(original):restored=original
                else:
                    original_lines=''.join(line for line in original.splitlines(keepends=True)
                        if any(re.match(r'^'+re.escape(key)+r'\s*:',line) for key in LIMINE_KEYS))
                    restored=original_lines+('\n' if original_lines else '')+limine_body(current)
                temp=path.with_name('.'+path.name+'.mannco-new');temp.write_text(restored);os.replace(temp,path)
            else:
                if path.exists():shutil.rmtree(path) if path.is_dir() else path.unlink()
                if item['backup']:
                    saved=Path(item['backup']);shutil.copytree(saved,path) if saved.is_dir() else shutil.copy2(saved,path)
        if self.apply:
            self.manifest['entries']=list(reversed(retained));manage.atomic_write(self.path,self.manifest)

def system_plan(target,activate=False,assets=None,visuals=None,desktop_only=False):
    plan=[
        {'path':target/'usr/share/mannco/shell','source':ROOT/'shell'},
        {'path':target/'usr/libexec/mannco-greeter-client','source':ROOT/'boot/greeter-client'},
        {'path':target/'usr/libexec/mannco-greeter-session','source':ROOT/'boot/greeter-session'},
        {'path':target/'usr/share/plymouth/themes/mannco','source':ROOT/'boot/plymouth/mannco'},
        {'path':target/'boot/mannco/mannco.png','source':ROOT/'boot/limine/mannco.png'},
    ]
    if desktop_only:
        if assets or visuals:raise ValueError('--desktop-only cannot change boot visuals or assets')
        plan=plan[:3]
    if visuals:
        for item in plan:
            if item['path']==target/'usr/share/plymouth/themes/mannco':item['source']=Path(visuals)/'plymouth'
            if item['path']==target/'boot/mannco/mannco.png':item['source']=Path(visuals)/'mannco.png'
    greeter_config=target/'etc/greetd/config.toml'
    greeter_user=tomllib.loads(greeter_config.read_text()).get('default_session',{}).get('user','greeter') if greeter_config.exists() else 'greeter'
    plan.append({'path':target/'etc/tmpfiles.d/mannco-teams.conf','text':'d /run/mannco-teams 0755 '+greeter_user+' '+greeter_user+' -\n'})
    if assets:
        plan.append({'path':target/'usr/share/mannco/tf2-local','source':Path(assets)})
    if not activate:return plan
    greeter=target/'etc/greetd/config.toml'
    original=greeter.read_text();parsed=tomllib.loads(original)
    if 'initial_session' in parsed:raise ValueError('Existing autologin must be reconciled before replacing the login interface')
    section=parsed.get('default_session',{})
    if not section.get('command') or not section.get('user'):raise ValueError('greetd default session needs a command and user')
    if target==Path('/'):
        pwd.getpwnam(section['user'])
        for tool in ['qs','uwsm','start-hyprland','dbus-run-session','noctalia-greeter-compositor']:
            if not shutil.which(tool):raise ValueError('Missing greeter dependency: '+tool)
    match=re.search(r'(?ms)(^\s*\[default_session\][^\n]*\n)(.*?)(?=^\s*\[|\Z)',original)
    if not match:raise ValueError('Cannot locate greetd default session')
    body=re.sub(r'(?m)^\s*command\s*=.*$', 'command = "/usr/libexec/mannco-greeter-session"',match.group(2))
    content=original[:match.start(2)]+body+original[match.end(2):]
    tomllib.loads(content)
    plan.append({'path':greeter,'text':content})
    if desktop_only:return plan
    plymouth=target/'etc/plymouth/plymouthd.conf'
    text=plymouth.read_text() if plymouth.exists() else '[Daemon]\n'
    from appearance import ini
    plan.append({'path':plymouth,'text':ini(text,{'Daemon':{'Theme':'mannco'}})})
    limine=next((target/x for x in ['boot/limine.conf','boot/limine/limine.conf','boot/limine/limine.cfg'] if (target/x).is_file()),None)
    if limine is None:raise ValueError('Limine config not detected; no system files changed')
    theme=(ROOT/'boot/limine/theme.conf').read_text()
    plan.append({'path':limine,'text':theme+'\n'+limine_body(limine.read_text()),'role':'limine-appearance'})
    return plan

def rebuild_command(target=Path('/')):
    """Match CachyOS/Plymouth's supported Limine rebuild path, without prompts."""
    helper=target/'usr/bin/limine-mkinitcpio'
    if helper.is_file() and os.access(helper,os.X_OK):return [str(helper)]
    mkinitcpio=target/'usr/bin/mkinitcpio'
    if mkinitcpio.is_file() and os.access(mkinitcpio,os.X_OK):
        if any((target/'etc/mkinitcpio.d').glob('*.preset')):return [str(mkinitcpio),'-P']
        raise ValueError('No mkinitcpio presets or Limine rebuild helper found; no system files changed')
    raise ValueError('Supported initramfs rebuild tool not found; no system files changed')

def rebuild(command=None):
    command=command or rebuild_command()
    print('Rebuilding boot images with '+command[0]+' ...',flush=True)
    result=subprocess.run(command,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
    print(result.stdout,end='',flush=True)
    output=re.sub(r'\x1b\[[0-9;]*m','',result.stdout)
    # limine-mkinitcpio can return zero after skipping a failed kernel build.
    # Treat its explicit error output as failure so rollback still runs.
    if result.returncode or re.search(r'(?m)^\s*(?:==>\s*)?ERROR:',output):
        raise subprocess.CalledProcessError(result.returncode or 1,command,output=result.stdout)

def apply_install(transaction,plan,rebuild_fn=None):
    """Keep this invocation's working system when initramfs rebuilding fails."""
    if rebuild_fn is None:
        transaction.batch(plan)
        return
    import copy
    previous=copy.deepcopy(transaction.manifest)
    had_manifest=transaction.path.exists()
    with tempfile.TemporaryDirectory(prefix='mannco-system-rollback-') as tmp:
        snapshots=[]
        for index,item in enumerate(plan):
            path=Path(item['path']);saved=Path(tmp)/str(index)
            if path.exists():
                shutil.copytree(path,saved) if path.is_dir() else shutil.copy2(path,saved)
            snapshots.append((path,saved))
        transaction.batch(plan)
        try:rebuild_fn()
        except subprocess.CalledProcessError:
            for path,saved in reversed(snapshots):
                if path.exists():shutil.rmtree(path) if path.is_dir() else path.unlink()
                if saved.exists():
                    path.parent.mkdir(parents=True,exist_ok=True)
                    shutil.copytree(saved,path) if saved.is_dir() else shutil.copy2(saved,path)
            transaction.manifest=previous
            if had_manifest:manage.atomic_write(transaction.path,previous)
            else:transaction.path.unlink(missing_ok=True)
            rebuild_fn()
            raise

def main():
    p=argparse.ArgumentParser()
    p.add_argument('action',choices=['install','remove'])
    p.add_argument('--root',default='/')
    p.add_argument('--apply',action='store_true')
    p.add_argument('--activate',action='store_true')
    p.add_argument('--rebuild',action='store_true')
    p.add_argument('--assets',type=Path)
    p.add_argument('--seed-user')
    p.add_argument('--visuals',type=Path)
    p.add_argument('--desktop-only',action='store_true',help='Update desktop/login files without touching boot themes')
    p.add_argument('--adopt-kde-login',action='store_true',help='Back up and replace the known agreety KDE command, retaining KDE in the greeter')
    args=p.parse_args();target=Path(args.root).resolve()
    if args.desktop_only and args.rebuild:raise ValueError('--desktop-only cannot rebuild boot images')
    if args.adopt_kde_login and (args.action!='install' or not args.activate):raise ValueError('--adopt-kde-login requires install --activate')
    if args.adopt_kde_login and target==Path('/'):
        for path in ['/usr/bin/startplasma-wayland','/usr/lib/plasma-dbus-run-session-if-needed']:
            if not os.access(path,os.X_OK):raise ValueError('KDE must remain installed: '+path)
    if args.apply and target==Path('/') and os.geteuid()!=0:raise ValueError('System installation requires root; run finalize.sh as your normal user')
    if args.rebuild:
        if target!=Path('/'):raise ValueError('Initramfs rebuilding is only supported for the live root')
        command=rebuild_command(target)
    transaction=SystemTransaction(args.apply,target,args.adopt_kde_login)
    if args.action=='remove':
        if args.apply:
            for entry in transaction.manifest['entries']:transaction.check(entry['path'])
        transaction.restore()
        if args.apply and args.rebuild:rebuild(command)
        return
    if args.assets:
        sys.path.insert(0,str(ROOT/'shell/scripts'))
        from importlib.machinery import SourceFileLoader
        health=SourceFileLoader('asset_health',str(ROOT/'shell/scripts/asset-health.py')).load_module().health(args.assets)
        if not health['ok']:raise ValueError('Asset validation failed: '+str(health))
    plan=system_plan(target,args.activate,args.assets,args.visuals)
    apply_install(transaction,plan,(lambda:rebuild(command)) if args.apply and args.rebuild else None)
    if args.apply and target==Path('/'):
        subprocess.run(['systemd-tmpfiles','--create','/etc/tmpfiles.d/mannco-teams.conf'],check=True)
        if args.assets:
            for file in (target/'usr/share/mannco/tf2-local').rglob('*'):file.chmod(0o755 if file.is_dir() else 0o644)
            (target/'usr/share/mannco/tf2-local').chmod(0o755)
        if args.seed_user:
            sys.path.insert(0,str(ROOT/'shell/scripts'))
            from importlib.machinery import SourceFileLoader
            teams=SourceFileLoader('teams',str(ROOT/'shell/scripts/team-state.py')).load_module()
            user=pwd.getpwnam(args.seed_user);teams.choose('/run/mannco-teams',user.pw_uid,'RED')
            owner=pwd.getpwnam(tomllib.loads((target/'etc/greetd/config.toml').read_text())['default_session']['user'])
            os.chown('/run/mannco-teams/'+str(user.pw_uid)+'.json',owner.pw_uid,owner.pw_gid)
    label='Mann Co. desktop and login files' if args.desktop_only else 'Mann Co. login and boot themes'
    print(label+' '+('installed for the next restart.' if args.apply else 'previewed.')+' No services were restarted.')
if __name__=='__main__':
    try:main()
    except (OSError,ValueError,KeyError,subprocess.SubprocessError) as error:
        print(error,file=sys.stderr);raise SystemExit(1)
