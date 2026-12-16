#!/usr/bin/env python3
import os
import re
import subprocess
import tempfile
import threading
import time
import webbrowser
import tkinter as tk
from tkinter import ttk

VERSION = "Alfa 0.1"
GITHUB_URL = "https://github.com"
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
LANG_DIR = os.path.join(BASE_DIR, "lang")
CONF_FILE = os.path.expanduser("~/.opendesk.conf")
LOG_FILE = os.path.expanduser("~/opendesk_reporte.log")

LANG_MAP = {
    "Español": "es",
    "English": "en",
    "Français": "fr",
    "Русский": "ru",
    "Italiano": "it",
}
REV_LANG_MAP = {v: k for k, v in LANG_MAP.items()}

THEMES = {
    "dark": {
        "bg": "#121212",
        "fg": "#e0e0e0",
        "panel": "#1a1a1a",
        "field": "#242424",
        "btn": "#282828",
        "btn_act": "#363636",
        "accent": "#2980b9",
        "toast": "#1e8449",
        "link": "#5dade2",
    },
    "light": {
        "bg": "#e5e9f0",
        "fg": "#2e3440",
        "panel": "#eceff4",
        "field": "#d8dee9",
        "btn": "#d0d7e2",
        "btn_act": "#c1cad8",
        "accent": "#5e81ac",
        "toast": "#1e8449",
        "link": "#3b5998",
    }
}

_CFG_ALLOWED = {
    "SAVED_CODEC": {"h264", "h265"},
    "SAVED_MOUSE": {"uhid", "sdk"},
    "SAVED_RENDER": {"opengles2", "auto", "opengl"},
    "SAVED_MODO": {"virtual", "mirror"},
    "THEME": {"dark", "light"},
    "LANG_CODE": {"es", "en", "fr", "ru", "it"},
    "SCRCPY_PROFILE": {"Auto", "3.0+", "2.0+", "1.x"},
    "SAVED_SCREEN_OFF": {"TRUE", "FALSE"},
    "SAVED_AUDIO": {"TRUE", "FALSE"},
    "SAVED_FULLSCREEN": {"TRUE", "FALSE"},
}
_CFG_REGEX = {
    "SAVED_RES": re.compile(r"^\d{3,4}x\d{3,4}$"),
    "SAVED_DPI": re.compile(r"^\d{2,3}$"),
    "SAVED_MBPS": re.compile(r"^\d{1,2}[MG]$"),
    "SAVED_FPS": re.compile(r"^\d{1,3}$"),
}

def load_lang_dict(code):
    strings = {}
    path = os.path.join(LANG_DIR, f"{code}.sh")
    if not os.path.isfile(path):
        path = os.path.join(LANG_DIR, "es.sh")
    if os.path.isfile(path):
        with open(path, "r", encoding="utf-8", errors="ignore") as f:
            content = f.read()
        for m in re.finditer(r'([A-Z0-9_]+)="((?:\\.|[^"\\])*)"', content):
            key, val = m.group(1), m.group(2)
            val = val.replace("$VERSION", VERSION).replace("\\n", "\n")
            strings[key] = val
    return strings

def run_cmd(cmd, timeout=3):
    try:
        res = subprocess.run(
            cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            text=True, timeout=timeout
        )
        return res.returncode, res.stdout.strip(), res.stderr.strip()
    except Exception as e:
        return -1, "", str(e)

class OpenDeskApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self._state_lock = threading.RLock()
        self._scrcpy_proc = None
        self._stay_restore = None
        self._adb_track_proc = None
        self.geometry("460x285")
        self.resizable(False, False)

        self.res_actual = "1024x600"
        self.scrcpy_ver = 300
        self.scrcpy_raw = "..."
        self.has_v2 = True
        self.has_v3 = True

        self.dev_id = ""
        self.dev_state = "none"
        self.dev_info = ""
        self.last_device_id = ""
        self.last_error = "Sin errores recientes."
        self.is_wifi = False
        self.busy = False
        self.toast_until = 0.0

        self.cfg = {
            "LANG_CODE": "es",
            "THEME": "dark",
            "SAVED_MODO": "virtual",
            "SAVED_RES": "1024x600",
            "SAVED_DPI": "210",
            "SAVED_MBPS": "4M",
            "SAVED_FPS": "60",
            "SAVED_CODEC": "h264",
            "SAVED_MOUSE": "uhid",
            "SAVED_RENDER": "opengles2",
            "SCRCPY_PROFILE": "Auto",
            "SAVED_SCREEN_OFF": "TRUE",
            "SAVED_AUDIO": "FALSE",
            "SAVED_FULLSCREEN": "TRUE",
            "LAST_DEVICE_ID": "",
        }
        self.load_config()
        self.tr = load_lang_dict(self.cfg["LANG_CODE"])

        self.build_ui()
        self.apply_theme()
        self.apply_language()
        self.protocol("WM_DELETE_WINDOW", self.on_close)
        threading.Thread(target=self.monitor_loop, daemon=True).start()

    def load_config(self):
        if not os.path.isfile(CONF_FILE):
            return
        try:
            with open(CONF_FILE, "r", encoding="utf-8", errors="ignore") as f:
                for line in f:
                    line = line.strip()
                    if "=" not in line or line.startswith("#"):
                        continue
                    k, v = line.split("=", 1)
                    v = v.strip().strip('"').strip("'")
                    if k in self.cfg:
                        self.cfg[k] = v
            if self.cfg["SAVED_MODO"] not in ("virtual", "mirror"):
                self.cfg["SAVED_MODO"] = "mirror" if "Espejo" in self.cfg["SAVED_MODO"] else "virtual"
            if self.cfg["THEME"] not in THEMES:
                self.cfg["THEME"] = "dark"
            self.last_device_id = self.cfg["LAST_DEVICE_ID"]
        except Exception:
            pass
        self._sanitize_cfg()

    def _sanitize_cfg(self):
        defaults = {"SAVED_CODEC": "h264", "SAVED_MOUSE": "uhid", "SAVED_RENDER": "opengles2", "SAVED_MODO": "virtual", "THEME": "dark", "LANG_CODE": "es", "SCRCPY_PROFILE": "Auto", "SAVED_SCREEN_OFF": "TRUE", "SAVED_AUDIO": "FALSE", "SAVED_FULLSCREEN": "TRUE", "SAVED_RES": "1024x600", "SAVED_DPI": "210", "SAVED_MBPS": "4M", "SAVED_FPS": "60"}
        for k, ok_set in _CFG_ALLOWED.items():
            if self.cfg.get(k) not in ok_set:
                self.cfg[k] = defaults[k]
        for k, rx in _CFG_REGEX.items():
            if not rx.match(str(self.cfg.get(k, ""))):
                self.cfg[k] = defaults[k]

    def save_config(self):
        if threading.current_thread() is not threading.main_thread():
            return
        self.cfg["LANG_CODE"] = LANG_MAP.get(self.var_lang.get(), "es")
        self.cfg["SAVED_MODO"] = "virtual" if self.var_mode.get() == self.tr.get("T_M_VIRT", "Escritorio Virtual (Android 13+)") else "mirror"
        self.cfg["SAVED_RES"] = self.var_res.get()
        self.cfg["SAVED_DPI"] = self.var_dpi.get()
        self.cfg["SAVED_MBPS"] = self.var_mbps.get()
        self.cfg["SAVED_FPS"] = self.var_fps.get()
        self.cfg["SAVED_CODEC"] = self.var_codec.get()
        self.cfg["SAVED_MOUSE"] = self.var_mouse.get()
        self.cfg["SAVED_RENDER"] = self.var_render.get()
        self.cfg["SAVED_SCREEN_OFF"] = "TRUE" if self.var_scroff.get() else "FALSE"
        self.cfg["SAVED_AUDIO"] = "TRUE" if self.var_audio.get() else "FALSE"
        self.cfg["SAVED_FULLSCREEN"] = "TRUE" if self.var_full.get() else "FALSE"
        self.cfg["LAST_DEVICE_ID"] = self.last_device_id
        try:
            fd, tmp_path = tempfile.mkstemp(dir=os.path.dirname(CONF_FILE), prefix=".opendesk_")
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                for k, v in self.cfg.items():
                    f.write(f'{k}="{v}"\n')
            os.replace(tmp_path, CONF_FILE)
        except Exception:
            pass

    def _close_menu(self, menu):
        try:
            menu.unpost()
        except Exception:
            pass
        if getattr(self, "_open_menu", None) == menu:
            self._open_menu = None

    def _on_root_click(self, event):
        m = getattr(self, "_open_menu", None)
        if m is None:
            return
        w = event.widget
        while w is not None:
            if getattr(w, "_is_selector_widget", False):
                return
            w = w.master
        self._close_menu(m)

    def make_select(self, parent, var, values, cmd, width=10):
        box = tk.Frame(parent, borderwidth=0, highlightthickness=0, cursor="hand2")
        box._is_selector_widget = True
        lbl_val = tk.Label(box, textvariable=var, anchor="w", padx=6, pady=3, width=width, font=("Sans", 9))
        lbl_arr = tk.Label(box, text="▾", anchor="e", padx=6, pady=3, font=("Sans", 9))
        lbl_val.pack(side="left", fill="x", expand=True)
        lbl_arr.pack(side="right")

        menu = tk.Menu(box, tearoff=0, relief="flat", borderwidth=0, font=("Sans", 9))
        box._menu = menu
        box._parts = (box, lbl_val, lbl_arr)

        def open_now(_event=None):
            prev = getattr(self, "_open_menu", None)
            if prev is not None and prev != menu:
                self._close_menu(prev)
            self._open_menu = menu
            menu.post(box.winfo_rootx(), box.winfo_rooty() + box.winfo_height())
            return "break"

        for w in (box, lbl_val, lbl_arr):
            w.bind("<Button-1>", open_now)
        menu.bind("<Escape>", lambda e: (self._close_menu(menu), "break")[1])

        self.rebuild_menu(box, var, values, cmd)
        self.select_widgets.append(box)
        return box

    def rebuild_menu(self, box, var, values, cmd):
        menu = box._menu
        menu.delete(0, "end")
        for v in values:
            def pick(val=v):
                var.set(val)
                self._open_menu = None
                cmd()
            menu.add_command(label=f"  {v}  ", command=pick)

    def build_ui(self):
        self.select_widgets = []
        self.style = ttk.Style(self)
        try:
            self.style.theme_use("clam")
        except Exception:
            pass

        self.bind("<Button-1>", self._on_root_click, add="+")
        self.nb = ttk.Notebook(self)
        self.nb.pack(fill="both", expand=True, padx=4, pady=(4, 0))

        self.tab1 = ttk.Frame(self.nb, padding=6)
        self.tab2 = ttk.Frame(self.nb, padding=6)
        self.tab3 = ttk.Frame(self.nb, padding=6)
        self.nb.add(self.tab1, text="Conexión")
        self.nb.add(self.tab2, text="Avanzado")
        self.nb.add(self.tab3, text="Atajos y Ayuda")

        # --- TAB 1: CONEXIÓN ---
        f_stat = ttk.Frame(self.tab1)
        f_stat.pack(fill="x", pady=(0, 6))
        self.lbl_dot = tk.Label(f_stat, text="●", fg="#e74c3c", font=("Sans", 11, "bold"))
        self.lbl_dot.pack(side="left")
        self.lbl_status = ttk.Label(f_stat, text="", font=("Sans", 9, "bold"))
        self.lbl_status.pack(side="left", padx=4)

        f_grid1 = ttk.Frame(self.tab1)
        f_grid1.pack(fill="x", pady=2)
        f_grid1.columnconfigure(1, weight=1)

        self.lbl_mode = ttk.Label(f_grid1, text="")
        self.lbl_mode.grid(row=0, column=0, sticky="w", pady=3, padx=(0, 8))
        self.var_mode = tk.StringVar(value="Escritorio Virtual (Android 13+)")
        self.cb_mode = self.make_select(f_grid1, self.var_mode, ["Escritorio Virtual (Android 13+)", "Espejo Fluido (Android 12- / Go)"], self.on_adv_change, width=28)
        self.cb_mode.grid(row=0, column=1, columnspan=2, sticky="ew", pady=3)

        self.lbl_lang = ttk.Label(f_grid1, text="Idioma / Language:")
        self.lbl_lang.grid(row=1, column=0, sticky="w", pady=3, padx=(0, 8))
        self.var_lang = tk.StringVar(value=REV_LANG_MAP.get(self.cfg["LANG_CODE"], "Español"))
        self.cb_lang = self.make_select(f_grid1, self.var_lang, list(LANG_MAP.keys()), self.on_lang_change, width=11)
        self.cb_lang.grid(row=1, column=1, sticky="w", pady=3)

        self.btn_theme = ttk.Button(f_grid1, command=self.on_toggle_theme, width=13)
        self.btn_theme.grid(row=1, column=2, sticky="e", pady=3)

        f_chk = ttk.Frame(self.tab1)
        f_chk.pack(fill="x", pady=(6, 0))
        self.var_scroff = tk.BooleanVar(value=self.cfg["SAVED_SCREEN_OFF"] == "TRUE")
        self.var_audio = tk.BooleanVar(value=self.cfg["SAVED_AUDIO"] == "TRUE")
        self.var_full = tk.BooleanVar(value=self.cfg["SAVED_FULLSCREEN"] == "TRUE")

        self.chk_scroff = ttk.Checkbutton(f_chk, variable=self.var_scroff, command=self.save_config)
        self.chk_scroff.grid(row=0, column=0, sticky="w", padx=(0, 12))
        self.chk_audio = ttk.Checkbutton(f_chk, variable=self.var_audio, command=self.save_config)
        self.chk_audio.grid(row=0, column=1, sticky="w")
        self.chk_full = ttk.Checkbutton(f_chk, variable=self.var_full, command=self.save_config)
        self.chk_full.grid(row=1, column=0, columnspan=2, sticky="w", pady=(2, 0))

        # --- TAB 2: AVANZADO ---
        self.tab2.columnconfigure(1, weight=1)
        self.tab2.columnconfigure(3, weight=1)

        def uvals(cur, items):
            res = [cur] if cur else []
            for i in items:
                if i not in res:
                    res.append(i)
            return res

        self.lbl_res = ttk.Label(self.tab2)
        self.lbl_res.grid(row=0, column=0, sticky="w", pady=3, padx=(0, 4))
        self.var_res = tk.StringVar(value=self.cfg["SAVED_RES"])
        cb_res = self.make_select(self.tab2, self.var_res, uvals(self.cfg["SAVED_RES"], ["1024x600", "1280x720", "1366x768", "800x480"]), self.on_adv_change, width=9)
        cb_res.grid(row=0, column=1, sticky="w", pady=3)

        self.lbl_dpi = ttk.Label(self.tab2)
        self.lbl_dpi.grid(row=0, column=2, sticky="w", pady=3, padx=(8, 4))
        self.var_dpi = tk.StringVar(value=self.cfg["SAVED_DPI"])
        cb_dpi = self.make_select(self.tab2, self.var_dpi, uvals(self.cfg["SAVED_DPI"], ["210", "180", "160", "240"]), self.on_adv_change, width=7)
        cb_dpi.grid(row=0, column=3, sticky="w", pady=3)

        self.lbl_mbps = ttk.Label(self.tab2)
        self.lbl_mbps.grid(row=1, column=0, sticky="w", pady=3, padx=(0, 4))
        self.var_mbps = tk.StringVar(value=self.cfg["SAVED_MBPS"])
        cb_mbps = self.make_select(self.tab2, self.var_mbps, uvals(self.cfg["SAVED_MBPS"], ["4M", "2M", "6M", "8M", "10M", "12M", "16M"]), self.on_adv_change, width=9)
        cb_mbps.grid(row=1, column=1, sticky="w", pady=3)

        self.lbl_fps = ttk.Label(self.tab2)
        self.lbl_fps.grid(row=1, column=2, sticky="w", pady=3, padx=(8, 4))
        self.var_fps = tk.StringVar(value=self.cfg["SAVED_FPS"])
        cb_fps = self.make_select(self.tab2, self.var_fps, uvals(self.cfg["SAVED_FPS"], ["60", "30", "45", "20", "120"]), self.on_adv_change, width=7)
        cb_fps.grid(row=1, column=3, sticky="w", pady=3)

        self.lbl_codec = ttk.Label(self.tab2)
        self.lbl_codec.grid(row=2, column=0, sticky="w", pady=3, padx=(0, 4))
        self.var_codec = tk.StringVar(value=self.cfg["SAVED_CODEC"])
        cb_codec = self.make_select(self.tab2, self.var_codec, uvals(self.cfg["SAVED_CODEC"], ["h264", "h265"]), self.on_adv_change, width=9)
        cb_codec.grid(row=2, column=1, sticky="w", pady=3)

        self.lbl_mouse = ttk.Label(self.tab2)
        self.lbl_mouse.grid(row=2, column=2, sticky="w", pady=3, padx=(8, 4))
        self.var_mouse = tk.StringVar(value=self.cfg["SAVED_MOUSE"])
        cb_mouse = self.make_select(self.tab2, self.var_mouse, uvals(self.cfg["SAVED_MOUSE"], ["uhid", "sdk"]), self.on_adv_change, width=7)
        cb_mouse.grid(row=2, column=3, sticky="w", pady=3)

        self.lbl_render = ttk.Label(self.tab2)
        self.lbl_render.grid(row=3, column=0, sticky="w", pady=3, padx=(0, 4))
        self.var_render = tk.StringVar(value=self.cfg["SAVED_RENDER"])
        cb_render = self.make_select(self.tab2, self.var_render, uvals(self.cfg["SAVED_RENDER"], ["opengles2", "auto", "opengl"]), self.on_adv_change, width=9)
        cb_render.grid(row=3, column=1, sticky="w", pady=3)

        self.lbl_prof = ttk.Label(self.tab2, text="scrcpy:")
        self.lbl_prof.grid(row=3, column=2, sticky="w", pady=3, padx=(8, 4))
        self.var_prof = tk.StringVar(value=self.cfg.get("SCRCPY_PROFILE", "Auto"))
        cb_prof = self.make_select(self.tab2, self.var_prof, ["Auto", "3.0+", "2.0+", "1.x"], self.on_adv_change, width=7)
        cb_prof.grid(row=3, column=3, sticky="w", pady=3)

        # --- TAB 3: ATAJOS Y AYUDA ---
        self.lbl_help = tk.Label(self.tab3, justify="left", anchor="nw", wraplength=435, font=("Sans", 8))
        self.lbl_help.pack(fill="both", expand=True)

        f_help_bot = ttk.Frame(self.tab3)
        f_help_bot.pack(fill="x", pady=(2, 0))
        self.lbl_git = tk.Label(f_help_bot, text=f"GitHub: {GITHUB_URL}", font=("Sans", 8, "underline"), cursor="hand2")
        self.lbl_git.pack(side="left")
        self.lbl_git.bind("<Button-1>", self.open_github)

        self.btn_log = ttk.Button(f_help_bot, text="Guardar Log", command=self.export_log)
        self.btn_log.pack(side="right")

        # --- BARRA DE ESTADO / TOAST + BOTONES INFERIORES ---
        self.lbl_toast = tk.Label(self, text="", anchor="w", padx=6, font=("Sans", 8, "bold"), fg="#ffffff")
        self.lbl_toast.pack(fill="x", padx=4, pady=(2, 2))

        f_btns = ttk.Frame(self)
        f_btns.pack(fill="x", padx=4, pady=(0, 4))

        self.btn_exit = ttk.Button(f_btns, command=self.on_close)
        self.btn_exit.pack(side="left")

        self.btn_start = ttk.Button(f_btns, command=self.on_start)
        self.btn_start.pack(side="right", padx=(4, 0))

        self.btn_net = ttk.Button(f_btns, command=self.on_toggle_net)
        self.btn_net.pack(side="right")

    def get_effective_ver(self):
        p = self.var_prof.get() if hasattr(self, "var_prof") else "Auto"
        if p == "3.0+":
            return 300, "3.0+ (Manual)"
        if p == "2.0+":
            return 200, "2.0+ (Manual)"
        if p == "1.x":
            return 100, "1.x (Manual)"
        return self.scrcpy_ver, f"v{self.scrcpy_raw}"

    def is_compatible(self):
        ver, _ = self.get_effective_ver()
        modo = "virtual" if self.var_mode.get() == self.tr.get("T_M_VIRT", "Escritorio Virtual (Android 13+)") else "mirror"
        if modo == "virtual" and ver < 300:
            return False, "⚠ Requiere scrcpy 3.0+ para Escritorio Virtual"
        if ver == 0:
            return False, "⚠ scrcpy no detectado"
        return True, "✓ Compatible"

    def update_status_bar(self):
        if time.time() <= self.toast_until or self.busy:
            return
        _, v_txt = self.get_effective_ver()
        res_sel = self.var_res.get() if hasattr(self, "var_res") else self.res_actual
        ok, st_txt = self.is_compatible()
        bg_c = "#1e8449" if ok else "#c0392b"
        self.lbl_toast.config(text=f"scrcpy {v_txt} | {res_sel}  •  {st_txt}", bg=bg_c)

    def on_adv_change(self, _event=None):
        self.cfg["SCRCPY_PROFILE"] = self.var_prof.get()
        self.save_config()
        self.toast_until = 0.0
        self.update_status_bar()

    def on_toggle_theme(self):
        self.cfg["THEME"] = "light" if self.cfg["THEME"] == "dark" else "dark"
        self.save_config()
        self.apply_theme()

    def apply_theme(self):
        th = THEMES[self.cfg["THEME"]]
        self.configure(bg=th["bg"], highlightthickness=0)

        # Eliminar anillos de puntos (focus) y bordes en todos los widgets
        self.style.layout("TButton", [("Button.padding", {"sticky": "nswe", "children": [("Button.label", {"sticky": "nswe"})]})])
        self.style.layout("TCheckbutton", [("Checkbutton.padding", {"sticky": "nswe", "children": [("Checkbutton.indicator", {"side": "left", "sticky": ""}), ("Checkbutton.label", {"side": "left", "sticky": ""})]})])
        self.style.layout("TNotebook", [("Notebook.client", {"sticky": "nswe"})])
        self.style.layout("TNotebook.Tab", [("Notebook.tab", {"sticky": "nswe", "children": [("Notebook.padding", {"side": "top", "sticky": "nswe", "children": [("Notebook.label", {"side": "top", "sticky": ""})]})]})])

        self.style.configure(".", background=th["bg"], foreground=th["fg"], fieldbackground=th["field"], borderwidth=0, focusthickness=0, focuscolor=th["panel"])
        self.style.configure("TFrame", background=th["panel"], borderwidth=0, relief="flat")
        self.style.configure("TLabel", background=th["panel"], foreground=th["fg"], font=("Sans", 9))
        self.style.configure("TCheckbutton", background=th["panel"], foreground=th["fg"], indicatorcolor=th["field"], indicatorrelief="flat", font=("Sans", 9))
        self.style.map("TCheckbutton", background=[("active", th["panel"])], indicatorcolor=[("selected", th["accent"])])
        self.style.configure("TButton", background=th["btn"], foreground=th["fg"], borderwidth=0, relief="flat", font=("Sans", 9), padding=[8, 3])
        self.style.map("TButton", background=[("active", th["btn_act"])])
        self.style.configure("TNotebook", background=th["bg"], borderwidth=0, tabmargins=[0, 0, 0, 0])
        self.style.configure("TNotebook.Tab", background=th["btn"], foreground=th["fg"], padding=[10, 3], borderwidth=0, relief="flat", font=("Sans", 9, "bold"))
        self.style.map("TNotebook.Tab", background=[("selected", th["panel"]), ("active", th["btn_act"])], foreground=[("selected", th["fg"])])

        # Combobox y su lista desplegable 100% mate / azul sin bordes blancos
        self.style.configure("TCombobox", fieldbackground=th["field"], background=th["btn"], foreground=th["fg"], arrowcolor=th["fg"], bordercolor=th["field"], lightcolor=th["field"], darkcolor=th["field"], borderwidth=0, relief="flat", padding=3)
        self.style.map("TCombobox", fieldbackground=[("readonly", th["field"]), ("active", th["field"])], foreground=[("readonly", th["fg"])], background=[("active", th["btn_act"])])
        self.option_add("*TCombobox*Listbox.background", th["field"])
        self.option_add("*TCombobox*Listbox.foreground", th["fg"])
        self.option_add("*TCombobox*Listbox.selectBackground", th["accent"])
        self.option_add("*TCombobox*Listbox.selectForeground", "#ffffff")
        self.option_add("*TCombobox*Listbox.borderWidth", 0)
        self.option_add("*TCombobox*Listbox.highlightThickness", 0)

        self.lbl_dot.config(bg=th["panel"])
        self.lbl_help.config(bg=th["panel"], fg=th["fg"])
        self.lbl_git.config(bg=th["panel"], fg=th["link"])
        self.lbl_toast.config(bg=th["toast"], fg="#ffffff")
        self.btn_theme.config(text="☀ Claro" if self.cfg["THEME"] == "dark" else "☾ Oscuro")
        for om in self.select_widgets:
            for part in getattr(om, "_parts", (om,)):
                part.config(bg=th["field"])
                if isinstance(part, tk.Label):
                    part.config(fg=th["fg"])
            om._menu.config(bg=th["field"], fg=th["fg"], activebackground=th["accent"], activeforeground="#ffffff")
        for w in self.tab1.winfo_children() + self.tab2.winfo_children():
            for child in ([w] + w.winfo_children()):
                if isinstance(child, ttk.Combobox):
                    child.configure(style="TCombobox")
        self.update_idletasks()

    def open_github(self, _event=None):
        try:
            webbrowser.open(GITHUB_URL)
            self.show_toast(f"Abriendo {GITHUB_URL}...", "#2980b9", 4.0)
        except Exception:
            self.clipboard_clear()
            self.clipboard_append(GITHUB_URL)
            self.show_toast("Enlace copiado al portapapeles.", "#27ae60", 4.0)

    def export_log(self, auto=False):
        try:
            _, sys_os, _ = run_cmd(["uname", "-a"], timeout=2)
            _, adb_v, _ = run_cmd(["adb", "version"], timeout=2)
            with open(LOG_FILE, "w", encoding="utf-8") as f:
                f.write(f"=== Proyecto OpenDesk {VERSION} - Reporte de Diagnóstico ===\n")
                f.write(f"Fecha: {time.strftime('%Y-%m-%d %H:%M:%S')}\n")
                f.write(f"Sistema: {sys_os}\n")
                f.write(f"scrcpy: v{self.scrcpy_raw} | Pantalla PC: {self.res_actual}\n")
                f.write(f"ADB: {adb_v.splitlines()[0] if adb_v else 'N/A'}\n")
                f.write(f"Dispositivo: {self.dev_id or 'Ninguno'} ({self.dev_state}) - {self.dev_info}\n")
                f.write(f"Configuración: {self.cfg}\n")
                f.write(f"Último error:\n{self.last_error}\n")
            if not auto:
                self.show_toast(f"Log guardado en: {LOG_FILE}", "#27ae60", 6.0)
        except Exception as e:
            if not auto:
                self.show_toast(f"Error guardando log: {e}", "#c0392b", 5.0)

    def show_toast(self, msg, color=None, sec=5.0):
        c = color or THEMES[self.cfg["THEME"]]["toast"]
        self.toast_until = time.time() + sec
        self.after(0, lambda: self.lbl_toast.config(text=msg, bg=c))

    def on_lang_change(self, _event=None):
        self.save_config()
        code = LANG_MAP.get(self.var_lang.get(), "es")
        self.tr = load_lang_dict(code)
        self.apply_language()

    def apply_language(self):
        t = self.tr
        self.title(t.get("T_TITLE", f"Proyecto OpenDesk {VERSION}"))
        self.nb.tab(0, text=t.get("T_TAB1", "Conexión"))
        self.nb.tab(1, text=t.get("T_TAB2", "Avanzado"))
        self.nb.tab(2, text=t.get("T_TAB3", "Atajos y Ayuda"))

        self.lbl_mode.config(text=t.get("T_MODE", "Modo de Pantalla") + ":")
        modes = [
            t.get("T_M_VIRT", "Escritorio Virtual (Android 13+)"),
            t.get("T_M_MIRR", "Espejo Fluido (Android 12- / Go)")
        ]
        self.rebuild_menu(self.cb_mode, self.var_mode, modes, self.on_adv_change)
        self.var_mode.set(modes[0] if self.cfg["SAVED_MODO"] == "virtual" else modes[1])

        self.chk_scroff.config(text=t.get("T_SCR_OFF", "Apagar pantalla del teléfono"))
        self.chk_audio.config(text=t.get("T_AUDIO", "Transmitir audio"))
        self.chk_full.config(text=t.get("T_FULL", "Iniciar en pantalla completa"))

        self.lbl_res.config(text=t.get("T_RES", "Resolución") + ":")
        self.lbl_dpi.config(text=t.get("T_DPI", "Escala (DPI)") + ":")
        self.lbl_mbps.config(text=t.get("T_MBPS", "Nitidez (Mbps)") + ":")
        self.lbl_fps.config(text=t.get("T_FPS", "FPS Máximos") + ":")
        self.lbl_codec.config(text=t.get("T_CODEC", "Códec de Video") + ":")
        self.lbl_mouse.config(text=t.get("T_MOUSE", "Control del Mouse") + ":")
        self.lbl_render.config(text=t.get("T_RENDER", "Motor Gráfico") + ":")

        raw_help = t.get("T_HELP", "• Alt+F: Pantalla completa | Alt+H: Inicio | Alt+B: Atrás | Alt: Soltar mouse")
        clean_help = re.sub(r"<[^>]+>", "", raw_help)
        self.lbl_help.config(text=clean_help)

        self.btn_exit.config(text=t.get("T_BTN_EXIT", "Salir"))
        self.btn_start.config(text=t.get("T_BTN_START", "Iniciar"))
        self.refresh_status_ui()

    def refresh_status_ui(self):
        t = self.tr
        if self.dev_state == "device":
            conn_type = "Wi-Fi" if self.is_wifi else "USB"
            self.lbl_dot.config(fg="#2ecc71")
            self.lbl_status.config(text=f"{t.get('T_CONN', 'CONECTADO')} ({conn_type}): {self.dev_info}")
            btn_txt = t.get("T_BTN_USB", "Volver a USB") if self.is_wifi else t.get("T_BTN_WIFI", "Modo Wi-Fi")
            self.btn_net.config(text=btn_txt)
        else:
            self.lbl_dot.config(fg="#e74c3c")
            if self.dev_state == "unauthorized":
                sub = t.get("T_UNAUTH", "Acepta Depuración USB")
            elif self.dev_state == "offline":
                sub = t.get("T_OFFLINE", "Sin respuesta")
            elif self.dev_state == "noperm":
                sub = t.get("T_NOPERM", "Sin permisos USB")
            else:
                sub = t.get("T_PLUG", "Conecta tu teléfono mediante cable USB")
            self.lbl_status.config(text=f"{t.get('T_DISC', 'DESCONECTADO')} — {sub}")
            self.btn_net.config(text=t.get("T_BTN_WIFI", "Modo Wi-Fi"))

    def monitor_loop(self):
        _, xout, _ = run_cmd(["xrandr"], timeout=2)
        for line in xout.splitlines():
            if "*" in line:
                self.res_actual = line.split()[0]
                break
        _, sout, serr = run_cmd(["scrcpy", "--version"], timeout=5)
        for tok in (sout + " " + serr).split():
            if tok[0].isdigit() and "." in tok:
                p = tok.split(".")
                self.scrcpy_ver = int(p[0]) * 100 + int(p[1])
                self.scrcpy_raw = tok
                self.has_v2 = self.scrcpy_ver >= 200
                self.has_v3 = self.scrcpy_ver >= 300
                break

        prev_sig = None
        while True:
            rc, out, _ = run_cmd(["adb", "devices"], timeout=3)
            found_id, found_st = "", "none"
            if rc == 0:
                for line in out.splitlines()[1:]:
                    parts = line.split()
                    if len(parts) >= 2:
                        if parts[1] == "device":
                            found_id, found_st = parts[0], "device"
                            break
                        elif parts[1] == "unauthorized":
                            found_id, found_st = parts[0], "unauthorized"
                        elif parts[1] == "offline" and found_st != "unauthorized":
                            found_id, found_st = parts[0], "offline"
                        elif "permissions" in line and found_st == "none":
                            found_id, found_st = parts[0], "noperm"

            sig = f"{found_id}:{found_st}"
            if sig != prev_sig:
                prev_sig = sig
                self.dev_id = found_id
                self.dev_state = found_st
                self.is_wifi = ":" in found_id

                if found_st == "device":
                    cmd_q = "printf '%s|%s|%s' \"$(settings get secure android_id)\" \"$(getprop ro.product.model)\" \"$(getprop ro.config.low_ram)\""
                    _, q_out, _ = run_cmd(["adb", "-s", found_id, "shell", cmd_q], timeout=3)
                    parts = (q_out + "||").split("|")
                    serial = parts[0].strip() or found_id
                    model = parts[1].strip() or "Android"
                    low_ram = parts[2].strip() == "true"
                    self.dev_info = f"{model} [Go]" if low_ram else model

                    if serial and serial != self.last_device_id:
                        self.last_device_id = serial
                        self.cfg["SAVED_MODO"] = "mirror" if low_ram else "virtual"
                        self.cfg["SAVED_MBPS"] = "2M" if low_ram else "4M"
                        self.after(0, self.apply_language)
                        self.after(0, self.save_config)
                else:
                    self.dev_info = ""

                self.after(0, self.refresh_status_ui)

            self.after(0, self.update_status_bar)

            time.sleep(2)

    def on_toggle_net(self):
        with self._state_lock:
            if self.busy:
                return
            self.busy = True
        t = self.tr
        if self.dev_state != "device":
            with self._state_lock:
                self.busy = False
            self.show_toast(t.get("M_NO_USB", "Conecta el teléfono por USB primero."), "#c0392b")
            return
        fn = self._disable_wifi if self.is_wifi else self._enable_wifi
        threading.Thread(target=fn, daemon=True).start()

    def _enable_wifi(self):
        try:
            t = self.tr
            dev = self.dev_id
            _, out, _ = run_cmd(["adb", "-s", dev, "shell", "ip -4 -o addr show"], timeout=3)
            ip_tel = ""
            for line in out.splitlines():
                if re.search(r"\b(wlan|swlan|ap)\d*\b", line):
                    m = re.search(r"inet\s+(\d+\.\d+\.\d+\.\d+)", line)
                    if m:
                        ip_tel = m.group(1)
                        break
            if not ip_tel:
                self.show_toast(t.get("M_NO_IP", "Sin IP Wi-Fi detectada."), "#c0392b")
                return

            run_cmd(["adb", "-s", dev, "tcpip", "5555"], timeout=4)
            time.sleep(1)
            ok = False
            for _ in range(5):
                _, c_out, _ = run_cmd(["adb", "connect", f"{ip_tel}:5555"], timeout=3)
                if "connected" in c_out.lower():
                    ok = True
                    break
                time.sleep(1)

            if ok:
                msg = t.get("M_WIFI_OK", "Wi-Fi listo en %s:5555.")
                self.show_toast(msg % ip_tel if "%s" in msg else msg, "#27ae60", 7.0)
            else:
                rc_u, _, _ = run_cmd(["adb", "-s", dev, "usb"], timeout=3)
                key = "M_WIFI_CLOSED" if rc_u == 0 else "M_WIFI_REBOOT"
                self.show_toast(t.get(key, "Falló Wi-Fi."), "#c0392b", 7.0)
        finally:
            with self._state_lock:
                self.busy = False

    def _disable_wifi(self):
        try:
            t = self.tr
            dev = self.dev_id
            rc_u, _, _ = run_cmd(["adb", "-s", dev, "usb"], timeout=3)
            run_cmd(["adb", "disconnect", dev], timeout=3)
            key = "M_USB_OK" if rc_u == 0 else "M_USB_WARN"
            self.show_toast(t.get(key, "Modo Wi-Fi desactivado."), "#27ae60" if rc_u == 0 else "#d35400", 6.0)
        finally:
            with self._state_lock:
                self.busy = False

    def on_start(self):
        with self._state_lock:
            if self.busy:
                return
            self.busy = True
        t = self.tr
        if self.dev_state != "device":
            with self._state_lock:
                self.busy = False
            self.show_toast(t.get("M_NO_DEV", "Conecta el teléfono primero."), "#c0392b")
            return
        self.save_config()
        eff_ver, _ = self.get_effective_ver()
        if self.cfg["SAVED_MODO"] == "virtual" and eff_ver < 300:
            with self._state_lock:
                self.busy = False
            self.show_toast(t.get("M_NO_V3", "Requiere scrcpy 3.0+."), "#c0392b", 6.0)
            return
        snap = dict(self.cfg)
        dev = self.dev_id
        threading.Thread(target=self._run_scrcpy, args=(snap, dev, eff_ver), daemon=True).start()

    def _run_scrcpy(self, cfg, dev, eff_ver):
        t = self.tr
        try:
            cmd = ["scrcpy", "-s", dev, f"--max-fps={cfg['SAVED_FPS']}", "--stay-awake", "--no-mipmaps"]
            if eff_ver >= 200:
                cmd += [
                    f"--video-bit-rate={cfg['SAVED_MBPS']}",
                    f"--video-codec={cfg['SAVED_CODEC']}",
                    f"--mouse={cfg['SAVED_MOUSE']}",
                ]
                if cfg["SAVED_RENDER"] != "auto":
                    cmd.append(f"--render-driver={cfg['SAVED_RENDER']}")
                if cfg["SAVED_AUDIO"] == "FALSE":
                    cmd.append("--no-audio")
            else:
                cmd += ["-b", cfg["SAVED_MBPS"]]

            if cfg["SAVED_SCREEN_OFF"] == "TRUE":
                cmd.append("--turn-screen-off")
            if cfg["SAVED_FULLSCREEN"] == "TRUE":
                cmd.append("-f")

            if cfg["SAVED_MODO"] == "virtual":
                cmd.append(f"--new-display={cfg['SAVED_RES']}/{cfg['SAVED_DPI']}")
            else:
                cmd += ["-m", "800"]

            _, prev_stay, _ = run_cmd(["adb", "-s", dev, "shell", "settings get global stay_on_while_plugged_in"], timeout=2)
            prev_stay = prev_stay if prev_stay and prev_stay != "null" else "0"
            with self._state_lock:
                self._stay_restore = (dev, prev_stay)

            self.show_toast("Iniciando scrcpy...", "#2980b9", 10.0)
            proc = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
            with self._state_lock:
                self._scrcpy_proc = proc
            _, err = proc.communicate()
            rc = proc.returncode

            if rc not in (0, -15):
                self.last_error = f"CMD: {' '.join(cmd)}\nRC: {rc}\nSTDERR:\n{err}"
                self.export_log(auto=True)
                last_line = err.splitlines()[-1] if err else ""
                msg = t.get("M_ERR_BODY", "Error scrcpy (%s)")
                base = msg % rc if "%s" in msg else msg
                self.show_toast(f"{base} (Log guardado) {last_line[:30]}", "#c0392b", 8.0)
        except Exception as e:
            self.last_error = f"EXC: {e}"
            self.export_log(auto=True)
            self.show_toast(f"Error: {e}", "#c0392b", 6.0)
        finally:
            with self._state_lock:
                self._scrcpy_proc = None
                stay = self._stay_restore
                self._stay_restore = None
            if stay:
                run_cmd(["adb", "-s", stay[0], "shell", f"settings put global stay_on_while_plugged_in {stay[1]}"], timeout=2)
            with self._state_lock:
                self.busy = False

    def on_close(self):
        try:
            self.save_config()
        except Exception:
            pass
        with self._state_lock:
            proc = self._scrcpy_proc
            stay = self._stay_restore
            self._stay_restore = None
        if proc is not None and proc.poll() is None:
            try:
                proc.terminate()
                proc.wait(timeout=2)
            except Exception:
                try:
                    proc.kill()
                except Exception:
                    pass
        if stay:
            run_cmd(["adb", "-s", stay[0], "shell", f"settings put global stay_on_while_plugged_in {stay[1]}"], timeout=2)
        try:
            self.destroy()
        except Exception:
            pass

if __name__ == "__main__":
    app = OpenDeskApp()
    app.mainloop()
