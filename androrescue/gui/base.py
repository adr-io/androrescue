"""Grundgerüst der Oberfläche: Fenster, Gerätewahl, Threads, Log und Hilfe."""

from __future__ import annotations

import json
import queue
import re
import threading
import time
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from ..adb import Adb, AdbError, AdbNotFound, state_hint
from ..i18n import DEFAULT_LANG, LANG_LABELS, get_language, set_language, tr, tr_text
from ..info import HardwareReport, quick_info
from ..rescue import DEFAULT_CATEGORIES, RescueResult
from ..setup_adb import download_platform_tools
from ..util import (
    APP_NAME,
    APP_TAGLINE,
    APP_VERSION,
    config_dir,
    human_size,
    open_path,
    resource_path,
)
from .flags import make_flag
from .theme import (
    ACCENT,
    ACCENT_DARK,
    AMBER,
    BG,
    BLUE,
    BORDER,
    CARD,
    CARD2,
    ENTRY_BG,
    FG,
    LOG_BG,
    MUTED,
    RED,
    apply_theme,
    pick_fonts,
    set_text,
)

SETTINGS_FILE = config_dir() / "settings.json"


def load_settings() -> dict:
    defaults = {
        "dest": str(Path.home() / "AndroRescue"),
        "categories": list(DEFAULT_CATEGORIES),
        "skip_existing": True,
        "checksums": True,
        "fallback": True,
        "export_sms": True,
        "export_contacts": True,
        "export_calllog": True,
        "apk_list": True,
        "include_apks": False,
        "adb_path": "",
        "lang": "",
    }
    try:
        if SETTINGS_FILE.is_file():
            stored = json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
            if isinstance(stored, dict):
                defaults.update(stored)
    except (OSError, ValueError):
        pass
    return defaults


class AppBase(tk.Tk):
    """Basisklasse; die Tabs werden über Mixins ergänzt."""

    def __init__(self, adb_path: str | None = None, device: str | None = None):
        super().__init__()
        self.settings = load_settings()
        set_language(self.settings.get("lang") or DEFAULT_LANG)
        self.title(f"{APP_NAME} {APP_VERSION} – {tr(APP_TAGLINE)}")
        self.geometry("1200x880")
        self.minsize(1000, 700)
        self.configure(bg=BG)
        self.protocol("WM_DELETE_WINDOW", self._on_close)

        self.adb: Adb | None = None
        self.adb_error = ""
        self.adb_version = ""
        self.devices = []
        self.device = None
        self._device_map: dict[str, object] = {}
        self._initial_device = device
        self.quick: dict[str, str] = {}
        self.report: HardwareReport | None = None
        self.last_rescue: RescueResult | None = None
        self.report_paths: dict[str, str] = {}

        self.queue: queue.Queue = queue.Queue()
        self.stop_event = threading.Event()
        self._task_running = False
        self._devices_loading = False
        self._quick_loading = False
        self._closing = False
        self._adb_downloading = False
        self.logcat_process = None
        self.logcat_thread: threading.Thread | None = None
        self.logcat_path: str | None = None

        self.family, self.mono = pick_fonts(self)
        self.style = apply_theme(self, self.family, self.mono)
        self._set_window_icon()
        self._init_adb(adb_path)
        self._build_ui()

        self.after(100, self._poll)
        self.after(250, self.refresh_devices)
        self.after(700, self._load_adb_version)

    # ------------------------------------------------------------------ Aufbau
    def _set_window_icon(self) -> None:
        try:
            icon = tk.PhotoImage(file=str(resource_path("assets/androrescue.png")))
            self._window_icon = icon
            self.iconphoto(True, icon)
        except Exception:
            pass

    def _init_adb(self, explicit: str | None) -> None:
        candidate = explicit or self.settings.get("adb_path") or None
        try:
            self.adb = Adb(candidate)
        except AdbNotFound as exc:
            self.adb = None
            self.adb_error = str(exc)
        except AdbError as exc:
            self.adb = None
            self.adb_error = str(exc)

    def _build_ui(self) -> None:
        self._build_header()
        self._build_devicebar()
        self._build_statusbar()
        self._build_log()
        self._build_notebook()

    def _build_header(self) -> None:
        header = ttk.Frame(self, padding=(20, 15, 20, 8))
        header.pack(fill="x")
        brand = tk.Frame(header, bg=BG)
        brand.pack(side="left")
        tk.Label(brand, text="Andro", bg=BG, fg=FG, font=(self.family, 23, "bold")).pack(side="left")
        tk.Label(brand, text="Rescue", bg=BG, fg=ACCENT, font=(self.family, 23, "bold")).pack(side="left")
        tk.Label(
            brand,
            text="  " + tr(APP_TAGLINE),
            bg=BG,
            fg=MUTED,
            font=(self.family, 10),
        ).pack(side="left", padx=(8, 0), pady=(6, 0))

        right = ttk.Frame(header)
        right.pack(side="right")
        self.adb_label = ttk.Label(right, text=tr("ADB …"), style="Muted.TLabel")
        self.adb_label.pack(side="left", padx=(0, 10))
        ttk.Button(right, text=tr("ADB einrichten"), command=self._adb_setup).pack(side="left", padx=3)
        ttk.Button(right, text=tr("Hilfe"), command=self._show_help).pack(side="left", padx=3)

    def _build_devicebar(self) -> None:
        bar = ttk.Frame(self, style="Card.TFrame", padding=(12, 9))
        bar.pack(fill="x", padx=20, pady=(0, 8))
        ttk.Label(bar, text=tr("Gerät"), style="Card.TLabel").pack(side="left", padx=(4, 8))
        self.device_var = tk.StringVar()
        self.device_combo = ttk.Combobox(bar, textvariable=self.device_var, state="readonly", width=62)
        self.device_combo.pack(side="left", fill="x", expand=True)
        self.device_combo.bind("<<ComboboxSelected>>", self._on_device_selected)
        ttk.Button(bar, text=tr("Aktualisieren"), command=self.refresh_devices).pack(side="left", padx=(8, 4))
        self.state_badge = tk.Label(
            bar,
            text="…",
            bg=CARD2,
            fg=MUTED,
            padx=12,
            pady=5,
            font=(self.family, 9, "bold"),
        )
        self.state_badge.pack(side="left", padx=(4, 2))

    def _build_statusbar(self) -> None:
        bar = ttk.Frame(self, padding=(20, 6))
        bar.pack(side="bottom", fill="x")
        self.status_var = tk.StringVar(value=tr("Bereit."))
        ttk.Label(bar, textvariable=self.status_var, style="Muted.TLabel").pack(side="left")

        ttk.Label(bar, text=f"v{APP_VERSION}", style="Muted.TLabel").pack(side="right", padx=(8, 0))
        ttk.Button(bar, text=tr("Hilfe"), command=self._show_help).pack(side="right", padx=2)
        ttk.Button(bar, text=tr("Protokoll speichern"), command=self._save_log).pack(side="right", padx=2)
        ttk.Button(bar, text=tr("Leeren"), command=self._clear_log).pack(side="right", padx=2)

        # Sprachumschalter mit Flaggen (unten rechts in der Statusleiste)
        self._flags = {code: make_flag(code) for code in ("de", "en")}
        language_bar = ttk.Frame(bar)
        language_bar.pack(side="right", padx=(10, 8))
        self._lang_buttons: dict[str, ttk.Button] = {}
        for code in ("de", "en"):
            button = ttk.Button(
                language_bar,
                text=LANG_LABELS[code],
                image=self._flags[code],
                compound="left",
                command=lambda value=code: self._change_language(value),
            )
            button.pack(side="left", padx=2)
            self._lang_buttons[code] = button
        self._update_lang_buttons()

    def _build_log(self) -> None:
        frame = ttk.Frame(self, padding=(20, 0, 20, 4))
        frame.pack(side="bottom", fill="x")
        head = ttk.Frame(frame)
        head.pack(fill="x")
        ttk.Label(head, text=tr("Protokoll"), style="Muted.TLabel").pack(side="left")
        self.log_text = tk.Text(
            frame,
            height=4,
            wrap="word",
            bg=LOG_BG,
            fg=FG,
            insertbackground=FG,
            relief="flat",
            borderwidth=1,
            highlightthickness=1,
            highlightbackground=BORDER,
            font=(self.mono, 9),
            padx=8,
            pady=6,
            state="disabled",
        )
        scroll = ttk.Scrollbar(frame, orient="vertical", command=self.log_text.yview)
        self.log_text.configure(yscrollcommand=scroll.set)
        self.log_text.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")
        self.log_text.tag_configure("info", foreground=FG)
        self.log_text.tag_configure("ok", foreground=ACCENT)
        self.log_text.tag_configure("warn", foreground=AMBER)
        self.log_text.tag_configure("error", foreground=RED)
        self.log_text.tag_configure("muted", foreground=MUTED)
        self.log_text.tag_configure("link", foreground=BLUE)

    def _build_notebook(self) -> None:
        self.notebook = ttk.Notebook(self)
        self.tab_overview = ttk.Frame(self.notebook, padding=14)
        self.tab_rescue = ttk.Frame(self.notebook, padding=14)
        self.tab_check = ttk.Frame(self.notebook, padding=14)
        self.tab_tools = ttk.Frame(self.notebook, padding=14)
        self.tab_reports = ttk.Frame(self.notebook, padding=14)
        self.notebook.add(self.tab_overview, text=tr("Übersicht"))
        self.notebook.add(self.tab_rescue, text=tr("Datenrettung"))
        self.notebook.add(self.tab_check, text=tr("Hardware-Check"))
        self.notebook.add(self.tab_tools, text=tr("Werkzeuge"))
        self.notebook.add(self.tab_reports, text=tr("Berichte"))
        self._build_overview_tab()
        self._build_rescue_tab()
        self._build_check_tab()
        self._build_tools_tab()
        self._build_reports_tab()
        self.notebook.pack(fill="both", expand=True, padx=20, pady=(0, 6))
        self.bind_all("<MouseWheel>", self._global_wheel, add="+")
        self.bind_all("<Button-4>", self._global_wheel, add="+")
        self.bind_all("<Button-5>", self._global_wheel, add="+")

    # ------------------------------------------------------------------ ADB
    def _refresh_adb_label(self) -> None:
        if not hasattr(self, "adb_label"):
            return
        if self.adb:
            suffix = f" · {self.adb_version}" if self.adb_version else ""
            self.adb_label.configure(text=tr("ADB bereit") + suffix, foreground=ACCENT)
        else:
            self.adb_label.configure(text=tr("ADB fehlt"), foreground=RED)

    def _load_adb_version(self) -> None:
        if not self.adb:
            self._refresh_adb_label()
            return
        adb = self.adb

        def work():
            try:
                return adb.version()
            except Exception as exc:  # noqa: BLE001
                return f"Fehler: {exc}"

        def done(value: str) -> None:
            self.adb_version = value if not str(value).startswith("Fehler") else ""
            self._refresh_adb_label()
            if str(value).startswith("Fehler"):
                self._log(str(value), "warn")
            else:
                self._log(f"ADB: {value}", "muted")

        self._run_task("adb_version", work, on_done=done, busy=False)

    def _adb_setup(self) -> None:
        dialog = tk.Toplevel(self)
        dialog.title(tr("ADB einrichten"))
        dialog.configure(bg=BG)
        dialog.transient(self)
        dialog.grab_set()
        dialog.resizable(False, False)
        frame = ttk.Frame(dialog, padding=22)
        frame.pack(fill="both", expand=True)
        ttk.Label(frame, text="Android Debug Bridge (adb)", style="Title.TLabel").pack(anchor="w")
        ttk.Label(
            frame,
            text=tr(
                "AndroRescue benötigt die Android Platform-Tools. Sie werden von Google "
                "bereitgestellt und nicht mit dieser App ausgeliefert."
            ),
            style="Muted.TLabel",
            wraplength=560,
            justify="left",
        ).pack(anchor="w", pady=(6, 14))

        if self.adb:
            ttk.Label(frame, text=tr("Gefunden:"), style="CardTitle.TLabel").pack(anchor="w")
            ttk.Label(frame, text=self.adb.path, style="Muted.TLabel", wraplength=560).pack(anchor="w", pady=(2, 12))
        else:
            ttk.Label(frame, text=tr("adb wurde nicht gefunden."), foreground=AMBER).pack(anchor="w")
            ttk.Label(
                frame,
                text=tr(
                    "Du kannst die offiziellen Platform-Tools jetzt herunterladen oder eine "
                    "vorhandene adb-Datei auswählen."
                ),
                style="Muted.TLabel",
                wraplength=560,
                justify="left",
            ).pack(anchor="w", pady=(4, 12))

        progress = ttk.Label(frame, text="", style="Muted.TLabel", wraplength=560)
        progress.pack(anchor="w", pady=(0, 8))

        buttons = ttk.Frame(frame)
        buttons.pack(fill="x", pady=(4, 0))
        download_btn = ttk.Button(
            buttons,
            text=tr("Platform-Tools herunterladen"),
            style="Accent.TButton",
            command=lambda: self._download_adb(dialog, progress),
        )
        download_btn.pack(side="left")
        ttk.Button(buttons, text=tr("adb-Datei auswählen …"), command=lambda: self._choose_adb_file(dialog)).pack(
            side="left", padx=8
        )
        ttk.Button(buttons, text=tr("Schließen"), command=dialog.destroy).pack(side="right")

        ttk.Label(
            frame,
            text=tr("Linux: Bei „keine Berechtigung“ zusätzlich die udev-Regeln installieren (siehe Hilfe)."),
            style="Muted.TLabel",
            wraplength=560,
        ).pack(anchor="w", pady=(14, 0))
        dialog.update_idletasks()
        dialog.geometry("+%d+%d" % (self.winfo_rootx() + 120, self.winfo_rooty() + 100))

    def _download_adb(self, dialog: tk.Toplevel, progress_label: ttk.Label) -> None:
        if self._adb_downloading:
            return
        self._adb_downloading = True
        progress_label.configure(text=tr("Download läuft …"))
        self._log(tr("Lade Android Platform-Tools von dl.google.com …"), "muted")

        def progress(received: int, total: int) -> None:
            self.queue.put(("adb_download", received, total))

        def work():
            return download_platform_tools(progress)

        def done(path) -> None:
            self._adb_downloading = False
            try:
                self.adb = Adb(str(path))
            except AdbError as exc:
                messagebox.showerror("ADB", str(exc), parent=dialog)
                return
            self.settings["adb_path"] = str(path)
            self._save_settings()
            self.adb_version = ""
            self._refresh_adb_label()
            self._load_adb_version()
            self._log(tr("Platform-Tools installiert: {path}", path=path), "ok")
            progress_label.configure(text=tr("Installiert: {path}", path=path))
            if dialog.winfo_exists():
                dialog.destroy()
            self.refresh_devices()

        def failed(exc) -> None:
            self._adb_downloading = False
            progress_label.configure(text=tr("Fehler: {exc}", exc=exc))
            messagebox.showerror(tr("Download fehlgeschlagen"), tr("Fehler: {exc}", exc=exc), parent=dialog)
            self._log(tr("ADB-Download fehlgeschlagen: {exc}", exc=exc), "error")

        self._run_task("adb_download", work, on_done=done, on_error=failed, busy=False)

    def _choose_adb_file(self, dialog: tk.Toplevel) -> None:
        path = filedialog.askopenfilename(
            parent=dialog,
            title=tr("adb auswählen"),
            filetypes=[("adb", "adb*"), (tr("Alle Dateien"), "*")],
        )
        if not path:
            return
        try:
            adb = Adb(path)
        except AdbError as exc:
            messagebox.showerror("adb", str(exc), parent=dialog)
            return
        self.adb = adb
        self.adb_version = ""
        self.settings["adb_path"] = adb.path
        self._save_settings()
        self._refresh_adb_label()
        self._load_adb_version()
        self._log(tr("adb ausgewählt: {path}", path=adb.path), "ok")
        dialog.destroy()
        self.refresh_devices()

    # ------------------------------------------------------------------ Geräte
    def refresh_devices(self) -> None:
        if self._devices_loading:
            return
        if not self.adb:
            try:
                self.adb = Adb()
                self.settings["adb_path"] = self.adb.path
                self._refresh_adb_label()
                self._load_adb_version()
            except AdbNotFound as exc:
                self.adb_error = str(exc)
                self._apply_devices_error(str(exc))
                return
        self._devices_loading = True
        self._set_status(tr("Suche angeschlossene Geräte …"))
        adb = self.adb

        def work():
            try:
                devices = adb.devices()
            except Exception as exc:  # noqa: BLE001
                self.queue.put(("devices_error", str(exc)))
            else:
                self.queue.put(("devices", devices, self._initial_device))
            finally:
                self.queue.put(("devices_finished",))

        threading.Thread(target=work, daemon=True, name="devices").start()

    def _apply_devices(self, devices: list, initial: str | None) -> None:
        self.devices = devices
        self._device_map = {device.label: device for device in devices}
        labels = list(self._device_map.keys())
        self.device_combo.configure(values=labels or ["—"])
        if not devices:
            self.device = None
            self.device_combo.configure(values=[tr("Kein Gerät verbunden")])
            self.device_var.set(tr("Kein Gerät verbunden"))
            self._update_state_badge(None)
            self._update_help(None)
            self._clear_overview()
            self._set_status(tr("Kein Gerät gefunden"))
            self._log(tr("Kein Android-Gerät gefunden."), "warn")
            return
        preferred = initial or (self.device.serial if self.device else None)
        selected = next((device for device in devices if preferred and device.serial == preferred), None)
        if selected is None:
            selected = next((device for device in devices if device.ready), devices[0])
        if selected.label in labels:
            self.device_combo.current(labels.index(selected.label))
        self._set_device(selected)
        self._initial_device = None
        ready = sum(1 for device in devices if device.ready)
        self._log(
            tr("{n} Gerät(e) gefunden, {ready} einsatzbereit.", n=len(devices), ready=ready),
            "ok" if ready else "warn",
        )

    def _apply_devices_error(self, message: str) -> None:
        self._devices_loading = False
        self._set_status(tr("Kein Gerät gefunden"))
        self.device_combo.configure(values=[tr("Kein Gerät verbunden")])
        self.device_var.set(tr("Kein Gerät verbunden"))
        self.device = None
        self._update_state_badge(None)
        self._update_help(None)
        self._clear_overview()
        self._log(tr("Gerätesuche: {message}", message=message), "warn")
        if not self.adb and hasattr(self, "help_text"):
            set_text(self.help_text, tr_text("help.no_adb"))

    def _on_device_selected(self, _event=None) -> None:
        device = self._device_map.get(self.device_var.get())
        if device:
            self._set_device(device)

    def _set_device(self, device) -> None:
        changed = self.device is None or self.device.serial != device.serial
        self.device = device
        self.device_var.set(device.label)
        self.title(f"{APP_NAME} – {device.display_model}")
        self._update_state_badge(device)
        self._update_help(device)
        self._set_status(f"{device.display_model} · {tr(device.state_de)}")
        if device.ready:
            if changed or not self.quick:
                self._refresh_quick_info()
        else:
            self._clear_overview()
            self._log(f"{device.serial}: {tr(state_hint(device.state))}", "warn")

    def _update_state_badge(self, device) -> None:
        if device is None:
            text, fg, bg = tr("Kein Gerät"), MUTED, CARD2
        elif device.ready:
            text, fg, bg = tr(device.state_de), ACCENT, ACCENT_DARK
        elif device.state in {"unauthorized", "authorizing"}:
            text, fg, bg = tr(device.state_de), AMBER, "#3b2300"
        else:
            text, fg, bg = tr(device.state_de), RED, "#3a1d27"
        self.state_badge.configure(text=text, fg=fg, bg=bg)

    def _update_help(self, device) -> None:
        if not hasattr(self, "help_text"):
            return
        if device is None:
            text = tr_text("help.no_device")
        elif not device.ready:
            text = tr(
                "Status: {state}\n\n{hint}\n\nWeitere Schritte findest du unter „Hilfe“ oben rechts.",
                state=tr(device.state_de),
                hint=tr(state_hint(device.state)),
            )
        else:
            text = tr_text("help.device_ready").format(model=device.display_model)
        set_text(self.help_text, text)

    def _require_device(self):
        if not self.adb:
            messagebox.showwarning(
                tr("ADB fehlt"),
                tr("adb wurde nicht gefunden. Bitte zuerst „ADB einrichten“ oben rechts öffnen."),
                parent=self,
            )
            return None
        if not self.device:
            messagebox.showwarning(tr("Kein Gerät"), tr("Bitte ein Gerät anschließen und autorisieren."), parent=self)
            return None
        if not self.device.ready:
            messagebox.showerror(
                tr("Gerät nicht bereit"),
                tr(
                    "Status: {state}\n\n{hint}",
                    state=tr(self.device.state_de),
                    hint=tr(state_hint(self.device.state)),
                ),
                parent=self,
            )
            return None
        return self.device

    # ------------------------------------------------------------------ Threads
    def _global_wheel(self, event):
        if not hasattr(self, "notebook"):
            return None
        try:
            selected = self.notebook.select()
        except tk.TclError:
            return None
        scroller = None
        if selected == str(self.tab_rescue):
            scroller = getattr(self, "_rescue_scroller", None)
        elif selected == str(self.tab_tools):
            scroller = getattr(self, "_tools_scroller", None)
        if scroller is not None:
            scroller._on_wheel(event)
            return "break"
        return None

    def _run_task(self, name: str, fn, on_done=None, on_error=None, busy: bool = True) -> bool:
        if busy:
            if self._task_running:
                messagebox.showinfo(
                    tr("Bitte warten"), tr("Es läuft bereits eine Aufgabe. Bitte kurz warten."), parent=self
                )
                return False
            self._task_running = True
            self.configure(cursor="watch")
        def worker():
            try:
                result = fn()
            except Exception as exc:  # noqa: BLE001
                self.queue.put(("task_error", name, exc, on_error, busy))
            else:
                self.queue.put(("task_done", name, result, on_done, busy))
        threading.Thread(target=worker, daemon=True, name=f"task-{name}").start()
        return True

    def _poll(self) -> None:
        if self._closing:
            return
        try:
            while True:
                message = self.queue.get_nowait()
                kind = message[0]
                if kind == "log":
                    self._log(message[1], message[2] if len(message) > 2 else "info")
                elif kind == "status":
                    self._set_status(message[1])
                elif kind == "devices":
                    self._apply_devices(message[1], message[2])
                elif kind == "devices_error":
                    self._apply_devices_error(message[1])
                elif kind == "devices_finished":
                    self._devices_loading = False
                elif kind == "adb_download":
                    received, total = message[1], message[2]
                    if total:
                        self._set_status(tr("ADB-Download: {percent} %", percent=received * 100 // total))
                    else:
                        self._set_status(tr("ADB-Download: {size}", size=human_size(received)))
                elif kind == "adb_version":
                    self.adb_version = message[1]
                    self._refresh_adb_label()
                elif kind == "progress" and hasattr(self, "_on_rescue_progress"):
                    self._on_rescue_progress(message[1])
                elif kind == "check_progress" and hasattr(self, "_check_progress"):
                    self._check_progress(message[1])
                elif kind == "task_done":
                    _, name, result, callback, busy = message
                    if busy:
                        self._task_running = False
                        self.configure(cursor="")
                    if callback:
                        try:
                            callback(result)
                        except Exception as exc:  # noqa: BLE001
                            self._log(tr("Interner Fehler ({name}): {exc}", name=name, exc=exc), "error")
                            messagebox.showerror(tr("Fehler"), str(exc), parent=self)
                elif kind == "task_error":
                    _, name, exc, callback, busy = message
                    if busy:
                        self._task_running = False
                        self.configure(cursor="")
                    self._log(f"{name}: {exc}", "error")
                    if callback:
                        try:
                            callback(exc)
                        except Exception:  # noqa: BLE001
                            messagebox.showerror(tr("Fehler"), str(exc), parent=self)
                    else:
                        messagebox.showerror(tr("Fehler"), str(exc), parent=self)
                elif kind == "logcat_progress" and hasattr(self, "_logcat_progress"):
                    self._logcat_progress(message[1])
                elif kind == "logcat_done" and hasattr(self, "_logcat_done"):
                    self._logcat_done(message[1], message[2] if len(message) > 2 else "")
        except queue.Empty:
            pass
        self.after(110, self._poll)

    # ------------------------------------------------------------------ Helfer
    def _log(self, message: str, level: str = "info") -> None:
        if not hasattr(self, "log_text"):
            return
        prefix = {"ok": "✓ ", "warn": "! ", "error": "✗ ", "muted": "  "}.get(level, "  ")
        stamp = time.strftime("%H:%M:%S")
        self.log_text.configure(state="normal")
        self.log_text.insert("end", f"{stamp}  {prefix}{message}\n", level if level in {"ok", "warn", "error", "muted"} else "info")
        lines = int(self.log_text.index("end-1c").split(".")[0])
        if lines > 2000:
            self.log_text.delete("1.0", "400.0")
        self.log_text.see("end")
        self.log_text.configure(state="disabled")

    def _set_status(self, text: str) -> None:
        if hasattr(self, "status_var"):
            self.status_var.set(text)

    def _clear_log(self) -> None:
        self.log_text.configure(state="normal")
        self.log_text.delete("1.0", "end")
        self.log_text.configure(state="disabled")

    def _save_log(self) -> None:
        path = filedialog.asksaveasfilename(
            parent=self,
            title=tr("Protokoll speichern"),
            defaultextension=".txt",
            initialfile=f"androrescue_log_{time.strftime('%Y-%m-%d_%H-%M')}.txt",
            initialdir=str(Path.home()),
            filetypes=[("Text", "*.txt"), (tr("Alle Dateien"), "*")],
        )
        if not path:
            return
        try:
            Path(path).write_text(self.log_text.get("1.0", "end"), encoding="utf-8")
            self._log(tr("Protokoll gespeichert: {path}", path=path), "ok")
        except OSError as exc:
            messagebox.showerror(tr("Speichern"), str(exc), parent=self)

    def _add_report(self, title: str, path: str) -> None:
        if not path or not Path(path).exists() or not hasattr(self, "reports_tree"):
            return
        absolute = str(Path(path).resolve())
        if absolute in self.report_paths.values():
            return
        item = self.reports_tree.insert("", "end", values=(title, absolute))
        self.report_paths[item] = absolute

    def _open_path(self, path: str) -> None:
        if not open_path(path):
            messagebox.showwarning(tr("Öffnen"), tr("Konnte nicht geöffnet werden:\n{path}", path=path), parent=self)

    def _choose_dest(self) -> None:
        current = self.dest_var.get().strip() if hasattr(self, "dest_var") else str(Path.home())
        path = filedialog.askdirectory(parent=self, title=tr("Zielordner wählen"), initialdir=current or str(Path.home()))
        if path:
            self.dest_var.set(path)

    def _screen_size(self) -> tuple[int, int]:
        resolution = self.quick.get("resolution", "") if self.quick else ""
        match = re.match(r"(\d+)x(\d+)", resolution)
        if match:
            return int(match.group(1)), int(match.group(2))
        return 1080, 2400

    def _save_settings(self) -> None:
        data = dict(self.settings)
        if hasattr(self, "dest_var"):
            data["dest"] = self.dest_var.get()
        if hasattr(self, "category_vars"):
            data["categories"] = [key for key, var in self.category_vars.items() if var.get()]
        for key, attr in (
            ("skip_existing", "skip_var"),
            ("checksums", "checksum_var"),
            ("fallback", "fallback_var"),
            ("export_sms", "sms_var"),
            ("export_contacts", "contacts_var"),
            ("export_calllog", "calllog_var"),
            ("apk_list", "apklist_var"),
            ("include_apks", "apks_var"),
        ):
            if hasattr(self, attr):
                data[key] = bool(getattr(self, attr).get())
        try:
            SETTINGS_FILE.parent.mkdir(parents=True, exist_ok=True)
            SETTINGS_FILE.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
        except OSError:
            pass

    def _on_close(self) -> None:
        if self._task_running:
            if not self._ask_yes_no(
                tr("Aufgabe läuft"),
                tr(
                    "Es läuft noch eine Aufgabe. Trotzdem beenden?\n"
                    "Eine laufende Sicherung wird abgebrochen (Teildaten bleiben erhalten)."
                ),
            ):
                return
        self.stop_event.set()
        try:
            if self.logcat_process:
                self.logcat_process.terminate()
        except Exception:
            pass
        self._save_settings()
        self._closing = True
        self.destroy()

    def _ask_yes_no(self, title: str, message: str, yes: str = "Ja", no: str = "Nein") -> bool:
        """Modaler Bestätigungsdialog mit deutschen Schaltflächen."""
        dialog = tk.Toplevel(self)
        dialog.title(title)
        dialog.configure(bg=BG)
        dialog.transient(self)
        dialog.resizable(False, False)
        try:
            dialog.grab_set()
        except tk.TclError:
            pass
        frame = ttk.Frame(dialog, padding=22)
        frame.pack(fill="both", expand=True)
        ttk.Label(frame, text=title, style="H2.TLabel").pack(anchor="w")
        ttk.Label(
            frame,
            text=message,
            style="Muted.TLabel",
            wraplength=520,
            justify="left",
        ).pack(anchor="w", pady=(10, 18))
        buttons = ttk.Frame(frame)
        buttons.pack(fill="x")
        answer = {"value": False}

        def close(value: bool) -> None:
            answer["value"] = value
            dialog.destroy()

        ttk.Button(buttons, text=tr(no), command=lambda: close(False)).pack(side="right")
        ttk.Button(
            buttons, text=tr(yes), style="Accent.TButton", command=lambda: close(True)
        ).pack(side="right", padx=(0, 8))
        dialog.protocol("WM_DELETE_WINDOW", lambda: close(False))
        dialog.bind("<Escape>", lambda _event: close(False))
        dialog.bind("<Return>", lambda _event: close(True))
        dialog.update_idletasks()
        width = max(dialog.winfo_width(), 420)
        height = dialog.winfo_height()
        x = self.winfo_rootx() + max(0, (self.winfo_width() - width) // 2)
        y = self.winfo_rooty() + max(0, (self.winfo_height() - height) // 3)
        dialog.geometry(f"{width}x{height}+{x}+{y}")
        dialog.wait_window()
        return answer["value"]

    def _show_about(self) -> None:
        messagebox.showinfo(
            APP_NAME,
            f"{APP_NAME} {APP_VERSION}\n{tr(APP_TAGLINE)}\n\n{tr_text('about')}",
            parent=self,
        )

    def _show_help(self) -> None:
        dialog = tk.Toplevel(self)
        dialog.title(tr("Hilfe – AndroRescue"))
        dialog.configure(bg=BG)
        dialog.transient(self)
        dialog.geometry("760x680")
        frame = ttk.Frame(dialog, padding=18)
        frame.pack(fill="both", expand=True)
        ttk.Label(frame, text=tr("Hilfe & Anleitung"), style="Title.TLabel").pack(anchor="w")
        text = tk.Text(
            frame,
            wrap="word",
            bg=CARD,
            fg=FG,
            relief="flat",
            padx=14,
            pady=12,
            font=(self.family, 10),
            highlightthickness=1,
            highlightbackground=BORDER,
        )
        scroll = ttk.Scrollbar(frame, orient="vertical", command=text.yview)
        text.configure(yscrollcommand=scroll.set)
        text.pack(side="left", fill="both", expand=True, pady=(10, 8))
        scroll.pack(side="right", fill="y", pady=(10, 8))
        text.insert("1.0", tr_text("help.main"))
        text.configure(state="disabled")
        buttons = ttk.Frame(frame)
        buttons.pack(fill="x")
        ttk.Button(buttons, text=tr("Schließen"), command=dialog.destroy).pack(side="right")
        ttk.Button(
            buttons,
            text=tr("udev-Befehl kopieren"),
            command=lambda: self._copy_udev(dialog),
        ).pack(side="left")

    def _copy_udev(self, dialog: tk.Toplevel) -> None:
        command = (
            "sudo cp packaging/99-androrescue.rules /etc/udev/rules.d/ && "
            "sudo udevadm control --reload-rules && sudo udevadm trigger"
        )
        self.clipboard_clear()
        self.clipboard_append(command)
        self._log(tr("udev-Befehl in die Zwischenablage kopiert."), "muted")

    # ------------------------------------------------------------------ Sprache
    def _update_lang_buttons(self) -> None:
        """Hebt die aktive Sprache hervor."""
        for code, button in getattr(self, "_lang_buttons", {}).items():
            button.configure(
                style="Accent.TButton" if code == get_language() else "TButton"
            )

    def _change_language(self, code: str) -> None:
        """Sprachwechsel unten in der Statusleiste; Fenster wird neu aufgebaut."""
        if code == get_language():
            return
        if self._task_running:
            messagebox.showinfo(
                tr("Bitte warten"),
                tr("Sprache kann während einer laufenden Aufgabe nicht geändert werden. Bitte kurz warten."),
                parent=self,
            )
            return
        set_language(code)
        self.settings["lang"] = code
        self._save_settings()
        self._rebuild_ui()
        self._log(tr("Sprache geändert."), "muted")

    def _rebuild_ui(self) -> None:
        """Baut das komplette Fenster in der aktiven Sprache neu auf."""
        reports: list[tuple[str, str]] = []
        if hasattr(self, "reports_tree"):
            for item in self.reports_tree.get_children():
                values = self.reports_tree.item(item, "values")
                path = self.report_paths.get(item)
                if path:
                    reports.append((str(values[0]) if values else "", path))
        try:
            tab_index = self.notebook.index(self.notebook.select())
        except (AttributeError, tk.TclError):
            tab_index = 0
        self.unbind_all("<MouseWheel>")
        self.unbind_all("<Button-4>")
        self.unbind_all("<Button-5>")
        for child in tuple(self.winfo_children()):
            child.destroy()
        self.quick = {}
        self.report_paths = {}
        self._build_ui()
        try:
            self.notebook.select(tab_index)
        except (AttributeError, tk.TclError):
            pass
        self.title(f"{APP_NAME} {APP_VERSION} – {tr(APP_TAGLINE)}")
        for title, path in reports:
            self._add_report(title, path)
        self._refresh_adb_label()
        if self.logcat_process is not None:
            self.logcat_btn.configure(text=tr("Logcat beenden"))
            if self.logcat_path:
                self.logcat_status_var.set(
                    tr("Logcat läuft → {path}", path=self.logcat_path)
                )
        self.refresh_devices()
