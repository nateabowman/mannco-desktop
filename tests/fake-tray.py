#!/usr/bin/env python3
"""StatusNotifierItem and DBusMenu fixture on a private session bus."""
import os
import dbus,dbus.service
from dbus.mainloop.glib import DBusGMainLoop
from gi.repository import GLib
DBusGMainLoop(set_as_default=True)
PROPS='org.freedesktop.DBus.Properties';SNI='org.kde.StatusNotifierItem';MENU='com.canonical.dbusmenu'
bus=dbus.SessionBus()
name=dbus.service.BusName('org.kde.StatusNotifierItem-'+str(os.getpid())+'-1',bus)
class Properties(dbus.service.Object):
 @dbus.service.method(PROPS,in_signature='s',out_signature='a{sv}')
 def GetAll(self,interface):return self.properties(interface)
 @dbus.service.method(PROPS,in_signature='ss',out_signature='v')
 def Get(self,interface,key):return self.properties(interface)[key]
class Item(Properties):
 def properties(self,interface):
  return {'Category':'ApplicationStatus','Id':'ManncoTrayFixture','Title':'Mann Co tray fixture','Status':'Active','WindowId':dbus.UInt32(0),'IconName':'utilities-terminal','IconPixmap':dbus.Array([],signature='(iiay)'),'AttentionIconName':'','AttentionIconPixmap':dbus.Array([],signature='(iiay)'),'OverlayIconName':'','OverlayIconPixmap':dbus.Array([],signature='(iiay)'),'ToolTip':dbus.Struct(['utilities-terminal',dbus.Array([],signature='(iiay)'),'Mann Co tray fixture','Private protocol test'],signature='sa(iiay)ss'),'ItemIsMenu':False,'Menu':dbus.ObjectPath('/Menu')}
 @dbus.service.method(SNI,in_signature='ii')
 def Activate(self,x,y):print('Activate',flush=True)
 @dbus.service.method(SNI,in_signature='ii')
 def SecondaryActivate(self,x,y):print('SecondaryActivate',flush=True)
 @dbus.service.method(SNI,in_signature='ii')
 def ContextMenu(self,x,y):print('ContextMenu',flush=True)
class Menu(Properties):
 def properties(self,interface):return {'Version':dbus.UInt32(4),'TextDirection':'ltr','Status':'normal','IconThemePath':dbus.Array([],signature='s')}
 @dbus.service.method(MENU,in_signature='iias',out_signature='u(ia{sv}av)')
 def GetLayout(self,parent,depth,properties):
  print('GetLayout',flush=True)
  child=dbus.Struct([dbus.Int32(1),dbus.Dictionary({'label':'Fixture action','enabled':True,'visible':True},signature='sv'),dbus.Array([],signature='v')],signature='ia{sv}av',variant_level=1)
  root=dbus.Struct([dbus.Int32(0),dbus.Dictionary({'children-display':'submenu'},signature='sv'),dbus.Array([child],signature='v')],signature='ia{sv}av')
  return dbus.UInt32(1),root
 @dbus.service.method(MENU,in_signature='aias',out_signature='a(ia{sv})')
 def GetGroupProperties(self,ids,properties):return [(i,dbus.Dictionary({'label':'Fixture action','enabled':True,'visible':True},signature='sv')) for i in ids]
 @dbus.service.method(MENU,in_signature='isvu')
 def Event(self,id,event,data,timestamp):print('Event '+str(id)+' '+event,flush=True)
 @dbus.service.method(MENU,in_signature='i',out_signature='b')
 def AboutToShow(self,id):return False
item=Item(bus,'/StatusNotifierItem');menu=Menu(bus,'/Menu')
watcher=dbus.Interface(bus.get_object('org.kde.StatusNotifierWatcher','/StatusNotifierWatcher'),'org.kde.StatusNotifierWatcher')
watcher.RegisterStatusNotifierItem(str(name.get_name()));print('TRAY READY',flush=True);GLib.MainLoop().run()
