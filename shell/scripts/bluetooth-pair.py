#!/usr/bin/env python3
"""BlueZ pairing agent for one user-selected device, with JSON prompts on stdio."""
import json
import re
import sys
import dbus
import dbus.service
from dbus.mainloop.glib import DBusGMainLoop
from gi.repository import GLib

INTERFACE = 'org.bluez.Agent1'
PATH = '/org/mannco/PairingAgent'


class Rejected(dbus.DBusException):
    _dbus_error_name = 'org.bluez.Error.Rejected'


def emit(event):
    print(json.dumps(event), flush=True)


class Agent(dbus.service.Object):
    def __init__(self, bus, device, output=emit):
        super().__init__(bus, PATH)
        self.device = device
        self.output = output
        self.pending = None

    def prompt(self, device, kind, value='', reply=None, error=None):
        if str(device) != self.device or self.pending:
            if error: error(Rejected('Another device or request is already being handled'))
            return
        if reply is not None: self.pending = (kind, reply, error)
        self.output({'event':'prompt', 'kind':kind, 'value':value})

    def respond(self, response):
        if not self.pending: return
        kind, reply, error = self.pending
        if not response.get('accept'):
            self.pending = None
            error(Rejected('Pairing declined'))
        else:
            value = str(response.get('value',''))
            if kind == 'pin' and not 1 <= len(value) <= 16:
                raise ValueError('Enter a PIN of 1 to 16 characters')
            if kind == 'passkey' and not re.fullmatch(r'[0-9]{1,6}',value):
                raise ValueError('Enter a numeric PIN of up to 6 digits')
            self.pending = None
            if kind == 'pin': reply(value)
            elif kind == 'passkey': reply(dbus.UInt32(int(value)))
            else: reply()
        self.output({'event':'prompt', 'kind':'', 'value':''})

    @dbus.service.method(INTERFACE, in_signature='o', out_signature='s', async_callbacks=('reply','error'))
    def RequestPinCode(self, device, reply, error):
        self.prompt(device,'pin',reply=reply,error=error)

    @dbus.service.method(INTERFACE, in_signature='o', out_signature='u', async_callbacks=('reply','error'))
    def RequestPasskey(self, device, reply, error):
        self.prompt(device,'passkey',reply=reply,error=error)

    @dbus.service.method(INTERFACE, in_signature='ou', async_callbacks=('reply','error'))
    def RequestConfirmation(self, device, passkey, reply, error):
        self.prompt(device,'confirm',f'{int(passkey):06d}',reply,error)

    @dbus.service.method(INTERFACE, in_signature='o', async_callbacks=('reply','error'))
    def RequestAuthorization(self, device, reply, error):
        self.prompt(device,'authorize','',reply,error)

    @dbus.service.method(INTERFACE, in_signature='os', async_callbacks=('reply','error'))
    def AuthorizeService(self, device, uuid, reply, error):
        self.prompt(device,'authorize',str(uuid),reply,error)

    @dbus.service.method(INTERFACE, in_signature='os')
    def DisplayPinCode(self, device, pin):
        self.prompt(device,'display',str(pin))

    @dbus.service.method(INTERFACE, in_signature='ouq')
    def DisplayPasskey(self, device, passkey, entered):
        self.prompt(device,'display',f'{int(passkey):06d}')

    @dbus.service.method(INTERFACE)
    def Cancel(self):
        if self.pending: self.respond({'accept':False})
        self.output({'event':'prompt','kind':'','value':''})

    @dbus.service.method(INTERFACE)
    def Release(self):
        self.Cancel()


def main():
    device_path = sys.argv[1]
    if not re.fullmatch(r'/org/bluez/hci[0-9]+/dev_(?:[0-9A-F]{2}_){5}[0-9A-F]{2}',device_path):
        raise ValueError('Invalid Bluetooth device')
    DBusGMainLoop(set_as_default=True)
    bus = dbus.SystemBus()
    manager = dbus.Interface(bus.get_object('org.bluez','/org/bluez'),'org.bluez.AgentManager1')
    device = dbus.Interface(bus.get_object('org.bluez',device_path),'org.bluez.Device1')
    agent = Agent(bus,device_path)
    loop = GLib.MainLoop()
    result = {'done':False}
    def finish(success,message):
        if result['done']: return
        result['done'] = True
        emit({'event':'result','ok':success,'message':message})
        loop.quit()
    def cancel():
        agent.Cancel()
        device.CancelPairing(reply_handler=lambda:None,error_handler=lambda error:None)
        finish(False,'Pairing cancelled')
    def incoming(source,condition):
        if condition & GLib.IO_HUP: cancel(); return False
        line = sys.stdin.readline(4097)
        if not line: cancel(); return False
        try:
            response = json.loads(line)
            if response.get('cancel'): cancel(); return False
            agent.respond(response)
        except (ValueError,TypeError) as error:
            emit({'event':'error','message':str(error)})
        return True
    def timeout():
        device.CancelPairing(reply_handler=lambda:None,error_handler=lambda error:None)
        finish(False,'Pairing timed out. Put the device in pairing mode and try again.')
        return False
    manager.RegisterAgent(PATH,'KeyboardDisplay')
    try:
        GLib.io_add_watch(sys.stdin,GLib.IO_IN | GLib.IO_HUP,incoming)
        GLib.timeout_add_seconds(90,timeout)
        device.Pair(reply_handler=lambda:finish(True,'Device paired. Click Connect to use it.'),error_handler=lambda error:finish(False,str(error)))
        loop.run()
    finally:
        try: manager.UnregisterAgent(PATH)
        except dbus.DBusException: pass


if __name__ == '__main__':
    try: main()
    except (ValueError,IndexError,dbus.DBusException) as error:
        emit({'event':'result','ok':False,'message':str(error)})
        raise SystemExit(2)
