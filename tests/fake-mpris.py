#!/usr/bin/env python3
"""No audio: MPRIS protocol fixture on the private session bus."""
import os
import dbus, dbus.service
from dbus.mainloop.glib import DBusGMainLoop
from gi.repository import GLib
DBusGMainLoop(set_as_default=True)
ROOT='org.mpris.MediaPlayer2';PLAYER=ROOT+'.Player';PROPS='org.freedesktop.DBus.Properties'
class Player(dbus.service.Object):
    def __init__(self):
        bus=dbus.SessionBus();self.name=dbus.service.BusName(ROOT+'.'+os.environ.get('MANNCO_FIXTURE_NAME','ManncoFixture'),bus);super().__init__(bus,'/org/mpris/MediaPlayer2')
        self.status='Stopped';self.position=0;self.volume=.5
    def properties(self,interface):
        if interface==ROOT:return {'CanQuit':False,'CanRaise':False,'HasTrackList':False,'Identity':os.environ.get('MANNCO_FIXTURE_IDENTITY','Company Radio Fixture'),'DesktopEntry':'mannco-fixture','SupportedUriSchemes':dbus.Array([],signature='s'),'SupportedMimeTypes':dbus.Array([],signature='s')}
        if interface==PLAYER:return {'PlaybackStatus':self.status,'LoopStatus':'None','Rate':1.,'Shuffle':False,'Metadata':dbus.Dictionary({'mpris:trackid':dbus.ObjectPath('/org/mpris/MediaPlayer2/track/1'),'mpris:length':dbus.Int64(120000000),'xesam:title':os.environ.get('MANNCO_FIXTURE_TITLE','Original test signal'),'xesam:artist':dbus.Array(['MANN CO.'],signature='s')},signature='sv'),'Volume':self.volume,'Position':dbus.Int64(self.position),'MinimumRate':1.,'MaximumRate':1.,'CanGoNext':True,'CanGoPrevious':True,'CanPlay':True,'CanPause':True,'CanSeek':True,'CanControl':True}
        return {}
    @dbus.service.method(PROPS,in_signature='s',out_signature='a{sv}')
    def GetAll(self,interface):return self.properties(interface)
    @dbus.service.method(PROPS,in_signature='ss',out_signature='v')
    def Get(self,interface,name):return self.properties(interface)[name]
    @dbus.service.method(PROPS,in_signature='ssv')
    def Set(self,interface,name,value):
        if name=='Volume':self.volume=float(value)
        self.PropertiesChanged(interface,{name:value},[]);print('Set '+name,flush=True)
    @dbus.service.signal(PROPS,signature='sa{sv}as')
    def PropertiesChanged(self,interface,values,invalidated):pass
    def update(self,status):self.status=status;self.PropertiesChanged(PLAYER,{'PlaybackStatus':status},[]);print(status,flush=True)
    @dbus.service.method(PLAYER)
    def PlayPause(self):self.update('Paused' if self.status=='Playing' else 'Playing')
    @dbus.service.method(PLAYER)
    def Play(self):self.update('Playing')
    @dbus.service.method(PLAYER)
    def Pause(self):self.update('Paused')
    @dbus.service.method(PLAYER)
    def Stop(self):self.update('Stopped')
    @dbus.service.method(PLAYER)
    def Next(self):print('Next',flush=True)
    @dbus.service.method(PLAYER)
    def Previous(self):print('Previous',flush=True)
    @dbus.service.method(PLAYER,in_signature='x')
    def Seek(self,offset):self.position+=int(offset);self.Seeked(self.position);print('Seek',flush=True)
    @dbus.service.method(PLAYER,in_signature='ox')
    def SetPosition(self,track,position):self.position=int(position);self.Seeked(self.position);print('SetPosition',flush=True)
    @dbus.service.signal(PLAYER,signature='x')
    def Seeked(self,position):pass
player=Player();print('MPRIS READY',flush=True);GLib.MainLoop().run()
