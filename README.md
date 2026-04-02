# BT Battery Tray

System tray indikator koji prikazuje stanje baterije Bluetooth uredaja (mis, tastatura...).

Koristi UPower za citanje baterije i BlueZ za detekciju povezanosti uredaja. Automatski se pojavljuje kad je uredaj povezan i nestaje kad se iskljuci.

## Zavisnosti

- Python 3
- UPower
- GTK 3
- AppIndicator3

Na Ubuntu/Pop!_OS:
```bash
sudo apt install python3 upower gir1.2-appindicator3-0.1
```

## Instalacija

```bash
git clone https://github.com/bojanvicevic/bt-battery-tray.git ~/bt-battery
cd ~/bt-battery
chmod +x install.sh
./install.sh
```

## Deinstalacija

```bash
cd ~/bt-battery
chmod +x uninstall.sh
./uninstall.sh
```
