#!/bin/bash
set -euo pipefail

echo "=================================================="
echo "   Instalador de Proyecto OpenDesk Alfa 0.1       "
echo "=================================================="

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SOURCE_SCRIPT="$SCRIPT_DIR/opendesk.sh"
INSTALL_DIR="$HOME/.local/bin"
TARGET_SCRIPT="$INSTALL_DIR/opendesk"

if [ ! -f "$SOURCE_SCRIPT" ]; then
    echo "Error: No se encontró opendesk.sh en la misma carpeta que este instalador."
    exit 1
fi

echo "[1/4] Verificando dependencias del sistema..."
FALTANTES=()
for cmd in yad adb; do
    command -v "$cmd" >/dev/null 2>&1 || FALTANTES+=("$cmd")
done

if [ ${#FALTANTES[@]} -gt 0 ]; then
    echo "Faltan paquetes necesarios: ${FALTANTES[*]}"
    if command -v apt-get >/dev/null 2>&1; then
        sudo apt-get update && sudo apt-get install -y yad adb xdg-user-dirs
    elif command -v pacman >/dev/null 2>&1; then
        sudo pacman -Sy --noconfirm yad android-tools xdg-user-dirs
    elif command -v dnf >/dev/null 2>&1; then
        sudo dnf install -y yad android-tools xdg-user-dirs
    else
        echo "Por favor instala manualmente: yad, adb y scrcpy (v3.0+)."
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

echo "[3/4] Instalando Proyecto OpenDesk en $INSTALL_DIR..."
mkdir -p "$INSTALL_DIR"
cp "$SOURCE_SCRIPT" "$TARGET_SCRIPT"
chmod +x "$TARGET_SCRIPT"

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
Exec=$TARGET_SCRIPT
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
