import contextlib, copy, importlib.util, io, json, os, struct, subprocess, tempfile, unittest, zlib
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1]
def module(name,path):
    spec=importlib.util.spec_from_file_location(name,path);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m
import sys
sys.path.insert(0,str(ROOT/'shell/scripts'))
import preferences
telemetry=module('telemetry',ROOT/'shell/scripts/telemetry.py')
network=module('network',ROOT/'shell/scripts/network.py')
extractor=module('extractor',ROOT/'shell/scripts/extract-tf2.py')
clipboard=module('clipboard',ROOT/'shell/scripts/clipboard.py')
manage=module('manage',ROOT/'manage.py')
windows=module('windows',ROOT/'shell/scripts/window-ops.py')
class Workflows(unittest.TestCase):
    def test_clipboard_worker_recovers_after_malformed_request(self):
        with tempfile.TemporaryDirectory() as tmp:
            result=subprocess.run([sys.executable,str(ROOT/'shell/scripts/clipboard.py')],
                input='{broken\n'+json.dumps({'action':'list'})+'\n',text=True,capture_output=True,
                env={**os.environ,'XDG_DATA_HOME':tmp,'PATH':''},timeout=5)
            self.assertEqual(result.returncode,0,result.stderr)
            replies=[json.loads(line) for line in result.stdout.splitlines()]
            self.assertFalse(replies[0]['ok'])
            self.assertTrue(replies[1]['ok'])
            self.assertEqual(replies[1]['entries'],[])
    def test_clipboard_copy_returns_while_daemon_retains_stderr(self):
        with tempfile.TemporaryDirectory() as tmp:
            base=Path(tmp);pidfile=base/'daemon.pid';tool=base/'wl-copy'
            tool.write_text('#!'+sys.executable+'\nimport os,time\npid=os.fork()\nif pid:\n open('+repr(str(pidfile))+',"w").write(str(pid))\n os._exit(0)\nfd=os.open("/dev/null",os.O_RDWR)\nos.dup2(fd,0);os.dup2(fd,1);os.close(fd)\ntime.sleep(10)\nos._exit(0)\n')
            tool.chmod(0o700)
            code='import sys;sys.path.insert(0,'+repr(str(ROOT/'shell/scripts'))+');import clipboard;clipboard.run(["wl-copy","--type","text/plain"],b"copied");print("returned")'
            try:
                result=subprocess.run([sys.executable,'-c',code],env={**os.environ,'PATH':tmp},capture_output=True,text=True,timeout=2)
                self.assertEqual(result.returncode,0,result.stderr)
                self.assertEqual(result.stdout.strip(),'returned')
                os.kill(int(pidfile.read_text()),0)
            finally:
                if pidfile.exists():
                    try:os.kill(int(pidfile.read_text()),15)
                    except ProcessLookupError:pass
    def test_clipboard_copy_reports_parent_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            tool=Path(tmp)/'wl-copy';tool.write_text('#!'+sys.executable+'\nimport sys\nprint("Wayland connection failed",file=sys.stderr)\nraise SystemExit(7)\n');tool.chmod(0o700)
            with patch.dict(os.environ,{'PATH':tmp}):
                with self.assertRaisesRegex(ValueError,'Wayland connection failed'):
                    clipboard.run(['wl-copy','--type','text/plain'],b'copy')
    def test_runtime_python_cache_does_not_block_owned_update(self):
        with tempfile.TemporaryDirectory() as tmp,contextlib.redirect_stdout(io.StringIO()):
            base=Path(tmp);source=base/'source';source.mkdir();(source/'worker.py').write_text('original')
            target=base/'installed';transaction=manage.Transaction(True,state=base/'state')
            transaction.put(target,source=source)
            (target/'__pycache__').mkdir();(target/'__pycache__/worker.pyc').write_bytes(b'generated')
            transaction.check(target)
            (target/'worker.py').write_text('user edit')
            with self.assertRaisesRegex(ValueError,'User edits'):transaction.check(target)
    def test_maximize_and_restore_dispatch_without_argument_collision(self):
        client={'address':'0x123','mapped':True,'at':[40,60],'size':[500,400],
                'workspace':{'name':'1'},'monitor':0,'floating':False,'fullscreen':0}
        obj=object.__new__(windows.Windows);obj.clients=[client]
        obj.monitors=[{'id':0,'focused':True,'x':0,'y':0,'width':1600,'height':1000,'scale':1,'reserved':[0,40,0,40]}]
        obj.saved={}
        with tempfile.TemporaryDirectory() as tmp:
            obj.path=Path(tmp)/'windows.json'
            with patch.object(obj,'dispatch') as dispatch,patch.object(obj,'bar',return_value=0):
                obj.execute('maximize','0x123')
                self.assertTrue(any('float' in call.args[0] and 'enable' in call.args[0] for call in dispatch.call_args_list))
                self.assertIn('maximize',obj.saved['0x123'])
                obj.execute('maximize','0x123')
                self.assertNotIn('maximize',obj.saved['0x123'])
                self.assertTrue(any('float' in call.args[0] and 'disable' in call.args[0] for call in dispatch.call_args_list))
    def test_saved_wifi_reuses_credentials_without_duplicate_profile(self):
        def fake(args):
            if args==['-t','-e','yes','-f','UUID,TYPE','connection','show']:return '12345678-1234-1234-1234-123456789abc:802-11-wireless'
            if args[:2]==['-g','802-11-wireless.ssid']:return 'Saved network'
            return ''
        with patch.object(network,'run',side_effect=fake) as run:
            result=network.request({'action':'connect','ssid':'Saved network','device':'wlan0','security':'WPA2','password':''})
            self.assertTrue(result['ok'])
            self.assertFalse(any('add' in call.args[0] for call in run.call_args_list))
            self.assertEqual(run.call_args_list[-1].args[0],['connection','up','uuid','12345678-1234-1234-1234-123456789abc','ifname','wlan0'])
    def test_emoji_copy_waits_for_success_and_reports_failures(self):
        with tempfile.TemporaryDirectory() as tmp,patch.dict(os.environ,{'XDG_DATA_HOME':tmp}):
            store=clipboard.Clipboard()
            with patch.object(clipboard,'run',return_value=b'') as run:
                self.assertTrue(store.request({'action':'copy-text','text':'😀'})['ok'])
                run.assert_called_once_with(['wl-copy','--type','text/plain'],'😀'.encode())
            with patch.object(clipboard,'run',side_effect=ValueError('Wayland clipboard unavailable')):
                with self.assertRaisesRegex(ValueError,'clipboard unavailable'):store.request({'action':'copy-text','text':'😀'})
    def test_telemetry_parsing_and_unavailable(self):
        self.assertEqual(telemetry.cpu_totals('cpu 10 20 30 40 5 6 7 8 99 99'),(126,45))
        self.assertEqual(telemetry.memory('MemTotal: 100 kB\nMemAvailable: 60 kB\n'),40)
        with patch.object(telemetry,'command',return_value=None),patch.object(Path,'glob',return_value=[]):
            sample,_=telemetry.sample();self.assertIsNone(sample['gpu']);self.assertIn('timestamp',sample)
    def test_network_escaped_names_and_failure(self):
        self.assertEqual(network.fields(r'one\:two:50:WPA2:wlan0'),['one:two','50','WPA2','wlan0'])
        with patch.object(network,'run',side_effect=ValueError('NM permission denied')):
            with self.assertRaisesRegex(ValueError,'permission'):network.request({'action':'radio','enabled':True})
    def test_private_install_roundtrip_and_user_edits(self):
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()):
            base=Path(tmp);original=base/'config/hypr/test.lua';original.parent.mkdir(parents=True);original.write_text('original')
            with patch.object(manage,'STATE',base/'state'):
                t=manage.Transaction(True);t.put(original,text='mannco');t.put(original,text='updated')
                self.assertEqual(original.read_text(),'updated');t.restore();self.assertEqual(original.read_text(),'original')
                t=manage.Transaction(True);t.put(original,text='mannco');original.write_text('user edit');t.restore()
                self.assertEqual(original.read_text(),'user edit');self.assertEqual(len(t.manifest['entries']),1)
    def test_dry_run_is_read_only(self):
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()):
            base=Path(tmp)
            with patch.object(manage,'STATE',base/'state'):
                manage.Transaction(False).put(base/'file',text='candidate');self.assertFalse((base/'file').exists());self.assertFalse((base/'state').exists())
    def test_install_activation_rollback_with_mocked_actions(self):
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()):
            base=Path(tmp);config=base/'config';state=base/'state'
            hypr=config/'hypr';(hypr/'config').mkdir(parents=True)
            originals={'hyprland.lua':'require("config.overwatch")\nrequire("config.stacking")\nrequire("config.titlebars")\n','config/autostart.lua':'hl.exec_cmd("~/.config/quickshell/overwatch/scripts/owctl start")\n','config/binds.lua':'local shellCall = "~/.config/quickshell/overwatch/scripts/owctl "\n'}
            for path,text in originals.items():(hypr/path).write_text(text)
            with patch.object(manage,'STATE',state),patch.object(manage,'CONFIG',config),patch.object(manage,'DATA',base/'data'):
                with patch.object(sys,'argv',['manage.py','install','--apply']):manage.main()
                preferences.atomic_write(config/'mannco/preferences.json',{'retained':True})
                fake=subprocess.CompletedProcess([],1,stdout='',stderr='')
                with patch.object(manage.subprocess,'run',return_value=fake),patch.object(manage,'command',return_value=''),patch.object(manage.time,'sleep'):
                    with patch.object(sys,'argv',['manage.py','activate','--apply']):manage.main()
                    self.assertNotIn('require("config.stacking")',(hypr/'hyprland.lua').read_text())
                    self.assertIn('mannco/scripts/mannctl',(hypr/'config/autostart.lua').read_text())
                    with patch.object(sys,'argv',['manage.py','rollback','--apply']):manage.main()
                for path,text in originals.items():self.assertEqual((hypr/path).read_text(),text)
                with patch.object(manage.subprocess,'run',return_value=fake):
                    with patch.object(sys,'argv',['manage.py','remove','--apply']):manage.main()
                self.assertFalse((config/'quickshell/mannco').exists());self.assertTrue((config/'mannco/preferences.json').exists())
    def test_system_theme_roundtrip_preserves_boot_entries(self):
        system=module('system_install',ROOT/'boot/system-install.py')
        with tempfile.TemporaryDirectory() as tmp,contextlib.redirect_stdout(io.StringIO()):
            target=Path(tmp);(target/'boot').mkdir();(target/'etc/greetd').mkdir(parents=True)
            boot='timeout: 5\n/Linux\nprotocol: linux\npath: boot():/vmlinuz\ncmdline: root=UUID=fixture\n'
            greet='[terminal]\nvt = 1\n[default_session]\ncommand = "original-greeter"\nuser = "greeter"\n'
            (target/'boot/limine.conf').write_text(boot);(target/'etc/greetd/config.toml').write_text(greet)
            with patch.object(sys,'argv',['system-install.py','install','--root',str(target),'--activate','--apply']):system.main()
            installed=(target/'boot/limine.conf').read_text();self.assertIn('/Linux\nprotocol: linux\npath: boot():/vmlinuz\ncmdline: root=UUID=fixture',installed)
            self.assertTrue(os.access(target/'usr/libexec/mannco-greeter-client',os.X_OK))
            with patch.object(sys,'argv',['system-install.py','remove','--root',str(target),'--apply']):system.main()
            self.assertEqual((target/'boot/limine.conf').read_text(),boot);self.assertEqual((target/'etc/greetd/config.toml').read_text(),greet)
    def test_system_missing_boot_config_makes_no_partial_changes(self):
        system=module('system_install',ROOT/'boot/system-install.py')
        with tempfile.TemporaryDirectory() as tmp,contextlib.redirect_stdout(io.StringIO()):
            target=Path(tmp);(target/'etc/greetd').mkdir(parents=True)
            greet='[default_session]\ncommand="original-greeter"\nuser="greeter"\n'
            (target/'etc/greetd/config.toml').write_text(greet)
            with patch.object(sys,'argv',['system-install.py','install','--root',str(target),'--activate','--apply']):
                with self.assertRaisesRegex(ValueError,'Limine config not detected'):system.main()
            self.assertEqual((target/'etc/greetd/config.toml').read_text(),greet)
            self.assertFalse((target/'usr').exists());self.assertFalse((target/'var').exists())
    def test_desktop_update_adopts_kde_login_and_restores_it_without_boot_changes(self):
        system=module('system_install',ROOT/'boot/system-install.py')
        with tempfile.TemporaryDirectory() as tmp,contextlib.redirect_stdout(io.StringIO()):
            target=Path(tmp);(target/'etc/greetd').mkdir(parents=True)
            greeter=target/'etc/greetd/config.toml'
            greeter.write_text('[terminal]\nvt=1\n[default_session]\ncommand="original"\nuser="greeter"\n')
            transaction=system.SystemTransaction(True,target)
            transaction.put(greeter,text=greeter.read_text().replace('command="original"','command="/usr/libexec/mannco-greeter-session"'))
            kde='[terminal]\nvt=2\n[default_session]\ncommand='+json.dumps(system.KDE_LOGIN_COMMAND)+'\nuser="greeter"\n'
            greeter.write_text(kde)
            with self.assertRaisesRegex(ValueError,'User edits'):system.SystemTransaction(True,target).check(greeter)
            transaction=system.SystemTransaction(True,target,adopt_kde_login=True)
            plan=system.system_plan(target,activate=True,desktop_only=True)
            transaction.batch(plan)
            self.assertIn('vt=2',greeter.read_text())
            self.assertIn('command = "/usr/libexec/mannco-greeter-session"',greeter.read_text())
            self.assertFalse((target/'boot').exists());self.assertFalse((target/'etc/plymouth').exists())
            system.SystemTransaction(True,target).restore()
            self.assertEqual(greeter.read_text(),kde)

    def test_kde_login_adoption_refuses_unknown_commands_and_autologin(self):
        system=module('system_install',ROOT/'boot/system-install.py')
        with tempfile.TemporaryDirectory() as tmp,contextlib.redirect_stdout(io.StringIO()):
            target=Path(tmp);greeter=target/'etc/greetd/config.toml';greeter.parent.mkdir(parents=True)
            transaction=system.SystemTransaction(True,target)
            transaction.put(greeter,text='[default_session]\ncommand="original"\nuser="greeter"\n')
            for text in ['[default_session]\ncommand="custom-user-greeter"\nuser="greeter"\n',
                         '[default_session]\ncommand='+json.dumps(system.KDE_LOGIN_COMMAND)+'\nuser="greeter"\n[initial_session]\ncommand="autologin"\nuser="demo"\n']:
                greeter.write_text(text)
                with self.assertRaisesRegex(ValueError,'User edits'):
                    system.SystemTransaction(True,target,adopt_kde_login=True).check(greeter)
                self.assertEqual(greeter.read_text(),text)
    def test_window_move_and_address_validation(self):
        obj=object.__new__(windows.Windows);obj.clients=[{'address':'0x123','mapped':True,'workspace':{'name':'1'}}]
        self.assertEqual(obj.window('0x123')['address'],'0x123')
        with self.assertRaises(ValueError):obj.window('0x123; command')
        with patch.object(obj,'expression') as expression:
            obj.execute('workspace','0x123','2');expression.assert_called_once_with('move',obj.clients[0],workspace=2,follow=False)
            with self.assertRaises(ValueError):obj.execute('workspace','0x123','2;command')
    def test_opt_in_extraction_allowlist_and_crc(self):
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()):
            base=Path(tmp);data=b'original fixture, not Valve content';tree=b'wav\0sound/ui\0buttonclick\0'+struct.pack('<IHHIIH',zlib.crc32(data),0,0x7fff,0,len(data),0xffff)+b'\0\0\0'
            file=base/'pak_dir.vpk';file.write_bytes(struct.pack('<III',0x55aa1234,1,len(tree))+tree+data)
            self.assertEqual(extractor.extract(file,base/'output'),['sound/ui/buttonclick.wav']);self.assertFalse((base/'output').exists())
            extractor.extract(file,base/'output',True);self.assertEqual((base/'output/sound/ui/buttonclick.wav').read_bytes(),data)
            file.write_bytes(file.read_bytes()[:-1]+b'X')
            with self.assertRaisesRegex(ValueError,'checksum'):extractor.extract(file,base/'output')
    def test_text_contrast(self):
        def luminance(color):
            values=[int(color[i:i+2],16)/255 for i in (1,3,5)]
            values=[v/12.92 if v<=.04045 else ((v+.055)/1.055)**2.4 for v in values]
            return sum(a*b for a,b in zip(values,[.2126,.7152,.0722]))
        for ink in ['#302C28','#594f40','#85372e','#30535e','#644d28']:
            for paper in ['#EFE4CE','#D8C6A5']:
                self.assertGreaterEqual((luminance(paper)+.05)/(luminance(ink)+.05),4.5,(ink,paper))
