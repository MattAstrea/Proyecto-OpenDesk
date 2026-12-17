# Proyecto OpenDesk (Alpha-v0.3)

**Español:** Interfaz gráfica ultraligera en **Python 3 + Tkinter** para convertir tu teléfono Android en un **Escritorio Virtual** o espejo fluido en distribuciones Linux de bajos recursos y Termux + Termux-X11 (impulsado por `scrcpy`).

**English:** Ultralight **Python 3 + Tkinter** GUI to turn your Android phone into a **Virtual Desktop** or low-resource smooth mirror on Linux and Termux + Termux-X11 (powered by `scrcpy`).

---

## Novedades en Alpha-v0.3 / What's New in Alpha-v0.3
* **Perfiles inteligentes + Modo Personalizado (`custom`):** Detección automática del hardware y capa Android (MIUI/HyperOS, OneUI, ColorOS, XOS/HiOS, Android Go y TV Box) con persistencia real del perfil manual sin sobrescrituras.
* **Diagnóstico visual de requisitos:** Verificación en tiempo real de *Forzar modo escritorio*, *Ventanas libres* y *Actividades redimensionables* con consejos específicos por fabricante.
* **ADB inalámbrico mejorado (`adb pair` + Wi-Fi):** Soporte directo de formato `IP:Puerto`, validación estricta de octetos IPv4 (`0..255`), cambio rápido USB ↔ Wi-Fi y aviso si `adb < 30.0`.
* **Multi-idioma completo (5 idiomas) + Temas en vivo:** Interfaz compacta (`480x350 px`) traducida al 100 % en `Español`, `English`, `Français`, `Русский` e `Italiano`, con temas Oscuro y Claro instantáneos.
* **Seguridad y soporte Termux + Termux-X11:** Configuración atómica (`~/.config/opendesk/config.json`) con permisos estrictos (`0700`/`0600`), hilos sincronizados (`RLock`) e instalador multi-entorno (`install.sh`).

---

## Capturas / Screenshots

### 1. Interfaz Principal (Alpha-v0.3): Español, English y Modo Claro / Main UI

| Español (Conectado) | English (Connected) | Tema Claro / Light Theme |
| :---: | :---: | :---: |
| ![Modo Oscuro](assets/modo-oscuro.png) | ![Connected English](assets/connected-english.png) | ![Modo Claro](assets/modo-claro.png) |

| Estado Desconectado (ES) | Disconnected State (EN) |
| :---: | :---: |
| ![Desconectado ES](assets/desconectado-es.png) | ![Disconnected EN](assets/disconnected-en.png) |
### 2. Escritorio Virtual y Cloud Gaming / Virtual Desktop & Cloud Gaming

| Escritorio Virtual / Virtual Desktop | GeForce NOW / OpenNOW |
| :---: | :---: |
| ![Escritorio Virtual](assets/escritorio-virtual.png) | ![GeForce NOW](assets/geforce-now.png) |

### 3. Emulación y Multimedia / Emulation & Media

| PPSSPP (Gran Turismo) en Escritorio Virtual | Modo Espejo Horizontal (PPSSPP) |
| :---: | :---: |
| ![Gran Turismo PSP](assets/gran-turismo-psp.png) | ![Modo Espejo PSP](assets/espejo-psp.png) |

| YouTube en Escritorio Virtual | VLC Media Player en Escritorio Virtual |
| :---: | :---: |
| ![YouTube](assets/youtube.png) | ![VLC](assets/vlc.png) |

---

## Características principales / Key Features
* **Consumo mínimo de RAM:** Diseñado y probado en hardware real de bajos recursos (Canaima Educativa EF10MI2 *"Letras Rojas"*, 2 GB de RAM, y **Loc-OS Linux 32-bit**).
* **Detección instantánea por ADB (`track-devices`):** Detecta conexión USB o Wi-Fi en tiempo real sin consumir ciclos de CPU en espera.
* **Pantalla virtual dedicada (`--new-display`):** Crea un entorno de escritorio independiente sin encender la pantalla física del teléfono (ahorrando batería y temperatura).
* **Renderizado y entrada optimizados:** Usa OpenGL ES 2 (`--render-driver=opengles2`), desactiva mipmaps (`--no-mipmaps`) y controla el ratón físico mediante UHID (`--mouse=uhid`).

---

## Requisitos / Requirements
* Distribución Linux ligera (probado en Loc-OS 32-bit / Debian / AntiX).
* `python3` y `python3-tk` (Tkinter).
* `scrcpy` (v3.0+ recomendado para Escritorio Virtual; compatible con v2.x y v1.x en Modo Espejo) y `adb`.
* Smartphone Android con **Depuración USB** activada.

---

## Instalación rápida / Quick Installation

Clona el repositorio, otorga permisos de ejecución y corre el instalador automático:

```bash
git clone
https://github.com/MattAstrea/Proyecto-OpenDesk
cd Proyecto-OpenDesk
chmod +x install.sh opendesk.py
./install.sh
```

Una vez instalado, ejecútalo desde tu menú de aplicaciones (**Proyecto OpenDesk**), desde el acceso directo del escritorio o escribiendo `opendesk` en la terminal.

---

## Créditos y Reconocimientos / Credits & Acknowledgments
* **Proyecto OpenDesk** es una interfaz independiente de código abierto desarrollada por [MattAstrea](https://github.com/MattAstrea/Proyecto-OpenDesk).
* Impulsado por **[scrcpy](https://github.com/genymobile/scrcpy)**, creado y mantenido por **Romain Vimont ([rom1v](https://github.com/rom1v)) / Genymobile** bajo licencia Apache 2.0.

---

## Apoya el Proyecto / Support the Project

**Español:** Si **Proyecto OpenDesk** te resulta útil y deseas apoyar su desarrollo continuo o contribuir para adquirir mejores equipos de prueba y hardware, puedes realizar un aporte voluntario a través de **Binance Pay**:

**English:** If you find **Proyecto OpenDesk** useful and would like to support ongoing development or help fund better testing hardware, voluntary contributions are welcome via **Binance Pay**:

* **Binance Pay ID:** `1056771332`
