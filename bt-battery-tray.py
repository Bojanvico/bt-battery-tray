#!/usr/bin/env python3
"""
Bluetooth Battery Tray - prikazuje stanje baterije Bluetooth uređaja u system tray-u.
Automatski detektuje sve povezane Bluetooth uređaje sa baterijom.
"""

import subprocess
import gi
gi.require_version('Gtk', '3.0')
gi.require_version('AppIndicator3', '0.1')
from gi.repository import Gtk, AppIndicator3, GLib, Gio

POLL_SECONDS = 10  # Provera svakih 10 sekundi


def is_bt_device_connected(mac_clean):
    """Proverava preko BlueZ D-Bus da li je uređaj sa datim MAC-om povezan."""
    try:
        bus = Gio.bus_get_sync(Gio.BusType.SYSTEM)
        result = bus.call_sync(
            'org.bluez', '/',
            'org.freedesktop.DBus.ObjectManager', 'GetManagedObjects',
            None, None, Gio.DBusCallFlags.NONE, -1, None
        )
        objects = result.get_child_value(0)
        for i in range(objects.n_children()):
            entry = objects.get_child_value(i)
            interfaces = entry.get_child_value(1)
            for j in range(interfaces.n_children()):
                iface_entry = interfaces.get_child_value(j)
                if iface_entry.get_child_value(0).get_string() != 'org.bluez.Device1':
                    continue
                props = iface_entry.get_child_value(1)
                address = connected = None
                for k in range(props.n_children()):
                    prop = props.get_child_value(k)
                    key = prop.get_child_value(0).get_string()
                    val = prop.get_child_value(1).get_variant()
                    if key == 'Address':
                        address = val.get_string().lower().replace(':', '')
                    elif key == 'Connected':
                        connected = val.get_boolean()
                if address == mac_clean and connected:
                    return True
    except Exception:
        pass
    return False


def get_bt_devices():
    """Pronalazi sve povezane Bluetooth uređaje sa baterijom."""
    devices = []
    try:
        result = subprocess.run(['upower', '-e'], capture_output=True, text=True)
        for path in result.stdout.strip().splitlines():
            path = path.strip()
            if 'hid' not in path.lower():
                continue

            # Izvuci MAC iz upower path-a
            mac_from_path = ''
            for part in path.lower().split('/'):
                if 'hid' in part:
                    cleaned = part.replace('mouse_hid_', '').replace('_battery', '')
                    cleaned = cleaned.replace('o', '').replace('-', '').replace(':', '')
                    mac_from_path = ''.join(c for c in cleaned if c in '0123456789abcdef')[:12]

            # Preskoči ako uređaj nije povezan
            if mac_from_path and not is_bt_device_connected(mac_from_path):
                continue

            info = subprocess.run(['upower', '-i', path], capture_output=True, text=True)
            model = None
            percentage = None
            for line in info.stdout.splitlines():
                line = line.strip()
                if line.startswith('model:'):
                    model = line.split(':', 1)[1].strip()
                elif line.startswith('percentage:'):
                    val = line.split(':', 1)[1].strip().replace('%', '')
                    try:
                        percentage = int(val)
                    except ValueError:
                        pass

            if percentage is not None and percentage > 0:
                devices.append({
                    'path': path,
                    'model': model or 'BT Device',
                    'percentage': percentage
                })
    except Exception:
        pass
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

        separator = Gtk.SeparatorMenuItem()
        self.menu.append(separator)

        refresh_item = Gtk.MenuItem(label='Osveži')
        refresh_item.connect('activate', lambda _: self.update())
        self.menu.append(refresh_item)

        self.menu.show_all()
        self.indicator.set_menu(self.menu)

        # Odloži prvi update da se tray panel potpuno učita
        GLib.timeout_add_seconds(5, self._initial_update)

    def _initial_update(self):
        self.update()
        GLib.timeout_add_seconds(POLL_SECONDS, self.update)
        return False

    def update(self):
        # Ukloni stare stavke uređaja
        for item in list(self.device_items.values()):
            self.menu.remove(item)
        self.device_items.clear()

        devices = get_bt_devices()

        if devices:
            labels = []
            for dev in devices:
                labels.append(f"{dev['model']} {dev['percentage']}%")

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
