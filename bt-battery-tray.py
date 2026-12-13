#!/usr/bin/env python3
"""
Bluetooth Battery Tray - prikazuje stanje baterije Bluetooth uređaja u system tray-u.
Automatski detektuje sve povezane Bluetooth uređaje sa baterijom.
"""

import re
import subprocess
import sys
import gi
gi.require_version('Gtk', '3.0')
gi.require_version('AppIndicator3', '0.1')
from gi.repository import Gtk, AppIndicator3, GLib, Gio

POLL_SECONDS = 10  # Provera svakih 10 sekundi
CONNECT_TIMEOUT_MS = 15000  # Koliko dugo čekamo da BlueZ poveže uređaj
DBUS_TIMEOUT_MS = 5000
UPOWER_TIMEOUT_S = 5

MAC_RE = re.compile(r'([0-9a-f]{2}:){5}[0-9a-f]{2}', re.IGNORECASE)

# Apple vendor ID u BlueZ Modalias-u i product ID-jevi Magic Mouse modela
APPLE_VENDOR = 'v004c'
MAGIC_MOUSE_PRODUCTS = ('p030d', 'p0269', 'p0310')  # Magic Mouse 1, 2, 2 (USB-C)


_last_error = None


def log_error(msg):
    """Ispisuje grešku na stderr, ali istu poruku ne ponavlja svakog ciklusa."""
    global _last_error
    if msg != _last_error:
        print(f'bt-battery-tray: {msg}', file=sys.stderr, flush=True)
        _last_error = msg


def _is_magic_mouse(props):
    """Prepoznaje Magic Mouse po Modalias-u (vendor/product) ili po imenu."""
    modalias = props.get('Modalias', '').lower()
    if APPLE_VENDOR in modalias and any(p in modalias for p in MAGIC_MOUSE_PRODUCTS):
        return True
    return 'magic mouse' in props.get('Name', '').lower()


def get_bluez_objects():
    """Vraća sve BlueZ objekte (adaptere i uređaje) kao rečnik putanja -> interfejsi."""
    try:
        bus = Gio.bus_get_sync(Gio.BusType.SYSTEM)
        result = bus.call_sync(
            'org.bluez', '/',
            'org.freedesktop.DBus.ObjectManager', 'GetManagedObjects',
            None, None, Gio.DBusCallFlags.NONE, DBUS_TIMEOUT_MS, None
        )
        return result.unpack()[0]
    except GLib.Error as e:
        log_error(f'BlueZ nije dostupan: {e.message}')
        return {}


def find_disconnected_magic_mice(objects):
    """Vraća D-Bus putanje uparenih Magic Mouse uređaja koji trenutno nisu povezani."""
    # Uzmi samo adaptere koji su uključeni
    powered_adapters = {
        path for path, ifaces in objects.items()
        if ifaces.get('org.bluez.Adapter1', {}).get('Powered')
    }
    found = []
    for path, ifaces in objects.items():
        dev = ifaces.get('org.bluez.Device1')
        if not dev or dev.get('Adapter') not in powered_adapters:
            continue
        if dev.get('Paired') and not dev.get('Connected') and _is_magic_mouse(dev):
            found.append(path)
    return found


def connected_bt_macs(objects):
    """Vraća skup MAC adresa (mala slova, sa dvotačkama) svih povezanih BT uređaja."""
    macs = set()
    for ifaces in objects.values():
        dev = ifaces.get('org.bluez.Device1')
        if dev and dev.get('Connected') and dev.get('Address'):
            macs.add(dev['Address'].lower())
    return macs


def run_upower(*args):
    """Pokreće upower sa vremenskim ograničenjem; vraća stdout ili None."""
    try:
        result = subprocess.run(
            ['upower', *args], capture_output=True, text=True, timeout=UPOWER_TIMEOUT_S
        )
        return result.stdout
    except (OSError, subprocess.TimeoutExpired) as e:
        log_error(f'upower {" ".join(args)} nije uspeo: {e}')
        return None


def get_bt_devices(objects):
    """Pronalazi sve povezane Bluetooth uređaje sa baterijom."""
    listing = run_upower('-e')
    if listing is None:
        return []
    connected = connected_bt_macs(objects)

    devices = []
    for path in listing.split():
        if 'hid' not in path.lower():
            continue

        info = run_upower('-i', path)
        if info is None:
            continue

        props = {}
        for line in info.splitlines():
            key, sep, val = line.strip().partition(':')
            if sep and key not in props:
                props[key] = val.strip()

        # native-path izgleda kao "hid-bc:d0:74:c8:0c:99-battery" za miševe/tastature
        match = MAC_RE.search(props.get('native-path', ''))
        if match and match.group(0).lower() not in connected:
            continue  # BT uređaj nije povezan; UPower drži staru vrednost

        try:
            percentage = round(float(props.get('percentage', '').rstrip('%')))
        except ValueError:
            continue

        devices.append({
            'path': path,
            'model': props.get('model') or 'BT Device',
            'percentage': percentage
        })
    return devices


class BtBatteryTray:
    def __init__(self):
        self.indicator = AppIndicator3.Indicator.new(
            'bt-battery-tray',
            'battery-full-symbolic',
            AppIndicator3.IndicatorCategory.HARDWARE
        )
        self.indicator.set_status(AppIndicator3.IndicatorStatus.ACTIVE)

        self.menu = Gtk.Menu()
        self.device_items = {}
        self.connecting = set()  # Putanje uređaja za koje je povezivanje u toku

        separator = Gtk.SeparatorMenuItem()
        self.menu.append(separator)

        self.autoconnect_item = Gtk.CheckMenuItem(label='Automatski poveži Magic Mouse')
        self.autoconnect_item.set_active(True)
        self.menu.append(self.autoconnect_item)

        refresh_item = Gtk.MenuItem(label='Osveži')
        refresh_item.connect('activate', lambda _: self.update())
        self.menu.append(refresh_item)

        quit_item = Gtk.MenuItem(label='Izađi')
        quit_item.connect('activate', lambda _: Gtk.main_quit())
        self.menu.append(quit_item)

        self.menu.show_all()
        self.indicator.set_menu(self.menu)

        # Odloži prvi update da se tray panel potpuno učita
        GLib.timeout_add_seconds(5, self._initial_update)

    def _initial_update(self):
        self.update()
        GLib.timeout_add_seconds(POLL_SECONDS, self.update)
        return False

    def try_connect_magic_mice(self, objects):
        """Asinhrono pokušava da poveže upareni Magic Mouse koji je upaljen, a nije povezan.

        Ako je miš ugašen, BlueZ vrati grešku (Page Timeout / Host is down) i
        pokušaj se ponavlja u sledećem ciklusu. Poziv ne blokira GTK petlju.
        """
        if not self.autoconnect_item.get_active():
            return
        try:
            bus = Gio.bus_get_sync(Gio.BusType.SYSTEM)
        except GLib.Error as e:
            log_error(f'Sistemski D-Bus nije dostupan: {e.message}')
            return
        for path in find_disconnected_magic_mice(objects):
            if path in self.connecting:
                continue
            self.connecting.add(path)
            bus.call(
                'org.bluez', path, 'org.bluez.Device1', 'Connect',
                None, None, Gio.DBusCallFlags.NONE, CONNECT_TIMEOUT_MS, None,
                self._on_connect_done, path
            )

    def _on_connect_done(self, bus, res, path):
        self.connecting.discard(path)
        try:
            bus.call_finish(res)
        except GLib.Error:
            return  # Miš je verovatno ugašen; probaćemo ponovo
        # Povezan: osveži malo kasnije, kad UPower dobije podatak o bateriji
        GLib.timeout_add_seconds(3, self._update_once)

    def _update_once(self):
        self.update()
        return False

    def update(self):
        objects = get_bluez_objects()
        self.try_connect_magic_mice(objects)

        # Ukloni stare stavke uređaja
        for item in list(self.device_items.values()):
            self.menu.remove(item)
        self.device_items.clear()

        devices = get_bt_devices(objects)

        if devices:
            if len(devices) == 1 and '/mouse_' in devices[0]['path']:
                # Samo miš: ikona govori šta je, pa je dovoljan procenat (pun naziv je u meniju)
                self.indicator.set_icon_full('input-mouse-symbolic', 'miš')
                self.indicator.set_label(f"{devices[0]['percentage']}%  |", '')  # crta odvaja od ostalih ikonica
            else:
                labels = [f"{dev['model']} {dev['percentage']}%" for dev in devices]
                self.indicator.set_icon_full('battery-full-symbolic', 'baterija')
                self.indicator.set_label('  ' + '  |  '.join(labels), '')
            self.indicator.set_status(AppIndicator3.IndicatorStatus.ACTIVE)

            for i, dev in enumerate(devices):
                item = Gtk.MenuItem(label=f"{dev['model']}: {dev['percentage']}%")
                item.set_sensitive(False)
                self.menu.insert(item, i)
                self.device_items[dev['path']] = item
        else:
            self.indicator.set_label('', '')
            self.indicator.set_status(AppIndicator3.IndicatorStatus.PASSIVE)

        self.menu.show_all()
        return True


if __name__ == '__main__':
    app = BtBatteryTray()
    Gtk.main()
