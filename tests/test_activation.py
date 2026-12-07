"""Desktop switching and recovery using a private copy of laptop wiring."""
import contextlib
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import manage

class Activation(unittest.TestCase):
    def fixture(self,base,shell='wardogs'):
        config=base/'config';hypr=config/'hypr';(hypr/'config').mkdir(parents=True)
        ctl=manage.SHELLS[shell]
        files={
            'hypr/hyprland.lua':'require("config.inputs")\nrequire("config.stacking")\nrequire("'+shell+'.look")\n',
            'hypr/config/autostart.lua':'hl.exec_cmd("~/.config/quickshell/'+shell+'/scripts/'+ctl+' start")\n',
            'hypr/config/binds.lua':'local shellCall = "~/.config/quickshell/'+shell+'/scripts/'+ctl+' "\nhl.bind("SUPER + B", hl.dsp.exec_cmd(shellCall .. "stealth"))\nhl.bind("SUPER + Comma", hl.dsp.exec_cmd(shellCall .. "calendar"))\nhl.bind("SUPER + F12", hl.dsp.exec_cmd(shellCall .. "diagnostics"))\n',
            'gtk-3.0/settings.ini':'[Settings]\ngtk-cursor-theme-name=capitaine-cursors\ngtk-application-prefer-dark-theme=true\n',
            'gtk-3.0/gtk.css':'@import url("noctalia.css");\n',
            'qt6ct/qt6ct.conf':'[Appearance]\nstyle=Fusion\nicon_theme=breeze\n[Fonts]\ngeneral=Noto Sans\n',
            'kitty/kitty.conf':'font_size 12.5\ninclude themes/overwatch.conf\n',
            'kdeglobals':'[General]\nBrowserApplication=brave.desktop\n',
        }
        for path,text in files.items():
            target=config/path;target.parent.mkdir(parents=True,exist_ok=True);target.write_text(text)
        return config,files

    def invoke(self,*args):
        with patch.object(sys,'argv',['manage.py',*args]):manage.main()

    def test_switch_each_shell_and_restore_all_originals(self):
        for shell in ['wardogs','overwatch']:
            with self.subTest(shell=shell),tempfile.TemporaryDirectory() as tmp,contextlib.redirect_stdout(io.StringIO()):
                base=Path(tmp);config,files=self.fixture(base,shell)
                with patch.object(manage,'CONFIG',config),patch.object(manage,'STATE',base/'state'),patch.object(manage,'DATA',base/'data'):
                    self.invoke('install','--apply')
                    inactive=subprocess.CompletedProcess([],1,stdout='',stderr='')
                    with patch.object(manage.subprocess,'run',return_value=inactive),patch.object(manage,'command',return_value=''),patch.object(manage.time,'sleep'):
                        self.invoke('activate','--apply')
                        main=(config/'hypr/hyprland.lua').read_text()
                        self.assertNotIn('stacking',main);self.assertNotIn(shell+'.look',main)
                        self.assertIn('config.inputs',main)
                        self.assertIn('mannco/scripts/mannctl start',(config/'hypr/config/autostart.lua').read_text())
                        binds=(config/'hypr/config/binds.lua').read_text()
                        self.assertNotIn('calendar',binds);self.assertIn('work toggle',binds);self.assertIn('diagnostics-panel',binds)
                        self.assertIn('capitaine-cursors',(config/'gtk-3.0/settings.ini').read_text())
                        self.assertNotIn('noctalia',(config/'gtk-3.0/gtk.css').read_text())
                        self.assertIn('icon_theme=breeze',(config/'qt6ct/qt6ct.conf').read_text())
                        self.assertIn('BrowserApplication=brave.desktop',(config/'kdeglobals').read_text())
                        self.assertNotIn('overwatch',(config/'kitty/kitty.conf').read_text())
                        self.invoke('activate','--apply')
                        self.assertEqual((config/'hypr/hyprland.lua').read_text().count('/mannco/hypr.lua'),1)
                        self.invoke('rollback','--apply')
                    for path,text in files.items():self.assertEqual((config/path).read_text(),text,path)
                    self.assertFalse((base/'data/color-schemes/MannCo.colors').exists())
                    self.assertTrue((config/'quickshell/mannco/shell.qml').exists())

    def test_failed_shell_start_restores_wiring_and_application_colors(self):
        with tempfile.TemporaryDirectory() as tmp,contextlib.redirect_stdout(io.StringIO()):
            base=Path(tmp);config,files=self.fixture(base)
            calls=[]
            def command(args):
                calls.append(args)
                if args==['qs','-c','mannco','ipc','call','mannco','state']:raise ValueError('Shell failed to start')
                return ''
            with patch.object(manage,'CONFIG',config),patch.object(manage,'STATE',base/'state'),patch.object(manage,'DATA',base/'data'):
                self.invoke('install','--apply')
                with patch.object(manage.subprocess,'run',return_value=subprocess.CompletedProcess([],1)),patch.object(manage,'command',side_effect=command),patch.object(manage.time,'sleep'):
                    with self.assertRaisesRegex(ValueError,'Shell failed'):self.invoke('activate','--apply')
            for path,text in files.items():self.assertEqual((config/path).read_text(),text,path)
            self.assertIn([str(config/'quickshell/wardogs/scripts/wdctl'),'start'],calls)

    def test_later_edit_refuses_switch_before_any_writes(self):
        with tempfile.TemporaryDirectory() as tmp,contextlib.redirect_stdout(io.StringIO()):
            base=Path(tmp);config,files=self.fixture(base)
            with patch.object(manage,'CONFIG',config),patch.object(manage,'STATE',base/'state'),patch.object(manage,'DATA',base/'data'):
                self.invoke('install','--apply')
                with patch.object(manage.subprocess,'run',return_value=subprocess.CompletedProcess([],1)),patch.object(manage,'command',return_value=''),patch.object(manage.time,'sleep'):
                    self.invoke('activate','--apply')
                    marker=config/'kitty/kitty.conf';marker.write_text('later user edit\n')
                    before=(config/'hypr/hyprland.lua').read_text()
                    with self.assertRaisesRegex(ValueError,'User edits'):self.invoke('activate','--apply')
                    self.assertEqual((config/'hypr/hyprland.lua').read_text(),before)
                    with self.assertRaisesRegex(ValueError,'Later edits'):self.invoke('rollback','--apply')
                    self.assertEqual(marker.read_text(),'later user edit\n')

    def test_partial_file_write_failure_compensates_transaction(self):
        with tempfile.TemporaryDirectory() as tmp,contextlib.redirect_stdout(io.StringIO()):
            base=Path(tmp);first=base/'first';second=base/'second'
            first.write_text('original');second.write_text('unchanged')
            with patch.object(manage,'STATE',base/'state'):
                transaction=manage.Transaction(True);put=transaction.put
                def fail(**item):
                    if item['path']==second:raise OSError('fixture write failure')
                    return put(**item)
                with patch.object(transaction,'put',side_effect=fail):
                    with self.assertRaisesRegex(OSError,'write failure'):
                        transaction.batch([{'path':first,'text':'new'},{'path':second,'text':'new'}])
                self.assertEqual(first.read_text(),'original');self.assertEqual(second.read_text(),'unchanged')
                self.assertFalse(transaction.path.exists());self.assertEqual(transaction.manifest['entries'],[])

