#!/usr/bin/env bash
set -e
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
APP_SRC="$SCRIPT_DIR/opendesk.py"
[ -f "$SCRIPT_DIR/opendesk_test.py" ] && APP_SRC="$SCRIPT_DIR/opendesk_test.py"
echo "=== Instalador de Proyecto OpenDesk ==="
if [ -n "$TERMUX_VERSION" ] || [[ "$PREFIX" == *"com.termux"* ]]; then
    PREFIX="${PREFIX:-/data/data/com.termux/files/usr}"
    pkg update -y && pkg install -y x11-repo
    pkg install -y python python-tkinter android-tools scrcpy
    mkdir -p "$PREFIX/bin" "$PREFIX/share/opendesk"
    cp "$APP_SRC" "$PREFIX/share/opendesk/opendesk.py"
    [ -d "$SCRIPT_DIR/lang" ] && cp -r "$SCRIPT_DIR/lang" "$PREFIX/share/opendesk/"
    chmod +x "$PREFIX/share/opendesk/opendesk.py"
    printf '#!/data/data/com.termux/files/usr/bin/bash\nexport DISPLAY="${DISPLAY:-:0}"\nexec python3 "%s/share/opendesk/opendesk.py" "$@"\n' "$PREFIX" > "$PREFIX/bin/opendesk"
    chmod +x "$PREFIX/bin/opendesk"
    [ -d "$PREFIX/share/applications" ] && printf '[Desktop Entry]\nName=Proyecto OpenDesk\nExec=%s/bin/opendesk\nIcon=phone\nTerminal=false\nType=Application\nCategories=Utility;System;\n' "$PREFIX" > "$PREFIX/share/applications/opendesk.desktop"
    echo "[✓] Instalado en Termux."
    exit 0
fi
if command -v apt-get >/dev/null 2>&1; then
    PKGS="python3 python3-tk adb"
    command -v scrcpy >/dev/null 2>&1 || PKGS="$PKGS scrcpy"
    sudo apt-get update && sudo apt-get install -y $PKGS
elif command -v pacman >/dev/null 2>&1; then
    sudo pacman -Sy --needed --noconfirm python tk android-tools scrcpy
elif command -v dnf >/dev/null 2>&1; then
    sudo dnf install -y python3 python3-tkinter android-tools scrcpy
fi
sudo mkdir -p /usr/local/share/opendesk
sudo cp "$APP_SRC" /usr/local/share/opendesk/opendesk.py
[ -d "$SCRIPT_DIR/lang" ] && sudo cp -r "$SCRIPT_DIR/lang" /usr/local/share/opendesk/
sudo chmod +x /usr/local/share/opendesk/opendesk.py
sudo bash -c 'printf "#!/usr/bin/env bash\nexec python3 /usr/local/share/opendesk/opendesk.py \"\$@\"\n" > /usr/local/bin/opendesk'
sudo chmod +x /usr/local/bin/opendesk
mkdir -p "$HOME/.local/share/applications"
printf '[Desktop Entry]\nName=Proyecto OpenDesk\nExec=/usr/local/bin/opendesk\nIcon=phone\nTerminal=false\nType=Application\nCategories=Utility;System;\n' > "$HOME/.local/share/applications/opendesk.desktop"
echo "[✓] Instalación completada."
