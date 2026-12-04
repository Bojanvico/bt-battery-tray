#!/bin/bash
# Instalacija BT Battery Tray

set -e

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
DESKTOP_FILE="$HOME/.config/autostart/bt-battery-tray.desktop"

# Proveri zavisnosti
echo "Provera zavisnosti..."
missing=""
command -v python3 >/dev/null 2>&1 || missing="$missing python3"
command -v upower >/dev/null 2>&1 || missing="$missing upower"
python3 -c "import gi; gi.require_version('Gtk', '3.0'); gi.require_version('AppIndicator3', '0.1')" 2>/dev/null || missing="$missing gir1.2-appindicator3-0.1"

if [ -n "$missing" ]; then
    echo "Nedostaju paketi:$missing"
    echo "Instaliraj sa: sudo apt install$missing"
    exit 1
fi

echo "Sve zavisnosti su prisutne."

# Napravi autostart
# Putanja ide pod navodnike (zbog razmaka); po .desktop specifikaciji se unutar
# navodnika escape-uju \, ", ` i $, a % se piše kao %%
EXEC_PATH=$(printf '%s' "$SCRIPT_DIR/bt-battery-tray.py" | sed -e 's/[\\"`$]/\\\\&/g' -e 's/%/%%/g')
mkdir -p "$HOME/.config/autostart"
cat > "$DESKTOP_FILE" << EOF
[Desktop Entry]
Type=Application
Name=BT Battery Tray
Comment=Bluetooth battery indicator in system tray
Exec=python3 "$EXEC_PATH"
Icon=bluetooth-active-symbolic
Terminal=false
X-GNOME-Autostart-enabled=true
EOF

echo "Autostart postavljen: $DESKTOP_FILE"

# Pokreni odmah ako nije već pokrenut
if ! pgrep -f "bt-battery-tray.py" > /dev/null; then
    nohup python3 "$SCRIPT_DIR/bt-battery-tray.py" &>/dev/null &
    echo "Pokrenuto u pozadini (PID: $!)"
else
    echo "Već je pokrenuto."
fi

echo "Instalacija završena!"
