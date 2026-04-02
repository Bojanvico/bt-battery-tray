#!/bin/bash
# Deinstalacija BT Battery Tray

pkill -f "bt-battery-tray.py" 2>/dev/null && echo "Proces zaustavljen." || echo "Proces nije bio pokrenut."
rm -f "$HOME/.config/autostart/bt-battery-tray.desktop" && echo "Autostart uklonjen."
echo "Deinstalacija završena. Možeš obrisati ovaj direktorijum ručno."
