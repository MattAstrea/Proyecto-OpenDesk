# Proyecto OpenDesk (Alfa v1.0)

**Español:** Interfaz gráfica ultraligera en **Python 3 + Tkinter** para convertir tu teléfono Android en un **Escritorio Virtual** o espejo fluido en distribuciones Linux de bajos recursos (impulsado por `scrcpy`).

**English:** Ultralight **Python 3 + Tkinter** GUI to turn your Android phone into a **Virtual Desktop** or low-resource smooth mirror on Linux (powered by `scrcpy`).

---

## Novedades en Alfa v1.0 / What's New in Alfa v1.0
* **Interfaz nativa en Python 3 + Tkinter (`460x290 px`):** Compacta y optimizada para pantallas netbook (`1024x600`), eliminando la dependencia de `yad`.
* **Temas Oscuro y Claro en vivo:** Cambio instantáneo con indicadores visuales verdes (`✓`) y soporte multi-idioma (`Español`, `English`, `Français`, `Русский`, `Italiano`).
* **Catálogo de apps + detector en vivo (`?`):** Lanza apps directamente en el Escritorio Virtual o detecta el paquete de la app abierta en tu teléfono con un clic.
* **Modo Wi-Fi (ADB TCP/IP) y retorno a USB:** Conecta y desconecta el modo inalámbrico desde la misma barra de estado.
* **Motor asíncrono de 0% CPU en reposo:** Monitoreo instantáneo mediante `adb track-devices` con `select`, cola *thread-safe* para Tkinter, escritura atómica de configuración (`~/.opendesk.conf`) y recuperación automática ante cortes de energía.

---

## Capturas / Screenshots

### 1. Interfaz Principal: Tema Oscuro y Tema Claro / Main UI: Dark & Light Themes

| Tema Oscuro / Dark Theme | Tema Claro / Light Theme |
| :---: | :---: |
| ![Modo Oscuro](assets/modo-oscuro.png) | ![Modo Claro](assets/modo-claro.png) |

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
