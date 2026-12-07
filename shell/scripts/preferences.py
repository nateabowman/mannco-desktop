#!/usr/bin/env python3
"""MANN CO. preference store. JSON-line protocol; no system mutations.

All writes use private temporary files, fsync and atomic replacement. Unknown
fields are rejected so imports cannot quietly persist secrets or clipboard data.
"""
import copy
import json
import math
import os
from pathlib import Path
import shutil
import sys
import tempfile

VERSION = 1
MAX_BYTES = 256 * 1024
DEFAULTS = {
    'appearance': {'stealth': False, 'palette': 'neutral', 'wallpaper': 0, 'backdropMode': 'rotate',
                   'atmosphere': 'Operational', 'density': 'comfortable', 'textScale': 1.0},
    'motion': {'mode': 'full'},
    'sound': {'level': 0, 'volume': 0.7, 'voice': False},
    'panels': {'taskbarPosition': 'bottom', 'taskbarSize': 40, 'autoHide': False,
               'monitorPolicy': 'all', 'pins': []},
    'launcher': {'favorites': [], 'recents': [], 'fileSearch': False, 'folders': []},
    'notifications': {'dnd': False, 'criticalBypass': True, 'historyLimit': 100,
                      'scheduleEnabled': False, 'quietStart': '22:00', 'quietEnd': '07:00'},
    'idle': {'enabled': True, 'dimAfter': 240, 'lockAfter': 300, 'offAfter': 360,
             'sleepAfter': 1200},
    'monitors': {},
}
ENUMS = {'palette': ('neutral','RED','BLU'), 'backdropMode': ('random','rotate','fixed'), 'atmosphere': ('Minimal','Operational','Cinematic'),
         'density': ('compact','comfortable'), 'mode': ('full','reduced','disabled'),
         'taskbarPosition': ('top','bottom'), 'monitorPolicy': ('all','current','primary')}
RANGES = {'wallpaper': (0,100000), 'textScale': (1,1.5), 'level': (0,2), 'volume': (0,1),
          'taskbarSize': (32,72), 'historyLimit': (0,500), 'dimAfter': (30,86400),
          'lockAfter': (30,86400), 'offAfter': (30,86400), 'sleepAfter': (30,86400)}


def validate(value):
    if not isinstance(value, dict) or type(value.get('version')) is not int or value['version'] != VERSION:
        raise ValueError('Unsupported or missing preferences version')
    unknown = set(value) - set(DEFAULTS) - {'version'}
    if unknown:
        raise ValueError('Unknown sections: ' + ', '.join(sorted(unknown)))
    result = {'version': VERSION, **copy.deepcopy(DEFAULTS)}
    for section, defaults in DEFAULTS.items():
        incoming = value.get(section, {})
        if not isinstance(incoming, dict):
            raise ValueError(section + ' must be an object')
        if section == 'monitors':
            if len(incoming) > 32:
                raise ValueError('Too many monitor overrides')
            for name, overrides in incoming.items():
                if not isinstance(name,str) or not name or len(name) > 128 or not isinstance(overrides,dict):
                    raise ValueError('Invalid monitor override')
                if set(overrides) - {'wallpaper', 'textScale'}:
                    raise ValueError('Unknown monitor override')
                for key, item in overrides.items():
                    check(key, item, DEFAULTS['appearance'][key])
            result[section] = copy.deepcopy(incoming)
            continue
        if set(incoming) - set(defaults):
            raise ValueError('Unknown fields in ' + section)
        for key, item in incoming.items():
            check(key, item, defaults[key])
            result[section][key] = copy.deepcopy(item)
    idle = result['idle']
    if not idle['dimAfter'] <= idle['lockAfter'] <= idle['offAfter'] <= idle['sleepAfter']:
        raise ValueError('Idle timeouts must follow dim ≤ lock ≤ screen off ≤ suspend')
    return result


def check(key, value, default):
    if isinstance(default, bool):
        valid = type(value) is bool
    elif isinstance(default, int):
        valid = type(value) is int
    elif isinstance(default, float):
        valid = type(value) in (int,float) and math.isfinite(value)
    else:
        valid = type(value) is type(default)
    if not valid:
        raise ValueError('Invalid type for ' + key)
    if key in ENUMS and value not in ENUMS[key]:
        raise ValueError('Invalid choice for ' + key)
    if key in RANGES and not RANGES[key][0] <= value <= RANGES[key][1]:
        raise ValueError('Out of range: ' + key)
    if isinstance(value, list):
        if len(value) > 100 or any(not isinstance(v,str) or not v or len(v)>4096 for v in value):
            raise ValueError('Invalid list: ' + key)
        if len(set(value)) != len(value):
            raise ValueError('Duplicate entries in ' + key)
        if key == 'folders' and any(not Path(v).is_absolute() for v in value):
            raise ValueError('Search folders must be absolute paths')
    if key in ('quietStart','quietEnd'):
        import re
        if not re.fullmatch(r'(?:[01]\d|2[0-3]):[0-5]\d',value):
            raise ValueError('Time must be HH:MM')


def read_json(path):
    with path.open('rb') as file:
        data = file.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise ValueError('Preferences exceed size limit')
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError('Duplicate JSON key: ' + key)
            result[key] = value
        return result
    return json.loads(data, object_pairs_hook=pairs)


def atomic_write(path, data):
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    raw = json.dumps(data, ensure_ascii=False, allow_nan=False, indent=2).encode() + b'\n'
    if len(raw) > MAX_BYTES:
        raise ValueError('Preferences exceed size limit')
    fd, temp = tempfile.mkstemp(prefix='.'+path.name, dir=path.parent)
    try:
        with os.fdopen(fd,'wb') as file:
            file.write(raw)
            file.flush()
            os.fsync(file.fileno())
        os.replace(temp,path)
        directory = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)
    finally:
        if os.path.exists(temp):
            os.unlink(temp)


class Store:
    def __init__(self, config=None, state=None):
        home = Path.home()
        self.path = Path(config or os.environ.get('XDG_CONFIG_HOME', home/'.config'))/'mannco/preferences.json'
        self.backup = self.path.with_suffix('.last-good.json')
        self.legacy = Path(state or os.environ.get('XDG_STATE_HOME', home/'.local/state'))/'mannco/state.json'
        self.value = {'version': VERSION, **copy.deepcopy(DEFAULTS)}
        self.message = ''
        self.load()
        marker=self.path.parent/'hud-wallpaper-v1.json'
        if self.path.exists() and not marker.exists() and not self.message:
            self.value['appearance']['backdropMode']='rotate'
            self.value['appearance']['wallpaper']=0
            self.save(self.value)
            atomic_write(marker,{'version':1})

    def load(self):
        failures = []
        for path in (self.path, self.backup):
            try:
                self.value = validate(read_json(path))
                if path == self.backup:
                    self.message = 'Recovered last-good preferences; original file retained until next save'
                return
            except FileNotFoundError:
                continue
            except (OSError,ValueError) as error:
                failures.append(str(error))
        if not failures and self.legacy.exists():
            try:
                old = read_json(self.legacy)
                if not isinstance(old,dict): raise ValueError("Legacy state must be an object")
                migrated = copy.deepcopy(self.value)
                for key in ('wallpaper','stealth','backdropMode'):
                    if key in old: migrated['appearance'][key] = old[key]
                if 'soundLevel' in old:
                    migrated['sound']['level'] = old['soundLevel']
                    migrated['sound']['voice'] = old['soundLevel'] == 2
                self.value = validate(migrated)
                self.save(self.value)
                self.message = 'Migrated legacy state; legacy file retained'
            except (OSError,ValueError) as error:
                failures.append(str(error))
        if failures:
            self.message = 'Using defaults: ' + '; '.join(failures)

    def save(self, value):
        value = validate(value)
        # Retain the last validated version. Never copy a corrupt file to backup.
        try:
            previous = validate(read_json(self.path))
        except (OSError, ValueError):
            previous = self.value
        atomic_write(self.backup,previous)
        atomic_write(self.path,value)
        self.value = value
        self.message = ''
        return value

    def request(self, request):
        action = request.get('action')
        if action == 'load': pass
        elif action == 'save': self.save(request['value'])
        elif action == 'set':
            candidate = copy.deepcopy(self.value)
            section, key = request['section'], request['key']
            if section not in DEFAULTS or key not in DEFAULTS[section]:
                raise ValueError('Unknown preference')
            candidate[section][key] = request['value']
            self.save(candidate)
        elif action == 'reset':
            candidate = copy.deepcopy(self.value)
            section = request['section']
            if section not in DEFAULTS: raise ValueError('Unknown section')
            candidate[section] = copy.deepcopy(DEFAULTS[section])
            self.save(candidate)
        elif action == 'import':
            path = Path(request['path'])
            if not path.is_absolute(): raise ValueError('Import path must be absolute')
            self.save(validate(read_json(path)))
        elif action == 'export':
            path = Path(request['path'])
            if not path.is_absolute(): raise ValueError('Export path must be absolute')
            if path in (self.path, self.backup, self.legacy): raise ValueError('Export must use a separate file')
            atomic_write(path,self.value)
        elif action == 'diagnostics':
            names = ['qs','hyprctl','python3','jq','nmcli','bluetoothctl','brightnessctl','wpctl',
                     'wl-copy','wl-paste','cliphist','grim','slurp','swash','wf-recorder',
                     'fd','find','powerprofilesctl','pw-play','nmtui','pavucontrol']
            return {'ok':True, 'tools':{name:bool(shutil.which(name)) for name in names}, 'path':str(self.path)}
        else: raise ValueError('Unknown action')
        return {'ok':True, 'value':self.value, 'message':self.message, 'path':str(self.path)}


def main():
    store = Store()
    for line in sys.stdin:
        try:
            if len(line.encode()) > MAX_BYTES: raise ValueError('Request exceeds size limit')
            request = json.loads(line)
            response = store.request(request)
        except (OSError,ValueError,KeyError,TypeError) as error:
            response = {'ok':False, 'kind':'io' if isinstance(error,OSError) else 'validation', 'message':str(error)}
        print(json.dumps(response, allow_nan=False),flush=True)


if __name__ == '__main__':
    main()
