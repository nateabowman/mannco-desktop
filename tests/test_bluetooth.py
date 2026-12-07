import importlib.util
import json
import os
from pathlib import Path
import select
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('bluetooth_pair',ROOT/'shell/scripts/bluetooth-pair.py')
pairing = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pairing)
DEVICE = '/org/bluez/hci0/dev_00_11_22_33_44_55'


class Pairing(unittest.TestCase):
    def agent(self):
        agent = object.__new__(pairing.Agent)
        agent.device = DEVICE; agent.pending = None; self.events = []; agent.output = self.events.append
        return agent

    def test_confirmation_requires_matching_user_approval(self):
        agent = self.agent(); replies = []; errors = []
        agent.RequestConfirmation(DEVICE,123,replies.append,errors.append)
        self.assertEqual(self.events[-1]['value'],'000123')
        self.assertFalse(replies)
        agent.respond({'accept':False})
        self.assertIsInstance(errors[0],pairing.Rejected)

    def test_numeric_pin_validation_and_reply(self):
        agent = self.agent(); replies = []; errors = []
        agent.RequestPasskey(DEVICE,replies.append,errors.append)
        with self.assertRaises(ValueError):agent.respond({'accept':True,'value':'abc'})
        self.assertIsNotNone(agent.pending)
        agent.respond({'accept':True,'value':'012345'})
        self.assertEqual(int(replies[0]),12345)
        self.assertIsNone(agent.pending)

    def test_other_device_is_rejected(self):
        agent = self.agent(); errors = []
        agent.RequestPinCode('/org/bluez/hci0/dev_AA_BB_CC_DD_EE_FF',lambda value:None,errors.append)
        self.assertEqual(len(errors),1)
        self.assertFalse(self.events)

    def test_agent_pairs_through_private_bluez_dbus(self):
        server = '''import dbus, dbus.service
from dbus.mainloop.glib import DBusGMainLoop
from gi.repository import GLib
DBusGMainLoop(set_as_default=True)
bus=dbus.SessionBus(); name=dbus.service.BusName('org.bluez',bus)
class Manager(dbus.service.Object):
    @dbus.service.method('org.bluez.AgentManager1',in_signature='os',sender_keyword='sender')
    def RegisterAgent(self,path,capability,sender): self.sender=sender; self.path=path
    @dbus.service.method('org.bluez.AgentManager1',in_signature='o')
    def UnregisterAgent(self,path): pass
manager=Manager(bus,'/org/bluez')
class Device(dbus.service.Object):
    @dbus.service.method('org.bluez.Device1',async_callbacks=('reply','error'))
    def Pair(self,reply,error):
        agent=dbus.Interface(bus.get_object(manager.sender,manager.path),'org.bluez.Agent1')
        agent.RequestConfirmation('/org/bluez/hci0/dev_00_11_22_33_44_55',123456,reply_handler=reply,error_handler=error)
    @dbus.service.method('org.bluez.Device1')
    def CancelPairing(self): pass
device=Device(bus,'/org/bluez/hci0/dev_00_11_22_33_44_55')
print('READY',flush=True); GLib.MainLoop().run()
'''
        def line(process):
            if not select.select([process.stdout],[],[],5)[0]:self.fail('Pairing fixture timed out')
            value = process.stdout.readline().strip()
            return value.decode() if isinstance(value,bytes) else value
        with tempfile.TemporaryDirectory() as tmp:
            processes=[]
            try:
                config=Path(tmp)/'bus.conf'
                config.write_text('<busconfig><type>session</type><listen>unix:path='+tmp+'/bus</listen><policy context="default"><allow own="*"/><allow send_destination="*"/><allow receive_sender="*"/></policy></busconfig>')
                bus=subprocess.Popen(['dbus-daemon','--nofork','--print-address','--config-file='+str(config)],stdout=subprocess.PIPE,text=True);processes.append(bus)
                address=line(bus); env={**os.environ,'DBUS_SESSION_BUS_ADDRESS':address,'DBUS_SYSTEM_BUS_ADDRESS':address}
                fake=subprocess.Popen(['python3','-c',server],env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True);processes.append(fake)
                self.assertEqual(line(fake),'READY')
                worker=subprocess.Popen(['python3',str(ROOT/'shell/scripts/bluetooth-pair.py'),DEVICE],env=env,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,bufsize=0);processes.append(worker)
                prompt=json.loads(line(worker));self.assertEqual(prompt['kind'],'confirm');self.assertEqual(prompt['value'],'123456')
                worker.stdin.write((json.dumps({'accept':True})+'\n').encode());worker.stdin.flush()
                while True:
                    result=json.loads(line(worker))
                    if result['event']=='result':break
                output,error=worker.communicate(timeout=5)
                self.assertTrue(result['ok'],result);self.assertEqual(worker.returncode,0,error)
            finally:
                for process in reversed(processes):
                    if process.poll() is None:process.terminate()
                for process in processes:
                    process.wait(timeout=3)
                    for stream in [process.stdin,process.stdout,process.stderr]:
                        if stream and not stream.closed:stream.close()
