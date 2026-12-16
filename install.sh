#!/bin/bash
set -euo pipefail

echo "=================================================="
echo "   Instalador de Proyecto OpenDesk Alfa v1.0       "
echo "=================================================="

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
APP_SHARE="$HOME/.local/share/opendesk"
INSTALL_DIR="$HOME/.local/bin"
TARGET_BIN="$INSTALL_DIR/opendesk"

if [ ! -f "$SCRIPT_DIR/opendesk.py" ] || [ ! -d "$SCRIPT_DIR/lang" ]; then
    echo "Error: No se encontró opendesk.py o la carpeta lang/ en $SCRIPT_DIR."
    exit 1
fi

echo "[1/4] Verificando dependencias del sistema (Python 3 + Tkinter + ADB)..."
FALTA_TK=false
python3 -c "import tkinter" >/dev/null 2>&1 || FALTA_TK=true
FALTA_ADB=false
command -v adb >/dev/null 2>&1 || FALTA_ADB=true

if [ "$FALTA_TK" = true ] || [ "$FALTA_ADB" = true ]; then
    echo "Instalando paquetes necesarios..."
    if command -v apt-get >/dev/null 2>&1; then
        sudo apt-get update && sudo apt-get install -y python3 python3-tk adb xdg-user-dirs
    elif command -v pacman >/dev/null 2>&1; then
        sudo pacman -Sy --noconfirm python tk android-tools xdg-user-dirs
    elif command -v dnf >/dev/null 2>&1; then
        sudo dnf install -y python3 python3-tkinter android-tools xdg-user-dirs
    else
        echo "Por favor instala manualmente: python3, python3-tk, adb y scrcpy (v3.0+)."
        exit 1
    fi
fi

echo "[2/4] Verificando scrcpy..."
if ! command -v scrcpy >/dev/null 2>&1; then
    echo "AVISO: No tienes 'scrcpy' instalado."
    echo "Para usar el modo Escritorio Virtual necesitas scrcpy 3.0 o superior."
else
    VER=$(scrcpy --version 2>/dev/null | head -n 1)
    echo "Detectado: $VER"
fi

echo "[3/4] Instalando Proyecto OpenDesk en $APP_SHARE..."
rm -rf "$APP_SHARE"
mkdir -p "$APP_SHARE" "$INSTALL_DIR"
cp "$SCRIPT_DIR/opendesk.py" "$APP_SHARE/opendesk.py"
cp -r "$SCRIPT_DIR/lang" "$APP_SHARE/lang"
chmod +x "$APP_SHARE/opendesk.py"

cat << RUNNER > "$TARGET_BIN"
#!/bin/bash
exec python3 "$APP_SHARE/opendesk.py" "\$@"
RUNNER
chmod +x "$TARGET_BIN"

if [[ ":$PATH:" != *":$INSTALL_DIR:"* ]]; then
    echo 'export PATH="$HOME/.local/bin:$PATH"' >> "$HOME/.bashrc"
fi

echo "[4/4] Creando lanzador en el menú de aplicaciones..."
mkdir -p "$HOME/.local/share/applications"
cat << DESK > "$HOME/.local/share/applications/opendesk.desktop"
[Desktop Entry]
Version=1.0
Type=Application
Name=Proyecto OpenDesk
Comment=Modo Escritorio y Espejo Fluido para Android (basado en scrcpy)
Exec=$TARGET_BIN
Icon=computer
Terminal=false
Categories=Utility;System;
DESK

DESKTOP_DIR=$(xdg-user-dir DESKTOP 2>/dev/null || echo "")
if [ -n "$DESKTOP_DIR" ] && [ -d "$DESKTOP_DIR" ]; then
    cp "$HOME/.local/share/applications/opendesk.desktop" "$DESKTOP_DIR/OpenDesk.desktop"
    chmod +x "$DESKTOP_DIR/OpenDesk.desktop"
fi

echo "=================================================="
echo " ¡Instalación completada con éxito!"
echo " Ejecuta 'opendesk' en terminal o desde tu menú."
echo "=================================================="
