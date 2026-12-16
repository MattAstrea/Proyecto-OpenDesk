#!/bin/bash
set -uo pipefail
umask 077

VERSION="Alfa 0.1"
CONFIG_FILE="$HOME/.opendesk.conf"
SCRIPT_PATH="$(readlink -f "${BASH_SOURCE[0]}")"
DESKTOP_FILE="$HOME/.local/share/applications/opendesk.desktop"
RUNTIME_DIR="${XDG_RUNTIME_DIR:-/tmp}"
FLAG_REFRESH="$RUNTIME_DIR/opendesk_refresh_$$"
YAD_PID_FILE="$RUNTIME_DIR/opendesk_yad_$$.pid"
YAD_OUT_FILE="$RUNTIME_DIR/opendesk_out_$$"
ERR_LOG=""
MONITOR_PID=""
YAD_PID=""
SCRCPY_PID=""
DEV_ID=""
STAY_ON_PREV=""

limpiar_salida() {
    if [ -n "$SCRCPY_PID" ]; then
        kill "$SCRCPY_PID" 2>/dev/null || true
        wait "$SCRCPY_PID" 2>/dev/null || true
        if [ -n "$DEV_ID" ]; then
            timeout -k 2 2 adb -s "$DEV_ID" shell settings put global stay_on_while_plugged_in "${STAY_ON_PREV:-0}" 2>/dev/null || true
        fi
    fi
    if [ -n "$MONITOR_PID" ]; then
        kill "$MONITOR_PID" 2>/dev/null || true
        wait "$MONITOR_PID" 2>/dev/null || true
    fi
    if [ -n "$YAD_PID" ]; then
        kill "$YAD_PID" 2>/dev/null || true
        wait "$YAD_PID" 2>/dev/null || true
    fi
    if [ -f "$YAD_PID_FILE" ]; then
        _pid=$(cat "$YAD_PID_FILE" 2>/dev/null || true)
        [ -n "$_pid" ] && kill "$_pid" 2>/dev/null || true
    fi
    rm -f "$FLAG_REFRESH" "$YAD_PID_FILE" "$YAD_OUT_FILE"
    [ -n "$ERR_LOG" ] && rm -f "$ERR_LOG"
}
trap limpiar_salida EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

for cmd in adb scrcpy yad; do
    if ! command -v "$cmd" >/dev/null 2>&1; then
        echo "Error: Falta instalar '$cmd'."
        if command -v yad >/dev/null 2>&1; then
            yad --error --title="OpenDesk - Error" \
                --text="Falta instalar el programa requerido: <b>$cmd</b>\n\nInstálalo antes de continuar." \
                --button="Salir:1" --center
        fi
        exit 1
    fi
done

SCRCPY_RAW_VER=$(scrcpy --version 2>/dev/null | awk 'NR==1 {for(i=1;i<=NF;i++) if($i ~ /^[0-9]+\.[0-9]+/) {print $i; exit}}')
SCRCPY_MAJOR="${SCRCPY_RAW_VER%%.*}"
SCRCPY_MINOR="${SCRCPY_RAW_VER#*.}"; SCRCPY_MINOR="${SCRCPY_MINOR%%.*}"
SCRCPY_VER=$(( ${SCRCPY_MAJOR:-0} * 100 + ${SCRCPY_MINOR:-0} ))
HAS_V2=false
HAS_V3=false
[ "$SCRCPY_VER" -ge 200 ] && HAS_V2=true
[ "$SCRCPY_VER" -ge 300 ] && HAS_V3=true

crear_acceso_directo() {
    mkdir -p "$HOME/.local/share/applications"
    cat << DESK > "$DESKTOP_FILE"
[Desktop Entry]
Version=1.0
Type=Application
Name=Proyecto OpenDesk
Comment=Modo Escritorio y Espejo Fluido para Android (basado en scrcpy)
Exec="$SCRIPT_PATH"
Icon=computer
Terminal=false
Categories=Utility;System;
DESK
    DESKTOP_DIR=$(xdg-user-dir DESKTOP 2>/dev/null || echo "")
    if [ -n "$DESKTOP_DIR" ] && [ -d "$DESKTOP_DIR" ]; then
        cp "$DESKTOP_FILE" "$DESKTOP_DIR/OpenDesk.desktop" && chmod +x "$DESKTOP_DIR/OpenDesk.desktop"
    fi
}
[ ! -f "$DESKTOP_FILE" ] && crear_acceso_directo

detectar_resolucion() {
    if command -v xrandr >/dev/null 2>&1 && xrandr 2>/dev/null | grep -Fq '*'; then
        xrandr 2>/dev/null | awk '/\*/ {print $1; exit}'
    elif command -v wlr-randr >/dev/null 2>&1; then
        wlr-randr 2>/dev/null | awk '/current/ {print $1; exit}'
    else
        echo "1024x600"
    fi
}
RES_ACTUAL=$(detectar_resolucion)
[ -z "$RES_ACTUAL" ] && RES_ACTUAL="1024x600"

SAVED_MODO=""; SAVED_RES=""; SAVED_DPI=""; SAVED_MBPS=""; SAVED_FPS=""
SAVED_CODEC=""; SAVED_MOUSE=""; SAVED_RENDER=""; SAVED_SCREEN_OFF=""
SAVED_AUDIO=""; SAVED_FULLSCREEN=""; LAST_DEVICE_ID=""

if [ -f "$CONFIG_FILE" ]; then
    tr -d '\r' < "$CONFIG_FILE" > "${CONFIG_FILE}.tmp" && mv "${CONFIG_FILE}.tmp" "$CONFIG_FILE"
    while IFS='=' read -r key val; do
        val="${val#\"}"; val="${val%\"}"
        case "$key" in
            SAVED_MODO) SAVED_MODO="$val" ;;
            SAVED_RES) SAVED_RES="$val" ;;
            SAVED_DPI) SAVED_DPI="$val" ;;
            SAVED_MBPS) SAVED_MBPS="$val" ;;
            SAVED_FPS) SAVED_FPS="$val" ;;
            SAVED_CODEC) SAVED_CODEC="$val" ;;
            SAVED_MOUSE) SAVED_MOUSE="$val" ;;
            SAVED_RENDER) SAVED_RENDER="$val" ;;
            SAVED_SCREEN_OFF) SAVED_SCREEN_OFF="$val" ;;
            SAVED_AUDIO) SAVED_AUDIO="$val" ;;
            SAVED_FULLSCREEN) SAVED_FULLSCREEN="$val" ;;
            LAST_DEVICE_ID) LAST_DEVICE_ID="$val" ;;
        esac
    done < "$CONFIG_FILE"
fi

SAVED_MODO="${SAVED_MODO:-Escritorio Virtual (Android 13+)}"
SAVED_RES="${SAVED_RES:-$RES_ACTUAL}"
SAVED_DPI="${SAVED_DPI:-210}"
SAVED_MBPS="${SAVED_MBPS:-4M}"
SAVED_FPS="${SAVED_FPS:-60}"
SAVED_CODEC="${SAVED_CODEC:-h264}"
SAVED_MOUSE="${SAVED_MOUSE:-uhid}"
SAVED_RENDER="${SAVED_RENDER:-opengles2}"
SAVED_SCREEN_OFF="${SAVED_SCREEN_OFF:-TRUE}"
SAVED_AUDIO="${SAVED_AUDIO:-FALSE}"
SAVED_FULLSCREEN="${SAVED_FULLSCREEN:-TRUE}"

ordenar_lista() {
    local actual="$1"; shift; local lista="$actual"
    for item in "$@"; do [ "$item" != "$actual" ] && lista="${lista}!${item}"; done
    echo "$lista"
}

guardar_config() {
    local tmp="${CONFIG_FILE}.tmp.$$"
    cat << CONF > "$tmp"
SAVED_MODO="$SAVED_MODO"
SAVED_RES="$SAVED_RES"
SAVED_DPI="$SAVED_DPI"
SAVED_MBPS="$SAVED_MBPS"
SAVED_FPS="$SAVED_FPS"
SAVED_CODEC="$SAVED_CODEC"
SAVED_MOUSE="$SAVED_MOUSE"
SAVED_RENDER="$SAVED_RENDER"
SAVED_SCREEN_OFF="$SAVED_SCREEN_OFF"
SAVED_AUDIO="$SAVED_AUDIO"
SAVED_FULLSCREEN="$SAVED_FULLSCREEN"
LAST_DEVICE_ID="$LAST_DEVICE_ID"
CONF
    mv "$tmp" "$CONFIG_FILE"
}

obtener_dispositivo() {
    timeout -k 2 3 adb devices 2>/dev/null | awk 'NR>1 && $2=="device" {print $1; exit}'
}

while true; do
    DEV_ID=$(obtener_dispositivo)
    TIPO_CONEXION="USB"
    BTN_RED="Modo Wi-Fi!network-wireless:3"

    if [ -n "$DEV_ID" ]; then
        SERIAL=$(timeout -k 2 3 adb -s "$DEV_ID" shell settings get secure android_id 2>/dev/null | tr -d '\r')
        [ -z "$SERIAL" ] && SERIAL=$(timeout -k 2 3 adb -s "$DEV_ID" shell getprop ro.serialno 2>/dev/null | tr -d '\r')
        [ -z "$SERIAL" ] && SERIAL="$DEV_ID"
        MODELO=$(timeout -k 2 3 adb -s "$DEV_ID" shell getprop ro.product.model 2>/dev/null | tr -d '\r')
        LOW_RAM=$(timeout -k 2 3 adb -s "$DEV_ID" shell getprop ro.config.low_ram 2>/dev/null | tr -d '\r')
        [ -z "$MODELO" ] && MODELO="Dispositivo Android"

        if printf '%s' "$DEV_ID" | grep -q ":"; then
            TIPO_CONEXION="Wi-Fi"
            BTN_RED="Volver a USB!network-wired:4"
        fi

        if [ -n "$SERIAL" ] && [ "$SERIAL" != "$LAST_DEVICE_ID" ]; then
            LAST_DEVICE_ID="$SERIAL"
            if [ "$LOW_RAM" = "true" ]; then
                SAVED_MODO="Espejo Fluido (Android 12- / Go)"; SAVED_MBPS="2M"; SAVED_CODEC="h264"
            else
                SAVED_MODO="Escritorio Virtual (Android 13+)"; SAVED_MBPS="4M"
            fi
            guardar_config
        fi

        MODELO_ESC=$(printf '%s' "$MODELO" | sed 's/&/\&amp;/g; s/</\&lt;/g; s/>/\&gt;/g')
        EXTRA_TAG=""; [ "$LOW_RAM" = "true" ] && EXTRA_TAG=" [Android Go]"
        ESTADO_TXT="<span foreground='#2ecc71'><b>● CONECTADO ($TIPO_CONEXION): $MODELO_ESC$EXTRA_TAG</b></span>"
        ESTADO_RAW="CONECTADO:$DEV_ID"
    else
        ESTADO_TXT="<span foreground='#e74c3c'><b>● DESCONECTADO</b></span> (Conecta el cable USB...)"
        ESTADO_RAW="DESCONECTADO"
    fi

    LISTA_MODO=$(ordenar_lista "$SAVED_MODO" "Escritorio Virtual (Android 13+)" "Espejo Fluido (Android 12- / Go)")
    LISTA_RES=$(ordenar_lista "$SAVED_RES" "$RES_ACTUAL" "1024x600" "1280x720" "1366x768" "800x480")
    LISTA_DPI=$(ordenar_lista "$SAVED_DPI" "210" "180" "160" "240")
    LISTA_MBPS=$(ordenar_lista "$SAVED_MBPS" "16M" "12M" "10M" "8M" "6M" "4M" "2M")
    LISTA_FPS=$(ordenar_lista "$SAVED_FPS" "120" "60" "45" "30" "20")
    LISTA_CODEC=$(ordenar_lista "$SAVED_CODEC" "h264" "h265")
    LISTA_MOUSE=$(ordenar_lista "$SAVED_MOUSE" "uhid" "sdk")
    LISTA_RENDER=$(ordenar_lista "$SAVED_RENDER" "opengles2" "auto" "opengl")

    rm -f "$FLAG_REFRESH" "$YAD_PID_FILE" "$YAD_OUT_FILE"

    yad --form \
        --title="Proyecto OpenDesk $VERSION" \
        --text="Estado: $ESTADO_TXT\n<small><i>Atajos: <b>Alt+F</b> (Pantalla completa) | <b>Alt+H</b> (Inicio) | <b>Alt+B</b> (Atrás) | <b>Alt</b> (Soltar mouse)</i></small>" \
        --align=left \
        --separator=$'\x1f' \
        --field="Modo de Pantalla:CB" "$LISTA_MODO" \
        --field="Resolución (Escritorio):CB" "$LISTA_RES" \
        --field="Escala / Tamaño de iconos (DPI):CB" "$LISTA_DPI" \
        --field="Tasa de bits / Nitidez (Mbps):CB" "$LISTA_MBPS" \
        --field="FPS Máximos:CB" "$LISTA_FPS" \
        --field="Códec de Video (h264=Estándar | h265=Alta eficiencia):CB" "$LISTA_CODEC" \
        --field="Control del Mouse (uhid=Físico/Directo | sdk=Táctil):CB" "$LISTA_MOUSE" \
        --field="Motor Gráfico (opengles2=Ligero | auto=Global):CB" "$LISTA_RENDER" \
        --field="Apagar pantalla del teléfono:CHK" "$SAVED_SCREEN_OFF" \
        --field="Transmitir audio:CHK" "$SAVED_AUDIO" \
        --field="Iniciar en pantalla completa:CHK" "$SAVED_FULLSCREEN" \
        --button="Salir!application-exit:1" \
        --button="$BTN_RED" \
        --button="Iniciar Transmisión!media-playback-start:0" \
        --center --width=540 > "$YAD_OUT_FILE" &
    YAD_PID=$!
    echo "$YAD_PID" > "$YAD_PID_FILE"

    (
        ESTADO_MON="$ESTADO_RAW"
        while true; do
            sleep 2
            CUR_DEV=$(timeout -k 2 3 adb devices 2>/dev/null | awk 'NR>1 && $2=="device" {print $1; exit}')
            [ -n "$CUR_DEV" ] && CUR_RAW="CONECTADO:$CUR_DEV" || CUR_RAW="DESCONECTADO"
            if [ "$CUR_RAW" != "$ESTADO_MON" ]; then
                touch "$FLAG_REFRESH"
                _ypid=$(cat "$YAD_PID_FILE" 2>/dev/null || true)
                [ -n "$_ypid" ] && kill "$_ypid" 2>/dev/null || true
                break
            fi
        done
    ) &
    MONITOR_PID=$!

    wait "$YAD_PID" 2>/dev/null
    BOTON=$?
    YAD_PID=""

    if [ -n "$MONITOR_PID" ]; then
        kill "$MONITOR_PID" 2>/dev/null || true
        wait "$MONITOR_PID" 2>/dev/null || true
        MONITOR_PID=""
    fi

    SALIDA=$(cat "$YAD_OUT_FILE" 2>/dev/null || true)
    rm -f "$YAD_PID_FILE" "$YAD_OUT_FILE"

    if { [ "$BOTON" -ge 130 ] && [ "$BOTON" -le 250 ]; } && [ -f "$FLAG_REFRESH" ]; then
        rm -f "$FLAG_REFRESH"
        continue
    fi
    rm -f "$FLAG_REFRESH"

    if [ -n "$SALIDA" ]; then
        IFS=$'\x1f' read -r SAVED_MODO SAVED_RES SAVED_DPI SAVED_MBPS SAVED_FPS \
            SAVED_CODEC SAVED_MOUSE SAVED_RENDER SAVED_SCREEN_OFF SAVED_AUDIO SAVED_FULLSCREEN <<< "$SALIDA"
        if [ -n "${SAVED_MODO:-}" ] && [ -n "${SAVED_MBPS:-}" ]; then
            guardar_config
        fi
    fi

    if [ "$BOTON" -eq 1 ] || [ "$BOTON" -eq 252 ]; then
        exit 0
    fi

    if [ "$BOTON" -eq 3 ]; then
        DEV_ID=$(obtener_dispositivo)
        if [ -z "$DEV_ID" ]; then
            yad --warning --title="OpenDesk" --text="<b>Conecta por USB primero</b>" --button="OK:0" --center
            continue
        fi
        IP_TEL=$(timeout -k 2 3 adb -s "$DEV_ID" shell ip route 2>/dev/null | awk '{for(i=1;i<=NF;i++) if($i=="src"){print $(i+1); exit}}' | tr -d '\r')
        if [ -z "$IP_TEL" ]; then
            yad --error --title="OpenDesk" --text="Sin IP Wi-Fi detectada. Verifica que el teléfono esté conectado al Wi-Fi." --button="OK:0" --center
            continue
        fi
        timeout -k 2 3 adb -s "$DEV_ID" tcpip 5555 >/dev/null 2>&1
        sleep 1
        WIFI_OK=false
        for _ in 1 2 3 4 5; do
            if timeout -k 2 3 adb connect "${IP_TEL}:5555" 2>&1 | grep -q "connected"; then
                WIFI_OK=true; break
            fi
            sleep 1
        done
        if [ "$WIFI_OK" = true ]; then
            yad --info --title="OpenDesk" --text="<b>Wi-Fi listo en $IP_TEL:5555</b>\nYa puedes quitar el cable USB." --button="OK:0" --center
        else
            yad --error --title="OpenDesk" --text="Error conectando a $IP_TEL:5555" --button="OK:0" --center
        fi
        continue
    fi

    if [ "$BOTON" -eq 4 ]; then
        timeout -k 2 3 adb disconnect "$DEV_ID" >/dev/null 2>&1 || true
        timeout -k 2 3 adb usb >/dev/null 2>&1 || true
        sleep 1
        yad --info --title="OpenDesk" --text="<b>Modo Wi-Fi desactivado.</b>\nConexión devuelta a cable USB." --button="OK:0" --center
        continue
    fi

    if [ "$BOTON" -eq 0 ]; then
        DEV_ID=$(obtener_dispositivo)
        if [ -z "$DEV_ID" ]; then
            yad --warning --title="OpenDesk" --text="<b>Conecta el teléfono primero</b>" --button="OK:0" --center
            continue
        fi

        if [ "$SAVED_MODO" = "Escritorio Virtual (Android 13+)" ] && [ "$HAS_V3" = false ]; then
            yad --error --title="OpenDesk - Versión incompatible" \
                --text="<b>Escritorio Virtual requiere scrcpy 3.0 o superior.</b>\n\nTu versión instalada es <b>${SCRCPY_RAW_VER:-desconocida}</b>.\nCambia al modo <i>Espejo Fluido</i> o actualiza scrcpy." \
                --button="OK:0" --center --width=440
            continue
        fi

        CMD=(scrcpy -s "$DEV_ID" --max-fps="$SAVED_FPS" --stay-awake)
        if [ "$HAS_V2" = true ]; then
            CMD+=(--video-bit-rate="$SAVED_MBPS" --video-codec="$SAVED_CODEC" --mouse="$SAVED_MOUSE")
            [ "$SAVED_RENDER" != "auto" ] && CMD+=(--render-driver="$SAVED_RENDER")
            [ "$SAVED_AUDIO" = "FALSE" ] && CMD+=(--no-audio)
        else
            CMD+=(-b "$SAVED_MBPS")
        fi
        [ "$SAVED_SCREEN_OFF" = "TRUE" ] && CMD+=(--turn-screen-off)
        [ "$SAVED_FULLSCREEN" = "TRUE" ] && CMD+=(-f)
        
        if [ "$SAVED_MODO" = "Escritorio Virtual (Android 13+)" ]; then
            CMD+=(--new-display="${SAVED_RES}/${SAVED_DPI}")
        else
            CMD+=(-m 800)
        fi

        STAY_ON_PREV=$(timeout -k 2 2 adb -s "$DEV_ID" shell settings get global stay_on_while_plugged_in 2>/dev/null | tr -d '\r')
        [ -z "$STAY_ON_PREV" ] || [ "$STAY_ON_PREV" = "null" ] && STAY_ON_PREV="0"
        ERR_LOG=$(mktemp)
        "${CMD[@]}" 2> "$ERR_LOG" &
        SCRCPY_PID=$!
        wait "$SCRCPY_PID"
        EXIT_CODE=$?
        SCRCPY_PID=""
        timeout -k 2 2 adb -s "$DEV_ID" shell settings put global stay_on_while_plugged_in "${STAY_ON_PREV:-0}" 2>/dev/null || true
        STAY_ON_PREV=""

        if [ "$EXIT_CODE" -ne 0 ]; then
            ERR_MSG=$(tail -n 6 "$ERR_LOG" | tr -d '<>&')
            yad --error --title="OpenDesk - Error de Transmisión" \
                --text="<b>scrcpy se detuvo con un error (Código $EXIT_CODE).</b>\n\nSi usas <i>Escritorio Virtual</i>, asegúrate de tener <b>scrcpy 3.0+</b> y <b>Android 13+</b>.\n\nDetalle técnico:\n$ERR_MSG" \
                --button="Volver al menú:0" --center --width=480
        fi
        rm -f "$ERR_LOG"
        ERR_LOG=""
    fi
done
