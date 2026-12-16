#!/usr/bin/env python3
import os, queue, re, select, subprocess, tempfile, threading, time
import tkinter as tk
from tkinter import ttk

VERSION = "Alfa v1.0"
GITHUB_URL = "https://github.com"
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
LANG_DIR = os.path.join(BASE_DIR, "lang")
CONF_FILE = os.path.expanduser("~/.opendesk.conf")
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
    "dark": {"bg": "#121212", "fg": "#e0e0e0", "panel": "#1a1a1a", "field": "#252525", "btn": "#2a2a2a", "act": "#383838", "link": "#5dade2"},
    "light": {"bg": "#e5e9f0", "fg": "#2e3440", "panel": "#eceff4", "field": "#d8dee9", "btn": "#d0d7e2", "act": "#c1cad8", "link": "#3b5998"},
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
    "SAVED_SCREEN_OFF": {"TRUE", "FALSE"},
    "SAVED_AUDIO":      {"TRUE", "FALSE"},
    "SAVED_FULLSCREEN": {"TRUE", "FALSE"},
}
_CFG_REGEX = {
    "SAVED_RES":      re.compile(r"^\d{3,4}x\d{3,4}$"),
    "SAVED_DPI":      re.compile(r"^\d{2,3}$"),
    "SAVED_MBPS":     re.compile(r"^\d{1,2}[MG]$"),
    "SAVED_FPS":      re.compile(r"^\d{1,3}$"),
    "LAST_DEVICE_ID": re.compile(r"^[A-Za-z0-9._:-]+$"),
}

def load_lang(code):
    tr = {}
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
        self.geometry("460x290")
        self.resizable(False, False)

        self.res_pc, self.scrcpy_ver, self.scrcpy_raw = "1024x600", 300, "..."
        self.dev_id, self.dev_state, self.dev_info = "", "none", ""
        self.is_wifi, self.busy, self.toast_until = False, False, 0.0
        self.last_error = "Sin errores."

        self.cfg = {
            "LANG_CODE": "es", "THEME": "dark", "SAVED_MODO": "virtual",
            "SAVED_APP": "Ninguna (Escritorio vacío)", "SAVED_RES": "1024x600",
            "SAVED_DPI": "210", "SAVED_MBPS": "4M", "SAVED_FPS": "60",
            "SAVED_CODEC": "h264", "SAVED_MOUSE": "uhid", "SAVED_RENDER": "opengles2",
            "SCRCPY_PROFILE": "Auto", "SAVED_SCREEN_OFF": "TRUE",
            "SAVED_AUDIO": "FALSE", "SAVED_FULLSCREEN": "TRUE",
        }
        self.load_config()
        self.tr = load_lang(self.cfg["LANG_CODE"])
        self.build_ui()
        self.apply_theme()
        self.apply_lang()
        self.protocol("WM_DELETE_WINDOW", self.on_close)
        self.after(50, self._pump)
        threading.Thread(target=self.monitor_loop, daemon=True).start()

    def load_config(self):
        defaults = dict(self.cfg)
        if os.path.isfile(CONF_FILE):
            try:
                with open(CONF_FILE, "r", encoding="utf-8", errors="ignore") as f:
                    for line in f:
                        if "=" in line and not line.startswith("#"):
                            k, v = line.strip().split("=", 1)
                            if k in self.cfg: self.cfg[k] = v.strip().strip('"')
            except Exception: pass
        for k, allowed in _CFG_ALLOWED.items():
            if self.cfg.get(k) not in allowed:
                self.cfg[k] = defaults[k]
        for k, rx in _CFG_REGEX.items():
            if self.cfg.get(k) and not rx.match(self.cfg[k]):
                self.cfg[k] = defaults[k]
        self._mode_key = self.cfg["SAVED_MODO"]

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
        self.cfg["SAVED_SCREEN_OFF"] = "TRUE" if self.var_scroff.get() else "FALSE"
        self.cfg["SAVED_AUDIO"] = "TRUE" if self.var_audio.get() else "FALSE"
        self.cfg["SAVED_FULLSCREEN"] = "TRUE" if self.var_full.get() else "FALSE"
        try:
            fd, tmp = tempfile.mkstemp(dir=os.path.dirname(CONF_FILE), prefix=".od_")
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                for k, v in self.cfg.items(): f.write(f'{k}="{v}"\n')
            os.replace(tmp, CONF_FILE)
        except Exception: pass

    def make_chk(self, parent, var):
        cb = tk.Checkbutton(parent, variable=var, indicatoron=0, relief="flat", borderwidth=0, highlightthickness=0, font=("Sans", 9), padx=6, pady=2, anchor="w", command=lambda: (self._style_chks(), self.save_config()))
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

    def toggle_theme(self):
        self.cfg["THEME"] = "light" if self.cfg["THEME"] == "dark" else "dark"
        self.save_config(); self.apply_theme()

    def on_mode_pick(self, mode_key=None):
        if mode_key in ("virtual", "mirror"):
            self._mode_key = mode_key
        self.cfg["SAVED_MODO"] = self._mode_key
        self.save_config(); self.toast_until = 0.0; self.update_bar()

    def on_lang_pick(self):
        self.save_config()
        self.tr = load_lang(LANG_MAP.get(self.var_lang.get(), "es"))
        self.apply_lang()

    def on_adv(self):
        self.save_config(); self.toast_until = 0.0; self.update_bar()

    def build_ui(self):
        self.opts = []
        self.st = ttk.Style(self)
        try: self.st.theme_use("clam")
        except Exception: pass

        self.nb = ttk.Notebook(self)
        self.nb.pack(fill="both", expand=True, padx=4, pady=(4, 0))
        self.t1, self.t2, self.t3 = ttk.Frame(self.nb, padding=6), ttk.Frame(self.nb, padding=6), ttk.Frame(self.nb, padding=6)
        self.nb.add(self.t1, text="Conexión"); self.nb.add(self.t2, text="Avanzado"); self.nb.add(self.t3, text="Atajos y Ayuda")

        f0 = ttk.Frame(self.t1); f0.pack(fill="x", pady=(0, 4))
        self.dot = tk.Label(f0, text="●", fg="#e74c3c", font=("Sans", 11, "bold")); self.dot.pack(side="left")
        self.lbl_st = ttk.Label(f0, font=("Sans", 9, "bold")); self.lbl_st.pack(side="left", padx=4)

        g1 = ttk.Frame(self.t1); g1.pack(fill="x")
        self.lbl_mode = ttk.Label(g1); self.lbl_mode.grid(row=0, column=0, sticky="w", pady=2, padx=(0, 6))
        self.var_mode = tk.StringVar()
        self.om_mode = self.make_opt(g1, self.var_mode, ["virtual", "mirror"], 28, self.on_mode_pick)
        self.om_mode.grid(row=0, column=1, sticky="ew", pady=2)

        self.lbl_app = ttk.Label(g1, text="App [Exp]:"); self.lbl_app.grid(row=1, column=0, sticky="w", pady=2, padx=(0, 6))
        f_app = ttk.Frame(g1); f_app.grid(row=1, column=1, sticky="ew", pady=2)
        self.var_app = tk.StringVar(value=self.cfg["SAVED_APP"])
        self.make_opt(f_app, self.var_app, list(APPS_CATALOG.keys()), 22).pack(side="left", fill="x", expand=True)
        ttk.Button(f_app, text="?", width=2, command=self.detect_current_app).pack(side="right", padx=(4, 0))

        self.lbl_lang = ttk.Label(g1, text="Idioma:"); self.lbl_lang.grid(row=2, column=0, sticky="w", pady=2, padx=(0, 6))
        self.var_lang = tk.StringVar(value=REV_LANG.get(self.cfg["LANG_CODE"], "Español"))
        self.make_opt(g1, self.var_lang, list(LANG_MAP.keys()), 14, self.on_lang_pick).grid(row=2, column=1, sticky="w", pady=2)

        fc = ttk.Frame(self.t1); fc.pack(fill="x", pady=(4, 0))
        self.var_scroff = tk.BooleanVar(value=self.cfg["SAVED_SCREEN_OFF"] == "TRUE")
        self.var_audio = tk.BooleanVar(value=self.cfg["SAVED_AUDIO"] == "TRUE")
        self.var_full = tk.BooleanVar(value=self.cfg["SAVED_FULLSCREEN"] == "TRUE")
        self.chks = []
        self.chk_off = self.make_chk(fc, self.var_scroff); self.chk_off.grid(row=0, column=0, sticky="w", padx=(0, 10), pady=2)
        self.chk_aud = self.make_chk(fc, self.var_audio); self.chk_aud.grid(row=0, column=1, sticky="w", pady=2)
        self.chk_ful = self.make_chk(fc, self.var_full); self.chk_ful.grid(row=1, column=0, columnspan=2, sticky="w", pady=2)

        self.lbl_res = ttk.Label(self.t2); self.lbl_res.grid(row=0, column=0, sticky="w", pady=3)
        self.var_res = tk.StringVar(value=self.cfg["SAVED_RES"])
        self.make_opt(self.t2, self.var_res, ["1024x600", "1280x720", "1366x768", "800x480"], 9, self.on_adv).grid(row=0, column=1, padx=4, pady=3)

        self.lbl_dpi = ttk.Label(self.t2); self.lbl_dpi.grid(row=0, column=2, sticky="w", padx=(8, 0))
        self.var_dpi = tk.StringVar(value=self.cfg["SAVED_DPI"])
        self.make_opt(self.t2, self.var_dpi, ["210", "180", "160", "240"], 7, self.on_adv).grid(row=0, column=3, padx=4, pady=3)

        self.lbl_mbps = ttk.Label(self.t2); self.lbl_mbps.grid(row=1, column=0, sticky="w", pady=3)
        self.var_mbps = tk.StringVar(value=self.cfg["SAVED_MBPS"])
        self.make_opt(self.t2, self.var_mbps, ["4M", "2M", "6M", "8M", "10M", "12M", "16M"], 9, self.on_adv).grid(row=1, column=1, padx=4, pady=3)

        self.lbl_fps = ttk.Label(self.t2); self.lbl_fps.grid(row=1, column=2, sticky="w", padx=(8, 0))
        self.var_fps = tk.StringVar(value=self.cfg["SAVED_FPS"])
        self.make_opt(self.t2, self.var_fps, ["60", "30", "45", "20", "120"], 7, self.on_adv).grid(row=1, column=3, padx=4, pady=3)

        self.lbl_cod = ttk.Label(self.t2); self.lbl_cod.grid(row=2, column=0, sticky="w", pady=3)
        self.var_codec = tk.StringVar(value=self.cfg["SAVED_CODEC"])
        self.make_opt(self.t2, self.var_codec, ["h264", "h265"], 9, self.on_adv).grid(row=2, column=1, padx=4, pady=3)

        self.lbl_mou = ttk.Label(self.t2); self.lbl_mou.grid(row=2, column=2, sticky="w", padx=(8, 0))
        self.var_mouse = tk.StringVar(value=self.cfg["SAVED_MOUSE"])
        self.make_opt(self.t2, self.var_mouse, ["uhid", "sdk"], 7, self.on_adv).grid(row=2, column=3, padx=4, pady=3)

        self.lbl_ren = ttk.Label(self.t2); self.lbl_ren.grid(row=3, column=0, sticky="w", pady=3)
        self.var_render = tk.StringVar(value=self.cfg["SAVED_RENDER"])
        self.make_opt(self.t2, self.var_render, ["opengles2", "auto", "opengl"], 9, self.on_adv).grid(row=3, column=1, padx=4, pady=3)

        ttk.Label(self.t2, text="scrcpy:").grid(row=3, column=2, sticky="w", padx=(8, 0))
        self.var_prof = tk.StringVar(value=self.cfg["SCRCPY_PROFILE"])
        self.make_opt(self.t2, self.var_prof, ["Auto", "3.0+", "2.0+", "1.x"], 7, self.on_adv).grid(row=3, column=3, padx=4, pady=3)

        self.lbl_help = tk.Label(self.t3, justify="left", anchor="nw", wraplength=435, font=("Sans", 8))
        self.lbl_help.pack(fill="both", expand=True)
        fb3 = ttk.Frame(self.t3); fb3.pack(fill="x")
        self.lbl_git = tk.Label(fb3, text="GitHub: MattAstrea/Proyecto-OpenDesk", font=("Sans", 8, "underline"), cursor="hand2")
        self.lbl_git.pack(side="left")
        self.lbl_git.bind("<Button-1>", lambda _e: open_url_lazy(GITHUB_URL))
        ttk.Button(fb3, text="Log", width=5, command=self.export_log).pack(side="right", padx=(4, 0))
        self.btn_thm = ttk.Button(fb3, width=9, command=self.toggle_theme); self.btn_thm.pack(side="right")

        self.toast = tk.Label(self, anchor="w", padx=6, font=("Sans", 8, "bold"), fg="#ffffff")
        self.toast.pack(fill="x", padx=4, pady=2)
        fb = ttk.Frame(self); fb.pack(fill="x", padx=4, pady=(0, 4))
        self.btn_exit = ttk.Button(fb, command=self.on_close); self.btn_exit.pack(side="left")
        self.btn_start = ttk.Button(fb, command=self.on_start); self.btn_start.pack(side="right", padx=(4, 0))
        self.btn_net = ttk.Button(fb, command=self.on_net); self.btn_net.pack(side="right")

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
        self.st.configure("TCheckbutton", background=th["panel"], foreground=th["fg"], indicatorcolor=th["field"], font=("Sans", 9))
        self._style_chks()
        self.st.configure("TButton", background=th["btn"], foreground=th["fg"], padding=[8, 3], font=("Sans", 9))
        self.st.map("TButton", background=[("active", th["act"])])
        self.st.configure("TNotebook", background=th["bg"])
        self.st.configure("TNotebook.Tab", background=th["btn"], foreground=th["fg"], padding=[10, 3], font=("Sans", 9, "bold"))
        self.st.map("TNotebook.Tab", background=[("selected", th["panel"])])
        for om in self.opts:
            om.config(bg=th["field"], fg=th["fg"], activebackground=th["act"], activeforeground=th["fg"])
            om["menu"].config(bg=th["field"], fg=th["fg"], activebackground="#2980b9", activeforeground="#ffffff")
        self.dot.config(bg=th["panel"]); self.lbl_help.config(bg=th["panel"], fg=th["fg"]); self.lbl_git.config(bg=th["panel"], fg=th["link"])
        self.btn_thm.config(text="☀ Claro" if self.cfg["THEME"] == "dark" else "☾ Oscuro")

    def apply_lang(self):
        t = self.tr
        self.title(t.get("T_TITLE", f"Proyecto OpenDesk {VERSION}"))
        self.nb.tab(0, text=t.get("T_TAB1", "Conexión")); self.nb.tab(1, text=t.get("T_TAB2", "Avanzado")); self.nb.tab(2, text=t.get("T_TAB3", "Atajos y Ayuda"))
        self.lbl_mode.config(text=t.get("T_MODE", "Modo") + ":")
        m_opts = [t.get("T_M_VIRT", "Escritorio Virtual") + " [Experimental]", t.get("T_M_MIRR", "Espejo Fluido (Android 12- / Go)")]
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
        self.lbl_help.config(text=re.sub(r"<[^>]+>", "", t.get("T_HELP", "")))
        self.btn_exit.config(text=t.get("T_BTN_EXIT", "Salir")); self.btn_start.config(text=t.get("T_BTN_START", "Iniciar"))
        self.refresh_dev_ui()

    def refresh_dev_ui(self):
        t = self.tr
        if self.dev_state == "device":
            self.dot.config(fg="#2ecc71")
            self.lbl_st.config(text=f"{t.get('T_CONN', 'CONECTADO')} ({'Wi-Fi' if self.is_wifi else 'USB'}): {self.dev_info}")
            self.btn_net.config(text=t.get("T_BTN_USB", "Volver a USB") if self.is_wifi else t.get("T_BTN_WIFI", "Modo Wi-Fi"))
        else:
            self.dot.config(fg="#e74c3c")
            msgs = {"unauthorized": t.get("T_UNAUTH", "Acepta Depuración USB"), "offline": t.get("T_OFFLINE", "Sin respuesta"), "noperm": t.get("T_NOPERM", "Sin permisos USB")}
            self.lbl_st.config(text=f"{t.get('T_DISC', 'DESCONECTADO')} — {msgs.get(self.dev_state, t.get('T_PLUG', 'Conecta por USB'))}")
            self.btn_net.config(text=t.get("T_BTN_WIFI", "Modo Wi-Fi"))

    def eff_ver(self):
        p = self.var_prof.get()
        return (300, "3.0+") if p == "3.0+" else (200, "2.0+") if p == "2.0+" else (100, "1.x") if p == "1.x" else (self.scrcpy_ver, f"v{self.scrcpy_raw}")

    def update_bar(self):
        if time.time() <= self.toast_until or self.busy: return
        v, vt = self.eff_ver()
        ok = not (self.cfg["SAVED_MODO"] == "virtual" and v < 300) and v > 0
        txt = f"scrcpy {vt} | {self.var_res.get()} • {'✓ Compatible' if ok else '⚠ No compatible'}"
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
                if self.winfo_exists(): self.after(50, self._pump)
            except tk.TclError: pass

    def _safe_after(self, _ms, fn):
        if not self._closing:
            self._q.put(fn)

    def _try_restore_pending_stay(self):
        with self.lock:
            if self.stay_restore is not None or not os.path.isfile(STAY_PENDING): return
        try:
            with open(STAY_PENDING, "r", encoding="utf-8") as f:
                val = f.read().strip()
            if val.isdigit() and self.dev_state == "device" and self.dev_id:
                rc, _, _ = run_cmd(["adb", "-s", self.dev_id, "shell", "settings", "put", "global", "stay_on_while_plugged_in", val], timeout=2)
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

    def monitor_loop(self):
        _, xo, _ = run_cmd(["xrandr"], 2)
        for l in xo.splitlines():
            if "*" in l: self.res_pc = l.split()[0]; break
        _, so, se = run_cmd(["scrcpy", "--version"], 5)
        for tok in (so + " " + se).split():
            if tok[0].isdigit() and "." in tok:
                p = tok.split("."); self.scrcpy_ver, self.scrcpy_raw = int(p[0]) * 100 + int(p[1]), tok; break
        self.ver_ready = True

        def _fetch_dev_meta(fid):
            self._try_restore_pending_stay()
            _, m, _ = run_cmd(["adb", "-s", fid, "shell", "getprop", "ro.product.model"], 2)
            if self.dev_id == fid and self.dev_state == "device":
                self.dev_info = m or "Android"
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
                self.dev_id, self.dev_state, self.is_wifi = fid, fst, ":" in fid
                if fst == "device":
                    self.dev_info = "Android"
                    threading.Thread(target=_fetch_dev_meta, args=(fid,), daemon=True).start()
                else:
                    self.dev_info = ""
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
                        self._safe_after(0, self.update_bar)
                        continue
                    chunk = os.read(fd, 4096)
                    if not chunk: break
                    buf += chunk
                    while len(buf) >= 4:
                        try:
                            n = int(buf[:4], 16)
                        except ValueError:
                            buf = b""; break
                        if len(buf) < 4 + n: break
                        payload = buf[4:4 + n].decode("utf-8", errors="ignore")
                        buf = buf[4 + n:]
                        _apply_payload(payload)
            except Exception:
                pass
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
                _apply_payload("")
                time.sleep(2)

    def detect_current_app(self):
        if self.dev_state != "device":
            self.show_msg(self.tr.get("M_NO_DEV", "Conecta el teléfono."), "#c0392b"); return
        dev = self.dev_id
        self.show_msg("Detectando app abierta...", "#2980b9", 3)
        def _worker():
            _, out, _ = run_cmd(["adb", "-s", dev, "shell", "dumpsys activity activities | grep -m1 -E 'mResumedActivity|topResumedActivity'"], 3)
            m = re.search(r"([a-zA-Z0-9._-]+)/(?:[a-zA-Z0-9._$-]+)", out)
            if m and m.group(1) not in ("com.android.launcher3", "com.transsion.hilauncher", "com.infinix.launcher"):
                pkg = m.group(1)
                def _apply():
                    self.var_app.set(pkg)
                    self.save_config()
                    self.show_msg(f"App detectada: {pkg}", "#1e8449", 5)
                self._safe_after(0, _apply)
            else:
                self.show_msg("Abre primero la app en tu teléfono y pulsa ?", "#d35400", 5)
        threading.Thread(target=_worker, daemon=True).start()

    def on_net(self):
        with self.lock:
            if self.busy: return
            self.busy = True
        if self.dev_state != "device":
            with self.lock: self.busy = False
            self.show_msg(self.tr.get("M_NO_USB", "Conecta USB primero."), "#c0392b"); return
        threading.Thread(target=self._wifi_off if self.is_wifi else self._wifi_on, daemon=True).start()

    def _wifi_on(self):
        try:
            dev = self.dev_id
            _, out, _ = run_cmd(["adb", "-s", dev, "shell", "ip -4 -o addr show"], 3)
            ip = next((re.search(r"inet\s+(\d+\.\d+\.\d+\.\d+)", l).group(1) for l in out.splitlines() if re.search(r"\b(wlan|swlan|ap)\d*\b", l) and re.search(r"inet\s+(\d+\.\d+\.\d+\.\d+)", l)), "")
            if not ip: self.show_msg(self.tr.get("M_NO_IP", "Sin IP Wi-Fi."), "#c0392b"); return
            run_cmd(["adb", "-s", dev, "tcpip", "5555"], 4); time.sleep(1)
            ok = False
            for _ in range(4):
                if "connected" in run_cmd(["adb", "connect", f"{ip}:5555"], 3)[1].lower():
                    ok = True; break
                time.sleep(1.5)
            if ok: self.show_msg(f"Wi-Fi listo en {ip}:5555", "#1e8449", 6)
            else: run_cmd(["adb", "-s", dev, "usb"], 3); self.show_msg("Falló Wi-Fi. Puerto cerrado.", "#c0392b", 6)
        finally:
            with self.lock: self.busy = False

    def _wifi_off(self):
        try:
            dev = self.dev_id
            run_cmd(["adb", "-s", dev, "usb"], 3); run_cmd(["adb", "disconnect", dev], 3)
            self.show_msg("Modo Wi-Fi desactivado.", "#1e8449", 5)
        finally:
            with self.lock: self.busy = False

    def on_start(self):
        with self.lock:
            if self.busy: return
            self.busy = True
        if not self.ver_ready:
            with self.lock: self.busy = False
            self.show_msg("Detectando scrcpy, espera...", "#d35400", 2); return
        if self.dev_state != "device":
            with self.lock: self.busy = False
            self.show_msg(self.tr.get("M_NO_DEV", "Conecta el teléfono."), "#c0392b"); return
        self.save_config(); v, _ = self.eff_ver()
        if self.cfg["SAVED_MODO"] == "virtual" and v < 300:
            with self.lock: self.busy = False
            self.show_msg(self.tr.get("M_NO_V3", "Requiere scrcpy 3.0+."), "#c0392b"); return
        threading.Thread(target=self._run_scrcpy, args=(dict(self.cfg), self.dev_id, v), daemon=True).start()

    def _run_scrcpy(self, cfg, dev, v):
        try:
            cmd = ["scrcpy", "-s", dev, f"--max-fps={cfg['SAVED_FPS']}", "--stay-awake", "--no-mipmaps"]
            if v >= 200:
                cmd += [f"--video-bit-rate={cfg['SAVED_MBPS']}", f"--video-codec={cfg['SAVED_CODEC']}", f"--mouse={cfg['SAVED_MOUSE']}"]
                if cfg["SAVED_RENDER"] != "auto": cmd.append(f"--render-driver={cfg['SAVED_RENDER']}")
                if cfg["SAVED_AUDIO"] == "FALSE": cmd.append("--no-audio")
            if cfg["SAVED_SCREEN_OFF"] == "TRUE": cmd.append("--turn-screen-off")
            if cfg["SAVED_FULLSCREEN"] == "TRUE": cmd.append("-f")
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
                with open(STAY_PENDING, "w", encoding="utf-8") as sf: sf.write(prev)
            except Exception: pass
            with self.lock: self.stay_restore = (dev, prev)
            self.show_msg("Iniciando scrcpy...", "#2980b9", 8)
            try:
                p = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
            except FileNotFoundError:
                self.show_msg("scrcpy no encontrado en PATH", "#c0392b", 6); return
            with self.lock: self.proc = p
            _, err = p.communicate()
            if not self._closing and p.returncode not in (0, -15):
                self.last_error = f"CMD: {' '.join(cmd)}\nRC: {p.returncode}\n{err}"
                self.export_log(True)
                self.show_msg(f"Error scrcpy ({p.returncode}) - Log guardado", "#c0392b", 7)
        finally:
            with self.lock:
                self.proc = None; st = self.stay_restore; self.stay_restore = None
            if st:
                rc, _, _ = run_cmd(["adb", "-s", st[0], "shell", "settings", "put", "global", "stay_on_while_plugged_in", st[1]], 2)
                if rc == 0 and os.path.isfile(STAY_PENDING):
                    try: os.remove(STAY_PENDING)
                    except Exception: pass
            with self.lock: self.busy = False

    def export_log(self, auto=False):
        try:
            with open(LOG_FILE, "w", encoding="utf-8") as f:
                f.write(f"OpenDesk {VERSION} | scrcpy {self.scrcpy_raw} | Dev: {self.dev_info}\nCFG: {self.cfg}\nERR:\n{self.last_error}\n")
            if not auto: self.show_msg(f"Log en {LOG_FILE}", "#1e8449", 5)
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
