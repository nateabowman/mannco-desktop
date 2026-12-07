import copy,contextlib,importlib.util,io,json,os,sys,tempfile,time,unittest
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'shell/scripts'))
from preferences import Store,atomic_write

def module(name,file):
    spec=importlib.util.spec_from_file_location(name,ROOT/'shell/scripts'/file);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m
teams=module('teams','team-state.py');assets=module('assets','asset-health.py');extractor=module('extractor_hud','extract-tf2.py')

class HudTests(unittest.TestCase):
    def test_same_boot_selection_is_immutable_and_reboot_resets(self):
        with tempfile.TemporaryDirectory() as tmp:
            a=teams.choose(tmp,1000,'RED','boot-one',time.time()-1800)
            self.assertEqual(teams.choose(tmp,1000,'BLU','boot-one'),a)
            self.assertIsNone(teams.read_state(tmp,1000,'boot-two'))
            self.assertEqual(teams.choose(tmp,1000,'BLU','boot-two')['team'],'BLU')
            self.assertEqual((Path(tmp)/'1000.json').stat().st_mode&0o777,0o644)
    def test_state_contains_only_cosmetic_fields(self):
        with tempfile.TemporaryDirectory() as tmp:
            v=teams.choose(tmp,1000,'RED','boot')
            self.assertEqual(set(v),{'uid','boot_id','team','rotation_start'})
            v['password']='invalid';atomic_write(Path(tmp)/'1000.json',v)
            self.assertIsNone(teams.read_state(tmp,1000,'boot'))
    def test_failed_state_write_is_retryable(self):
        with tempfile.TemporaryDirectory() as tmp:
            with patch.object(teams,'atomic_write',side_effect=OSError('fixture')):
                with self.assertRaises(OSError):teams.choose(tmp,1000,'RED','boot')
            self.assertEqual(teams.choose(tmp,1000,'RED','boot')['team'],'RED')
    def test_missing_corrupt_assets_keep_valid_roles(self):
        import hashlib
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp);(folder/'ok.png').write_bytes(b'ok')
            (folder/'PROVENANCE.json').write_text(json.dumps({'steam_build':'fixture','missing':['heading'],'assets':[{'role':'logo','output':'ok.png','sha256':hashlib.sha256(b'ok').hexdigest()},{'role':'broken','output':'missing.png','sha256':'invalid'}]}))
            result=assets.health(folder);self.assertFalse(result['ok']);self.assertIn('logo',result['assets']);self.assertNotIn('broken',result['assets'])
            self.assertEqual(result['missing'],['heading'])
    def test_missing_pack_returns_fallback_health(self):
        with tempfile.TemporaryDirectory() as tmp:self.assertEqual(assets.health(Path(tmp))['assets'],{})
    def test_wallpaper_migration_changes_only_requested_fields_once(self):
        with tempfile.TemporaryDirectory() as tmp:
            store=Store(tmp,tmp);v=copy.deepcopy(store.value);v['appearance'].update(wallpaper=7,backdropMode='fixed',palette='BLU',textScale=1.5);v['sound']['level']=1;store.save(v)
            migrated=Store(tmp,tmp);expected=copy.deepcopy(v);expected['appearance'].update(wallpaper=0,backdropMode='rotate')
            self.assertEqual(migrated.value,expected)
            migrated.value['appearance']['wallpaper']=4;migrated.save(migrated.value)
            self.assertEqual(Store(tmp,tmp).value['appearance']['wallpaper'],4)
    def test_corrupt_import_retains_previous_pack(self):
        # Run in the pinned import environment; corruption must fail before commit.
        import subprocess
        python=Path.home()/'.local/share/mannco/import-venv/bin/python'
        if not python.exists():self.skipTest('Pinned converter environment not installed')
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp);tf=folder/'tf';tf.mkdir();(tf/'broken_dir.vpk').write_bytes(b'corrupt')
            data=folder/'data';target=data/'mannco/tf2-local';target.mkdir(parents=True);old=target/'old';old.mkdir();(target/'current').symlink_to('old');(old/'sentinel').write_text('good')
            result=subprocess.run([str(python),str(ROOT/'shell/scripts/extract-tf2.py'),'--tf',str(tf),'--apply'],env={**os.environ,'XDG_DATA_HOME':str(data)},capture_output=True)
            self.assertNotEqual(result.returncode,0);self.assertEqual((target/'current/sentinel').read_text(),'good')
    def test_converted_alpha_and_composite_are_recorded(self):
        pack=Path.home()/'.local/share/mannco/tf2-local/current/PROVENANCE.json'
        if not pack.exists():self.skipTest('Local game assets unavailable')
        v=json.loads(pack.read_text());self.assertEqual(v['converter']['srctools'],'2.7.0')
        roles={x['role']:x for x in v['assets']};self.assertEqual(roles['2fort']['transformations'][1]['display_aspect'],16/9)
        self.assertIn('composite',roles['RED-scoreboard']['transformations'][1])

    def test_converted_transparency_survives(self):
        from PIL import Image
        pack=Path.home()/'.local/share/mannco/tf2-local/current'
        if not pack.exists():self.skipTest('Local game assets unavailable')
        for role in ['mannco','RED-art','BLU-art','RED-scoreboard']:
            image=Image.open(pack/(role+'.png')).convert('RGBA')
            low,high=image.getchannel('A').getextrema()
            self.assertEqual(low,0)
            self.assertGreater(high,0)
            self.assertLess(high,255) if role.endswith('scoreboard') else self.assertEqual(high,255)

    def test_rebuild_failure_restores_working_update_not_first_install(self):
        import subprocess
        spec=importlib.util.spec_from_file_location('system_install_hud',ROOT/'boot/system-install.py');system=importlib.util.module_from_spec(spec);spec.loader.exec_module(system)
        import manage
        with tempfile.TemporaryDirectory() as tmp,contextlib.redirect_stdout(io.StringIO()):
            folder=Path(tmp);file=folder/'theme';file.write_text('before-mannco')
            transaction=manage.Transaction(True,state=folder/'state');transaction.batch([{'path':file,'text':'working-mannco'}])
            previous=copy.deepcopy(transaction.manifest)
            calls=[]
            def rebuild():
                calls.append(1)
                if len(calls)==1:raise subprocess.CalledProcessError(1,['fixture-rebuild'])
            with self.assertRaises(subprocess.CalledProcessError):system.apply_install(transaction,[{'path':file,'text':'new-hud'}],rebuild)
            self.assertEqual(file.read_text(),'working-mannco');self.assertEqual(transaction.manifest,previous);self.assertEqual(len(calls),2)

    def limine_fixture(self,folder):
        spec=importlib.util.spec_from_file_location('system_install_limine',ROOT/'boot/system-install.py')
        system=importlib.util.module_from_spec(spec);spec.loader.exec_module(system)
        path=folder/'boot/limine.conf';path.parent.mkdir()
        original='wallpaper: boot():/custom.png\ntimeout: 5\n/Linux\n    protocol: linux\n    path: boot():/vmlinuz-old\n    cmdline: root=UUID=fixture quiet\n'
        path.write_text(original)
        return system,path,original

    def test_limine_legacy_guard_preserves_updated_boot_entries_and_removal(self):
        import manage
        with tempfile.TemporaryDirectory() as tmp,contextlib.redirect_stdout(io.StringIO()):
            folder=Path(tmp);system,path,original=self.limine_fixture(folder)
            old_theme=system.LIMINE_HEADER+'\n'+''.join(key+': '+values[0]+'\n' for key,values in system.LEGACY_APPEARANCE.items())
            manage.Transaction(True,state=folder/'var/lib/mannco-install').batch([
                {'path':path,'text':old_theme+'\n'+system.limine_body(original)}])
            path.write_text(path.read_text().replace('vmlinuz-old','vmlinuz-current').replace('quiet','quiet splash'))
            before_body=system.limine_body(path.read_text())
            transaction=system.SystemTransaction(True,folder)
            theme=(ROOT/'boot/limine/theme.conf').read_text()
            transaction.batch([{'path':path,'text':theme+'\n'+before_body,'role':'limine-appearance'}])
            self.assertEqual(system.limine_body(path.read_text()),before_body)
            self.assertEqual(transaction.manifest['entries'][0]['limine_appearance'],system.limine_values(theme))
            # A later kernel upgrade remains valid even for removal.
            path.write_text(path.read_text().replace('vmlinuz-current','vmlinuz-next'))
            transaction=system.SystemTransaction(True,folder);transaction.check(path);transaction.restore()
            self.assertEqual(path.read_text(),'wallpaper: boot():/custom.png\n\n'+before_body.replace('vmlinuz-current','vmlinuz-next'))
            self.assertEqual(transaction.manifest['entries'],[])

    def test_limine_custom_appearance_still_blocks_entire_install(self):
        with tempfile.TemporaryDirectory() as tmp,contextlib.redirect_stdout(io.StringIO()):
            folder=Path(tmp);system,path,original=self.limine_fixture(folder)
            transaction=system.SystemTransaction(True,folder)
            theme=(ROOT/'boot/limine/theme.conf').read_text()
            transaction.batch([{'path':path,'text':theme+'\n'+system.limine_body(original)}])
            path.write_text(path.read_text().replace('interface_branding_color: 7','interface_branding_color: 6'))
            before=path.read_text();other=folder/'untouched'
            with self.assertRaisesRegex(ValueError,'Limine appearance.*interface_branding_color'):
                transaction.batch([{'path':other,'text':'no partial writes'},{'path':path,'text':theme}])
            self.assertFalse(other.exists());self.assertEqual(path.read_text(),before)
            transaction.restore();self.assertEqual(path.read_text(),before)

    def test_limine_repeated_update_does_not_grow_and_keeps_entry_local_options(self):
        with tempfile.TemporaryDirectory() as tmp,contextlib.redirect_stdout(io.StringIO()):
            folder=Path(tmp);system,path,original=self.limine_fixture(folder)
            original+='    wallpaper: boot():/entry-specific.png\n'
            path.write_text(original)
            transaction=system.SystemTransaction(True,folder);theme=(ROOT/'boot/limine/theme.conf').read_text()
            for _ in range(3):
                transaction.batch([{'path':path,'text':theme+'\n'+system.limine_body(path.read_text())}])
            self.assertEqual(path.read_text().count(system.LIMINE_HEADER),1)
            self.assertIn('    wallpaper: boot():/entry-specific.png\n',path.read_text())
            transaction.restore();self.assertEqual(path.read_text(),original)

    def test_limine_rebuild_rollback_keeps_latest_kernel_and_ownership(self):
        import subprocess
        with tempfile.TemporaryDirectory() as tmp,contextlib.redirect_stdout(io.StringIO()):
            folder=Path(tmp);system,path,original=self.limine_fixture(folder)
            transaction=system.SystemTransaction(True,folder);theme=(ROOT/'boot/limine/theme.conf').read_text()
            transaction.batch([{'path':path,'text':theme+'\n'+system.limine_body(original)}])
            path.write_text(path.read_text().replace('vmlinuz-old','vmlinuz-upgraded'))
            previous=copy.deepcopy(transaction.manifest);before=path.read_text();calls=[]
            def rebuild():
                calls.append(1)
                if len(calls)==1:raise subprocess.CalledProcessError(1,['fixture-rebuild'])
            with self.assertRaises(subprocess.CalledProcessError):system.apply_install(transaction,[
                {'path':path,'text':before.replace('interface_branding_color: 7','interface_branding_color: 0')}],rebuild)
            self.assertEqual(path.read_text(),before);self.assertEqual(transaction.manifest,previous)
            system.SystemTransaction(True,folder).check(path)

    def test_rebuild_selects_limine_without_presets_and_preflights_plain_mkinitcpio(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp);system,_,_=self.limine_fixture(folder)
            binary=folder/'usr/bin/mkinitcpio';binary.parent.mkdir(parents=True)
            binary.write_text('#!/bin/sh\n');binary.chmod(0o755)
            with self.assertRaisesRegex(ValueError,'No mkinitcpio presets'):system.rebuild_command(folder)
            helper=binary.with_name('limine-mkinitcpio');helper.write_text('#!/bin/sh\n');helper.chmod(0o755)
            self.assertEqual(system.rebuild_command(folder),[str(helper)])
            helper.unlink();presets=folder/'etc/mkinitcpio.d';presets.mkdir(parents=True)
            (presets/'linux.preset').write_text('fixture')
            self.assertEqual(system.rebuild_command(folder),[str(binary),'-P'])

    def test_rebuild_rejects_errors_hidden_by_limine_exit_status(self):
        import subprocess
        with tempfile.TemporaryDirectory() as tmp,contextlib.redirect_stdout(io.StringIO()):
            system,_,_=self.limine_fixture(Path(tmp))
            for code,output in [(0,'==> Image generation successful\n'),
                                (0,'\x1b[91mERROR: mkinitcpio failed for kernel fixture, skipping.\x1b[0m\n'),
                                (1,'unusual failure\n'),(0,'==> ERROR: build failed\n')]:
                result=subprocess.CompletedProcess(['fixture'],code,stdout=output)
                with patch.object(system.subprocess,'run',return_value=result):
                    if code or 'ERROR:' in output:
                        with self.assertRaises(subprocess.CalledProcessError):system.rebuild(['fixture'])
                    else:system.rebuild(['fixture'])
