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
        self.title(f"{APP_NAME} {APP_VERSION} – {APP_TAGLINE}")
        self.geometry("1200x880")
        self.minsize(1000, 700)
        self.configure(bg=BG)
        self.protocol("WM_DELETE_WINDOW", self._on_close)

        self.settings = load_settings()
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
            text="  Android-Datenrettung & Hardware-Check",
            bg=BG,
            fg=MUTED,
            font=(self.family, 10),
        ).pack(side="left", padx=(8, 0), pady=(6, 0))

        right = ttk.Frame(header)
        right.pack(side="right")
        self.adb_label = ttk.Label(right, text="ADB …", style="Muted.TLabel")
        self.adb_label.pack(side="left", padx=(0, 10))
        ttk.Button(right, text="ADB einrichten", command=self._adb_setup).pack(side="left", padx=3)
        ttk.Button(right, text="Hilfe", command=self._show_help).pack(side="left", padx=3)

    def _build_devicebar(self) -> None:
        bar = ttk.Frame(self, style="Card.TFrame", padding=(12, 9))
        bar.pack(fill="x", padx=20, pady=(0, 8))
        ttk.Label(bar, text="Gerät", style="Card.TLabel").pack(side="left", padx=(4, 8))
        self.device_var = tk.StringVar()
        self.device_combo = ttk.Combobox(bar, textvariable=self.device_var, state="readonly", width=62)
        self.device_combo.pack(side="left", fill="x", expand=True)
        self.device_combo.bind("<<ComboboxSelected>>", self._on_device_selected)
        ttk.Button(bar, text="Aktualisieren", command=self.refresh_devices).pack(side="left", padx=(8, 4))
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
        self.status_var = tk.StringVar(value="Bereit.")
        ttk.Label(bar, textvariable=self.status_var, style="Muted.TLabel").pack(side="left")
        ttk.Label(bar, text=f"v{APP_VERSION}", style="Muted.TLabel").pack(side="right", padx=(8, 0))
        ttk.Button(bar, text="Hilfe", command=self._show_help).pack(side="right", padx=2)
        ttk.Button(bar, text="Protokoll speichern", command=self._save_log).pack(side="right", padx=2)
        ttk.Button(bar, text="Leeren", command=self._clear_log).pack(side="right", padx=2)

    def _build_log(self) -> None:
        frame = ttk.Frame(self, padding=(20, 0, 20, 4))
        frame.pack(side="bottom", fill="x")
        head = ttk.Frame(frame)
        head.pack(fill="x")
        ttk.Label(head, text="Protokoll", style="Muted.TLabel").pack(side="left")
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
        self.notebook.add(self.tab_overview, text="Übersicht")
        self.notebook.add(self.tab_rescue, text="Datenrettung")
        self.notebook.add(self.tab_check, text="Hardware-Check")
        self.notebook.add(self.tab_tools, text="Werkzeuge")
        self.notebook.add(self.tab_reports, text="Berichte")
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
            self.adb_label.configure(text=f"ADB bereit{suffix}", foreground=ACCENT)
        else:
            self.adb_label.configure(text="ADB fehlt", foreground=RED)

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
        dialog.title("ADB einrichten")
        dialog.configure(bg=BG)
        dialog.transient(self)
        dialog.grab_set()
        dialog.resizable(False, False)
        frame = ttk.Frame(dialog, padding=22)
        frame.pack(fill="both", expand=True)
        ttk.Label(frame, text="Android Debug Bridge (adb)", style="Title.TLabel").pack(anchor="w")
        ttk.Label(
            frame,
            text="AndroRescue benötigt die Android Platform-Tools. Sie werden von Google "
            "bereitgestellt und nicht mit dieser App ausgeliefert.",
            style="Muted.TLabel",
            wraplength=560,
            justify="left",
        ).pack(anchor="w", pady=(6, 14))

        if self.adb:
            ttk.Label(frame, text="Gefunden:", style="CardTitle.TLabel").pack(anchor="w")
            ttk.Label(frame, text=self.adb.path, style="Muted.TLabel", wraplength=560).pack(anchor="w", pady=(2, 12))
        else:
            ttk.Label(frame, text="adb wurde nicht gefunden.", foreground=AMBER).pack(anchor="w")
            ttk.Label(
                frame,
                text="Du kannst die offiziellen Platform-Tools jetzt herunterladen oder eine "
                "vorhandene adb-Datei auswählen.",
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
            text="Platform-Tools herunterladen",
            style="Accent.TButton",
            command=lambda: self._download_adb(dialog, progress),
        )
        download_btn.pack(side="left")
        ttk.Button(buttons, text="adb-Datei auswählen …", command=lambda: self._choose_adb_file(dialog)).pack(
            side="left", padx=8
        )
        ttk.Button(buttons, text="Schließen", command=dialog.destroy).pack(side="right")

        ttk.Label(
            frame,
            text="Linux: Bei „keine Berechtigung“ zusätzlich die udev-Regeln installieren (siehe Hilfe).",
            style="Muted.TLabel",
            wraplength=560,
        ).pack(anchor="w", pady=(14, 0))
        dialog.update_idletasks()
        dialog.geometry("+%d+%d" % (self.winfo_rootx() + 120, self.winfo_rooty() + 100))

    def _download_adb(self, dialog: tk.Toplevel, progress_label: ttk.Label) -> None:
        if self._adb_downloading:
            return
        self._adb_downloading = True
        progress_label.configure(text="Download läuft …")
        self._log("Lade Android Platform-Tools von dl.google.com …", "muted")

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
            self._log(f"Platform-Tools installiert: {path}", "ok")
            progress_label.configure(text=f"Installiert: {path}")
            if dialog.winfo_exists():
                dialog.destroy()
            self.refresh_devices()

        def failed(exc) -> None:
            self._adb_downloading = False
            progress_label.configure(text=f"Fehler: {exc}")
            messagebox.showerror("Download fehlgeschlagen", str(exc), parent=dialog)
            self._log(f"ADB-Download fehlgeschlagen: {exc}", "error")

        self._run_task("adb_download", work, on_done=done, on_error=failed, busy=False)

    def _choose_adb_file(self, dialog: tk.Toplevel) -> None:
        path = filedialog.askopenfilename(
            parent=dialog,
            title="adb auswählen",
            filetypes=[("adb", "adb*"), ("Alle Dateien", "*")],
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
        self._log(f"adb ausgewählt: {adb.path}", "ok")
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
        self._set_status("Suche angeschlossene Geräte …")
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
            self.device_combo.configure(values=["Kein Gerät verbunden"])
            self.device_var.set("Kein Gerät verbunden")
            self._update_state_badge(None)
            self._update_help(None)
            self._clear_overview()
            self._set_status("Kein Gerät gefunden")
            self._log("Kein Android-Gerät gefunden.", "warn")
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
        self._log(f"{len(devices)} Gerät(e) gefunden, {ready} einsatzbereit.", "ok" if ready else "warn")

    def _apply_devices_error(self, message: str) -> None:
        self._devices_loading = False
        self._set_status("Kein Gerät gefunden")
        self.device_combo.configure(values=["Kein Gerät verbunden"])
        self.device_var.set("Kein Gerät verbunden")
        self.device = None
        self._update_state_badge(None)
        self._update_help(None)
        self._clear_overview()
        self._log(f"Gerätesuche: {message}", "warn")
        if not self.adb and hasattr(self, "help_text"):
            set_text(
                self.help_text,
                "ADB ist noch nicht eingerichtet.\n\n"
                "Klicke oben rechts auf „ADB einrichten“, um die offiziellen Platform-Tools "
                "herunterzuladen. Danach USB-Debugging am Telefon aktivieren und das Gerät "
                "neu anschließen.\n\n"
                "Ohne ADB ist keine Datenrettung möglich – das ist eine Sicherheitsbeschränkung "
                "von Android und lässt sich nicht umgehen.",
            )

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
        self._set_status(f"{device.display_model} · {device.state_de}")
        if device.ready:
            if changed or not self.quick:
                self._refresh_quick_info()
        else:
            self._clear_overview()
            self._log(f"{device.serial}: {state_hint(device.state)}", "warn")

    def _update_state_badge(self, device) -> None:
        if device is None:
            text, fg, bg = "Kein Gerät", MUTED, CARD2
        elif device.ready:
            text, fg, bg = device.state_de, ACCENT, ACCENT_DARK
        elif device.state in {"unauthorized", "authorizing"}:
            text, fg, bg = device.state_de, AMBER, "#3b2300"
        else:
            text, fg, bg = device.state_de, RED, "#3a1d27"
        self.state_badge.configure(text=text, fg=fg, bg=bg)

    def _update_help(self, device) -> None:
        if not hasattr(self, "help_text"):
            return
        if device is None:
            text = (
                "Kein Gerät verbunden.\n\n"
                "1. Entwickleroptionen aktivieren: Einstellungen → Über das Telefon → "
                "7× auf „Build-Nummer“ tippen.\n"
                "2. In den Entwickleroptionen „USB-Debugging“ einschalten.\n"
                "3. Telefon per USB verbinden und den Dialog „USB-Debugging zulassen“ bestätigen.\n\n"
                "Bei defektem Display: OTG-Adapter mit Maus verwenden, um den Dialog zu bestätigen. "
                "Alternativ ins Recovery wechseln – dort ist ADB oft ohne Bestätigung nutzbar.\n\n"
                "Linux: udev-Regeln installieren, falls „keine Berechtigung“ erscheint (siehe Hilfe)."
            )
        elif not device.ready:
            text = (
                f"Status: {device.state_de}\n\n{state_hint(device.state)}\n\n"
                "Weitere Schritte findest du unter „Hilfe“ oben rechts."
            )
        else:
            text = (
                f"{device.display_model} ist bereit.\n\n"
                "Empfohlener Ablauf:\n"
                "1. Hardware-Check starten – zeigt Akku, Speicher, Sensoren und Systemzustand.\n"
                "2. Datenrettung öffnen – Zielordner wählen und die gewünschten Bereiche sichern.\n"
                "3. SMS, Kontakte und Anrufliste werden automatisch mit exportiert.\n\n"
                "Bei defektem Display oder Touch: Werkzeuge → Fernbedienung oder "
                "OTG-Blindmodus. scrcpy lässt sich dort direkt nachladen.\n\n"
                "Alle Zugriffe erfolgen lesend; es werden keine Daten gelöscht."
            )
        set_text(self.help_text, text)

    def _require_device(self):
        if not self.adb:
            messagebox.showwarning(
                "ADB fehlt",
                "adb wurde nicht gefunden. Bitte zuerst „ADB einrichten“ oben rechts öffnen.",
                parent=self,
            )
            return None
        if not self.device:
            messagebox.showwarning("Kein Gerät", "Bitte ein Gerät anschließen und autorisieren.", parent=self)
            return None
        if not self.device.ready:
            messagebox.showerror(
                "Gerät nicht bereit",
                f"Status: {self.device.state_de}\n\n{state_hint(self.device.state)}",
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
                messagebox.showinfo("Bitte warten", "Es läuft bereits eine Aufgabe. Bitte kurz warten.", parent=self)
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
                        self._set_status(f"ADB-Download: {received * 100 // total} %")
                    else:
                        self._set_status(f"ADB-Download: {human_size(received)}")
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
                            self._log(f"Interner Fehler ({name}): {exc}", "error")
                            messagebox.showerror("Fehler", str(exc), parent=self)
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
                            messagebox.showerror("Fehler", str(exc), parent=self)
                    else:
                        messagebox.showerror("Fehler", str(exc), parent=self)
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
            title="Protokoll speichern",
            defaultextension=".txt",
            initialfile=f"androrescue_log_{time.strftime('%Y-%m-%d_%H-%M')}.txt",
            initialdir=str(Path.home()),
            filetypes=[("Text", "*.txt"), ("Alle Dateien", "*")],
        )
        if not path:
            return
        try:
            Path(path).write_text(self.log_text.get("1.0", "end"), encoding="utf-8")
            self._log(f"Protokoll gespeichert: {path}", "ok")
        except OSError as exc:
            messagebox.showerror("Speichern", str(exc), parent=self)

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
            messagebox.showwarning("Öffnen", f"Konnte nicht geöffnet werden:\n{path}", parent=self)

    def _choose_dest(self) -> None:
        current = self.dest_var.get().strip() if hasattr(self, "dest_var") else str(Path.home())
        path = filedialog.askdirectory(parent=self, title="Zielordner wählen", initialdir=current or str(Path.home()))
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
                "Aufgabe läuft",
                "Es läuft noch eine Aufgabe. Trotzdem beenden?\n"
                "Eine laufende Sicherung wird abgebrochen (Teildaten bleiben erhalten).",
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

        ttk.Button(buttons, text=no, command=lambda: close(False)).pack(side="right")
        ttk.Button(
            buttons, text=yes, style="Accent.TButton", command=lambda: close(True)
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
            f"{APP_NAME} {APP_VERSION}\n{APP_TAGLINE}\n\n"
            "Lesende ADB-Diagnose und Datenrettung.\n"
            "Nur für Geräte verwenden, für die eine Berechtigung vorliegt.\n\n"
            "Lizenz: MIT · Keine Gewähr für Datenverlust oder Geräteschäden.",
            parent=self,
        )

    def _show_help(self) -> None:
        dialog = tk.Toplevel(self)
        dialog.title("Hilfe – AndroRescue")
        dialog.configure(bg=BG)
        dialog.transient(self)
        dialog.geometry("760x680")
        frame = ttk.Frame(dialog, padding=18)
        frame.pack(fill="both", expand=True)
        ttk.Label(frame, text="Hilfe & Anleitung", style="Title.TLabel").pack(anchor="w")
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
        text.insert(
            "1.0",
            """USB-DEBUGGING AKTIVIEREN
1. Einstellungen → Über das Telefon → 7× auf „Build-Nummer“ tippen.
2. Einstellungen → System → Entwickleroptionen → „USB-Debugging“ einschalten.
3. Gerät per USB verbinden, USB-Modus „Dateiübertragung“ wählen.
4. Den Dialog „USB-Debugging zulassen“ mit „Immer zulassen“ bestätigen.

DEFEKTES DISPLAY / DEFEKTER TOUCH
• OTG-Adapter + USB-Maus: damit lässt sich der Autorisierungsdialog bedienen.
• Bei aktiviertem ADB: Tab „Werkzeuge“ → Fernbedienung. HOME, BACK, ENTER, POWER und
  Wischgesten funktionieren ohne Touchscreen.
• Ohne ADB-Freigabe: Tab „Werkzeuge“ → OTG-Blindmodus. scrcpy wirkt dann als
  USB-Tastatur/Maus (kein Videobild). PIN tippen, dann Tab/Leertaste/Enter für den
  ADB-Dialog. „scrcpy einrichten“ lädt die offizielle Version von GitHub nach.
• Bildschirmspiegelung mit ADB: „Bildschirm spiegeln“. Alternativ scrcpy manuell
  installieren (Linux: pacman/apt, Windows: github.com/Genymobile/scrcpy).
• Recovery-Modus: Oft ist adb dort ohne Autorisierung nutzbar. Daten liegen meist unter
  /sdcard und können mit der Datenrettung gesichert werden.
• Startet Android nicht mehr: „Fastboot-Info lesen“ zeigt Bootloader-Variablen
  (nur lesend). „USB-Diagnose“ prüft Kabel, Port und Treiber.

NICHT AUTORISIERT / OFFLINE
• Dialog am Telefon bestätigen; ggf. „USB-Debugging widerrufen“ und neu verbinden.
• Kabel und USB-Port wechseln (keine reinen Ladekabel).
• Linux: udev-Regeln installieren:
    sudo cp packaging/99-androrescue.rules /etc/udev/rules.d/
    sudo udevadm control --reload-rules && sudo udevadm trigger
  Danach neu anmelden bzw. Gerät neu einstecken.
• Windows: Herstellertreiber (z. B. Google USB Driver, Samsung USB Driver) installieren.
• Ohne USB-Debugging: MTP-Modus am Telefon wählen und in der App „MTP öffnen“ bzw.
  „MTP einbinden“. Unter Linux wird simple-mtpfs, jmtpfs oder GVFS benötigt.

WAS KANN GERETTET WERDEN?
• Fotos/Videos, Downloads, Dokumente, Musik, WhatsApp-Medien und -Datenbanken,
  Telegram-/Signal-Anhänge, Sprachaufnahmen, Android/media und externe SD-Karten.
• SMS, Kontakte und Anrufliste werden über Android-Content-Provider exportiert.
• App-APKs können je nach Android-Version eingeschränkt gesichert werden.

GRENZEN
• Ab Android 11 sind Android/data und viele App-Ordner für ADB gesperrt.
• WhatsApp-Datenbanken (msgstore.db.crypt*) sind ohne Schlüssel aus den App-Daten nicht
  entschlüsselbar; die Medien bleiben aber lesbar.
• Verschlüsselte Geräte müssen entsperrt sein, damit /data lesbar ist.
• Ein wirklich toter Akku, Wasserschaden oder defekter Flash-Speicher lässt sich per
  Software nicht retten – dann ist professionelle Datenrettung (z. B. JTAG/EDL) nötig.

SICHERHEIT
• Alle Funktionen arbeiten lesend. Es werden keine Gerätedaten verändert.
• Sicherungen enthalten persönliche Daten. Zielordner verschlüsseln und nicht teilen.
• Nur Geräte auswerten, für die du eine ausdrückliche Berechtigung hast.

RECHTLICHES
AndroRescue ist ein Hilfswerkzeug, kein forensisches Beweismittel. Die Nutzung erfolgt
auf eigene Verantwortung. Bei fremden Geräten ist die Zustimmung der Eigentümerin oder
des Eigentümers erforderlich.
""",
        )
        text.configure(state="disabled")
        buttons = ttk.Frame(frame)
        buttons.pack(fill="x")
        ttk.Button(buttons, text="Schließen", command=dialog.destroy).pack(side="right")
        ttk.Button(
            buttons,
            text="udev-Befehl kopieren",
            command=lambda: self._copy_udev(dialog),
        ).pack(side="left")

    def _copy_udev(self, dialog: tk.Toplevel) -> None:
        command = (
            "sudo cp packaging/99-androrescue.rules /etc/udev/rules.d/ && "
            "sudo udevadm control --reload-rules && sudo udevadm trigger"
        )
        self.clipboard_clear()
        self.clipboard_append(command)
        self._log("udev-Befehl in die Zwischenablage kopiert.", "muted")
