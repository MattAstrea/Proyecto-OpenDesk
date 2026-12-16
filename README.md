# Proyecto OpenDesk (Alfa 0.1)

**Español:** Interfaz gráfica ultraligera en **Python 3 + Tkinter** para convertir tu teléfono Android en un **Escritorio Virtual** o espejo fluido en distribuciones Linux de bajos recursos (impulsado por `scrcpy`).

**English:** Ultralight **Python 3 + Tkinter** GUI to turn your Android phone into a **Virtual Desktop** or low-resource smooth mirror on Linux (powered by `scrcpy`).

---

## Capturas / Screenshots

### 1. Sin dispositivo conectado / No device connected
![Sin conexión](assets/sin-conexion.png)

### 2. Dispositivo detectado por USB / USB device detected
![Conectado](assets/conectado.png)

### 3. Modo Escritorio Virtual activo / Virtual Desktop mode active
![Escritorio Virtual](assets/escritorio-virtual.png)

---

## Características principales / Key Features
* **Consumo mínimo de RAM:** Diseñado y probado en hardware real de bajos recursos (Canaima Educativa EF10MI2 (conocida popularmente como "Letras Rojas", 2 GB de RAM) y **Loc-OS Linux 32-bit**).
* **Detección automática por ADB:** Verifica en tiempo real si el dispositivo Android está conectado y autorizado antes de lanzar la sesión.
* **Pantalla virtual dedicada (`--new-display`):** Crea un entorno de escritorio independiente sin afectar la pantalla física del teléfono (manteniéndola apagada para ahorrar batería y temperatura).
* **Renderizado optimizado:** Usa OpenGL ES 2 (`opengles2`) y control de ratón físico mediante UHID (`--mouse=uhid`) para máxima fluidez.

---

## Requisitos / Requirements
* Distribución Linux ligera (probado en Loc-OS 32-bit / Debian / AntiX).
* `scrcpy` (v3.0 o superior) y `adb` instalados en el sistema.
* `yad` (Yet Another Dialog) para la interfaz gráfica.
* Smartphone Android con **Depuración USB** activada.

---

## Instalación rápida / Quick Installation

Clona el repositorio, otorga permisos de ejecución y corre el instalador automático:

```bash
git clone https://github.com/MattAstrea/Proyecto-OpenDesk.git
cd Proyecto-OpenDesk
chmod +x install.sh opendesk.py
./install.sh
```

## Uso / Usage

Conecta tu smartphone Android mediante cable USB y ejecuta:

```bash
python3 opendesk.py
```

---

## Apoya el proyecto / Support the Project

**Español:** Si **Proyecto OpenDesk** te ayudó a darle nueva vida a tu laptop de bajos recursos y quieres apoyar el desarrollo de futuras versiones, puedes contribuir sin comisiones a través de **Binance Pay**:

**English:** If **Proyecto OpenDesk** helped give new life to your low-spec laptop and you want to support future releases, you can contribute fee-free via **Binance Pay**:

* **Binance Pay ID (UID):** 1056771332
