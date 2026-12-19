#!/usr/bin/env python3
import copy
import json, os, queue, re, select, subprocess, tempfile, threading, time
import tkinter as tk
from tkinter import ttk

VERSION = "Alpha-v0.3"
GITHUB_URL = "https://github.com"
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
LANG_DIR = os.path.join(BASE_DIR, "lang")
LEGACY_CONF_FILE = os.path.expanduser("~/.opendesk.conf")
CONFIG_DIR = os.path.expanduser("~/.config/opendesk")
CONFIG_FILE = os.path.join(CONFIG_DIR, "config.json")
LOG_FILE = os.path.expanduser("~/opendesk_reporte.log")
STAY_PENDING = os.path.expanduser("~/.opendesk_stay.pending")

LANG_MAP = {"Español": "es", "English": "en", "Français": "fr", "Русский": "ru", "Italiano": "it"}
REV_LANG = {v: k for k, v in LANG_MAP.items()}

APPS_CATALOG = {
    "Ninguna (Escritorio vacío)": "",
    "OpenNOW": "com.opennow.client",
    "Google Chrome": "com.android.chrome",
    "YouTube": "com.google.android.youtube",
    "VLC Media Player": "org.videolan.vlc",
    "Archivos": "com.google.android.documentsui",
    "Steam Link": "com.valvesoftware.steamlink",
}

THEMES = {
    "dark": {"bg": "#121212", "fg": "#e6e9ef", "title_fg": "#aeb6bf", "panel": "#1a1a1a", "field": "#252525", "btn": "#2a2a2a", "act": "#383838", "link": "#5dade2"},
    "light": {"bg": "#e5e9f0", "fg": "#242933", "title_fg": "#2b547e", "panel": "#eceff4", "field": "#d8dee9", "btn": "#d0d7e2", "act": "#c1cad8", "link": "#3b5998"},
}

def open_url_lazy(url):
    import webbrowser
    webbrowser.open(url)

_CFG_ALLOWED = {
    "SAVED_CODEC":      {"h264", "h265"},
    "SAVED_MOUSE":      {"uhid", "sdk"},
    "SAVED_RENDER":     {"opengles2", "auto", "opengl"},
    "SAVED_MODO":       {"virtual", "mirror"},
    "THEME":            {"dark", "light"},
    "LANG_CODE":        {"es", "en", "fr", "ru", "it"},
    "SCRCPY_PROFILE":   {"Auto", "3.0+", "2.0+", "1.x"},
    "PERF_MODE":        {"auto", "lite", "quality", "ultra", "custom"},
}
_CFG_REGEX = {
    "SAVED_RES":      re.compile(r"^\d{3,4}x\d{3,4}$"),
    "SAVED_DPI":      re.compile(r"^\d{2,3}$"),
    "SAVED_MBPS":     re.compile(r"^\d{1,2}[MG]$"),
    "SAVED_FPS":      re.compile(r"^\d{1,3}$"),
    "LAST_DEVICE_ID": re.compile(r"^[A-Za-z0-9._:-]+$"),
    "LAST_WIFI_IP":   re.compile(r"^(\d{1,3}\.){3}\d{1,3}$"),
}
_CFG_BOOLS = {"SAVED_SCREEN_OFF", "SAVED_AUDIO", "SAVED_FULLSCREEN"}

I18N_V3 = {
    "es": {"LBL_APP": "App [Exp]:", "LBL_LANG": "Idioma:", "TIP_XIAOMI": "Xiaomi/MIUI/Vivo: Activa Depuración USB (Ajustes de seguridad) y reinicia.", "M_ADB_VERSION": "ADB < 30.0: adb pair Wi-Fi requiere ADB 30+", "HINT_NO_VIRT": "{0}: Escritorio Virtual no soportado. Cambiado a Espejo.", "HINT_XIAOMI": "Xiaomi/Vivo: Activa Depuración USB (Ajustes de seguridad) si falla el ratón.", "HINT_OPPO": "OPPO/Realme/OnePlus: Activa Desactivar monitoreo de permisos en Desarrollador.", "HINT_HUAWEI": "Huawei/Honor: Activa Permitir depuración ADB en modo solo carga.", "HINT_TV": "TV Box/Genérico: Desmarca Apagar pantalla si entra en suspensión.", "HINT_OK": "✓ {0} (Android {1}): Compatible con Escritorio Virtual.", "TIP_INFINIX": "Infinix/Tecno (XOS/HiOS): Activa Forzar modo escritorio y Ventanas libres en Desarrollador.", "M_PAIR_PORT_BAD": "Puerto Pair inválido (usa el de Vincular).", "M_ADB_OLD": "ADB antiguo (sin adb pair). Usa USB -> Wi-Fi.", "M_PAIR_FAIL": "Falló emparejamiento. Revisa puerto/código.", "M_CONN_OK": "Conectado a {0}:{1}", "M_CONN_FAIL": "No respondió. Revisa puerto o TCP/IP USB.", "M_WIFI_OK": "✓ Wi-Fi listo en {0}:5555 — Desconecta el cable USB.", "M_WIFI_FAIL": "Falló Wi-Fi. Puerto cerrado.", "M_WIFI_OFF_OK": "✓ Wi-Fi cerrado — Conecta cable USB.", "M_WAIT_SCRCPY": "Detectando scrcpy, espera...", "M_NO_VIRT_GO": "Este dispositivo (Android Go / <=10) solo soporta Espejo.", "M_TIP_A14": "Tip Android 14+: Si ves pantalla negra, elige una App inicial.", "M_STARTING": "Iniciando scrcpy...", "M_SCRCPY_ERR": "Error scrcpy: {0}", "M_LOG_SAVED": "Log guardado en {0}", "M_APP_OPEN_FIRST": "Abre primero la app en tu teléfono y pulsa ?", 
        "M_DET_APP": "Detectando app abierta...", "M_APP_OK": "App detectada:", "M_APP_NONE": "Abre primero la app en el teléfono.", "M_NO_VIRT": "No disponible en Android Go / <=10.", "M_PORT_BAD": "Puerto inválido.", "M_CODE_BAD": "Código inválido (6 dígitos).", "M_LOCAL_P": "En Localhost escribe el puerto inalámbrico (37xxx).",
        "TAB_USB": "● USB", "TAB_WIFI": "◈ Red / Wi-Fi", "TAB_REQ": "✓ Requisitos", "TAB_HELP": "? Ayuda",
        "W_NONE": " ● SIN CONEXIÓN ", "W_SUB": "Conecta por Wi-Fi o en el mismo teléfono",
        "W_1ST": "1ª vez (Vincular):", "W_PORT": "Puerto:", "W_CODE": "Clave:", "W_PAIR": "Vincular",
        "W_CONN_L": "Conectar (IP):", "W_CONN_B": "Conectar",
        "W_LOCAL": "◎ Mismo teléfono (Termux)", "W_USB_ON": "⇄ Pasar a Wi-Fi", "W_USB_OFF": "⇄ Volver a USB",
        "R_ADB": ("Depuración USB", "Conexión entre el teléfono y la PC"),
        "R_DESK": ("Modo Escritorio", "Obligatorio para pantalla virtual"),
        "R_FREE": ("Ventanas libres", "Opcional: mover/redimensionar apps"),
        "R_RESZ": ("Redimensionar", "Opcional: adapta apps al escritorio"),
        "R_WAIT": "Conecta tu teléfono para analizar requisitos.",
        "TH_TITLE": "Apariencia de Proyecto OpenDesk", "TH_DARK": "☾ Modo Oscuro (Mate)", "TH_LIGHT": "☀ Modo Claro (Nórdico)",
        "P_LBL": "Perfil:", "P_LITE": "Ultra-Ligero", "P_QUAL": "Calidad", "P_ULTRA": "Ultra", "P_CUST": "Personalizado",
        "RES_PC": "PC", "RES_DEV": "Móvil", "RES_CUST": "Personalizada...", "M_RES_BAD": "Resolución inválida (ej. 1280x720).",
        "M_PROF_AUTO": "Perfil auto:", "M_PROF_SAVED": "Perfil personalizado cargado.",
        "B_WAIT": " ESPERANDO ", "B_OK": " ✓ LISTO ", "B_REQ": " ⚠ OBLIGATORIO ", "B_OPT": " ○ OPCIONAL ", "B_NO": " ✕ NO SOPORTA ",
        "R_N_WAIT": "Conecta un teléfono por USB o Wi-Fi para comprobar sus ajustes.",
        "R_N_NO": "Este equipo (Android Go / <=10) solo soporta Modo Espejo Fluido.",
        "R_N_DESK": "Activa 'Forzar modo escritorio' en Opciones de desarrollador y reinicia.",
        "R_N_OK": "cumple todos los requisitos para Escritorio Virtual.",
        "W_B_LOC": " ✓ MISMO TELÉFONO ", "W_D_LOC": "Conectado en local (0 retraso • Termux-X11)",
        "W_B_5G": " ✓ WI-FI RÁPIDO (5 GHz) ", "W_D_5G": "Señal óptima (soporta 6M–12M fluidos)",
        "W_B_24G": " ⚠ WI-FI BÁSICO (2.4 GHz) ", "W_D_24G": "Puede tener retraso — usa 2M o 4M",
        "W_B_ON": " ● CONECTADO ", "W_D_ON": "Dispositivo listo para iniciar",
        "M_LOC": "Localhost: Escribe el puerto de Depuración inalámbrica.", "M_IP_BAD": "IP inválida.",
        "M_PAIRING": "Emparejando...", "M_PAIRED": "✓ Emparejado. Pon el puerto principal y pulsa Conectar.",
        "M_CONN": "Conectando...", "M_OK": "✓ Compatible", "M_NO": "⚠ No compatible",
        "H1_T": "▶ 1. Activar Modo Escritorio (Android)",
        "H1_B": "Ajustes > Acerca del teléfono > toca 7 veces 'Número de compilación'.\nEn Opciones de desarrollador activa: Depuración USB, Forzar modo escritorio\ny Ventanas de forma libre. (Xiaomi/Vivo: activa Ajustes de seguridad).",
        "H2_T": "▶ 2. Usar en el mismo teléfono (Termux-X11)",
        "H2_B": "• 127.0.0.1: Conecta tu teléfono consigo mismo (0 retraso).\n• 1ª vez: En Depuración inalámbrica > 'Vincular con código', pon Puerto y Clave.\n• Conectar: Escribe el Puerto principal de 5 dígitos y pulsa Conectar.",
        "H3_T": "▶ 3. Wi-Fi 5 GHz vs. 2.4 GHz y USB",
        "H3_B": "• Cable USB: 0 retraso. • Wi-Fi 5 GHz: Fluido (6M–12M); 2.4 GHz: usa 2M–4M.\n• Vincular (Android 11+): usa el Puerto y Código de 'Vincular con código', luego conecta con el Puerto principal.\n• Si tu ADB es antiguo (Linux 32-bit) o falla: conecta USB 1 seg -> Activar TCP/IP (5555) -> desconecta -> Conectar.",
        "H4_T": "▶ 4. Atajos de teclado (MOD = Alt o Super)",
        "H4_B": "• MOD+f: Pantalla completa   • MOD+o: Apagar pantalla móvil\n• MOD+h: Inicio   • MOD+b: Atrás   • MOD+s: Recientes   • MOD+m: Menú",
    },
    "en": {"LBL_APP": "App [Exp]:", "LBL_LANG": "Language:", "TIP_XIAOMI": "Xiaomi/MIUI/Vivo: Enable USB Debugging (Security settings) and reboot.", "M_ADB_VERSION": "ADB < 30.0: adb pair Wi-Fi requires ADB 30+", "HINT_NO_VIRT": "{0}: Virtual Desktop unsupported. Switched to Mirror.", "HINT_XIAOMI": "Xiaomi/Vivo: Enable USB Debugging (Security settings) if mouse fails.", "HINT_OPPO": "OPPO/Realme/OnePlus: Enable Disable permission monitoring in Developer options.", "HINT_HUAWEI": "Huawei/Honor: Enable Allow ADB debugging in charge only mode.", "HINT_TV": "TV Box/Generic: Uncheck Turn screen off if device sleeps.", "HINT_OK": "✓ {0} (Android {1}): Virtual Desktop compatible.", "TIP_INFINIX": "Infinix/Tecno (XOS/HiOS): Enable Force desktop mode and Freeform windows in Developer options.", "M_PAIR_PORT_BAD": "Invalid Pair port (use Pairing port).", "M_ADB_OLD": "Old ADB (no adb pair). Use USB -> Wi-Fi.", "M_PAIR_FAIL": "Pairing failed. Check port/code.", "M_CONN_OK": "Connected to {0}:{1}", "M_CONN_FAIL": "No response. Check port or USB TCP/IP.", "M_WIFI_OK": "✓ Wi-Fi ready at {0}:5555 — Unplug USB cable.", "M_WIFI_FAIL": "Wi-Fi failed. Port closed.", "M_WIFI_OFF_OK": "✓ Wi-Fi closed — Plug in USB cable.", "M_WAIT_SCRCPY": "Detecting scrcpy, wait...", "M_NO_VIRT_GO": "Device (Android Go / <=10) supports Mirror only.", "M_TIP_A14": "Android 14+ tip: On black screen, pick a start App.", "M_STARTING": "Starting scrcpy...", "M_SCRCPY_ERR": "scrcpy error: {0}", "M_LOG_SAVED": "Log saved to {0}", "M_APP_OPEN_FIRST": "Open the app on your phone first and tap ?", 
        "M_DET_APP": "Detecting active app...", "M_APP_OK": "App detected:", "M_APP_NONE": "Open the app on your phone first.", "M_NO_VIRT": "Not available on Android Go / <=10.", "M_PORT_BAD": "Invalid port.", "M_CODE_BAD": "Invalid code (6 digits).", "M_LOCAL_P": "For Localhost enter wireless port (37xxx).",
        "TAB_USB": "● USB", "TAB_WIFI": "◈ Wireless", "TAB_REQ": "✓ Checks", "TAB_HELP": "? Help",
        "W_NONE": " ● DISCONNECTED ", "W_SUB": "Connect via Wi-Fi or on the same phone",
        "W_1ST": "1st time (Pair):", "W_PORT": "Port:", "W_CODE": "Code:", "W_PAIR": "Pair",
        "W_CONN_L": "Connect (IP):", "W_CONN_B": "Connect",
        "W_LOCAL": "◎ Same phone (Termux)", "W_USB_ON": "⇄ Switch to Wi-Fi", "W_USB_OFF": "⇄ Switch back to USB",
        "R_ADB": ("USB Debugging", "Connection between phone and PC"),
        "R_DESK": ("Desktop Mode", "Required for virtual display"),
        "R_FREE": ("Freeform Windows", "Optional: move & resize windows"),
        "R_RESZ": ("Resizable Apps", "Optional: fit apps to desktop"),
        "R_WAIT": "Connect your phone to inspect device requirements.",
        "TH_TITLE": "Proyecto OpenDesk Appearance", "TH_DARK": "☾ Dark Mode (Matte)", "TH_LIGHT": "☀ Light Mode (Nordic)",
        "P_LBL": "Profile:", "P_LITE": "Ultra-Light", "P_QUAL": "Quality", "P_ULTRA": "Ultra", "P_CUST": "Custom",
        "RES_PC": "PC", "RES_DEV": "Phone", "RES_CUST": "Custom...", "M_RES_BAD": "Invalid resolution (e.g. 1280x720).",
        "M_PROF_AUTO": "Auto profile:", "M_PROF_SAVED": "Custom device profile loaded.",
        "B_WAIT": " WAITING ", "B_OK": " ✓ READY ", "B_REQ": " ⚠ REQUIRED ", "B_OPT": " ○ OPTIONAL ", "B_NO": " ✕ UNSUPPORTED ",
        "R_N_WAIT": "Connect a phone via USB or Wi-Fi to inspect settings.",
        "R_N_NO": "This device (Android Go / <=10) only supports Smooth Mirror mode.",
        "R_N_DESK": "Enable 'Force desktop mode' in Developer Options and reboot.",
        "R_N_OK": "meets all requirements for Virtual Desktop.",
        "W_B_LOC": " ✓ SAME PHONE ", "W_D_LOC": "Local connection (0 latency • Termux-X11)",
        "W_B_5G": " ✓ FAST WI-FI (5 GHz) ", "W_D_5G": "Optimal signal (supports smooth 6M–12M)",
        "W_B_24G": " ⚠ BASIC WI-FI (2.4 GHz) ", "W_D_24G": "May lag — lower bitrate to 2M or 4M",
        "W_B_ON": " ● CONNECTED ", "W_D_ON": "Device ready to start",
        "M_LOC": "Localhost: Enter the Wireless Debugging port.", "M_IP_BAD": "Invalid IP address.",
        "M_PAIRING": "Pairing...", "M_PAIRED": "✓ Paired. Enter main port and press Connect.",
        "M_CONN": "Connecting...", "M_OK": "✓ Compatible", "M_NO": "⚠ Incompatible",
        "H1_T": "▶ 1. Enable Desktop Mode (Android)",
        "H1_B": "Settings > About phone > tap 'Build number' 7 times.\nIn Developer Options enable: USB debugging, Force desktop mode\nand Freeform windows. (Xiaomi/Vivo: enable Security settings).",
        "H2_T": "▶ 2. Same-phone mode (Termux-X11)",
        "H2_B": "• 127.0.0.1: Connects your phone to itself (0 lag).\n• 1st time: In Wireless debugging > 'Pair with code', enter Port & Code.\n• Connect: Type the main 5-digit port and press Connect.",
        "H3_T": "▶ 3. Wi-Fi 5 GHz vs. 2.4 GHz & USB",
        "H3_B": "• USB Cable: 0 lag. • 5 GHz Wi-Fi: Smooth (6M–12M); 2.4 GHz: use 2M–4M.\n• Pair (Android 11+): use Port & Code from 'Pair with pairing code', then connect using the main Port.\n• If ADB is old (32-bit Linux) or fails: plug USB 1s -> Enable TCP/IP (5555) -> unplug -> Connect.",
        "H4_T": "▶ 4. Keyboard Shortcuts (MOD = Alt or Super)",
        "H4_B": "• MOD+f: Fullscreen   • MOD+o: Turn phone screen off\n• MOD+h: Home   • MOD+b: Back   • MOD+s: Recents   • MOD+m: Menu",
    },
    "fr": {"LBL_APP": "App [Exp] :", "LBL_LANG": "Langue :", "TIP_XIAOMI": "Xiaomi/MIUI/Vivo : Activez Débogage USB (Paramètres sécurité) et redémarrez.", "M_ADB_VERSION": "ADB < 30.0 : adb pair Wi-Fi nécessite ADB 30+", "HINT_NO_VIRT": "{0} : Bureau virtuel non pris en charge. Basculé en Miroir.", "HINT_XIAOMI": "Xiaomi/Vivo : Activez Débogage USB (Paramètres sécurité) si la souris échoue.", "HINT_OPPO": "OPPO/Realme/OnePlus : Activez Désactiver surveillance permissions (Développeur).", "HINT_HUAWEI": "Huawei/Honor : Activez Débogage ADB en mode charge seule.", "HINT_TV": "TV Box/Générique : Décochez Éteindre écran si mise en veille.", "HINT_OK": "✓ {0} (Android {1}) : Compatible Bureau virtuel.", "TIP_INFINIX": "Infinix/Tecno (XOS/HiOS) : Activez Mode bureau et Fenêtres libres (Développeur).", "M_PAIR_PORT_BAD": "Port Pair invalide (utilisez celui d association).", "M_ADB_OLD": "ADB ancien (sans adb pair). Utilisez USB -> Wi-Fi.", "M_PAIR_FAIL": "Échec association. Vérifiez port/code.", "M_CONN_OK": "Connecté à {0}:{1}", "M_CONN_FAIL": "Pas de réponse. Vérifiez port ou TCP/IP USB.", "M_WIFI_OK": "✓ Wi-Fi prêt sur {0}:5555 — Débranchez le câble USB.", "M_WIFI_FAIL": "Échec Wi-Fi. Port fermé.", "M_WIFI_OFF_OK": "✓ Wi-Fi fermé — Branchez le câble USB.", "M_WAIT_SCRCPY": "Détection de scrcpy, patientez...", "M_NO_VIRT_GO": "Appareil (Android Go / <=10) : Miroir uniquement.", "M_TIP_A14": "Astuce Android 14+ : Si écran noir, choisissez une App.", "M_STARTING": "Démarrage de scrcpy...", "M_SCRCPY_ERR": "Erreur scrcpy : {0}", "M_LOG_SAVED": "Journal enregistré : {0}", "M_APP_OPEN_FIRST": "Ouvrez d abord l app sur le téléphone et appuyez ?", 
        "M_DET_APP": "Détection de l'app active...", "M_APP_OK": "App détectée :", "M_APP_NONE": "Ouvrez d'abord l'app sur le téléphone.", "M_NO_VIRT": "Indisponible sur Android Go / <=10.", "M_PORT_BAD": "Port invalide.", "M_CODE_BAD": "Code invalide (6 chiffres).", "M_LOCAL_P": "Pour Localhost, entrez le port sans fil (37xxx).",
        "TAB_USB": "● USB", "TAB_WIFI": "◈ Sans fil", "TAB_REQ": "✓ Prérequis", "TAB_HELP": "? Aide",
        "W_NONE": " ● HORS LIGNE ", "W_SUB": "Connecter via Wi-Fi ou sur le même téléphone",
        "W_1ST": "1ère fois (Associer):", "W_PORT": "Port:", "W_CODE": "Code:", "W_PAIR": "Associer",
        "W_CONN_L": "Connecter (IP):", "W_CONN_B": "Connecter",
        "W_LOCAL": "◎ Même téléphone (Termux)", "W_USB_ON": "⇄ Activer Wi-Fi par USB", "W_USB_OFF": "⇄ Revenir à l'USB",
        "R_ADB": ("Débogage USB", "Connexion entre téléphone et PC"),
        "R_DESK": ("Mode Bureau", "Obligatoire pour écran virtuel"),
        "R_FREE": ("Fenêtres libres", "Optionnel: déplacer/redimensionner"),
        "R_RESZ": ("Redimensionner", "Optionnel: adapter les apps"),
        "R_WAIT": "Connectez votre téléphone pour vérifier les prérequis.",
        "TH_TITLE": "Apparence de Proyecto OpenDesk", "TH_DARK": "☾ Mode Sombre (Mat)", "TH_LIGHT": "☀ Mode Clair (Nordique)",
        "P_LBL": "Profil :", "P_LITE": "Ultra-Léger", "P_QUAL": "Qualité", "P_ULTRA": "Ultra", "P_CUST": "Personnalisé",
        "RES_PC": "PC", "RES_DEV": "Mobile", "RES_CUST": "Personnalisée...", "M_RES_BAD": "Résolution invalide (ex. 1280x720).",
        "M_PROF_AUTO": "Profil auto :", "M_PROF_SAVED": "Profil personnalisé chargé.",
        "B_WAIT": " EN ATTENTE ", "B_OK": " ✓ PRÊT ", "B_REQ": " ⚠ OBLIGATOIRE ", "B_OPT": " ○ OPTIONNEL ", "B_NO": " ✕ NON SUPPORTÉ ",
        "R_N_WAIT": "Connectez un téléphone par USB ou Wi-Fi pour vérifier.",
        "R_N_NO": "Cet appareil (Android Go / <=10) supporte uniquement le mode Miroir.",
        "R_N_DESK": "Activez 'Forcer le mode bureau' dans Options développeur et redémarrez.",
        "R_N_OK": "remplit tous les prérequis pour le Bureau Virtuel.",
        "W_B_LOC": " ✓ MÊME TÉLÉPHONE ", "W_D_LOC": "Connexion locale (0 latence • Termux-X11)",
        "W_B_5G": " ✓ WI-FI RAPIDE (5 GHz) ", "W_D_5G": "Signal optimal (supporte 6M–12M fluides)",
        "W_B_24G": " ⚠ WI-FI BASIQUE (2.4 GHz) ", "W_D_24G": "Latence possible — baissez à 2M ou 4M",
        "W_B_ON": " ● CONNECTÉ ", "W_D_ON": "Appareil prêt à démarrer",
        "M_LOC": "Localhost : Entrez le port du Débogage sans fil.", "M_IP_BAD": "Adresse IP invalide.",
        "M_PAIRING": "Association...", "M_PAIRED": "✓ Associé. Entrez le port principal et cliquez Connecter.",
        "M_CONN": "Connexion...", "M_OK": "✓ Compatible", "M_NO": "⚠ Non compatible",
        "H1_T": "▶ 1. Activer le Mode Bureau (Android)",
        "H1_B": "Paramètres > À propos > appuyez 7 fois sur 'Numéro de build'.\nDans Options développeur activez : Débogage USB, Forcer mode bureau\net Fenêtres libres. (Xiaomi/Vivo : activez Paramètres de sécurité).",
        "H2_T": "▶ 2. Sur le même téléphone (Termux-X11)",
        "H2_B": "• 127.0.0.1 : Connecte le téléphone à lui-même (0 latence).\n• 1ère fois : Débogage sans fil > 'Associer avec code', entrez Port et Code.\n• Connecter : Saisissez le port principal à 5 chiffres et Connecter.",
        "H3_T": "▶ 3. Wi-Fi 5 GHz vs 2.4 GHz et USB",
        "H3_B": "• Câble USB : 0 latence. • Wi-Fi 5 GHz : Fluide (6M–12M) ; 2.4 GHz : 2M–4M.\n• Associer (Android 11+) : utilisez le Port/Code d'association, puis connectez via le Port principal.\n• Si ADB est ancien (Linux 32 bits) : branchez USB 1s -> Activer TCP/IP (5555) -> débranchez -> Connecter.",
        "H4_T": "▶ 4. Raccourcis clavier (MOD = Alt ou Super)",
        "H4_B": "• MOD+f : Plein écran   • MOD+o : Éteindre écran mobile\n• MOD+h : Accueil   • MOD+b : Retour   • MOD+s : Récents   • MOD+m : Menu",
    },
    "ru": {"LBL_APP": "Прил. [Exp]:", "LBL_LANG": "Язык:", "TIP_XIAOMI": "Xiaomi/MIUI/Vivo: Включите Отладка по USB (Настройки безопасности) и перезагрузите.", "M_ADB_VERSION": "ADB < 30.0: adb pair Wi-Fi требует ADB 30+", "HINT_NO_VIRT": "{0}: Виртуальный стол не поддерживается. Включено Зеркало.", "HINT_XIAOMI": "Xiaomi/Vivo: Включите Отладку по USB (Настройки безопасности) для мыши.", "HINT_OPPO": "OPPO/Realme/OnePlus: Включите Отключить контроль разрешений (Для разработчиков).", "HINT_HUAWEI": "Huawei/Honor: Включите Отладку ADB в режиме только зарядка.", "HINT_TV": "ТВ-бокс: Снимите Выключать экран, если устройство засыпает.", "HINT_OK": "✓ {0} (Android {1}): Поддерживает виртуальный стол.", "TIP_INFINIX": "Infinix/Tecno (XOS/HiOS): Включите Режим рабочего стола и Свободные окна.", "M_PAIR_PORT_BAD": "Неверный порт Pair (нужен порт подключения).", "M_ADB_OLD": "Старый ADB (нет adb pair). Используйте USB -> Wi-Fi.", "M_PAIR_FAIL": "Ошибка сопряжения. Проверьте порт/код.", "M_CONN_OK": "Подключено к {0}:{1}", "M_CONN_FAIL": "Нет ответа. Проверьте порт или TCP/IP по USB.", "M_WIFI_OK": "✓ Wi-Fi готов на {0}:5555 — Отключите кабель USB.", "M_WIFI_FAIL": "Ошибка Wi-Fi. Порт закрыт.", "M_WIFI_OFF_OK": "✓ Wi-Fi отключён — Подключите кабель USB.", "M_WAIT_SCRCPY": "Поиск scrcpy, подождите...", "M_NO_VIRT_GO": "Устройство (Android Go / <=10): только Зеркало.", "M_TIP_A14": "Совет Android 14+: при чёрном экране выберите App.", "M_STARTING": "Запуск scrcpy...", "M_SCRCPY_ERR": "Ошибка scrcpy: {0}", "M_LOG_SAVED": "Лог сохранён: {0}", "M_APP_OPEN_FIRST": "Сначала откройте приложение на телефоне и нажмите ?", 
        "M_DET_APP": "Поиск активного приложения...", "M_APP_OK": "Найдено:", "M_APP_NONE": "Сначала откройте приложение на телефоне.", "M_NO_VIRT": "Недоступно на Android Go / <=10.", "M_PORT_BAD": "Неверный порт.", "M_CODE_BAD": "Неверный код (6 цифр).", "M_LOCAL_P": "Для Localhost введите порт отладки (37xxx).",
        "TAB_USB": "● USB", "TAB_WIFI": "◈ Сеть", "TAB_REQ": "✓ Проверка", "TAB_HELP": "? Помощь",
        "W_NONE": " ● НЕТ СВЯЗИ ", "W_SUB": "Подключение по Wi-Fi или на одном телефоне",
        "W_1ST": "1-й раз (Связь):", "W_PORT": "Порт:", "W_CODE": "Код:", "W_PAIR": "Связать",
        "W_CONN_L": "Подкл. (IP):", "W_CONN_B": "Подкл.",
        "W_LOCAL": "◎ Этот же телефон (Termux)", "W_USB_ON": "⇄ Вкл. Wi-Fi через USB", "W_USB_OFF": "⇄ Вернуться на USB",
        "R_ADB": ("Отладка по USB", "Связь между телефоном и ПК"),
        "R_DESK": ("Режим рабочего стола", "Обязательно для виртуал. экрана"),
        "R_FREE": ("Свободные окна", "Опционально: размер и перемещение"),
        "R_RESZ": ("Изменение размера", "Опционально: адаптация окон"),
        "R_WAIT": "Подключите телефон для проверки параметров.",
        "TH_TITLE": "Оформление Proyecto OpenDesk", "TH_DARK": "☾ Тёмная тема", "TH_LIGHT": "☀ Светлая тема",
        "P_LBL": "Профиль:", "P_LITE": "Ультра-лёгкий", "P_QUAL": "Качество", "P_ULTRA": "Ультра", "P_CUST": "Свой",
        "RES_PC": "ПК", "RES_DEV": "Телефон", "RES_CUST": "Своё...", "M_RES_BAD": "Неверное разрешение (напр. 1280x720).",
        "M_PROF_AUTO": "Автопрофиль:", "M_PROF_SAVED": "Загружен свой профиль.",
        "B_WAIT": " ОЖИДАНИЕ ", "B_OK": " ✓ ГОТОВО ", "B_REQ": " ⚠ ОБЯЗАТЕЛЬНО ", "B_OPT": " ○ ОПЦИЯ ", "B_NO": " ✕ НЕТ ПОДДЕРЖКИ ",
        "R_N_WAIT": "Подключите телефон по USB или Wi-Fi для проверки.",
        "R_N_NO": "Это устройство (Android Go / <=10) поддерживает только Зеркало.",
        "R_N_DESK": "Включите 'Принудительный режим ПК' для разработчиков и перезагрузите.",
        "R_N_OK": "подходит для Режима рабочего стола.",
        "W_B_LOC": " ✓ ЭТОТ ТЕЛЕФОН ", "W_D_LOC": "Локально (0 задержки • Termux-X11)",
        "W_B_5G": " ✓ БЫСТРЫЙ WI-FI (5 ГГц) ", "W_D_5G": "Отличный сигнал (плавно 6M–12M)",
        "W_B_24G": " ⚠ БАЗОВЫЙ WI-FI (2.4 ГГц) ", "W_D_24G": "Возможны задержки — снизьте до 2M/4M",
        "W_B_ON": " ● ПОДКЛЮЧЕНО ", "W_D_ON": "Устройство готово к запуску",
        "M_LOC": "Localhost: Введите порт беспроводной отладки.", "M_IP_BAD": "Неверный IP-адрес.",
        "M_PAIRING": "Связывание...", "M_PAIRED": "✓ Связано. Введите основной порт и нажмите Подкл.",
        "M_CONN": "Подключение...", "M_OK": "✓ Совместимо", "M_NO": "⚠ Несовместимо",
        "H1_T": "▶ 1. Включить Режим рабочего стола (Android)",
        "H1_B": "Настройки > О телефоне > нажмите 7 раз 'Номер сборки'.\nДля разработчиков включите: Отладка по USB, Режим рабочего стола\nи Свободные окна. (Xiaomi/Vivo: Отладка USB - Настройки безопасности).",
        "H2_T": "▶ 2. На одном телефоне (Termux-X11)",
        "H2_B": "• 127.0.0.1: Подключает телефон к самому себе (0 задержки).\n• 1-й раз: Беспроводная отладка > 'Подключить по коду' (Порт и Код).\n• Подкл.: Введите основной 5-значный порт и нажмите Подкл.",
        "H3_T": "▶ 3. Wi-Fi 5 ГГц против 2.4 ГГц и USB",
        "H3_B": "• Кабель USB: 0 задержки. • Wi-Fi 5 ГГц: 6M–12M; 2.4 ГГц: 2M–4M.\n• Привязка (Android 11+): введите порт и код привязки, затем подключитесь по основному порту.\n• Если ADB старый (Linux 32-bit): подключите USB на 1с -> Включить TCP/IP (5555) -> отключите -> Подключить.",
        "H4_T": "▶ 4. Горячие клавиши (MOD = Alt или Super)",
        "H4_B": "• MOD+f: Полный экран   • MOD+o: Выкл. экран телефона\n• MOD+h: Домой   • MOD+b: Назад   • MOD+s: Недавние   • MOD+m: Меню",
    },
    "it": {"LBL_APP": "App [Exp]:", "LBL_LANG": "Lingua:", "TIP_XIAOMI": "Xiaomi/MIUI/Vivo: Attiva Debug USB (Impostazioni sicurezza) e riavvia.", "M_ADB_VERSION": "ADB < 30.0: adb pair Wi-Fi richiede ADB 30+", "HINT_NO_VIRT": "{0}: Desktop virtuale non supportato. Passato a Specchio.", "HINT_XIAOMI": "Xiaomi/Vivo: Attiva Debug USB (Impostazioni sicurezza) se il mouse non va.", "HINT_OPPO": "OPPO/Realme/OnePlus: Attiva Disattiva monitoraggio permessi (Sviluppatore).", "HINT_HUAWEI": "Huawei/Honor: Attiva Debug ADB in modalità solo carica.", "HINT_TV": "TV Box/Generico: Deseleziona Spegni schermo se va in sospensione.", "HINT_OK": "✓ {0} (Android {1}): Compatibile con Desktop virtuale.", "TIP_INFINIX": "Infinix/Tecno (XOS/HiOS): Attiva Forza modalità desktop e Finestre libere.", "M_PAIR_PORT_BAD": "Porta Pair non valida (usa quella di Associa).", "M_ADB_OLD": "ADB vecchio (senza adb pair). Usa USB -> Wi-Fi.", "M_PAIR_FAIL": "Associazione fallita. Controlla porta/codice.", "M_CONN_OK": "Connesso a {0}:{1}", "M_CONN_FAIL": "Nessuna risposta. Controlla porta o TCP/IP USB.", "M_WIFI_OK": "✓ Wi-Fi pronto su {0}:5555 — Scollega il cavo USB.", "M_WIFI_FAIL": "Wi-Fi fallito. Porta chiusa.", "M_WIFI_OFF_OK": "✓ Wi-Fi chiuso — Collega il cavo USB.", "M_WAIT_SCRCPY": "Rilevamento scrcpy, attendi...", "M_NO_VIRT_GO": "Dispositivo (Android Go / <=10): solo Specchio.", "M_TIP_A14": "Consiglio Android 14+: se schermo nero, scegli un App.", "M_STARTING": "Avvio di scrcpy...", "M_SCRCPY_ERR": "Errore scrcpy: {0}", "M_LOG_SAVED": "Log salvato in {0}", "M_APP_OPEN_FIRST": "Apri prima l app sul telefono e premi ?", 
        "M_DET_APP": "Rilevamento app aperta...", "M_APP_OK": "App rilevata:", "M_APP_NONE": "Apri prima l'app sul telefono.", "M_NO_VIRT": "Non disponibile su Android Go / <=10.", "M_PORT_BAD": "Porta non valida.", "M_CODE_BAD": "Codice non valido (6 cifre).", "M_LOCAL_P": "Per Localhost inserisci la porta wireless (37xxx).",
        "TAB_USB": "● USB", "TAB_WIFI": "◈ Wireless", "TAB_REQ": "✓ Requisiti", "TAB_HELP": "? Aiuto",
        "W_NONE": " ● NON CONNESSO ", "W_SUB": "Connetti via Wi-Fi o sullo stesso telefono",
        "W_1ST": "1ª volta (Associa):", "W_PORT": "Porta:", "W_CODE": "Codice:", "W_PAIR": "Associa",
        "W_CONN_L": "Connetti (IP):", "W_CONN_B": "Connetti",
        "W_LOCAL": "◎ Stesso telefono (Termux)", "W_USB_ON": "⇄ Attiva Wi-Fi da USB", "W_USB_OFF": "⇄ Torna a cavo USB",
        "R_ADB": ("Debug USB", "Connessione tra telefono e PC"),
        "R_DESK": ("Modalità Desktop", "Obbligatoria per schermo virtuale"),
        "R_FREE": ("Finestre libere", "Opzionale: sposta/ridimensiona app"),
        "R_RESZ": ("Ridimensiona app", "Opzionale: adatta app al desktop"),
        "R_WAIT": "Collega il telefono per verificare i requisiti.",
        "TH_TITLE": "Aspetto di Proyecto OpenDesk", "TH_DARK": "☾ Tema Scuro (Opaco)", "TH_LIGHT": "☀ Tema Chiaro (Nordico)",
        "P_LBL": "Profilo:", "P_LITE": "Ultra-Leggero", "P_QUAL": "Qualità", "P_ULTRA": "Ultra", "P_CUST": "Personalizzato",
        "RES_PC": "PC", "RES_DEV": "Telefono", "RES_CUST": "Personalizzata...", "M_RES_BAD": "Risoluzione non valida (es. 1280x720).",
        "M_PROF_AUTO": "Profilo auto:", "M_PROF_SAVED": "Profilo personalizzato caricato.",
        "B_WAIT": " IN ATTESA ", "B_OK": " ✓ PRONTO ", "B_REQ": " ⚠ OBBLIGATORIO ", "B_OPT": " ○ OPZIONALE ", "B_NO": " ✕ NON SUPPORTATO ",
        "R_N_WAIT": "Collega un telefono via USB o Wi-Fi per verificare i parametri.",
        "R_N_NO": "Questo dispositivo (Android Go / <=10) supporta solo Mirroring Fluido.",
        "R_N_DESK": "Attiva 'Forza modalità desktop' in Opzioni sviluppatore e riavvia.",
        "R_N_OK": "soddisfa tutti i requisiti per il Desktop Virtuale.",
        "W_B_LOC": " ✓ STESSO TELEFONO ", "W_D_LOC": "Connessione locale (0 ritardo • Termux-X11)",
        "W_B_5G": " ✓ WI-FI VELOCE (5 GHz) ", "W_D_5G": "Segnale ottimale (supporta 6M–12M fluidi)",
        "W_B_24G": " ⚠ WI-FI BASE (2.4 GHz) ", "W_D_24G": "Possibile ritardo — usa 2M o 4M",
        "W_B_ON": " ● CONNESSO ", "W_D_ON": "Dispositivo pronto per avviare",
        "M_LOC": "Localhost: Inserisci la porta del Debug wireless.", "M_IP_BAD": "Indirizzo IP non valido.",
        "M_PAIRING": "Associazione...", "M_PAIRED": "✓ Associato. Inserisci la porta principale e premi Connetti.",
        "M_CONN": "Connessione...", "M_OK": "✓ Compatibile", "M_NO": "⚠ Non compatibile",
        "H1_T": "▶ 1. Attivare Modalità Desktop (Android)",
        "H1_B": "Impostazioni > Info telefono > tocca 7 volte 'Numero build'.\nIn Opzioni sviluppatore attiva: Debug USB, Forza modalità desktop\ne Finestre libere. (Xiaomi/Vivo: attiva Impostazioni di sicurezza).",
        "H2_T": "▶ 2. Sullo stesso telefono (Termux-X11)",
        "H2_B": "• 127.0.0.1: Collega il telefono a se stesso (0 ritardo).\n• 1ª volta: Debug wireless > 'Associa con codice', inserisci Porta e Codice.\n• Connetti: Scrivi la porta principale a 5 cifre e premi Connetti.",
        "H3_T": "▶ 3. Wi-Fi 5 GHz vs 2.4 GHz e USB",
        "H3_B": "• Cavo USB: 0 ritardo. • Wi-Fi 5 GHz: Fluido (6M–12M); 2.4 GHz: usa 2M–4M.\n• Associa (Android 11+): usa Porta e Codice di associazione, poi connetti con la Porta principale.\n• Se ADB è vecchio (Linux 32-bit): collega USB 1s -> Attiva TCP/IP (5555) -> scollega -> Connetti.",
        "H4_T": "▶ 4. Scorciatoie tastiera (MOD = Alt o Super)",
        "H4_B": "• MOD+f: Schermo intero   • MOD+o: Spegni schermo mobile\n• MOD+h: Home   • MOD+b: Indietro   • MOD+s: Recenti   • MOD+m: Menu",
    },
}

EMBED_LANG = {"es": {"T_TITLE": "Proyecto OpenDesk $VERSION", "T_TAB1": "Conexión", "T_TAB2": "Avanzado", "T_TAB3": "Atajos y Ayuda", "T_CONN": "CONECTADO", "T_DISC": "DESCONECTADO", "T_UNAUTH": "Acepta «Depuración USB» en el teléfono", "T_OFFLINE": "Sin respuesta: reconecta el cable", "T_NOPERM": "Sin permisos USB (revisa udev / plugdev)", "T_PLUG": "Conecta tu teléfono mediante cable USB", "T_MODE": "Modo de Pantalla", "T_M_VIRT": "Escritorio Virtual (Android 13+)", "T_M_MIRR": "Espejo Fluido (Android 12- / Go)", "T_RES": "Resolución", "T_DPI": "Escala (DPI)", "T_MBPS": "Nitidez (Mbps)", "T_FPS": "FPS Máximos", "T_CODEC": "Códec de Video", "T_MOUSE": "Control del Mouse", "T_RENDER": "Motor Gráfico", "T_SCR_OFF": "Apagar pantalla del teléfono", "T_AUDIO": "Transmitir audio", "T_FULL": "Iniciar en pantalla completa", "T_BTN_EXIT": "Salir", "T_BTN_WIFI": "Modo Wi-Fi", "T_BTN_USB": "Volver a USB", "T_BTN_START": "Iniciar", "T_HELP": "<b>Atajos de teclado durante la sesión:</b>\n\n• <b>Alt + F</b> : Pantalla completa\n• <b>Alt + H</b> : Botón Inicio (Home)\n• <b>Alt + B</b> : Botón Atrás (Back)\n• <b>Alt + S</b> : Aplicaciones recientes\n• <b>Alt</b> (toque) : Liberar cursor del mouse\n\n<small>Impulsado por scrcpy • Optimizado para Linux de bajos recursos</small>", "M_NO_USB": "Conecta el teléfono por USB primero.", "M_NO_IP": "Sin IP Wi-Fi detectada en el teléfono.", "M_WIFI_FAIL": "No se pudo activar ADB por Wi-Fi.", "M_WIFI_OK": "Wi-Fi listo en %s:5555. Ya puedes quitar el cable.", "M_WIFI_CLOSED": "Falló la conexión Wi-Fi. Puerto 5555 cerrado.", "M_WIFI_REBOOT": "Falló Wi-Fi. Reinicia el teléfono para cerrar puerto 5555.", "M_USB_OK": "Modo Wi-Fi desactivado. Puerto cerrado.", "M_USB_WARN": "No se pudo cerrar el puerto. Reinicia el teléfono.", "M_NO_DEV": "Conecta el teléfono primero.", "M_NO_V3": "Escritorio Virtual requiere scrcpy 3.0+. Cambia a Espejo Fluido.", "M_LOST": "Se perdió la conexión. Revisa el cable o el Wi-Fi.", "M_ERR_TITLE": "Error de Transmisión", "M_ERR_BODY": "scrcpy se detuvo con un error (Código %s)."}, "en": {"T_TITLE": "OpenDesk $VERSION", "T_TAB1": "Connection", "T_TAB2": "Advanced", "T_TAB3": "Shortcuts & Help", "T_CONN": "CONNECTED", "T_DISC": "DISCONNECTED", "T_UNAUTH": "Accept 'Allow USB debugging' on your phone", "T_OFFLINE": "No response: reconnect USB cable", "T_NOPERM": "No USB permissions (check udev / plugdev)", "T_PLUG": "Connect your phone via USB cable", "T_MODE": "Screen Mode", "T_M_VIRT": "Virtual Desktop (Android 13+)", "T_M_MIRR": "Smooth Mirror (Android 12- / Go)", "T_RES": "Resolution", "T_DPI": "Scale (DPI)", "T_MBPS": "Bitrate (Mbps)", "T_FPS": "Max FPS", "T_CODEC": "Video Codec", "T_MOUSE": "Mouse Control", "T_RENDER": "Graphics Driver", "T_SCR_OFF": "Turn off phone screen", "T_AUDIO": "Forward audio", "T_FULL": "Start in fullscreen", "T_BTN_EXIT": "Exit", "T_BTN_WIFI": "Wi-Fi Mode", "T_BTN_USB": "Back to USB", "T_BTN_START": "Start", "T_HELP": "<b>Keyboard Shortcuts during session:</b>\n\n• <b>Alt + F</b> : Toggle fullscreen\n• <b>Alt + H</b> : Home button\n• <b>Alt + B</b> : Back button\n• <b>Alt + S</b> : App switcher\n• <b>Alt</b> (tap) : Release mouse cursor\n\n<small>Powered by scrcpy • Designed for low-resource Linux</small>", "M_NO_USB": "Connect phone via USB first.", "M_NO_IP": "No Wi-Fi IP detected on phone.", "M_WIFI_FAIL": "Failed to enable ADB over Wi-Fi.", "M_WIFI_OK": "Wi-Fi ready at %s:5555. You can unplug USB.", "M_WIFI_CLOSED": "Wi-Fi failed. Port 5555 closed.", "M_WIFI_REBOOT": "Wi-Fi failed. Reboot phone to close port 5555.", "M_USB_OK": "Wi-Fi mode disabled. Port closed.", "M_USB_WARN": "Could not close port. Reboot phone.", "M_NO_DEV": "Connect your phone first.", "M_NO_V3": "Virtual Desktop requires scrcpy 3.0+. Switch to Smooth Mirror.", "M_LOST": "Connection lost. Check USB cable or Wi-Fi.", "M_ERR_TITLE": "Transmission Error", "M_ERR_BODY": "scrcpy stopped with an error (Code %s)."}, "fr": {"T_TITLE": "OpenDesk $VERSION", "T_TAB1": "Connexion", "T_TAB2": "Avancé", "T_TAB3": "Raccourcis & Aide", "T_CONN": "CONNECTÉ", "T_DISC": "DÉCONNECTÉ", "T_UNAUTH": "Acceptez « Débogage USB » sur le téléphone", "T_OFFLINE": "Aucune réponse : rebranchez le câble", "T_NOPERM": "Permissions USB manquantes (udev / plugdev)", "T_PLUG": "Branchez votre téléphone par câble USB", "T_MODE": "Mode d'écran", "T_M_VIRT": "Bureau Virtuel (Android 13+)", "T_M_MIRR": "Miroir Fluide (Android 12- / Go)", "T_RES": "Résolution", "T_DPI": "Échelle (DPI)", "T_MBPS": "Débit (Mbps)", "T_FPS": "FPS Max", "T_CODEC": "Codec Vidéo", "T_MOUSE": "Contrôle Souris", "T_RENDER": "Moteur Graphique", "T_SCR_OFF": "Éteindre l'écran du téléphone", "T_AUDIO": "Transmettre l'audio", "T_FULL": "Démarrer en plein écran", "T_BTN_EXIT": "Quitter", "T_BTN_WIFI": "Mode Wi-Fi", "T_BTN_USB": "Retour USB", "T_BTN_START": "Démarrer", "T_HELP": "<b>Raccourcis clavier pendant la session :</b>\n\n• <b>Alt + F</b> : Plein écran\n• <b>Alt + H</b> : Accueil\n• <b>Alt + B</b> : Retour\n• <b>Alt + S</b> : Applications récentes\n• <b>Alt</b> (clic) : Libérer la souris\n\n<small>Propulsé par scrcpy • Optimisé pour Linux léger</small>", "M_NO_USB": "Branchez d'abord le téléphone en USB.", "M_NO_IP": "Aucune IP Wi-Fi détectée sur le téléphone.", "M_WIFI_FAIL": "Impossible d'activer ADB en Wi-Fi.", "M_WIFI_OK": "Wi-Fi prêt sur %s:5555. Débranchez le câble.", "M_WIFI_CLOSED": "Échec Wi-Fi. Port 5555 fermé.", "M_WIFI_REBOOT": "Échec Wi-Fi. Redémarrez le téléphone.", "M_USB_OK": "Mode Wi-Fi désactivé. Port fermé.", "M_USB_WARN": "Port encore ouvert. Redémarrez le téléphone.", "M_NO_DEV": "Connectez d'abord votre téléphone.", "M_NO_V3": "Bureau Virtuel requiert scrcpy 3.0+. Utilisez Miroir Fluide.", "M_LOST": "Connexion perdue. Vérifiez le câble ou le Wi-Fi.", "M_ERR_TITLE": "Erreur de Transmission", "M_ERR_BODY": "scrcpy s'est arrêté avec une erreur (Code %s)."}, "ru": {"T_TITLE": "OpenDesk $VERSION", "T_TAB1": "Подключение", "T_TAB2": "Дополнительно", "T_TAB3": "Горячие клавиши", "T_CONN": "ПОДКЛЮЧЕНО", "T_DISC": "ОТКЛЮЧЕНО", "T_UNAUTH": "Разрешите «Отладку по USB» на телефоне", "T_OFFLINE": "Нет ответа: переподключите кабель", "T_NOPERM": "Нет прав USB (проверьте udev / plugdev)", "T_PLUG": "Подключите телефон через USB-кабель", "T_MODE": "Режим экрана", "T_M_VIRT": "Виртуальный стол (Android 13+)", "T_M_MIRR": "Плавный повтор (Android 12- / Go)", "T_RES": "Разрешение", "T_DPI": "Масштаб (DPI)", "T_MBPS": "Битрейт (Mbps)", "T_FPS": "Макс. FPS", "T_CODEC": "Видеокодек", "T_MOUSE": "Управление мышью", "T_RENDER": "Рендеринг", "T_SCR_OFF": "Выключить экран телефона", "T_AUDIO": "Передавать звук", "T_FULL": "На весь экран", "T_BTN_EXIT": "Выход", "T_BTN_WIFI": "Режим Wi-Fi", "T_BTN_USB": "Вернуть USB", "T_BTN_START": "Запуск", "T_HELP": "<b>Горячие клавиши во время сеанса:</b>\n\n• <b>Alt + F</b> : Полный экран\n• <b>Alt + H</b> : Домой\n• <b>Alt + B</b> : Назад\n• <b>Alt + S</b> : Список приложений\n• <b>Alt</b> (нажатие) : Освободить курсор\n\n<small>На базе scrcpy • Для слабых ПК на Linux</small>", "M_NO_USB": "Сначала подключите телефон по USB.", "M_NO_IP": "Wi-Fi IP не найден на телефоне.", "M_WIFI_FAIL": "Не удалось включить ADB по Wi-Fi.", "M_WIFI_OK": "Wi-Fi готов: %s:5555. Можно отключить кабель.", "M_WIFI_CLOSED": "Ошибка Wi-Fi. Порт 5555 закрыт.", "M_WIFI_REBOOT": "Ошибка Wi-Fi. Перезагрузите телефон.", "M_USB_OK": "Режим Wi-Fi отключен. Порт закрыт.", "M_USB_WARN": "Не удалось закрыть порт. Перезагрузите телефон.", "M_NO_DEV": "Сначала подключите телефон.", "M_NO_V3": "Нужен scrcpy 3.0+. Выберите Плавный повтор.", "M_LOST": "Соединение потеряно. Проверьте кабель или Wi-Fi.", "M_ERR_TITLE": "Ошибка трансляции", "M_ERR_BODY": "scrcpy завершился с ошибкой (Код %s)."}, "it": {"T_TITLE": "OpenDesk $VERSION", "T_TAB1": "Connessione", "T_TAB2": "Avanzate", "T_TAB3": "Scorciatoie & Aiuto", "T_CONN": "CONNESSO", "T_DISC": "DISCONNESSO", "T_UNAUTH": "Accetta «Debug USB» sul telefono", "T_OFFLINE": "Nessuna risposta: ricollega il cavo", "T_NOPERM": "Permessi USB mancanti (udev / plugdev)", "T_PLUG": "Collega il telefono tramite cavo USB", "T_MODE": "Modalità Schermo", "T_M_VIRT": "Desktop Virtuale (Android 13+)", "T_M_MIRR": "Mirror Fluido (Android 12- / Go)", "T_RES": "Risoluzione", "T_DPI": "Scala (DPI)", "T_MBPS": "Bitrate (Mbps)", "T_FPS": "FPS Max", "T_CODEC": "Codec Video", "T_MOUSE": "Controllo Mouse", "T_RENDER": "Motore Grafico", "T_SCR_OFF": "Spegni schermo telefono", "T_AUDIO": "Trasmetti audio", "T_FULL": "Avvia a schermo intero", "T_BTN_EXIT": "Esci", "T_BTN_WIFI": "Modalità Wi-Fi", "T_BTN_USB": "Torna a USB", "T_BTN_START": "Avvia", "T_HELP": "<b>Scorciatoie da tastiera nella sessione:</b>\n\n• <b>Alt + F</b> : Schermo intero\n• <b>Alt + H</b> : Home\n• <b>Alt + B</b> : Indietro\n• <b>Alt + S</b> : App recenti\n• <b>Alt</b> (tocco) : Rilascia cursore mouse\n\n<small>Basato su scrcpy • Ottimizzato per Linux leggero</small>", "M_NO_USB": "Collega prima il telefono via USB.", "M_NO_IP": "Nessun IP Wi-Fi rilevato sul telefono.", "M_WIFI_FAIL": "Impossibile attivare ADB su Wi-Fi.", "M_WIFI_OK": "Wi-Fi pronto su %s:5555. Puoi scollegare il cavo.", "M_WIFI_CLOSED": "Connessione Wi-Fi fallita. Porta 5555 chiusa.", "M_WIFI_REBOOT": "Wi-Fi fallito. Riavvia il telefono.", "M_USB_OK": "Modalità Wi-Fi disattivata. Porta chiusa.", "M_USB_WARN": "Porta ancora aperta. Riavvia il telefono.", "M_NO_DEV": "Collega prima il telefono.", "M_NO_V3": "Desktop Virtuale richiede scrcpy 3.0+. Usa Mirror Fluido.", "M_LOST": "Connessione persa. Controlla cavo o Wi-Fi.", "M_ERR_TITLE": "Errore di Trasmissione", "M_ERR_BODY": "scrcpy si è interrotto con un errore (Codice %s)."}}

def load_lang(code):
    tr = dict(EMBED_LANG.get(code, EMBED_LANG["es"]))
    path = os.path.join(LANG_DIR, f"{code}.sh")
    if not os.path.isfile(path): path = os.path.join(LANG_DIR, "es.sh")
    if os.path.isfile(path):
        with open(path, "r", encoding="utf-8", errors="ignore") as f: txt = f.read()
        for m in re.finditer(r'([A-Z0-9_]+)="((?:\\.|[^"\\])*)"', txt):
            tr[m.group(1)] = m.group(2).replace("$VERSION", VERSION).replace("\\n", "\n")
    return tr

def run_cmd(cmd, timeout=3):
    try:
        r = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=timeout)
        return r.returncode, r.stdout.strip(), r.stderr.strip()
    except Exception as e:
        return -1, "", str(e)

class OpenDeskApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.lock = threading.RLock()
        self.proc = None
        self.stay_restore = None
        self._mode_key = 'virtual'
        self._bar_sig = None
        self._closing = False
        self._track_proc = None
        self.ver_ready = False
        self._q = queue.Queue()
        self.geometry("480x350")
        self.resizable(False, False)

        sw, sh = max(640, self.winfo_screenwidth()), max(480, self.winfo_screenheight())
        self.res_pc, self.dev_res = f"{sw}x{sh}", ""
        self.pc_low_ram = False
        try:
            with open("/proc/meminfo", "r") as mf:
                m = re.search(r"MemTotal:\s+(\d+)", mf.read())
                if m and int(m.group(1)) <= 2300000: self.pc_low_ram = True
        except Exception: pass
        self.scrcpy_ver, self.scrcpy_raw = 300, "..."
        self.dev_id, self.dev_state, self.dev_info = "", "none", ""
        self.dev_sdk, self.dev_rel, self.dev_hint = 0, "", ""
        self.dev_checks = {"desk": None, "free": None, "resize": None, "brand_tip": ""}
        self.wifi_band, self.wifi_freq, self.wifi_speed = "", 0, 0
        self.is_wifi, self.busy, self.toast_until = False, False, 0.0
        self.last_error = "Sin errores."

        self.cfg = {
            "LANG_CODE": "es", "THEME": "dark", "SAVED_MODO": "virtual",
            "SAVED_APP": "Ninguna (Escritorio vacío)", "SAVED_RES": "1024x600",
            "SAVED_DPI": "210", "SAVED_MBPS": "4M", "SAVED_FPS": "60",
            "SAVED_CODEC": "h264", "SAVED_MOUSE": "uhid", "SAVED_RENDER": "opengles2",
            "SCRCPY_PROFILE": "Auto", "SAVED_SCREEN_OFF": True,
            "SAVED_AUDIO": False, "SAVED_FULLSCREEN": True,
            "LAST_WIFI_IP": "", "PERF_MODE": "auto", "DEVICE_PROFILES": {},
        }
        self.load_config()
        self.tr = load_lang(self.cfg["LANG_CODE"])
        self.build_ui()
        self.apply_theme()
        self.apply_lang()
        self.protocol("WM_DELETE_WINDOW", self.on_close)
        self.after(100, self._pump)
        threading.Thread(target=self.monitor_loop, daemon=True).start()

    def load_config(self):
        defaults = dict(self.cfg)
        loaded = {}
        migrated = False
        if os.path.isfile(CONFIG_FILE):
            try:
                with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                    data = json.load(f)
                if isinstance(data, dict):
                    loaded = data
            except Exception: pass
        elif os.path.isfile(LEGACY_CONF_FILE):
            try:
                with open(LEGACY_CONF_FILE, "r", encoding="utf-8", errors="ignore") as f:
                    for line in f:
                        if "=" in line and not line.startswith("#"):
                            k, v = line.strip().split("=", 1)
                            v = v.strip().strip('"')
                            loaded[k] = (v == "TRUE") if k in _CFG_BOOLS else v
                migrated = True
            except Exception: pass

        for k in defaults:
            if k not in loaded: continue
            val = loaded[k]
            if k in _CFG_ALLOWED and val not in _CFG_ALLOWED[k]: continue
            if k in _CFG_REGEX and val != "" and not _CFG_REGEX[k].match(str(val)): continue
            if k == "LAST_WIFI_IP" and val != "" and not all(0 <= int(x) <= 255 for x in str(val).split(".")): continue
            if k in _CFG_BOOLS and not isinstance(val, bool): continue
            if k == "DEVICE_PROFILES" and not isinstance(val, dict): continue
            if k == "SAVED_APP" and (not isinstance(val, str) or (val not in APPS_CATALOG and not re.fullmatch(r"[a-zA-Z0-9._-]+", val))): continue
            self.cfg[k] = val

        self._mode_key = self.cfg["SAVED_MODO"]
        if migrated:
            self._write_config_file()

    def _write_config_file(self):
        try:
            os.makedirs(CONFIG_DIR, mode=0o700, exist_ok=True)
            try: os.chmod(CONFIG_DIR, 0o700)
            except Exception: pass
            fd, tmp = tempfile.mkstemp(dir=CONFIG_DIR, prefix=".od_", suffix=".tmp")
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(copy.deepcopy(self.cfg), f, indent=2, ensure_ascii=False)
            os.chmod(tmp, 0o600)
            os.replace(tmp, CONFIG_FILE)
        except Exception:
            if "tmp" in locals() and os.path.exists(tmp):
                try: os.remove(tmp)
                except OSError: pass

    def save_config(self):
        if threading.current_thread() is not threading.main_thread(): return
        self.cfg["LANG_CODE"] = LANG_MAP.get(self.var_lang.get(), "es")
        self.cfg["SAVED_APP"] = self.var_app.get()
        self.cfg["SAVED_RES"] = self.var_res.get()
        self.cfg["SAVED_DPI"] = self.var_dpi.get()
        self.cfg["SAVED_MBPS"] = self.var_mbps.get()
        self.cfg["SAVED_FPS"] = self.var_fps.get()
        self.cfg["SAVED_CODEC"] = self.var_codec.get()
        self.cfg["SAVED_MOUSE"] = self.var_mouse.get()
        self.cfg["SAVED_RENDER"] = self.var_render.get()
        self.cfg["SCRCPY_PROFILE"] = self.var_prof.get()
        self.cfg["SAVED_SCREEN_OFF"] = bool(self.var_scroff.get())
        self.cfg["SAVED_AUDIO"] = bool(self.var_audio.get())
        self.cfg["SAVED_FULLSCREEN"] = bool(self.var_full.get())
        self._write_config_file()

    def make_chk(self, parent, var):
        cb = tk.Checkbutton(parent, variable=var, indicatoron=0, relief="flat", borderwidth=0, highlightthickness=0, font=("Sans", 9), padx=8, pady=3, anchor="w", command=lambda: (self._style_chks(), self.on_adv()))
        self.chks.append((cb, var))
        return cb

    def _style_chks(self):
        th = THEMES[self.cfg["THEME"]]
        for cb, var in getattr(self, "chks", []):
            on = var.get()
            cb.config(bg="#1e8449" if on else th["field"], fg="#ffffff" if on else th["fg"], activebackground="#27ae60" if on else th["act"], activeforeground="#ffffff" if on else th["fg"], selectcolor="#1e8449")

    def make_opt(self, parent, var, items, w=10, cmd=None):
        om = tk.OptionMenu(parent, var, *items, command=lambda _v: (cmd or self.save_config)())
        om.config(width=w, relief="flat", borderwidth=0, highlightthickness=0, indicatoron=0, font=("Sans", 9), anchor="w", padx=6, pady=3)
        om["menu"].config(relief="flat", borderwidth=0, font=("Sans", 9))
        self.opts.append(om)
        return om

    def set_theme_direct(self, name):
        self.cfg["THEME"] = name
        self.save_config()
        self.apply_theme()

    def toggle_theme(self):
        self.cfg["THEME"] = "light" if self.cfg["THEME"] == "dark" else "dark"
        self.save_config(); self.apply_theme()

    def on_mode_pick(self, mode_key=None):
        if mode_key == "virtual" and getattr(self, "_no_virtual", False):
            self.show_msg(I18N_V3.get(self.cfg["LANG_CODE"], I18N_V3["es"])["M_NO_VIRT"], "#c0392b", 4)
            return
        if mode_key in ("virtual", "mirror"):
            self._mode_key = mode_key
        self.cfg["SAVED_MODO"] = self._mode_key
        self.on_adv()

    def _rebuild_perf_menu(self):
        v3 = I18N_V3.get(self.cfg["LANG_CODE"], I18N_V3["es"])
        if hasattr(self, "lbl_perf"): self.lbl_perf.config(text=v3["P_LBL"])
        keys = ("lite", "quality", "ultra", "custom")
        names = [v3["P_LITE"], v3["P_QUAL"], v3["P_ULTRA"], v3["P_CUST"]]
        menu = self.om_perf["menu"]; menu.delete(0, "end")
        for k, nm in zip(keys, names):
            menu.add_command(label=nm, command=lambda key=k: self.on_perf_pick(key))
        cur = self.cfg.get("PERF_MODE", "quality")
        idx = keys.index(cur) if cur in keys else 1
        self.var_perf.set(names[idx])

    def on_perf_pick(self, key):
        self.cfg["PERF_MODE"] = key
        if key != "custom":
            self.apply_profile_preset(key, manual=True)
        else:
            self._save_dev_custom_profile()
        self._rebuild_perf_menu()
        self.save_config()

    def apply_profile_preset(self, key, manual=False):
        no_v = getattr(self, "_no_virtual", False)
        if key == "lite":
            self._mode_key = "mirror" if no_v else "virtual"
            self.cfg["SAVED_MODO"] = self._mode_key
            self.var_res.set(self.res_pc if self.res_pc in ("800x480", "1024x600") else "800x480")
            self.var_dpi.set("180"); self.var_mbps.set("2M"); self.var_fps.set("30")
            self.var_codec.set("h264"); self.var_render.set("opengles2")
            if no_v: self.var_audio.set(False)
        elif key == "quality":
            self._mode_key = "mirror" if no_v else "virtual"
            self.cfg["SAVED_MODO"] = self._mode_key
            self.var_res.set(self.res_pc); self.var_dpi.set("210")
            self.var_mbps.set("6M"); self.var_fps.set("60"); self.var_codec.set("h264")
            if not no_v: self.var_audio.set(True)
        elif key == "ultra":
            self._mode_key = "mirror" if no_v else "virtual"
            self.cfg["SAVED_MODO"] = self._mode_key
            self.var_res.set(self.res_pc if self.res_pc != "800x480" else "1280x720")
            self.var_dpi.set("210"); self.var_mbps.set("12M"); self.var_fps.set("60")
            self.var_codec.set("h265" if self.scrcpy_ver >= 200 else "h264")
            if not no_v: self.var_audio.set(True)
        self._style_chks(); self._rebuild_res_menu(); self.apply_lang(); self.save_config()

    def _save_dev_custom_profile(self):
        if not getattr(self, "dev_id", ""): return
        did = self.dev_id.split(":")[0] if ":" in self.dev_id else self.dev_id
        if did in ("127.0.0.1", "localhost"): did = "local"
        if not did: return
        profs = self.cfg.setdefault("DEVICE_PROFILES", {})
        profs[did] = {
            "modo": self._mode_key, "res": self.var_res.get(), "dpi": self.var_dpi.get(),
            "mbps": self.var_mbps.get(), "fps": self.var_fps.get(), "codec": self.var_codec.get(),
            "mouse": self.var_mouse.get(), "render": self.var_render.get(),
            "scroff": bool(self.var_scroff.get()), "audio": bool(self.var_audio.get()), "full": bool(self.var_full.get())
        }

    def _load_dev_custom_profile(self, did):
        key = did.split(":")[0] if ":" in did else did
        if key in ("127.0.0.1", "localhost"): key = "local"
        p = self.cfg.get("DEVICE_PROFILES", {}).get(key)
        if not isinstance(p, dict): return False
        nm = p.get("modo", self._mode_key)
        self._mode_key = "mirror" if (getattr(self, "_no_virtual", False) and nm == "virtual") else nm
        self.cfg["SAVED_MODO"] = self._mode_key
        for k, var in (("res", self.var_res), ("dpi", self.var_dpi), ("mbps", self.var_mbps), ("fps", self.var_fps), ("codec", self.var_codec), ("mouse", self.var_mouse), ("render", self.var_render)):
            if k in p: var.set(p[k])
        for k, var in (("scroff", self.var_scroff), ("audio", self.var_audio), ("full", self.var_full)):
            if k in p: var.set(bool(p[k]))
        self._style_chks(); self._rebuild_res_menu(); self.apply_lang()
        return True

    def _rebuild_res_menu(self):
        if not hasattr(self, "om_res"): return
        v3 = I18N_V3.get(self.cfg["LANG_CODE"], I18N_V3["es"])
        cur = self.var_res.get()
        opts = [(f"{v3['RES_PC']} ({self.res_pc})", self.res_pc)]
        if self.dev_res and self.dev_res != self.res_pc:
            opts.append((f"{v3['RES_DEV']} ({self.dev_res})", self.dev_res))
        for r in ("800x480", "1024x600", "1280x720", "1366x768", "1600x900", "1920x1080"):
            if r not in (self.res_pc, self.dev_res):
                opts.append((r, r))
        menu = self.om_res["menu"]; menu.delete(0, "end")
        matched_lbl = cur
        for lbl, val in opts:
            menu.add_command(label=lbl, command=lambda v=val: self.on_res_pick(v))
            if val == cur: matched_lbl = lbl
        menu.add_command(label=v3["RES_CUST"], command=lambda: self.on_res_pick("__custom__"))
        self.var_res_lbl.set(matched_lbl)

    def on_res_pick(self, val):
        if val == "__custom__":
            self.om_res.pack_forget()
            self.ent_res_cust.pack(side="left")
            self.ent_res_cust.focus_set()
            self.ent_res_cust.select_range(0, "end")
            return
        self.ent_res_cust.pack_forget()
        self.om_res.pack(side="left")
        self.var_res.set(val)
        self._rebuild_res_menu()
        self.on_adv()

    def on_custom_res_done(self):
        v3 = I18N_V3.get(self.cfg["LANG_CODE"], I18N_V3["es"])
        raw = self.var_res.get().strip().lower().replace(" ", "")
        if re.match(r"^\d{3,4}x\d{3,4}$", raw):
            w, h = map(int, raw.split("x"))
            if 320 <= w <= 3840 and 240 <= h <= 2160:
                self.var_res.set(f"{w}x{h}")
                self.ent_res_cust.pack_forget()
                self.om_res.pack(side="left")
                self._rebuild_res_menu()
                self.on_adv()
                return
        self.show_msg(v3["M_RES_BAD"], "#c0392b", 4)

    def _auto_select_profile(self):
        v3 = I18N_V3.get(self.cfg["LANG_CODE"], I18N_V3["es"])
        if self.cfg.get("PERF_MODE") == "custom":
            if getattr(self, "dev_id", ""):
                self._save_dev_custom_profile()
                self.save_config()
            self._rebuild_perf_menu()
            self._rebuild_res_menu()
            self.show_msg(v3["M_PROF_SAVED"], "#1e8449", 4)
            return
        if self.cfg.get("PERF_MODE") == "custom":
            if getattr(self, "dev_id", ""): self._save_dev_custom_profile()
            self._rebuild_perf_menu()
            self.show_msg(v3["M_PROF_SAVED"], "#1e8449", 4)
            return
        if self._load_dev_custom_profile(self.dev_id):
            self.cfg["PERF_MODE"] = "custom"
            self._rebuild_perf_menu()
            self.show_msg(v3["M_PROF_SAVED"], "#1e8449", 4)
            return
        if getattr(self, "_no_virtual", False) or self.wifi_band == "2.4GHz" or self.pc_low_ram:
            pk, p_lbl = "lite", v3["P_LITE"]
        elif self.scrcpy_ver >= 300 and (not self.is_wifi or self.wifi_band == "5GHz" or self.dev_id.startswith(("127.0.0.1:", "localhost:"))):
            pk, p_lbl = "ultra", v3["P_ULTRA"]
        else:
            pk, p_lbl = "quality", v3["P_QUAL"]
        self.cfg["PERF_MODE"] = pk
        self.apply_profile_preset(pk)
        self._rebuild_perf_menu()
        self.show_msg(f"{v3['M_PROF_AUTO']} {p_lbl}", "#2980b9", 4)

    def on_lang_pick(self):
        self.save_config()
        self.tr = load_lang(LANG_MAP.get(self.var_lang.get(), "es"))
        self.apply_lang()

    def on_adv(self):
        self.cfg["PERF_MODE"] = "custom"
        if getattr(self, "dev_state", "") == "device":
            self._save_dev_custom_profile()
        self._rebuild_perf_menu()
        self.save_config(); self.toast_until = 0.0; self.update_bar()

    def build_ui(self):
        self.opts = []
        self.st = ttk.Style(self)
        try: self.st.theme_use("clam")
        except Exception: pass
        self.nb = ttk.Notebook(self); self.nb.pack(fill="both", expand=True, padx=6, pady=(6, 2))
        self.t1 = ttk.Frame(self.nb, padding=8); self.t_wifi = ttk.Frame(self.nb, padding=8)
        self.t_req = ttk.Frame(self.nb, padding=8); self.t2 = ttk.Frame(self.nb, padding=8)
        self.t3 = ttk.Frame(self.nb, padding=6); self.t_thm = ttk.Frame(self.nb, padding=10)
        self.nb.add(self.t1, text="● USB"); self.nb.add(self.t_wifi, text="◈ Red / Wi-Fi")
        self.nb.add(self.t_req, text="✓ Requisitos"); self.nb.add(self.t2, text="⚙ Avanzado")
        self.nb.add(self.t3, text="? Ayuda"); self.nb.add(self.t_thm, text=("☀" if self.cfg["THEME"] == "dark" else "☾"))

        f0 = ttk.Frame(self.t1); f0.pack(fill="x", pady=(0, 6))
        self.dot = tk.Label(f0, text="●", fg="#e74c3c", font=("Sans", 11, "bold")); self.dot.pack(side="left")
        self.lbl_st = ttk.Label(f0, font=("Sans", 9, "bold")); self.lbl_st.pack(side="left", padx=5)
        g1 = ttk.Frame(self.t1); g1.pack(fill="x"); g1.columnconfigure(1, weight=1)
        self.lbl_mode = ttk.Label(g1); self.lbl_mode.grid(row=0, column=0, sticky="w", pady=3, padx=(0, 8))
        self.var_mode = tk.StringVar()
        self.om_mode = self.make_opt(g1, self.var_mode, ["virtual", "mirror"], 24, self.on_mode_pick)
        self.om_mode.grid(row=0, column=1, sticky="ew", pady=3)
        self.lbl_app = ttk.Label(g1, text="App [Exp]:"); self.lbl_app.grid(row=1, column=0, sticky="w", pady=3, padx=(0, 8))
        f_app = ttk.Frame(g1); f_app.grid(row=1, column=1, sticky="ew", pady=3)
        self.var_app = tk.StringVar(value=self.cfg["SAVED_APP"])
        self.make_opt(f_app, self.var_app, list(APPS_CATALOG.keys()), 20).pack(side="left", fill="x", expand=True)
        btn_q = ttk.Button(f_app, text="?", width=2, command=self.detect_current_app); btn_q.pack(side="right", padx=(4, 0))
        btn_q.bind("<Enter>", lambda _e: self.show_msg("Abre primero la app en el teléfono y pulsa ? para detectarla.", "#2980b9", 4))
        self.lbl_lang = ttk.Label(g1, text="Idioma:"); self.lbl_lang.grid(row=2, column=0, sticky="w", pady=3, padx=(0, 8))
        f_lp = ttk.Frame(g1); f_lp.grid(row=2, column=1, sticky="ew", pady=3)
        self.var_lang = tk.StringVar(value=REV_LANG.get(self.cfg["LANG_CODE"], "Español"))
        self.make_opt(f_lp, self.var_lang, list(LANG_MAP.keys()), 10, self.on_lang_pick).pack(side="left")
        self.lbl_perf = ttk.Label(f_lp, text="Perfil:"); self.lbl_perf.pack(side="left", padx=(8, 4))
        self.var_perf = tk.StringVar()
        self.om_perf = self.make_opt(f_lp, self.var_perf, ["lite", "quality", "ultra", "custom"], 12, self.on_perf_pick)
        self.om_perf.pack(side="left", fill="x", expand=True)

        fc = ttk.Frame(self.t1); fc.pack(fill="x", pady=(8, 0))
        self.var_scroff = tk.BooleanVar(value=bool(self.cfg["SAVED_SCREEN_OFF"]))
        self.var_audio = tk.BooleanVar(value=bool(self.cfg["SAVED_AUDIO"]))
        self.var_full = tk.BooleanVar(value=bool(self.cfg["SAVED_FULLSCREEN"]))
        self.chks = []
        self.chk_off = self.make_chk(fc, self.var_scroff); self.chk_off.grid(row=0, column=0, sticky="w", padx=(0, 10), pady=3)
        self.chk_aud = self.make_chk(fc, self.var_audio); self.chk_aud.grid(row=0, column=1, sticky="w", pady=3)
        self.chk_ful = self.make_chk(fc, self.var_full); self.chk_ful.grid(row=1, column=0, columnspan=2, sticky="w", pady=3)

        fw_top = ttk.Frame(self.t_wifi); fw_top.pack(fill="x", pady=(0, 6))
        self.badge_wifi = tk.Label(fw_top, text=" ● SIN CONEXIÓN ", font=("Sans", 8, "bold"), fg="#ffffff", bg="#555555", padx=8, pady=2); self.badge_wifi.pack(side="left", padx=(0, 8))
        self.lbl_wifi_detail = ttk.Label(fw_top, text="Conecta por Wi-Fi o en el mismo teléfono", font=("Sans", 8)); self.lbl_wifi_detail.pack(side="left", fill="x", expand=True)
        gw = ttk.Frame(self.t_wifi); gw.pack(fill="x", pady=2); gw.columnconfigure(1, weight=1)
        self.lbl_w_1st = ttk.Label(gw, text="1ª vez (Vincular):", width=16, font=("Sans", 8, "bold")); self.lbl_w_1st.grid(row=0, column=0, sticky="w", pady=4)
        f_pair = ttk.Frame(gw); f_pair.grid(row=0, column=1, sticky="ew", pady=4)
        self.lbl_w_pport = ttk.Label(f_pair, text="Puerto:", font=("Sans", 8)); self.lbl_w_pport.pack(side="left")
        self.var_pair_port = tk.StringVar(); self.ent_pair_port = tk.Entry(f_pair, textvariable=self.var_pair_port, width=6, font=("Sans", 8), relief="flat", bd=2); self.ent_pair_port.pack(side="left", padx=(3, 6))
        self.lbl_w_code = ttk.Label(f_pair, text="Clave:", font=("Sans", 8)); self.lbl_w_code.pack(side="left")
        self.var_pair_code = tk.StringVar(); self.ent_pair_code = tk.Entry(f_pair, textvariable=self.var_pair_code, width=7, font=("Sans", 8), relief="flat", bd=2); self.ent_pair_code.pack(side="left", padx=(3, 0))
        self.btn_w_pair = ttk.Button(gw, text="Vincular", width=10, command=self.pair_wireless_adb); self.btn_w_pair.grid(row=0, column=2, padx=(6, 0), pady=4)
        self.lbl_w_conn = ttk.Label(gw, text="Conectar (IP):", width=16, font=("Sans", 8, "bold")); self.lbl_w_conn.grid(row=1, column=0, sticky="w", pady=4)
        f_conn = ttk.Frame(gw); f_conn.grid(row=1, column=1, sticky="ew", pady=4)
        self.var_wifi_ip = tk.StringVar(value=self.cfg.get("LAST_WIFI_IP", "")); self.ent_wifi_ip = tk.Entry(f_conn, textvariable=self.var_wifi_ip, width=13, font=("Sans", 8), relief="flat", bd=2); self.ent_wifi_ip.pack(side="left", fill="x", expand=True)
        ttk.Label(f_conn, text=":", font=("Sans", 8, "bold")).pack(side="left", padx=2)
        self.var_wifi_port = tk.StringVar(value="5555"); self.ent_wifi_port = tk.Entry(f_conn, textvariable=self.var_wifi_port, width=6, font=("Sans", 8), relief="flat", bd=2); self.ent_wifi_port.pack(side="left")
        self.btn_w_conn = ttk.Button(gw, text="Conectar", width=10, command=self.connect_manual_ip); self.btn_w_conn.grid(row=1, column=2, padx=(6, 0), pady=4)
        fw_btns = ttk.Frame(self.t_wifi); fw_btns.pack(fill="x", pady=(8, 0))
        self.btn_w_local = ttk.Button(fw_btns, text="◎ Mismo teléfono (Termux)", command=self.set_localhost_mode); self.btn_w_local.pack(side="left", fill="x", expand=True, padx=(0, 4))
        self.btn_wifi_tab = ttk.Button(fw_btns, text="⇄ Pasar a Wi-Fi", command=self.on_net); self.btn_wifi_tab.pack(side="right", fill="x", expand=True, padx=(4, 0))

        self.req_rows = {}
        for key, title, desc in (("adb", "Depuración USB", "Conexión entre el teléfono y la PC"), ("desk", "Modo Escritorio", "Obligatorio para pantalla virtual"), ("free", "Ventanas libres", "Opcional: mover/redimensionar apps"), ("resz", "Redimensionar", "Opcional: adapta apps al escritorio")):
            row = ttk.Frame(self.t_req); row.pack(fill="x", pady=3)
            badge = tk.Label(row, text=" ESPERANDO ", width=13, font=("Sans", 7, "bold"), fg="#ffffff", bg="#555555", pady=1); badge.pack(side="left", padx=(0, 6))
            lt = ttk.Label(row, text=title, width=15, font=("Sans", 8, "bold")); lt.pack(side="left")
            ld = ttk.Label(row, text=desc, font=("Sans", 8)); ld.pack(side="left", fill="x", expand=True)
            self.req_rows[key] = (badge, lt, ld)
        self.lbl_req_note = tk.Label(self.t_req, text="Conecta tu teléfono para analizar requisitos.", anchor="w", justify="left", wraplength=450, font=("Sans", 8, "bold"), padx=6, pady=4, fg="#ffffff", bg="#34495e"); self.lbl_req_note.pack(fill="x", pady=(6, 0))

        self.lbl_res = ttk.Label(self.t2); self.lbl_res.grid(row=0, column=0, sticky="w", pady=5, padx=(0, 6))
        f_res = ttk.Frame(self.t2); f_res.grid(row=0, column=1, sticky="w", pady=5, padx=(0, 10))
        self.var_res = tk.StringVar(value=self.cfg["SAVED_RES"])
        self.var_res_lbl = tk.StringVar(value=self.cfg["SAVED_RES"])
        self.om_res = self.make_opt(f_res, self.var_res_lbl, [self.cfg["SAVED_RES"]], 13)
        self.om_res.pack(side="left")
        self.ent_res_cust = tk.Entry(f_res, textvariable=self.var_res, width=9, font=("Sans", 8), relief="flat", bd=2)
        self.ent_res_cust.bind("<Return>", lambda _e: self.on_custom_res_done())
        self.ent_res_cust.bind("<FocusOut>", lambda _e: self.on_custom_res_done())
        self.lbl_dpi = ttk.Label(self.t2); self.lbl_dpi.grid(row=0, column=2, sticky="w", pady=5, padx=(0, 6))
        self.var_dpi = tk.StringVar(value=self.cfg["SAVED_DPI"]); self.make_opt(self.t2, self.var_dpi, ["210", "180", "160", "240"], 9, self.on_adv).grid(row=0, column=3, sticky="w", pady=5)
        self.lbl_mbps = ttk.Label(self.t2); self.lbl_mbps.grid(row=1, column=0, sticky="w", pady=5, padx=(0, 6))
        self.var_mbps = tk.StringVar(value=self.cfg["SAVED_MBPS"]); self.make_opt(self.t2, self.var_mbps, ["4M", "2M", "6M", "8M", "10M", "12M", "16M"], 11, self.on_adv).grid(row=1, column=1, sticky="w", pady=5, padx=(0, 18))
        self.lbl_fps = ttk.Label(self.t2); self.lbl_fps.grid(row=1, column=2, sticky="w", pady=5, padx=(0, 6))
        self.var_fps = tk.StringVar(value=self.cfg["SAVED_FPS"]); self.make_opt(self.t2, self.var_fps, ["60", "30", "45", "20", "120"], 9, self.on_adv).grid(row=1, column=3, sticky="w", pady=5)
        self.lbl_cod = ttk.Label(self.t2); self.lbl_cod.grid(row=2, column=0, sticky="w", pady=5, padx=(0, 6))
        self.var_codec = tk.StringVar(value=self.cfg["SAVED_CODEC"]); self.make_opt(self.t2, self.var_codec, ["h264", "h265"], 11, self.on_adv).grid(row=2, column=1, sticky="w", pady=5, padx=(0, 18))
        self.lbl_mou = ttk.Label(self.t2); self.lbl_mou.grid(row=2, column=2, sticky="w", pady=5, padx=(0, 6))
        self.var_mouse = tk.StringVar(value=self.cfg["SAVED_MOUSE"]); self.make_opt(self.t2, self.var_mouse, ["uhid", "sdk"], 9, self.on_adv).grid(row=2, column=3, sticky="w", pady=5)
        self.lbl_ren = ttk.Label(self.t2); self.lbl_ren.grid(row=3, column=0, sticky="w", pady=5, padx=(0, 6))
        self.var_render = tk.StringVar(value=self.cfg["SAVED_RENDER"]); self.make_opt(self.t2, self.var_render, ["opengles2", "auto", "opengl"], 11, self.on_adv).grid(row=3, column=1, sticky="w", pady=5, padx=(0, 18))
        self.lbl_scrcpy = ttk.Label(self.t2, text="scrcpy:"); self.lbl_scrcpy.grid(row=3, column=2, sticky="w", pady=5, padx=(0, 6))
        self.var_prof = tk.StringVar(value=self.cfg["SCRCPY_PROFILE"]); self.make_opt(self.t2, self.var_prof, ["Auto", "3.0+", "2.0+", "1.x"], 9, self.on_adv).grid(row=3, column=3, sticky="w", pady=5)

        self.help_topics = [(I18N_V3["es"][f"H{i}_T"], I18N_V3["es"][f"H{i}_B"]) for i in range(1, 5)]
        self.help_btns = []
        f_acc = ttk.Frame(self.t3); f_acc.pack(fill="x")
        for idx, (title, _txt) in enumerate(self.help_topics):
            b = tk.Button(f_acc, text=title, anchor="w", relief="flat", borderwidth=0, padx=5, pady=1, font=("Sans", 8, "bold"), command=lambda i=idx: self.toggle_help_topic(i)); b.pack(fill="x", pady=0); self.help_btns.append(b)
        self.help_body = tk.Label(self.t3, justify="left", anchor="nw", wraplength=450, font=("Sans", 8), padx=6, pady=3); self.help_body.pack(fill="both", expand=True, pady=(2, 2)); self.toggle_help_topic(0)
        fb3 = ttk.Frame(self.t3); fb3.pack(fill="x")
        self.lbl_git = tk.Label(fb3, text="GitHub: MattAstrea/Proyecto-OpenDesk", font=("Sans", 8, "underline"), cursor="hand2"); self.lbl_git.pack(side="left"); self.lbl_git.bind("<Button-1>", lambda _e: open_url_lazy(GITHUB_URL))
        ttk.Button(fb3, text="Log", width=6, command=self.export_log).pack(side="right")

        self.lbl_thm_title = ttk.Label(self.t_thm, text="Apariencia de Proyecto OpenDesk", font=("Sans", 10, "bold")); self.lbl_thm_title.pack(pady=(8, 14))
        f_thm_btns = ttk.Frame(self.t_thm); f_thm_btns.pack()
        self.btn_thm_dark = ttk.Button(f_thm_btns, text="☾ Modo Oscuro (Mate)", width=22, command=lambda: self.set_theme_direct("dark")); self.btn_thm_dark.pack(side="left", padx=6)
        self.btn_thm_light = ttk.Button(f_thm_btns, text="☀ Modo Claro (Nórdico)", width=22, command=lambda: self.set_theme_direct("light")); self.btn_thm_light.pack(side="left", padx=6)

        self.toast = tk.Label(self, anchor="w", padx=8, pady=2, font=("Sans", 8, "bold"), fg="#ffffff"); self.toast.pack(fill="x", padx=6, pady=(2, 4))
        fb = ttk.Frame(self); fb.pack(fill="x", padx=6, pady=(0, 6))
        self.btn_exit = ttk.Button(fb, command=self.on_close); self.btn_exit.pack(side="left")
        self.btn_start = ttk.Button(fb, command=self.on_start); self.btn_start.pack(side="right", padx=(6, 0))
        self.btn_net = ttk.Button(fb, command=self.on_net); self.btn_net.pack(side="right")

    def toggle_help_topic(self, idx):
        self._open_topic = idx
        for i, (btn, (title, body)) in enumerate(zip(self.help_btns, self.help_topics)):
            if i == idx:
                btn.config(text="▼" + title[1:])
                self.help_body.config(text=body)
            else:
                btn.config(text="▶" + title[1:])

    def apply_theme(self):
        th = THEMES[self.cfg["THEME"]]
        self.configure(bg=th["bg"], highlightthickness=0)
        self.st.layout("TButton", [("Button.padding", {"sticky": "nswe", "children": [("Button.label", {"sticky": "nswe"})]})])
        self.st.layout("TCheckbutton", [("Checkbutton.padding", {"sticky": "nswe", "children": [("Checkbutton.indicator", {"side": "left"}), ("Checkbutton.label", {"side": "left"})]})])
        self.st.layout("TNotebook", [("Notebook.client", {"sticky": "nswe"})])
        self.st.layout("TNotebook.Tab", [("Notebook.tab", {"sticky": "nswe", "children": [("Notebook.padding", {"side": "top", "children": [("Notebook.label", {"side": "top"})]})]})])
        self.st.configure(".", background=th["bg"], foreground=th["fg"], borderwidth=0)
        self.st.configure("TFrame", background=th["panel"])
        self.st.configure("TLabel", background=th["panel"], foreground=th["fg"], font=("Sans", 9))
        self.st.configure("OptTitle.TLabel", background=th["panel"], foreground=th["title_fg"], font=("Sans", 9, "bold"))
        for lb in ("lbl_mode", "lbl_app", "lbl_lang", "lbl_perf", "lbl_res", "lbl_dpi", "lbl_mbps", "lbl_fps", "lbl_cod", "lbl_mou", "lbl_ren", "lbl_scrcpy"):
            if hasattr(self, lb): getattr(self, lb).configure(style="OptTitle.TLabel")
        self.st.configure("TCheckbutton", background=th["panel"], foreground=th["fg"], indicatorcolor=th["field"], font=("Sans", 9))
        self._style_chks()
        self.st.configure("TButton", background=th["btn"], foreground=th["fg"], padding=[8, 3], font=("Sans", 9))
        self.st.map("TButton", background=[("active", th["act"])])
        self.st.configure("TNotebook", background=th["bg"])
        self.st.configure("TNotebook.Tab", background=th["btn"], foreground=th["fg"], padding=[8, 3], font=("Sans", 9, "bold"))
        self.st.map("TNotebook.Tab", background=[("selected", th["panel"])])
        for om in self.opts:
            om.config(bg=th["field"], fg=th["fg"], activebackground=th["act"], activeforeground=th["fg"])
            om["menu"].config(bg=th["field"], fg=th["fg"], activebackground="#2980b9", activeforeground="#ffffff")
        self.dot.config(bg=th["panel"]); self.help_body.config(bg=th["field"], fg=th["fg"]); self.lbl_git.config(bg=th["panel"], fg=th["link"])
        for b in getattr(self, "help_btns", []): b.config(bg=th["btn"], fg=th["fg"], activebackground=th["act"], activeforeground=th["fg"])
        is_dk = (self.cfg["THEME"] == "dark")
        self.nb.tab(5, text=("☀" if is_dk else "☾"))
        v3 = I18N_V3.get(self.cfg["LANG_CODE"], I18N_V3["es"])
        if hasattr(self, "btn_thm_dark"):
            self.btn_thm_dark.config(text=("✓ " if is_dk else "") + v3["TH_DARK"])
            self.btn_thm_light.config(text=("✓ " if not is_dk else "") + v3["TH_LIGHT"])
        for en in ("ent_wifi_ip", "ent_wifi_port", "ent_pair_port", "ent_pair_code", "ent_res_cust"):
            if hasattr(self, en): getattr(self, en).config(bg=th["field"], fg=th["fg"], insertbackground=th["fg"])

    def apply_lang(self):
        t = self.tr
        self.title(t.get("T_TITLE", f"Proyecto OpenDesk {VERSION}").replace("$VERSION", VERSION))
        v3 = I18N_V3.get(self.cfg["LANG_CODE"], I18N_V3["es"])
        self.nb.tab(0, text=v3["TAB_USB"]); self.nb.tab(1, text=v3["TAB_WIFI"]); self.nb.tab(2, text=v3["TAB_REQ"])
        self.nb.tab(3, text="⚙ " + t.get("T_TAB2", "Avanzado")); self.nb.tab(4, text=v3["TAB_HELP"])
        self.nb.tab(5, text=("☀" if self.cfg["THEME"] == "dark" else "☾"))
        self.lbl_w_1st.config(text=v3["W_1ST"]); self.lbl_w_pport.config(text=v3["W_PORT"]); self.lbl_w_code.config(text=v3["W_CODE"])
        self.btn_w_pair.config(text=v3["W_PAIR"]); self.lbl_w_conn.config(text=v3["W_CONN_L"]); self.btn_w_conn.config(text=v3["W_CONN_B"])
        self.btn_w_local.config(text=v3["W_LOCAL"]); self.lbl_thm_title.config(text=v3["TH_TITLE"])
        for rk, mapk in (("adb", "R_ADB"), ("desk", "R_DESK"), ("free", "R_FREE"), ("resz", "R_RESZ")):
            if rk in self.req_rows:
                self.req_rows[rk][1].config(text=v3[mapk][0]); self.req_rows[rk][2].config(text=v3[mapk][1])
        self.help_topics = [(v3[f"H{i}_T"], v3[f"H{i}_B"]) for i in range(1, 5)]
        if hasattr(self, "help_btns"): self.toggle_help_topic(getattr(self, "_open_topic", 0))
        self._render_wifi_card(); self._render_req_cards(); self.apply_theme()
        self.lbl_mode.config(text=t.get("T_MODE", "Modo") + ":")
        self.lbl_app.config(text=I18N_V3.get(self.cfg["LANG_CODE"], I18N_V3["es"])["LBL_APP"])
        self.lbl_lang.config(text=I18N_V3.get(self.cfg["LANG_CODE"], I18N_V3["es"])["LBL_LANG"])
        m_opts = [t.get("T_M_VIRT", "Escritorio Virtual") + " [Exp]", t.get("T_M_MIRR", "Espejo Fluido (Android 12- / Go)")]
        menu = self.om_mode["menu"]; menu.delete(0, "end")
        for key, opt in zip(("virtual", "mirror"), m_opts):
            menu.add_command(label=opt, command=tk._setit(self.var_mode, opt, lambda _v, k=key: self.on_mode_pick(k)))
        self._mode_key = self.cfg["SAVED_MODO"]
        self.var_mode.set(m_opts[0] if self._mode_key == "virtual" else m_opts[1])
        for cb, var, k, fb in ((self.chk_off, self.var_scroff, "T_SCR_OFF", "Apagar pantalla"), (self.chk_aud, self.var_audio, "T_AUDIO", "Audio"), (self.chk_ful, self.var_full, "T_FULL", "Pantalla completa")):
            lbl = t.get(k, fb)
            cb.config(text=f"✓ {lbl}", command=lambda c=cb, v=var, l=lbl: (c.config(text=f"✓ {l}" if v.get() else f"   {l}"), self._style_chks(), self.save_config()))
            cb.config(text=f"✓ {lbl}" if var.get() else f"   {lbl}")
        self.lbl_res.config(text=t.get("T_RES", "Resolución") + ":"); self.lbl_dpi.config(text=t.get("T_DPI", "DPI") + ":")
        self.lbl_mbps.config(text=t.get("T_MBPS", "Mbps") + ":"); self.lbl_fps.config(text=t.get("T_FPS", "FPS") + ":")
        self.lbl_cod.config(text=t.get("T_CODEC", "Códec") + ":"); self.lbl_mou.config(text=t.get("T_MOUSE", "Mouse") + ":"); self.lbl_ren.config(text=t.get("T_RENDER", "Motor") + ":")
        self._rebuild_perf_menu(); self._rebuild_res_menu()
        self.btn_exit.config(text=t.get("T_BTN_EXIT", "Salir")); self.btn_start.config(text=t.get("T_BTN_START", "Iniciar"))
        self.refresh_dev_ui()

    def refresh_dev_ui(self):
        t = self.tr
        try:
            st_virt = "disabled" if getattr(self, "_no_virtual", False) else "normal"
            self.om_mode["menu"].entryconfig(0, state=st_virt)
        except Exception:
            pass
        if self.dev_state == "device":
            self.dot.config(fg="#2ecc71")
            self.lbl_st.config(text=f"{t.get('T_CONN', 'CONECTADO')} ({'Wi-Fi' if self.is_wifi else 'USB'}): {self.dev_info}")
            self.btn_net.config(text=t.get("T_BTN_USB", "Volver a USB") if self.is_wifi else t.get("T_BTN_WIFI", "Pasar a Wi-Fi"))
            self._render_req_cards()
            self._render_wifi_card()
        else:
            self.dot.config(fg="#e74c3c")
            msgs = {"unauthorized": t.get("T_UNAUTH", "Acepta Depuración USB"), "offline": t.get("T_OFFLINE", "Sin respuesta"), "noperm": t.get("T_NOPERM", "Sin permisos USB")}
            self.lbl_st.config(text=f"{t.get('T_DISC', 'DESCONECTADO')} — {msgs.get(self.dev_state, t.get('T_PLUG', 'Conecta por USB'))}")
            self.btn_net.config(text=t.get("T_BTN_WIFI", "Pasar a Wi-Fi"))
            self.dev_checks = {"desk": None, "free": None, "resize": None, "brand_tip": ""}
            self.wifi_band, self.wifi_freq, self.wifi_speed = "", 0, 0
            self._render_req_cards()
            self._render_wifi_card()

    def _set_badge(self, key, text, bg):
        if key in getattr(self, "req_rows", {}):
            self.req_rows[key][0].config(text=text, bg=bg)

    def _render_req_cards(self):
        if not hasattr(self, "req_rows"): return
        v3 = I18N_V3.get(self.cfg["LANG_CODE"], I18N_V3["es"])
        c = getattr(self, "dev_checks", {})
        if self.dev_state != "device" or c.get("desk") is None:
            for k in ("adb", "desk", "free", "resz"): self._set_badge(k, v3["B_WAIT"], "#555555")
            self.lbl_req_note.config(text=v3["R_N_WAIT"], bg="#34495e"); return
        self._set_badge("adb", v3["B_OK"], "#1e8449")
        if getattr(self, "_no_virtual", False):
            self._set_badge("desk", v3["B_NO"], "#c0392b")
            self._set_badge("free", " — N/A — ", "#555555"); self._set_badge("resz", " — N/A — ", "#555555")
            self.lbl_req_note.config(text=v3["R_N_NO"], bg="#c0392b"); return
        self._set_badge("desk", v3["B_OK"] if c["desk"] else v3["B_REQ"], "#1e8449" if c["desk"] else "#d35400")
        self._set_badge("free", v3["B_OK"] if c["free"] else v3["B_OPT"], "#1e8449" if c["free"] else "#2980b9")
        self._set_badge("resz", v3["B_OK"] if c["resize"] else v3["B_OPT"], "#1e8449" if c["resize"] else "#2980b9")
        tip = c.get("brand_tip", "")
        if not c["desk"]:
            self.lbl_req_note.config(text=v3["R_N_DESK"] + (f" | {tip}" if tip else ""), bg="#d35400")
        elif tip:
            self.lbl_req_note.config(text=f"✓ {tip}", bg="#1e8449")
        else:
            self.lbl_req_note.config(text=f"✓ {self.dev_info} {v3['R_N_OK']}", bg="#1e8449")

    def eff_ver(self):
        p = self.var_prof.get()
        return (300, "3.0+") if p == "3.0+" else (200, "2.0+") if p == "2.0+" else (100, "1.x") if p == "1.x" else (self.scrcpy_ver, f"v{self.scrcpy_raw}")

    def update_bar(self):
        if time.time() <= self.toast_until or self.busy: return
        v, vt = self.eff_ver()
        ok = not (self.cfg["SAVED_MODO"] == "virtual" and v < 300) and v > 0
        v3 = I18N_V3.get(self.cfg["LANG_CODE"], I18N_V3["es"])
        txt = f"scrcpy {vt} | {self.var_res.get()} • {v3['M_OK'] if ok else v3['M_NO']}"
        bg = "#1e8449" if ok else "#c0392b"
        sig = (txt, bg)
        if sig != self._bar_sig:
            self._bar_sig = sig
            self.toast.config(text=txt, bg=bg)

    def _pump(self):
        if self._closing: return
        try:
            while True:
                fn = self._q.get_nowait()
                try:
                    if self.winfo_exists(): fn()
                except Exception: pass
        except queue.Empty:
            pass
        if not self._closing:
            try:
                if self.winfo_exists(): self.after(100, self._pump)
            except tk.TclError: pass

    def _safe_after(self, _ms, fn):
        if not self._closing:
            self._q.put(fn)

    def _try_restore_pending_stay(self):
        with self.lock:
            if self.stay_restore is not None or not os.path.isfile(STAY_PENDING): return
            st, did = self.dev_state, self.dev_id
        try:
            with open(STAY_PENDING, "r", encoding="utf-8") as f:
                val = f.read().strip()
            if val.isdigit() and st == "device" and did:
                rc, _, _ = run_cmd(["adb", "-s", did, "shell", "settings", "put", "global", "stay_on_while_plugged_in", val], timeout=2)
                if rc == 0:
                    os.remove(STAY_PENDING)
        except Exception:
            pass

    def show_msg(self, txt, bg="#2980b9", sec=5.0):
        if self._closing: return
        def _do():
            self.toast_until = time.time() + sec
            self._bar_sig = None
            self.toast.config(text=txt, bg=bg)
        self._safe_after(0, _do)

    def _analyze_device_props(self, raw):
        lines = [l.strip() for l in raw.splitlines()]
        while len(lines) < 8:
            lines.append("")
        model = lines[0] or "Android"
        manuf = (lines[1] + " " + lines[2]).lower()
        rel = lines[3]
        try:
            sdk = int(re.sub(r"[^0-9]", "", lines[4]) or "0")
        except ValueError:
            sdk = 0
        miui = lines[5]
        chars = lines[6].lower()
        low_ram = lines[7].lower()

        self.dev_sdk = sdk
        self.dev_rel = rel
        is_go = (low_ram in ("true", "1")) or bool(re.search(r"\bgo\b", model.lower()))
        tag_go = " Go" if is_go else ""
        short_m = model[:18]
        self.dev_info = f"{short_m} (A{rel}{tag_go})" if rel else short_m
        self._no_virtual = False
        hint = ""
        bg = "#d35400"

        if (0 < sdk <= 29) or is_go:
            self._no_virtual = True
            why = "Android Go" if is_go else "Android <=10"
            hint = I18N_V3.get(self.cfg["LANG_CODE"], I18N_V3["es"])["HINT_NO_VIRT"].format(why)
            def _force_mirror():
                self._mode_key = "mirror"
                self.cfg["SAVED_MODO"] = "mirror"
                if 0 < sdk <= 29:
                    self.var_audio.set(False)
                    self.cfg["SAVED_AUDIO"] = False
                self._style_chks()
                self.apply_lang()
                self.save_config()
            self._safe_after(0, _force_mirror)
        elif miui or any(k in manuf for k in ("xiaomi", "redmi", "poco", "blackshark", "vivo", "iqoo")):
            hint = I18N_V3.get(self.cfg["LANG_CODE"], I18N_V3["es"])["HINT_XIAOMI"]
        elif any(k in manuf for k in ("oppo", "realme", "oneplus")):
            hint = I18N_V3.get(self.cfg["LANG_CODE"], I18N_V3["es"])["HINT_OPPO"]
        elif any(k in manuf for k in ("huawei", "honor")):
            hint = I18N_V3.get(self.cfg["LANG_CODE"], I18N_V3["es"])["HINT_HUAWEI"]
        elif "tv" in chars or any(k in manuf for k in ("rockchip", "allwinner", "amlogic")):
            hint = I18N_V3.get(self.cfg["LANG_CODE"], I18N_V3["es"])["HINT_TV"]
        elif sdk >= 30:
            hint = I18N_V3.get(self.cfg["LANG_CODE"], I18N_V3["es"])["HINT_OK"].format(model, rel)
            bg = "#1e8449"

        while len(lines) < 11:
            lines.append("")
        d_desk = (lines[8] == "1")
        d_free = (lines[9] == "1")
        d_resz = (lines[10] == "1")
        b_tip = ""
        if miui or any(k in manuf for k in ("xiaomi", "redmi", "poco", "blackshark", "vivo", "iqoo")):
            b_tip = I18N_V3.get(self.cfg["LANG_CODE"], I18N_V3["es"])["TIP_XIAOMI"]
        elif any(k in manuf for k in ("oppo", "realme", "oneplus")):
            b_tip = I18N_V3.get(self.cfg["LANG_CODE"], I18N_V3["es"])["HINT_OPPO"]
        elif any(k in manuf for k in ("huawei", "honor")):
            b_tip = I18N_V3.get(self.cfg["LANG_CODE"], I18N_V3["es"])["HINT_HUAWEI"]
        elif any(k in manuf for k in ("tecno", "infinix", "itel")):
            b_tip = I18N_V3.get(self.cfg["LANG_CODE"], I18N_V3["es"])["TIP_INFINIX"]
        self.dev_checks = {"desk": d_desk, "free": d_free, "resize": d_resz, "brand_tip": b_tip}
        w_raw = lines[11] if len(lines) > 11 else ""
        mf = re.search(r"(\d{4})\s*MHz", w_raw); ms = re.search(r"(\d+)\s*Mbps", w_raw)
        freq = int(mf.group(1)) if mf else 0; spd = int(ms.group(1)) if ms else 0
        self.wifi_freq, self.wifi_speed = freq, spd
        self.wifi_band = "5GHz" if freq >= 4900 else ("2.4GHz" if freq >= 2400 else "")
        sz_raw = lines[12] if len(lines) > 12 else ""
        msz = re.search(r"(\d{3,4})x(\d{3,4})", sz_raw)
        if msz:
            w1, h1 = int(msz.group(1)), int(msz.group(2))
            self.dev_res = f"{max(w1, h1)}x{min(w1, h1)}"
        else:
            self.dev_res = ""
        self.dev_hint = hint
        self._safe_after(0, self._auto_select_profile)
        if hint:
            self.show_msg(hint, bg, 7)

    def monitor_loop(self):
        _, so, se = run_cmd(["scrcpy", "--version"], 10)
        m_v = re.search(r"\bscrcpy\s+v?(\d+)\.(\d+)(?:\.(\d+))?", so + " " + se, re.I)
        if m_v:
            self.scrcpy_ver = int(m_v.group(1)) * 100 + int(m_v.group(2))
            self.scrcpy_raw = m_v.group(0).split()[-1].lstrip("vV")
        else:
            self.scrcpy_ver, self.scrcpy_raw = 0, "N/A"
        _, ao, ae = run_cmd(["adb", "version"], 8)
        ma = re.search(r"Version\s+(\d+)\.(\d+)", ao + " " + ae)
        self.adb_ver = int(ma.group(1)) * 100 + int(ma.group(2)) if ma else 0
        if 0 < self.adb_ver < 3000:
            self.show_msg(I18N_V3.get(self.cfg["LANG_CODE"], I18N_V3["es"])["M_ADB_VERSION"], "#d35400", 6)
        self.ver_ready = True
        self._safe_after(0, self.update_bar)

        def _fetch_dev_meta(fid):
            self._try_restore_pending_stay()
            cmd_p = "getprop ro.product.model; getprop ro.product.manufacturer; getprop ro.product.brand; getprop ro.build.version.release; getprop ro.build.version.sdk; getprop ro.miui.ui.version.name; getprop ro.build.characteristics; getprop ro.config.low_ram; settings get global force_desktop_mode_on_external_displays; settings get global enable_freeform_support; settings get global force_resizable_activities; (dumpsys wifi | grep -m1 -E 'Frequency:|mFrequency' || echo none); wm size | head -n1"
            _, raw, _ = run_cmd(["adb", "-s", fid, "shell", cmd_p], 3)
            with self.lock:
                if self.dev_id != fid or self.dev_state != "device": return
                self._analyze_device_props(raw)
            self._safe_after(0, self.refresh_dev_ui)

        def _apply_payload(payload):
            fid, fst = "", "none"
            for l in payload.splitlines():
                ps = l.split()
                if len(ps) >= 2 and ps[1] in ("device", "unauthorized", "offline"):
                    fid, fst = ps[0], ps[1]; break
            sig = f"{fid}:{fst}"
            if sig != self._prev_dev:
                self._prev_dev = sig
                with self.lock:
                    self.dev_id, self.dev_state, self.is_wifi = fid, fst, ":" in fid
                    if fst == "device":
                        self.dev_checks = {"desk": None, "free": None, "resize": None, "brand_tip": ""}
                        self.dev_info = "Android"
                    else:
                        self.dev_info = ""
                        self._no_virtual = False
                if fst == "device":
                    threading.Thread(target=_fetch_dev_meta, args=(fid,), daemon=True).start()
                self._safe_after(0, self.refresh_dev_ui)
            self._safe_after(0, self.update_bar)

        self._prev_dev = None
        self._safe_after(0, self.update_bar)
        while not self._closing:
            tp = None
            try:
                tp = subprocess.Popen(["adb", "track-devices"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
                with self.lock: self._track_proc = tp
                fd = tp.stdout.fileno()
                buf = b""
                while not self._closing:
                    r, _, _ = select.select([fd], [], [], 2.0)
                    if self._closing: break
                    if not r:
                        self._safe_after(0, self.update_bar); continue
                    chunk = os.read(fd, 4096)
                    if not chunk: break
                    buf += chunk
                    while len(buf) >= 4:
                        try: n = int(buf[:4], 16)
                        except ValueError: buf = b""; break
                        if len(buf) < 4 + n: break
                        payload = buf[4:4 + n].decode("utf-8", errors="ignore")
                        buf = buf[4 + n:]
                        _apply_payload(payload)
            except Exception: pass
            finally:
                with self.lock: self._track_proc = None
                if tp:
                    if tp.poll() is None:
                        try: tp.terminate(); tp.wait(1)
                        except Exception: pass
                    try:
                        if tp.stdout: tp.stdout.close()
                    except Exception: pass
            if not self._closing:
                _apply_payload(""); time.sleep(2)

    def detect_current_app(self):
        if self.dev_state != "device":
            self.show_msg(self.tr.get("M_NO_DEV", "Conecta el teléfono."), "#c0392b"); return
        dev = self.dev_id
        self.show_msg(I18N_V3.get(self.cfg["LANG_CODE"], I18N_V3["es"])["M_DET_APP"], "#2980b9", 3)
        def _worker():
            _, out, _ = run_cmd(["adb", "-s", dev, "shell", "dumpsys activity activities | grep -m1 -E 'mResumedActivity|topResumedActivity'"], 3)
            m = re.search(r"([a-zA-Z0-9._-]+)/(?:[a-zA-Z0-9._$-]+)", out)
            if m and m.group(1) not in ("com.android.launcher3", "com.transsion.hilauncher", "com.infinix.launcher"):
                pkg = m.group(1)
                def _apply():
                    self.var_app.set(pkg)
                    self.save_config()
                    self.show_msg(f"{I18N_V3.get(self.cfg['LANG_CODE'], I18N_V3['es'])['M_APP_OK']} {pkg}", "#1e8449", 5)
                self._safe_after(0, _apply)
            else:
                self.show_msg(I18N_V3.get(self.cfg["LANG_CODE"], I18N_V3["es"])["M_APP_OPEN_FIRST"], "#d35400", 5)
        threading.Thread(target=_worker, daemon=True).start()

    def on_net(self):
        with self.lock:
            if self.busy: return
            self.busy = True
            st, wifi = self.dev_state, self.is_wifi
        if st != "device":
            with self.lock: self.busy = False
            self.show_msg(self.tr.get("M_NO_USB", "Conecta USB primero."), "#c0392b"); return
        threading.Thread(target=self._wifi_off if wifi else self._wifi_on, daemon=True).start()

    def _render_wifi_card(self):
        if not hasattr(self, "badge_wifi"): return
        v3 = I18N_V3.get(self.cfg["LANG_CODE"], I18N_V3["es"])
        if self.dev_state != "device":
            self.badge_wifi.config(text=v3["W_NONE"], bg="#555555")
            self.lbl_wifi_detail.config(text=v3["W_SUB"])
            self.btn_wifi_tab.config(text=v3["W_USB_ON"]); return
        self.btn_wifi_tab.config(text=v3["W_USB_OFF"] if self.is_wifi else v3["W_USB_ON"])
        st = f" ({self.wifi_speed} Mbps)" if self.wifi_speed else ""
        if self.dev_id.startswith(("127.0.0.1:", "localhost:")):
            self.badge_wifi.config(text=v3["W_B_LOC"], bg="#1e8449"); self.lbl_wifi_detail.config(text=v3["W_D_LOC"])
        elif self.wifi_band == "5GHz":
            self.badge_wifi.config(text=v3["W_B_5G"], bg="#1e8449"); self.lbl_wifi_detail.config(text=v3["W_D_5G"] + st)
        elif self.wifi_band == "2.4GHz":
            self.badge_wifi.config(text=v3["W_B_24G"], bg="#d35400"); self.lbl_wifi_detail.config(text=v3["W_D_24G"] + st)
        else:
            self.badge_wifi.config(text=v3["W_B_ON"], bg="#2980b9"); self.lbl_wifi_detail.config(text=v3["W_D_ON"])

    def set_localhost_mode(self):
        self.var_wifi_ip.set("127.0.0.1")
        if self.var_wifi_port.get().strip() in ("", "5555"): self.var_wifi_port.set("")
        self.ent_wifi_port.focus_set()
        self.show_msg(I18N_V3.get(self.cfg["LANG_CODE"], I18N_V3["es"])["M_LOC"], "#2980b9", 6)

    def pair_wireless_adb(self):
        raw_ip = self.var_wifi_ip.get().strip()
        if ":" in raw_ip and not self.var_pair_port.get().strip():
            h, pt = raw_ip.rsplit(":", 1)
            self.var_wifi_ip.set(h)
            self.var_pair_port.set(pt)
        raw_ip = (self.var_wifi_ip.get().strip() or "127.0.0.1")
        pp = re.sub(r"\D", "", self.var_pair_port.get())
        pc = re.sub(r"\D", "", self.var_pair_code.get())
        if ":" in raw_ip:
            ip, embedded_p = raw_ip.split(":", 1)
            if not pp: pp = re.sub(r"\D", "", embedded_p)
            self.var_wifi_ip.set(ip.strip())
            if pp: self.var_pair_port.set(pp)
        else:
            ip = raw_ip
        if not re.match(r"^(\d{1,3}\.){3}\d{1,3}$", ip) or not all(0 <= int(x) <= 255 for x in ip.split(".")): self.show_msg(I18N_V3.get(self.cfg["LANG_CODE"], I18N_V3["es"])["M_IP_BAD"], "#c0392b", 4); return
        if ip in ("127.0.0.1", "localhost") and pp == "5555": self.show_msg(I18N_V3.get(self.cfg["LANG_CODE"], I18N_V3["es"])["M_LOCAL_P"], "#d35400", 5); return
        if not pp.isdigit() or not (1 <= int(pp) <= 65535): self.show_msg(I18N_V3.get(self.cfg["LANG_CODE"], I18N_V3["es"])["M_PAIR_PORT_BAD"], "#c0392b", 5); return
        if len(pc) != 6: self.show_msg(I18N_V3.get(self.cfg["LANG_CODE"], I18N_V3["es"])["M_CODE_BAD"], "#c0392b", 5); return
        with self.lock:
            if self.busy: return
            self.busy = True
        self.show_msg(I18N_V3.get(self.cfg["LANG_CODE"], I18N_V3["es"])["M_PAIRING"], "#2980b9", 5)
        def _w():
            try:
                _, out, err = run_cmd(["adb", "pair", f"{ip}:{pp}", pc], 6)
                low = (out + " " + err).lower()
                if "unknown command" in low or "android debug bridge version" in low or "usage:" in low:
                    self._safe_after(0, lambda: self.show_msg(I18N_V3.get(self.cfg["LANG_CODE"], I18N_V3["es"])["M_ADB_OLD"], "#d35400", 6))
                elif "paired" in (out + " " + err).lower():
                    self._safe_after(0, lambda: (self.var_pair_code.set(""), self.ent_wifi_port.focus_set()))
                    self.show_msg(I18N_V3.get(self.cfg["LANG_CODE"], I18N_V3["es"])["M_PAIRED"], "#1e8449", 7)
                else: self.show_msg(I18N_V3.get(self.cfg["LANG_CODE"], I18N_V3["es"])["M_PAIR_FAIL"], "#c0392b", 5)
            finally:
                with self.lock: self.busy = False
        threading.Thread(target=_w, daemon=True).start()

    def connect_manual_ip(self):
        ip, port = self.var_wifi_ip.get().strip(), self.var_wifi_port.get().strip() or "5555"
        if not re.match(r"^(\d{1,3}\.){3}\d{1,3}$", ip) or not all(0 <= int(x) <= 255 for x in ip.split(".")): self.show_msg(I18N_V3.get(self.cfg["LANG_CODE"], I18N_V3["es"])["M_IP_BAD"], "#c0392b", 4); return
        if not port.isdigit() or not (1 <= int(port) <= 65535): self.show_msg(I18N_V3.get(self.cfg["LANG_CODE"], I18N_V3["es"])["M_PORT_BAD"], "#c0392b", 4); return
        with self.lock:
            if self.busy: return
            self.busy = True
        self.show_msg(I18N_V3.get(self.cfg["LANG_CODE"], I18N_V3["es"])["M_CONN"], "#2980b9", 4)
        def _w():
            try:
                _, out, _ = run_cmd(["adb", "connect", f"{ip}:{port}"], 4)
                if "connected" in out.lower():
                    self._safe_after(0, lambda: (self.cfg.update({"LAST_WIFI_IP": ip}), self.save_config()))
                    self.show_msg(I18N_V3.get(self.cfg["LANG_CODE"], I18N_V3["es"])["M_CONN_OK"].format(ip, port), "#1e8449", 5)
                else: self.show_msg(I18N_V3.get(self.cfg["LANG_CODE"], I18N_V3["es"])["M_CONN_FAIL"], "#c0392b", 5)
            finally:
                with self.lock: self.busy = False
        threading.Thread(target=_w, daemon=True).start()

    def _wifi_on(self):
        try:
            dev = self.dev_id
            _, out, _ = run_cmd(["adb", "-s", dev, "shell", "ip -4 -o addr show"], 3)
            ip = next((re.search(r"inet\s+(\d+\.\d+\.\d+\.\d+)", l).group(1) for l in out.splitlines() if re.search(r"\b(wlan|swlan)\d*\b", l) and re.search(r"inet\s+(\d+\.\d+\.\d+\.\d+)", l)), "")
            if not ip: self.show_msg(self.tr.get("M_NO_IP", "Sin IP Wi-Fi."), "#c0392b"); return
            run_cmd(["adb", "-s", dev, "tcpip", "5555"], 4); time.sleep(1)
            ok = False
            for _ in range(4):
                if "connected" in run_cmd(["adb", "connect", f"{ip}:5555"], 3)[1].lower():
                    ok = True; break
                time.sleep(1.5)
            if ok:
                def _save_ip():
                    self.cfg["LAST_WIFI_IP"] = ip
                    if hasattr(self, "var_wifi_ip"): self.var_wifi_ip.set(ip)
                    self.save_config()
                self._safe_after(0, _save_ip)
                self.show_msg(I18N_V3.get(self.cfg["LANG_CODE"], I18N_V3["es"])["M_WIFI_OK"].format(ip), "#1e8449", 7)
            else:
                run_cmd(["adb", "-s", dev, "usb"], 3); self.show_msg(I18N_V3.get(self.cfg["LANG_CODE"], I18N_V3["es"])["M_WIFI_FAIL"], "#c0392b", 6)
        finally:
            with self.lock: self.busy = False

    def _wifi_off(self):
        try:
            dev = self.dev_id
            if not dev.startswith(("127.0.0.1:", "localhost:")):
                run_cmd(["adb", "-s", dev, "usb"], 3)
            run_cmd(["adb", "disconnect", dev], 3)
            self.show_msg(I18N_V3.get(self.cfg["LANG_CODE"], I18N_V3["es"])["M_WIFI_OFF_OK"], "#1e8449", 7)
        finally:
            with self.lock: self.busy = False

    def on_start(self):
        with self.lock:
            if self.busy: return
            self.busy = True
        if not self.ver_ready:
            with self.lock: self.busy = False
            self.show_msg(I18N_V3.get(self.cfg["LANG_CODE"], I18N_V3["es"])["M_WAIT_SCRCPY"], "#d35400", 2); return
        if self.dev_state != "device":
            with self.lock: self.busy = False
            self.show_msg(self.tr.get("M_NO_DEV", "Conecta el teléfono."), "#c0392b"); return
        if self.ent_res_cust.winfo_ismapped():
            self.on_custom_res_done()
            if self.ent_res_cust.winfo_ismapped():
                with self.lock: self.busy = False
                return
        self.save_config(); v, _ = self.eff_ver()
        if self.cfg["SAVED_MODO"] == "virtual" and v < 300:
            with self.lock: self.busy = False
            self.show_msg(self.tr.get("M_NO_V3", "Requiere scrcpy 3.0+."), "#c0392b"); return
        if self.cfg["SAVED_MODO"] == "virtual" and getattr(self, "_no_virtual", False):
            with self.lock: self.busy = False
            self.show_msg(I18N_V3.get(self.cfg["LANG_CODE"], I18N_V3["es"])["M_NO_VIRT_GO"], "#c0392b", 6); return
        if self.cfg["SAVED_MODO"] == "virtual" and self.dev_sdk >= 34 and self.cfg.get("SAVED_APP", "") == "Ninguna (Escritorio vacío)":
            self.show_msg(I18N_V3.get(self.cfg["LANG_CODE"], I18N_V3["es"])["M_TIP_A14"], "#d35400", 6)
        self.btn_start.config(state="disabled")
        threading.Thread(target=self._run_scrcpy, args=(dict(self.cfg), self.dev_id, v), daemon=True).start()

    def _run_scrcpy(self, cfg, dev, v):
        try:
            cmd = ["scrcpy", "-s", dev, f"--max-fps={cfg['SAVED_FPS']}", "--stay-awake"]
            if v < 200: cmd.append("--no-mipmaps")
            if v >= 200:
                cmd += [f"--video-bit-rate={cfg['SAVED_MBPS']}", f"--video-codec={cfg['SAVED_CODEC']}", f"--mouse={cfg['SAVED_MOUSE']}"]
                if cfg["SAVED_RENDER"] != "auto": cmd.append(f"--render-driver={cfg['SAVED_RENDER']}")
                if not cfg["SAVED_AUDIO"]: cmd.append("--no-audio")
            else:
                cmd += ["-b", cfg["SAVED_MBPS"]]
            if cfg["SAVED_SCREEN_OFF"] and not dev.startswith(("127.0.0.1:", "localhost:")): cmd.append("--turn-screen-off")
            if cfg["SAVED_FULLSCREEN"]: cmd.append("-f")
            if cfg["SAVED_MODO"] == "virtual":
                cmd.append(f"--new-display={cfg['SAVED_RES']}/{cfg['SAVED_DPI']}")
                sel = cfg.get("SAVED_APP", "")
                pkg = APPS_CATALOG.get(sel, sel if "." in sel and re.fullmatch(r"[a-zA-Z0-9._-]+", sel) else "")
                if pkg: cmd.append(f"--start-app=+{pkg}")
            else:
                cmd += ["-m", "800"]
            _, prev, _ = run_cmd(["adb", "-s", dev, "shell", "settings get global stay_on_while_plugged_in"], 2)
            prev = prev if prev and prev.isdigit() else "0"
            try:
                sfd = os.open(STAY_PENDING, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
                with os.fdopen(sfd, "w", encoding="utf-8") as sf: sf.write(prev)
            except Exception: pass
            with self.lock: self.stay_restore = (dev, prev)
            self.show_msg(I18N_V3.get(self.cfg["LANG_CODE"], I18N_V3["es"])["M_STARTING"], "#2980b9", 8)
            try:
                p = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
            except Exception as e:
                self.last_error = repr(e)
                self.show_msg(I18N_V3.get(self.cfg["LANG_CODE"], I18N_V3["es"])["M_SCRCPY_ERR"].format(e), "#c0392b", 6); return
            with self.lock: self.proc = p
            _, err = p.communicate()
            if not self._closing and p.returncode not in (0, -15):
                self.last_error = f"CMD: {' '.join(cmd)}\nRC: {p.returncode}\n{err}"
                self.export_log(True)
                self.show_msg(I18N_V3.get(self.cfg["LANG_CODE"], I18N_V3["es"])["M_SCRCPY_ERR"].format(p.returncode), "#c0392b", 7)
        finally:
            with self.lock:
                self.proc = None; st = self.stay_restore; self.stay_restore = None
            if st:
                rc, _, _ = run_cmd(["adb", "-s", st[0], "shell", "settings", "put", "global", "stay_on_while_plugged_in", st[1]], 2)
                if rc == 0 and os.path.isfile(STAY_PENDING):
                    try: os.remove(STAY_PENDING)
                    except Exception: pass
            with self.lock: self.busy = False
            self._safe_after(0, lambda: self.btn_start.config(state="normal"))

    def export_log(self, auto=False):
        try:
            fd, tmp = tempfile.mkstemp(dir=os.path.dirname(LOG_FILE) or ".", prefix=".odlog_", suffix=".tmp")
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                f.write(f"OpenDesk {VERSION} | scrcpy {self.scrcpy_raw} | Dev: {self.dev_info}\nCFG: {copy.deepcopy(self.cfg)}\nERR:\n{self.last_error}\n")
            os.chmod(tmp, 0o600)
            os.replace(tmp, LOG_FILE)
            if not auto: self.show_msg(I18N_V3.get(self.cfg["LANG_CODE"], I18N_V3["es"])["M_LOG_SAVED"].format(LOG_FILE), "#1e8449", 5)
        except Exception: pass

    def on_close(self):
        self._closing = True
        self.save_config()
        with self.lock: p, tp, st = self.proc, self._track_proc, self.stay_restore
        for proc in (p, tp):
            if proc and proc.poll() is None:
                try: proc.terminate(); proc.wait(2)
                except Exception: pass
        if st:
            rc, _, _ = run_cmd(["adb", "-s", st[0], "shell", "settings", "put", "global", "stay_on_while_plugged_in", st[1]], 2)
            if rc == 0 and os.path.isfile(STAY_PENDING):
                try: os.remove(STAY_PENDING)
                except Exception: pass
        time.sleep(0.2)
        self.destroy()

if __name__ == "__main__":
    OpenDeskApp().mainloop()
