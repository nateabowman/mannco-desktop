#!/usr/bin/env python3
import dbus,json,sys
request=json.loads(sys.argv[1]);bus=dbus.SessionBus();obj=bus.get_object('org.freedesktop.Notifications','/org/freedesktop/Notifications');interface=dbus.Interface(obj,'org.freedesktop.Notifications')
identifier=interface.Notify('Fixture App',dbus.UInt32(request.get('replace',0)),'','Fixture dispatch','Application message preserved',dbus.Array(['default','Open fixture'],signature='s'),dbus.Dictionary({'urgency':dbus.Byte(request.get('urgency',1))},signature='sv'),dbus.Int32(request.get('timeout',0)))
print(int(identifier))
