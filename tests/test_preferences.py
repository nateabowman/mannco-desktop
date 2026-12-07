import copy
import importlib.util
import json
import os
from pathlib import Path
import stat
import tempfile
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location('preferences', Path(__file__).parents[1]/'shell/scripts/preferences.py')
p = importlib.util.module_from_spec(spec)
spec.loader.exec_module(p)


class PreferencesTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.config = Path(self.temp.name)/'config'
        self.state = Path(self.temp.name)/'state'
        self.store = p.Store(self.config,self.state)

    def test_restart_and_private_files(self):
        value = copy.deepcopy(self.store.value)
        value['appearance']['stealth'] = True
        self.store.save(value)
        self.assertTrue(p.Store(self.config,self.state).value['appearance']['stealth'])
        self.assertEqual(stat.S_IMODE(self.store.path.stat().st_mode),0o600)
        self.assertEqual(stat.S_IMODE(self.store.path.parent.stat().st_mode),0o700)

    def test_migration(self):
        p.atomic_write(self.store.legacy,{'wallpaper':3,'soundLevel':2,'stealth':True,'backdropMode':'fixed'})
        loaded = p.Store(self.config,self.state)
        self.assertEqual(loaded.value['appearance']['wallpaper'],3)  # legacy load retains values until explicit HUD migration on a normal saved store
        self.assertTrue(loaded.value['sound']['voice'])
        self.assertTrue(loaded.legacy.exists())
        self.assertTrue(loaded.path.exists())

    def test_corruption_recovers_last_good(self):
        old = copy.deepcopy(self.store.value)
        old['appearance']['stealth'] = True
        self.store.save(old)
        new = copy.deepcopy(old)
        new['appearance']['stealth'] = False
        self.store.save(new)
        self.store.path.write_text('{broken')
        recovered = p.Store(self.config,self.state)
        self.assertTrue(recovered.value['appearance']['stealth'])
        self.assertIn('Recovered',recovered.message)
        self.assertEqual(self.store.path.read_text(),'{broken')

    def test_failed_replace_preserves_current(self):
        self.store.save(self.store.value)
        original = self.store.path.read_bytes()
        with patch.object(p.os,'replace',side_effect=PermissionError('denied')):
            with self.assertRaises(PermissionError): self.store.save(self.store.value)
        self.assertEqual(self.store.path.read_bytes(),original)
        self.assertFalse(list(self.store.path.parent.glob('.*')))

    def test_rejection(self):
        cases = [({'version':2}), ({'version':True}), ({'version':1,'credentials':{}}),
                 ({'version':1,'appearance':{'textScale':2}}),
                 ({'version':1,'motion':{'mode':'fast'}}),
                 ({'version':1,'sound':{'volume':float('nan')}}),
                 ({'version':1,'launcher':{'favorites':['x','x']}}),
                 ({'version':1,'idle':{'dimAfter':500}}),
                 ({'version':1,'monitors':{'DP-1':{'password':'secret'}}})]
        for value in cases:
            with self.subTest(value=value), self.assertRaises(ValueError): p.validate(value)

    def test_reset_export_import(self):
        self.store.request({'action':'set','section':'sound','key':'volume','value':0.2})
        export = Path(self.temp.name)/'export.json'
        self.store.request({'action':'export','path':str(export)})
        self.store.request({'action':'reset','section':'sound'})
        self.assertEqual(self.store.value['sound']['volume'],0.7)
        self.store.request({'action':'import','path':str(export)})
        self.assertEqual(self.store.value['sound']['volume'],0.2)
        self.assertNotIn('clipboard',json.loads(export.read_text()))

    def test_duplicate_keys_and_size_limit(self):
        bad = Path(self.temp.name)/'bad.json'
        bad.write_text('{"version":1,"version":1}')
        with self.assertRaises(ValueError): p.read_json(bad)
        bad.write_bytes(b' '*(p.MAX_BYTES+1))
        with self.assertRaises(ValueError): p.read_json(bad)

    def test_import_rejection_preserves_store(self):
        bad = Path(self.temp.name)/'bad.json'
        bad.write_text('{"version":1,"sound":{"volume":4}}')
        original = copy.deepcopy(self.store.value)
        with self.assertRaises(ValueError): self.store.request({'action':'import','path':str(bad)})
        self.assertEqual(self.store.value,original)


if __name__ == '__main__': unittest.main()
