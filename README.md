# BT Battery Tray

System tray indikator koji prikazuje stanje baterije Bluetooth uređaja (miš, tastatura...).

Koristi UPower za čitanje baterije i BlueZ za detekciju povezanosti uređaja. Automatski se pojavljuje kad je uređaj povezan i nestaje kad se isključi.

## Funkcije

- Prikaz nivoa baterije svih povezanih Bluetooth HID uređaja (miš, tastatura, touchpad) u tray-u i u meniju.
- **Automatsko povezivanje Magic Mouse-a**: kad upališ uparen Magic Mouse, aplikacija ga sama poveže sa računarom (u roku od ~10–15 s). Podržani su Magic Mouse 1, 2 i 2 (USB-C).
  - Miš mora biti bar jednom uparen preko Bluetooth podešavanja; aplikacija ne uparuje nove uređaje.
  - Opcija se isključuje u meniju: **Automatski poveži Magic Mouse**. Isključi je ako želiš ručno da prekineš vezu sa mišem, jer bi ga aplikacija inače odmah ponovo povezala. Podešavanje se ne pamti posle restarta.
- Meni: **Osveži** (ručno osvežavanje) i **Izađi**.

Stanje se proverava na svakih 10 sekundi.

## Zavisnosti

- Python 3
- UPower
- BlueZ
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

Instalacija dodaje aplikaciju u autostart i odmah je pokreće. Aplikacija se pokreće iz foldera u koji je klonirana, pa posle izmena koda treba restartovati proces.

## Rešavanje problema

Greške se ispisuju na stderr. Za pregled pokreni aplikaciju ručno iz terminala:

```bash
pkill -f bt-battery-tray.py
python3 ~/bt-battery/bt-battery-tray.py
```

## Deinstalacija

```bash
cd ~/bt-battery
chmod +x uninstall.sh
./uninstall.sh
```
