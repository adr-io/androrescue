"""Werkzeuge: Fernbedienung, Diagnose, Neustart und WLAN-ADB."""

from __future__ import annotations

import threading
from pathlib import Path
from tkinter import filedialog, messagebox, simpledialog, ttk
import tkinter as tk

from ..extras import (
    download_scrcpy,
    external_tools_text,
    fastboot_devices,
    fastboot_getvars,
    fastboot_info_text,
    find_fastboot,
    find_scrcpy,
    gvfs_mtp_mounts,
    mount_mtp,
    mtp_backends,
    mtp_mount_backends,
    mtp_status_text,
    scrcpy_command,
    screenrecord_remote_name,
    usb_devices,
    usb_diagnostics,
    usb_report_text,
)
from ..util import human_size, launch_detached, now_stamp, open_path, sh_quote
from .theme import BG, BORDER, CARD, FG, MUTED, set_text
from .widgets import ScrollableFrame


class ToolsMixin:
    def _build_tools_tab(self) -> None:
        container = ScrollableFrame(self.tab_tools)
        container.pack(fill="both", expand=True)
        self._tools_scroller = container
        tab = container.inner
        for column in (0, 1):
            tab.columnconfigure(column, weight=1, uniform="tools")
        for row in range(4):
            tab.rowconfigure(row, weight=1, uniform="tools")

        remote = ttk.Frame(tab, style="Card.TFrame", padding=12)
        remote.grid(row=0, column=0, sticky="nsew", padx=(0, 5), pady=(0, 5))
        for column in range(4):
            remote.columnconfigure(column, weight=1)
        ttk.Label(remote, text="Fernbedienung", style="CardTitle.TLabel").grid(
            row=0, column=0, columnspan=4, sticky="w", pady=(0, 6)
        )
        keys = [
            ("HOME", 3),
            ("ZURÜCK", 4),
            ("ENTER", 66),
            ("POWER", 26),
            ("MENÜ", 82),
            ("VOL +", 24),
            ("VOL −", 25),
            ("APP-WECHSEL", 187),
        ]
        for index, (label, code) in enumerate(keys):
            ttk.Button(remote, text=label, command=lambda c=code, n=label: self._send_keyevent(c, n)).grid(
                row=1 + index // 4, column=index % 4, sticky="ew", padx=3, pady=3
            )
        ttk.Button(remote, text="Entsperren (Menü + Wischen)", command=self._unlock).grid(
            row=3, column=0, columnspan=4, sticky="ew", padx=3, pady=3
        )
        ttk.Label(remote, text="Text senden (ASCII; Leerzeichen werden unterstützt)", style="CardMuted.TLabel").grid(
            row=4, column=0, columnspan=4, sticky="w", pady=(8, 2)
        )
        self.text_var = tk.StringVar()
        text_entry = ttk.Entry(remote, textvariable=self.text_var)
        text_entry.grid(row=5, column=0, columnspan=3, sticky="ew", padx=(3, 3))
        text_entry.bind("<Return>", lambda _event: self._send_text())
        ttk.Button(remote, text="Senden", command=self._send_text).grid(row=5, column=3, sticky="ew", padx=3)

        ttk.Label(remote, text="Tippen (x y)", style="CardMuted.TLabel").grid(
            row=6, column=0, sticky="w", padx=3, pady=(8, 2)
        )
        self.tap_var = tk.StringVar(value="540 1200")
        ttk.Entry(remote, textvariable=self.tap_var, width=12).grid(row=7, column=0, sticky="ew", padx=3)
        ttk.Button(remote, text="Tippen", command=self._send_tap).grid(row=7, column=1, sticky="ew", padx=3)
        ttk.Label(remote, text="Wischen (x1 y1 x2 y2 [ms])", style="CardMuted.TLabel").grid(
            row=6, column=2, columnspan=2, sticky="w", padx=3, pady=(8, 2)
        )
        self.swipe_var = tk.StringVar(value="540 1800 540 600 350")
        ttk.Entry(remote, textvariable=self.swipe_var).grid(row=7, column=2, sticky="ew", padx=3)
        ttk.Button(remote, text="Wischen", command=self._send_swipe).grid(row=7, column=3, sticky="ew", padx=3)
        ttk.Label(
            remote,
            text="Eingaben werden per „adb shell input“ injiziert und funktionieren auch bei defektem Touch. "
            "Bei gesperrtem Gerät zuerst entsperren (PIN ggf. über Tippen eingeben).",
            style="CardMuted.TLabel",
            wraplength=480,
        ).grid(row=8, column=0, columnspan=4, sticky="w", padx=3, pady=(10, 0))

        logs = ttk.Frame(tab, style="Card.TFrame", padding=12)
        logs.grid(row=0, column=1, sticky="nsew", padx=(5, 0), pady=(0, 5))
        logs.columnconfigure(0, weight=1)
        logs.columnconfigure(1, weight=1)
        ttk.Label(logs, text="Protokolle & Diagnose", style="CardTitle.TLabel").grid(
            row=0, column=0, columnspan=2, sticky="w", pady=(0, 6)
        )
        self.logcat_btn = ttk.Button(logs, text="Logcat aufzeichnen", command=self._logcat_toggle)
        self.logcat_btn.grid(row=1, column=0, sticky="ew", padx=(0, 4), pady=3)
        ttk.Button(logs, text="Bugreport erstellen", command=self._bugreport).grid(
            row=1, column=1, sticky="ew", padx=(4, 0), pady=3
        )
        ttk.Button(logs, text="Systemdump speichern", command=self._dumpsys).grid(
            row=2, column=0, sticky="ew", padx=(0, 4), pady=3
        )
        ttk.Button(logs, text="Abstürze (Dropbox)", command=self._dropbox).grid(
            row=2, column=1, sticky="ew", padx=(4, 0), pady=3
        )
        ttk.Button(logs, text="Screenshot", command=self._screenshot).grid(
            row=3, column=0, sticky="ew", padx=(0, 4), pady=3
        )
        ttk.Button(logs, text="Datenrettung öffnen", command=lambda: self.notebook.select(self.tab_rescue)).grid(
            row=3, column=1, sticky="ew", padx=(4, 0), pady=3
        )
        self.logcat_status_var = tk.StringVar(value="Logcat nicht aktiv.")
        ttk.Label(
            logs,
            textvariable=self.logcat_status_var,
            style="CardMuted.TLabel",
            wraplength=460,
        ).grid(row=4, column=0, columnspan=2, sticky="w", pady=(8, 0))
        ttk.Label(
            logs,
            text="Logcat und Bugreport helfen bei Bootloop, Abstürzen und unklaren Fehlern. "
            "Der Bugreport kann mehrere Minuten dauern und große Dateien erzeugen.",
            style="CardMuted.TLabel",
            wraplength=460,
        ).grid(row=5, column=0, columnspan=2, sticky="w", pady=(8, 0))

        reboot = ttk.Frame(tab, style="Card.TFrame", padding=12)
        reboot.grid(row=1, column=0, sticky="nsew", padx=(0, 5), pady=(5, 0))
        ttk.Label(reboot, text="Neustart", style="CardTitle.TLabel").pack(anchor="w")
        ttk.Label(
            reboot,
            text="Nur bei Bedarf. Ein Neustart trennt die ADB-Verbindung kurzzeitig.",
            style="CardMuted.TLabel",
        ).pack(anchor="w", pady=(2, 8))
        row = ttk.Frame(reboot, style="Card.TFrame")
        row.pack(fill="x")
        ttk.Button(row, text="Normal", command=lambda: self._reboot("normal")).pack(side="left", padx=(0, 5))
        ttk.Button(row, text="Recovery", command=lambda: self._reboot("recovery")).pack(side="left", padx=5)
        ttk.Button(row, text="Bootloader", command=lambda: self._reboot("bootloader")).pack(side="left", padx=5)

        wifi = ttk.Frame(tab, style="Card.TFrame", padding=12)
        wifi.grid(row=1, column=1, sticky="nsew", padx=(5, 0), pady=(5, 0))
        wifi.columnconfigure(1, weight=1)
        ttk.Label(wifi, text="WLAN-ADB", style="CardTitle.TLabel").grid(
            row=0, column=0, columnspan=3, sticky="w"
        )
        ttk.Label(
            wifi,
            text="Android 11+: Entwickleroptionen → Drahtloses Debugging. Gerät und Rechner im selben WLAN.",
            style="CardMuted.TLabel",
            wraplength=460,
        ).grid(row=1, column=0, columnspan=3, sticky="w", pady=(2, 6))
        ttk.Label(wifi, text="Adresse", style="CardMuted.TLabel").grid(row=2, column=0, sticky="w")
        self.wifi_host_var = tk.StringVar(value="192.168.1.100:5555")
        ttk.Entry(wifi, textvariable=self.wifi_host_var).grid(row=2, column=1, columnspan=2, sticky="ew", pady=2)
        ttk.Label(wifi, text="Pairing-Code", style="CardMuted.TLabel").grid(row=3, column=0, sticky="w")
        self.wifi_code_var = tk.StringVar()
        ttk.Entry(wifi, textvariable=self.wifi_code_var, width=12).grid(row=3, column=1, sticky="w", pady=2)
        buttons = ttk.Frame(wifi, style="Card.TFrame")
        buttons.grid(row=4, column=0, columnspan=3, sticky="w", pady=(8, 0))
        ttk.Button(buttons, text="Verbinden", command=self._wifi_connect).pack(side="left", padx=(0, 5))
        ttk.Button(buttons, text="Pairing", command=self._wifi_pair).pack(side="left", padx=5)
        ttk.Button(buttons, text="Trennen", command=self._wifi_disconnect).pack(side="left", padx=5)

        blind = ttk.Frame(tab, style="Card.TFrame", padding=12)
        blind.grid(row=2, column=0, sticky="nsew", padx=(0, 5), pady=(5, 5))
        ttk.Label(blind, text="Blindbedienung & Spiegelung", style="CardTitle.TLabel").pack(anchor="w")
        ttk.Label(
            blind,
            text="scrcpy spiegelt den Bildschirm auf den Rechner. Im OTG-Modus wirkt es als "
            "USB-Tastatur/Maus – das funktioniert sogar ohne ADB-Freigabe.",
            style="CardMuted.TLabel",
            wraplength=460,
            justify="left",
        ).pack(anchor="w", pady=(2, 8))
        scrcpy_row = ttk.Frame(blind, style="Card.TFrame")
        scrcpy_row.pack(fill="x")
        self.scrcpy_mirror_btn = ttk.Button(
            scrcpy_row, text="Bildschirm spiegeln", command=self._scrcpy
        )
        self.scrcpy_mirror_btn.pack(side="left", padx=(0, 5))
        self.scrcpy_otg_btn = ttk.Button(
            scrcpy_row, text="OTG-Blindmodus", command=self._scrcpy_otg
        )
        self.scrcpy_otg_btn.pack(side="left", padx=5)
        self.scrcpy_setup_btn = ttk.Button(
            scrcpy_row, text="scrcpy einrichten", command=self._scrcpy_setup
        )
        self.scrcpy_setup_btn.pack(side="left", padx=5)
        self.scrcpy_status_var = tk.StringVar(value="scrcpy wird geprüft …")
        ttk.Label(
            blind,
            textvariable=self.scrcpy_status_var,
            style="CardMuted.TLabel",
            wraplength=460,
            justify="left",
        ).pack(anchor="w", pady=(8, 0))
        ttk.Label(
            blind,
            text="OTG: Im scrcpy-Fenster tippen – PIN, dann Tab/Leertaste/Enter für den "
            "ADB-Dialog. Es wird kein Videobild übertragen.",
            style="CardMuted.TLabel",
            wraplength=460,
            justify="left",
        ).pack(anchor="w", pady=(4, 0))

        fastboot_card = ttk.Frame(tab, style="Card.TFrame", padding=12)
        fastboot_card.grid(row=2, column=1, sticky="nsew", padx=(5, 0), pady=(5, 5))
        ttk.Label(fastboot_card, text="Fastboot & USB", style="CardTitle.TLabel").pack(anchor="w")
        ttk.Label(
            fastboot_card,
            text="Fastboot liest Bootloader-Informationen, wenn Android nicht mehr startet. "
            "Alle Abfragen hier sind lesend.",
            style="CardMuted.TLabel",
            wraplength=460,
            justify="left",
        ).pack(anchor="w", pady=(2, 8))
        fastboot_row = ttk.Frame(fastboot_card, style="Card.TFrame")
        fastboot_row.pack(fill="x")
        self.fastboot_btn = ttk.Button(
            fastboot_row, text="Fastboot-Info lesen", command=self._fastboot_info
        )
        self.fastboot_btn.pack(side="left", padx=(0, 5))
        ttk.Button(
            fastboot_row, text="USB-Diagnose", command=self._usb_diagnose
        ).pack(side="left", padx=5)
        self.usb_status_var = tk.StringVar(value="USB-Status wird geprüft …")
        ttk.Label(
            fastboot_card,
            textvariable=self.usb_status_var,
            style="CardMuted.TLabel",
            wraplength=460,
            justify="left",
        ).pack(anchor="w", pady=(8, 0))
        ttk.Label(
            fastboot_card,
            text="Fastboot: Gerät ausschalten und mit Power + Lautstärke-Taste in den "
            "Bootloader starten. USB-Diagnose zeigt Kabel-, Treiber- und udev-Probleme.",
            style="CardMuted.TLabel",
            wraplength=460,
            justify="left",
        ).pack(anchor="w", pady=(4, 0))

        mtp_card = ttk.Frame(tab, style="Card.TFrame", padding=12)
        mtp_card.grid(row=3, column=0, sticky="nsew", padx=(0, 5), pady=(5, 0))
        ttk.Label(mtp_card, text="MTP & Bildschirmaufnahme", style="CardTitle.TLabel").pack(anchor="w")
        ttk.Label(
            mtp_card,
            text="MTP greift auf Fotos und Dateien zu, wenn USB-Debugging aus ist. "
            "Die Aufnahme dokumentiert Fehlerbilder (max. 3 Minuten).",
            style="CardMuted.TLabel",
            wraplength=460,
            justify="left",
        ).pack(anchor="w", pady=(2, 8))
        mtp_row = ttk.Frame(mtp_card, style="Card.TFrame")
        mtp_row.pack(fill="x")
        ttk.Button(mtp_row, text="MTP öffnen", command=self._mtp_open).pack(side="left", padx=(0, 5))
        ttk.Button(mtp_row, text="MTP einbinden …", command=self._mtp_mount).pack(side="left", padx=5)
        ttk.Button(mtp_row, text="Aufnahme", command=self._screenrecord).pack(side="left", padx=5)
        self.mtp_status_var = tk.StringVar(value="MTP-Status wird geprüft …")
        ttk.Label(
            mtp_card,
            textvariable=self.mtp_status_var,
            style="CardMuted.TLabel",
            wraplength=460,
            justify="left",
        ).pack(anchor="w", pady=(8, 0))
        ttk.Label(
            mtp_card,
            text="Am Telefon USB-Modus „Dateiübertragung“ wählen und entsperren. "
            "Zum Einbinden wird simple-mtpfs oder jmtpfs benötigt.",
            style="CardMuted.TLabel",
            wraplength=460,
            justify="left",
        ).pack(anchor="w", pady=(4, 0))

        external = ttk.Frame(tab, style="Card.TFrame", padding=12)
        external.grid(row=3, column=1, sticky="nsew", padx=(5, 0), pady=(5, 0))
        external.columnconfigure(0, weight=1)
        external.rowconfigure(1, weight=1)
        head = ttk.Frame(external, style="Card.TFrame")
        head.grid(row=0, column=0, sticky="ew", pady=(0, 6))
        ttk.Label(head, text="Externe Werkzeuge", style="CardTitle.TLabel").pack(side="left")
        ttk.Button(head, text="Aktualisieren", command=self._refresh_external_tools).pack(side="right")
        self.tools_status_text = tk.Text(
            external,
            height=9,
            wrap="word",
            bg=CARD,
            fg=MUTED,
            relief="flat",
            borderwidth=0,
            highlightthickness=0,
            font=(self.mono, 8),
        )
        tools_scroll = ttk.Scrollbar(external, orient="vertical", command=self.tools_status_text.yview)
        self.tools_status_text.configure(yscrollcommand=tools_scroll.set)
        self.tools_status_text.grid(row=1, column=0, sticky="nsew")
        tools_scroll.grid(row=1, column=1, sticky="ns")
        ttk.Label(
            external,
            text="Erkannt werden unter anderem Heimdall, MTKClient, EDL, signalbackup-tools, "
            "wa-crypt-tools, ALEAPP, MVT, TestDisk/PhotoRec und abe. Riskante Werkzeuge "
            "werden nur angezeigt, nicht automatisch gestartet.",
            style="CardMuted.TLabel",
            wraplength=460,
            justify="left",
        ).grid(row=2, column=0, columnspan=2, sticky="w", pady=(6, 0))

        self._update_scrcpy_status()
        self._refresh_external_tools()
        self._update_usb_status()
        self._refresh_mtp_status()

    # --------------------------------------------------------------- Eingaben
    def _shell(self, command: str, label: str) -> None:
        device = self._require_device()
        if not device:
            return
        adb = self.adb
        serial = device.serial
        self._set_status(f"{label} …")

        def work():
            return adb.shell(serial, command, timeout=45)

        def done(result) -> None:
            if result.ok:
                self._log(label, "ok")
                self._set_status(label)
            else:
                self._log(f"{label} fehlgeschlagen: {result.combined[:300]}", "error")
                self._set_status("Aktion fehlgeschlagen")

        self._run_task("shell", work, on_done=done, busy=False)

    def _send_keyevent(self, code: int, label: str) -> None:
        self._shell(f"input keyevent {code}", f"Taste {label}")

    def _send_text(self) -> None:
        text = self.text_var.get()
        if not text:
            return
        escaped = text.replace(" ", "%s")
        self._shell(f"input text {sh_quote(escaped)}", f"Text gesendet ({len(text)} Zeichen)")
        self.text_var.set("")

    def _send_tap(self) -> None:
        try:
            x, y = [int(value) for value in self.tap_var.get().split()]
        except ValueError:
            messagebox.showwarning("Tippen", "Bitte zwei Zahlen eingeben: x y", parent=self)
            return
        self._shell(f"input tap {x} {y}", f"Tippe auf {x},{y}")

    def _send_swipe(self) -> None:
        try:
            values = [int(value) for value in self.swipe_var.get().split()]
            if len(values) not in (4, 5):
                raise ValueError
            x1, y1, x2, y2 = values[:4]
            duration = values[4] if len(values) == 5 else 350
        except ValueError:
            messagebox.showwarning("Wischen", "Bitte 4 oder 5 Zahlen eingeben: x1 y1 x2 y2 [ms]", parent=self)
            return
        self._shell(f"input swipe {x1} {y1} {x2} {y2} {duration}", "Wischgeste ausgeführt")

    def _unlock(self) -> None:
        width, height = self._screen_size()
        command = (
            f"input keyevent 82; input swipe {width // 2} {int(height * 0.82)} "
            f"{width // 2} {int(height * 0.30)} 350"
        )
        self._shell(command, "Entsperrgeste ausgeführt")

    # --------------------------------------------------------------- Diagnose
    def _diagnose_path(self, name: str, suffix: str) -> Path:
        folder = Path.home() / "AndroRescue" / "Diagnose"
        folder.mkdir(parents=True, exist_ok=True)
        return folder / f"{name}_{now_stamp()}.{suffix}"

    def _logcat_toggle(self) -> None:
        if self.logcat_process is not None:
            self._stop_logcat()
        else:
            self._start_logcat()

    def _start_logcat(self) -> None:
        device = self._require_device()
        if not device:
            return
        default = self._diagnose_path("logcat", "txt")
        path = filedialog.asksaveasfilename(
            parent=self,
            title="Logcat speichern",
            defaultextension=".txt",
            initialfile=default.name,
            initialdir=str(default.parent),
            filetypes=[("Text", "*.txt"), ("Alle Dateien", "*")],
        )
        if not path:
            return
        try:
            process = self.adb.popen(["-s", device.serial, "logcat", "-v", "threadtime"])
        except Exception as exc:  # noqa: BLE001
            messagebox.showerror("Logcat", str(exc), parent=self)
            return
        self.logcat_process = process
        self.logcat_path = path
        self.logcat_btn.configure(text="Logcat beenden")
        self.logcat_status_var.set(f"Logcat läuft → {path}")
        self._log(f"Logcat gestartet: {path}", "muted")

        def reader():
            count = 0
            error = ""
            try:
                with open(path, "w", encoding="utf-8", errors="replace") as handle:
                    assert process.stdout is not None
                    while True:
                        line = process.stdout.readline()
                        if not line:
                            if process.poll() is not None:
                                break
                            continue
                        handle.write(line.decode("utf-8", "replace"))
                        handle.flush()
                        count += 1
                        if count % 50 == 0:
                            self.queue.put(("logcat_progress", count))
            except Exception as exc:  # noqa: BLE001
                error = str(exc)
            finally:
                try:
                    process.wait(timeout=3)
                except Exception:
                    pass
                self.queue.put(("logcat_done", path, error))

        self.logcat_thread = threading.Thread(target=reader, daemon=True, name="logcat")
        self.logcat_thread.start()

    def _stop_logcat(self) -> None:
        process = self.logcat_process
        if process is not None:
            try:
                process.terminate()
            except Exception:
                pass
            self._log("Logcat wird beendet …", "muted")

    def _logcat_progress(self, count: int) -> None:
        if self.logcat_path:
            self.logcat_status_var.set(f"Logcat läuft · {count} Zeilen → {self.logcat_path}")

    def _logcat_done(self, path: str, error: str) -> None:
        self.logcat_process = None
        self.logcat_thread = None
        self.logcat_btn.configure(text="Logcat aufzeichnen")
        if error:
            self.logcat_status_var.set(f"Logcat-Fehler: {error}")
            self._log(f"Logcat-Fehler: {error}", "error")
        else:
            size = Path(path).stat().st_size if Path(path).exists() else 0
            self.logcat_status_var.set(f"Logcat gespeichert: {path} ({human_size(size)})")
            self._log(f"Logcat gespeichert: {path} ({human_size(size)})", "ok")
            self._add_report("Logcat", path)
        self.logcat_path = None

    def _bugreport(self) -> None:
        device = self._require_device()
        if not device:
            return
        default = self._diagnose_path("bugreport", "zip")
        path = filedialog.asksaveasfilename(
            parent=self,
            title="Bugreport speichern",
            defaultextension=".zip",
            initialfile=default.name,
            initialdir=str(default.parent),
            filetypes=[("ZIP", "*.zip"), ("Alle Dateien", "*")],
        )
        if not path:
            return
        self._set_status("Bugreport wird erstellt – das kann mehrere Minuten dauern …")
        self._log("Bugreport gestartet. Bitte das Gerät verbunden lassen.", "muted")
        adb = self.adb
        serial = device.serial

        def work():
            return adb.run_text(["-s", serial, "bugreport", path], timeout=3600)

        def done(result) -> None:
            target = Path(path)
            if target.exists() and target.stat().st_size > 0:
                self._set_status("Bugreport erstellt")
                self._log(f"Bugreport gespeichert: {target} ({human_size(target.stat().st_size)})", "ok")
                self._add_report("Bugreport", str(target))
                if self._ask_yes_no("Bugreport", "Ordner mit dem Bugreport öffnen?"):
                    self._open_path(str(target.parent))
            else:
                self._set_status("Bugreport fehlgeschlagen")
                self._log(f"Bugreport fehlgeschlagen: {result.combined[:500]}", "error")
                messagebox.showerror("Bugreport", "Die Datei wurde nicht erstellt.", parent=self)

        self._run_task("bugreport", work, on_done=done)

    def _dumpsys(self) -> None:
        device = self._require_device()
        if not device:
            return
        default = self._diagnose_path("dumpsys", "txt")
        path = filedialog.asksaveasfilename(
            parent=self,
            title="Systemdump speichern",
            defaultextension=".txt",
            initialfile=default.name,
            initialdir=str(default.parent),
            filetypes=[("Text", "*.txt"), ("Alle Dateien", "*")],
        )
        if not path:
            return
        self._set_status("Systemdump wird geschrieben …")
        adb = self.adb
        serial = device.serial

        def work():
            return adb.exec_out_to_file(serial, "dumpsys", path, timeout=600)

        def done(size) -> None:
            self._log(f"Systemdump gespeichert: {path} ({human_size(size)})", "ok")
            self._set_status("Systemdump gespeichert")
            self._add_report("Systemdump", path)

        self._run_task("dumpsys", work, on_done=done)

    def _dropbox(self) -> None:
        device = self._require_device()
        if not device:
            return
        default = self._diagnose_path("abstuerze", "txt")
        path = filedialog.asksaveasfilename(
            parent=self,
            title="Absturzprotokolle speichern",
            defaultextension=".txt",
            initialfile=default.name,
            initialdir=str(default.parent),
            filetypes=[("Text", "*.txt"), ("Alle Dateien", "*")],
        )
        if not path:
            return
        self._set_status("Absturzprotokolle werden gelesen …")
        adb = self.adb
        serial = device.serial

        def work():
            return adb.exec_out_to_file(serial, "dumpsys dropbox --print", path, timeout=600)

        def done(size) -> None:
            self._log(f"Absturzprotokolle gespeichert: {path} ({human_size(size)})", "ok")
            self._set_status("Absturzprotokolle gespeichert")
            self._add_report("Absturzprotokolle (Dropbox)", path)
            if self._ask_yes_no("Abstürze", "Datei im Texteditor öffnen?"):
                self._open_path(path)

        self._run_task("dropbox", work, on_done=done)

    def _reboot(self, mode: str) -> None:
        device = self._require_device()
        if not device:
            return
        labels = {"normal": "Normal", "recovery": "Recovery", "bootloader": "Bootloader"}
        if not self._ask_yes_no(
            "Neustart",
            f"{device.display_model} in den Modus „{labels.get(mode, mode)}“ neu starten?",
        ):
            return
        adb = self.adb
        serial = device.serial
        adb_mode = None if mode == "normal" else mode

        def work():
            adb.reboot(serial, adb_mode)
            return mode

        def done(value) -> None:
            self._log(f"Neustart ausgelöst: {labels.get(value, value)}", "warn")
            self._set_status("Neustart läuft – Gerät wird kurz getrennt.")
            self.after(5000, self.refresh_devices)

        self._run_task("reboot", work, on_done=done, busy=False)

    # --------------------------------------------------------------- WLAN-ADB
    def _wifi_connect(self) -> None:
        if not self.adb:
            messagebox.showwarning("ADB", "adb ist nicht eingerichtet.", parent=self)
            return
        host = self.wifi_host_var.get().strip()
        if not host:
            return
        adb = self.adb
        self._log(f"WLAN-ADB: verbinde mit {host} …", "muted")

        def work():
            return adb.connect(host)

        def done(output) -> None:
            self._log(f"WLAN-ADB: {output}", "ok" if "connected" in output.lower() else "warn")
            self.after(1500, self.refresh_devices)

        self._run_task("wifi_connect", work, on_done=done, busy=False)

    def _wifi_pair(self) -> None:
        if not self.adb:
            messagebox.showwarning("ADB", "adb ist nicht eingerichtet.", parent=self)
            return
        host = self.wifi_host_var.get().strip()
        code = self.wifi_code_var.get().strip()
        if not host or not code:
            messagebox.showwarning("Pairing", "Bitte Adresse und Pairing-Code eingeben.", parent=self)
            return
        adb = self.adb
        self._log(f"WLAN-ADB: Pairing mit {host} …", "muted")

        def work():
            return adb.pair(host, code)

        def done(output) -> None:
            self._log(f"Pairing: {output or 'keine Antwort'}", "ok" if "success" in str(output).lower() else "warn")

        self._run_task("wifi_pair", work, on_done=done, busy=False)

    def _wifi_disconnect(self) -> None:
        if not self.adb:
            return
        host = self.wifi_host_var.get().strip() or None
        adb = self.adb
        self._run_task("wifi_disconnect", lambda: adb.disconnect(host), on_done=lambda out: self._log(f"WLAN-ADB: {out}", "muted"), busy=False)

    # ------------------------------------------------------- scrcpy/Spiegelung
    def _update_scrcpy_status(self) -> None:
        if not hasattr(self, "scrcpy_status_var"):
            return
        binary = find_scrcpy()
        if binary:
            self.scrcpy_status_var.set(f"scrcpy bereit: {binary}")
        else:
            self.scrcpy_status_var.set(
                "scrcpy ist nicht installiert. „scrcpy einrichten“ lädt die offizielle "
                "Version von GitHub nach (ohne Installation im System)."
            )

    def _scrcpy_binary(self, download: bool = True) -> str | None:
        binary = find_scrcpy()
        if binary or not download:
            return binary
        if not self._ask_yes_no(
            "scrcpy fehlt",
            "Für Bildschirmspiegelung und OTG wird scrcpy benötigt. Jetzt die offizielle "
            "Version von GitHub herunterladen?",
        ):
            return None
        self._scrcpy_setup()
        return None

    def _scrcpy(self) -> None:
        device = self._require_device()
        if not device:
            return
        binary = self._scrcpy_binary()
        if not binary:
            return
        command = scrcpy_command(
            binary,
            serial=device.serial,
            window_title=f"AndroRescue – {device.display_model}",
        )
        if launch_detached(command) is None:
            messagebox.showerror("scrcpy", "scrcpy konnte nicht gestartet werden.", parent=self)
            return
        self._log(f"scrcpy gestartet: {device.display_model}", "ok")
        self._set_status("scrcpy-Fenster geöffnet.")

    def _scrcpy_otg(self) -> None:
        binary = self._scrcpy_binary()
        if not binary:
            return
        serial = self.device.serial if self.device and self.device.serial else ""
        candidates: list[str] = []
        try:
            candidates = sorted(
                {item.serial for item in usb_devices() if item.android and item.serial}
            )
        except Exception:  # noqa: BLE001
            candidates = []
        if serial not in candidates and candidates:
            serial = candidates[0]
        if not serial:
            messagebox.showwarning(
                "OTG-Blindmodus",
                "Kein Android-Gerät mit USB-Seriennummer gefunden.\n\n"
                "Bitte Datenkabel prüfen und das Telefon am Rechner anschließen.",
                parent=self,
            )
            return
        if len(candidates) > 1 and self.device is None:
            messagebox.showinfo(
                "OTG-Blindmodus",
                "Mehrere Android-Geräte gefunden. Es wird das erste verwendet:\n"
                + "\n".join(candidates),
                parent=self,
            )
        command = scrcpy_command(
            binary,
            serial=serial,
            otg=True,
            window_title=f"AndroRescue OTG – Tastatur für {serial}",
        )
        if launch_detached(command) is None:
            messagebox.showerror("scrcpy", "scrcpy konnte nicht gestartet werden.", parent=self)
            return
        self._log(
            "OTG-Blindmodus gestartet – im scrcpy-Fenster tippen (PIN, dann Tab/Enter). "
            "Es wird kein Videobild übertragen.",
            "ok",
        )
        self._set_status("OTG-Blindmodus aktiv – Tastatureingaben gehen an das Telefon.")

    def _scrcpy_setup(self) -> None:
        if find_scrcpy():
            self._update_scrcpy_status()
            messagebox.showinfo("scrcpy", "scrcpy ist bereits eingerichtet.", parent=self)
            return
        self._log("Lade scrcpy von GitHub …", "muted")
        self._set_status("scrcpy wird heruntergeladen …")

        def work():
            return str(
                download_scrcpy(
                    lambda received, total: self.queue.put(
                        (
                            "status",
                            f"scrcpy-Download: {received * 100 // total} %"
                            if total
                            else f"scrcpy-Download: {human_size(received)}",
                        )
                    )
                )
            )

        def done(path) -> None:
            self._update_scrcpy_status()
            self._set_status("scrcpy eingerichtet")
            self._log(f"scrcpy installiert: {path}", "ok")

        def failed(exc) -> None:
            self._log(f"scrcpy-Download fehlgeschlagen: {exc}", "error")
            messagebox.showerror(
                "scrcpy",
                f"Der Download ist fehlgeschlagen:\n{exc}\n\n"
                "Alternativ scrcpy manuell von github.com/Genymobile/scrcpy installieren.",
                parent=self,
            )

        self._run_task("scrcpy_setup", work, on_done=done, on_error=failed)

    # ---------------------------------------------------------- Fastboot & USB
    def _fastboot_info(self) -> None:
        adb_path = self.adb.path if self.adb else None
        fastboot = find_fastboot(adb_path)
        if not fastboot:
            messagebox.showwarning(
                "fastboot fehlt",
                "fastboot wurde nicht gefunden.\n\n"
                "Es ist Teil der Android Platform-Tools: „ADB einrichten“ lädt beide Werkzeuge.",
                parent=self,
            )
            return
        self._set_status("Fastboot wird abgefragt …")
        self._log("Fastboot: lesende Abfrage gestartet.", "muted")

        def work():
            devices, raw = fastboot_devices(fastboot)
            if not devices:
                return {"devices": [], "raw": raw, "variables": {}, "serial": ""}
            serial = devices[0].serial
            variables, raw_vars = fastboot_getvars(fastboot, serial)
            return {
                "devices": devices,
                "raw": raw,
                "variables": variables,
                "serial": serial,
                "raw_vars": raw_vars,
            }

        def done(result) -> None:
            devices = result.get("devices") or []
            if not devices:
                self._set_status("Kein Fastboot-Gerät gefunden")
                messagebox.showinfo(
                    "Fastboot",
                    "Kein Gerät im Fastboot-/Bootloader-Modus gefunden.\n\n"
                    "Gerät ausschalten und mit Power + Lautstärke-Taste in den Bootloader "
                    "starten. Danach erneut versuchen.",
                    parent=self,
                )
                return
            variables = result.get("variables") or {}
            serial = result.get("serial") or devices[0].serial
            path = self._diagnose_path("fastboot", "txt")
            path.write_text(
                f"AndroRescue – Fastboot-Info\nGerät: {serial}\n\n"
                + fastboot_info_text(variables)
                + "\n\nRohausgabe:\n"
                + (result.get("raw_vars") or result.get("raw") or ""),
                encoding="utf-8",
            )
            self._add_report("Fastboot-Info", str(path))
            self._log(
                f"Fastboot-Info gelesen: {len(variables)} Variablen ({path.name})", "ok"
            )
            self._set_status("Fastboot-Info gespeichert")
            preview = "\n".join(
                f"{key}: {value}" for key, value in list(sorted(variables.items()))[:8]
            )
            if self._ask_yes_no(
                "Fastboot-Info",
                f"Gerät: {serial}\n{len(variables)} Variablen gelesen.\n\n"
                f"{preview or 'Keine Variablen gelesen.'}\n\nDatei öffnen?",
            ):
                self._open_path(str(path))

        self._run_task("fastboot_info", work, on_done=done)

    def _update_usb_status(self) -> None:
        if not hasattr(self, "usb_status_var"):
            return
        try:
            devices = usb_devices()
        except Exception as exc:  # noqa: BLE001
            self.usb_status_var.set(f"USB-Status nicht lesbar: {exc}")
            return
        android = [item for item in devices if item.android]
        if android:
            names = ", ".join(item.label for item in android[:3])
            self.usb_status_var.set(
                f"{len(devices)} USB-Geräte · Android erkannt: {names}"
            )
        else:
            self.usb_status_var.set(
                f"{len(devices)} USB-Geräte · kein bekanntes Android-Gerät sichtbar"
            )

    def _usb_diagnose(self) -> None:
        adb = self.adb
        self._set_status("USB-Diagnose läuft …")

        def work():
            return usb_diagnostics(adb)

        def done(diagnostic) -> None:
            text = usb_report_text(diagnostic)
            path = self._diagnose_path("usb", "txt")
            path.write_text(text, encoding="utf-8")
            self._add_report("USB-Diagnose", str(path))
            self._update_usb_status()
            self._log(f"USB-Diagnose gespeichert: {path}", "ok")
            self._set_status("USB-Diagnose gespeichert")
            if self._ask_yes_no(
                "USB-Diagnose",
                f"{len(diagnostic.get('devices') or [])} USB-Geräte, "
                f"{len(diagnostic.get('adb_devices') or [])} über ADB erreichbar.\n\n"
                "Bericht öffnen?",
            ):
                self._open_path(str(path))

        self._run_task("usb_diagnose", work, on_done=done)

    # -------------------------------------------------------- MTP & Aufnahme
    def _refresh_mtp_status(self) -> None:
        if hasattr(self, "mtp_status_var"):
            self.mtp_status_var.set(mtp_status_text())

    def _mtp_open(self) -> None:
        mounts = gvfs_mtp_mounts()
        if mounts:
            if not open_path(mounts[0]):
                messagebox.showwarning(
                    "MTP", f"Ordner konnte nicht geöffnet werden:\n{mounts[0]}", parent=self
                )
            else:
                self._log(f"MTP-Ordner geöffnet: {mounts[0]}", "ok")
            return
        backends = mtp_mount_backends()
        if backends:
            if self._ask_yes_no(
                "MTP",
                "Kein MTP-Speicher automatisch eingebunden.\n\n"
                f"Verfügbar: {backends[0][0]}\nJetzt einen Zielordner wählen und einbinden?",
            ):
                self._mtp_mount()
        else:
            messagebox.showinfo(
                "MTP",
                "Kein MTP-Speicher automatisch eingebunden.\n\n"
                "Zum Einbinden wird unter Linux simple-mtpfs, jmtpfs oder aft benötigt "
                "(GVFS-Dateimanager funktioniert ebenfalls).\n"
                "Am Telefon USB-Modus „Dateiübertragung“ wählen und entsperren.",
                parent=self,
            )

    def _mtp_mount(self) -> None:
        backends = mtp_mount_backends()
        if not backends:
            messagebox.showwarning(
                "MTP",
                "Kein MTP-Werkzeug gefunden.\n\n"
                "Unter Linux installieren: simple-mtpfs oder jmtpfs.\n"
                "Am Telefon USB-Modus „Dateiübertragung“ wählen.",
                parent=self,
            )
            return
        target = filedialog.askdirectory(
            parent=self,
            title="Zielordner für MTP-Einbindung",
            initialdir=str(Path.home()),
        )
        if not target:
            return
        backend = backends[0][0]
        self._set_status(f"MTP wird eingebunden ({backend}) …")
        self._log(f"MTP: {backend} → {target}", "muted")

        def work():
            return mount_mtp(backend, target)

        def done(output) -> None:
            self._log(f"MTP eingebunden: {target}", "ok")
            self._set_status("MTP eingebunden")
            if hasattr(self, "mtp_status_var"):
                self.mtp_status_var.set(f"Eingebunden: {target}")
            if self._ask_yes_no("MTP", "Ordner jetzt öffnen?"):
                if not open_path(target):
                    messagebox.showwarning("MTP", f"Ordner konnte nicht geöffnet werden:\n{target}", parent=self)

        def failed(exc) -> None:
            self._set_status("MTP-Einbindung fehlgeschlagen")
            self._log(f"MTP-Einbindung fehlgeschlagen: {exc}", "error")
            messagebox.showerror(
                "MTP",
                f"Einbinden fehlgeschlagen:\n{exc}\n\n"
                "Prüfe, ob das Telefon entsperrt ist und USB-Modus „Dateiübertragung“ aktiv ist.",
                parent=self,
            )

        self._run_task("mtp_mount", work, on_done=done, on_error=failed)

    def _screenrecord(self) -> None:
        device = self._require_device()
        if not device:
            return
        seconds = simpledialog.askinteger(
            "Bildschirmaufnahme",
            "Dauer in Sekunden (1–180):",
            parent=self,
            initialvalue=60,
            minvalue=1,
            maxvalue=180,
        )
        if not seconds:
            return
        default = self._diagnose_path("aufnahme", "mp4")
        path = filedialog.asksaveasfilename(
            parent=self,
            title="Bildschirmaufnahme speichern",
            defaultextension=".mp4",
            initialfile=default.name,
            initialdir=str(default.parent),
            filetypes=[("Video", "*.mp4"), ("Alle Dateien", "*")],
        )
        if not path:
            return
        adb = self.adb
        serial = device.serial
        remote = screenrecord_remote_name()
        self._set_status(f"Bildschirmaufnahme läuft ({seconds} s) …")
        self._log(f"Aufnahme gestartet ({seconds} s).", "muted")

        def work():
            try:
                result = adb.shell(
                    serial,
                    f"screenrecord --time-limit {seconds} --bit-rate 8000000 {sh_quote(remote)}",
                    timeout=seconds + 60,
                )
                if not result.ok:
                    raise RuntimeError(result.combined or "screenrecord fehlgeschlagen")
                adb.pull(serial, remote, path, timeout=900)
            finally:
                try:
                    adb.shell(serial, f"rm -f {sh_quote(remote)}", timeout=20)
                except Exception:  # noqa: BLE001
                    pass
            target = Path(path)
            return target.stat().st_size if target.exists() else 0

        def done(size) -> None:
            if not size:
                self._set_status("Aufnahme fehlgeschlagen")
                messagebox.showerror("Aufnahme", "Die Aufnahme wurde nicht übertragen.", parent=self)
                return
            self._set_status("Aufnahme gespeichert")
            self._log(f"Aufnahme gespeichert: {path} ({human_size(size)})", "ok")
            self._add_report("Bildschirmaufnahme", path)
            if self._ask_yes_no("Aufnahme", "Aufnahme jetzt öffnen?"):
                self._open_path(path)

        def failed(exc) -> None:
            self._set_status("Aufnahme fehlgeschlagen")
            self._log(f"Aufnahme fehlgeschlagen: {exc}", "error")
            messagebox.showerror("Aufnahme", f"Fehler bei der Aufnahme:\n{exc}", parent=self)

        self._run_task("screenrecord", work, on_done=done, on_error=failed)

    # ------------------------------------------------------------ Werkzeugliste
    def _refresh_external_tools(self) -> None:
        if not hasattr(self, "tools_status_text"):
            return
        adb_path = self.adb.path if self.adb else None
        try:
            text = external_tools_text(adb_path)
        except Exception as exc:  # noqa: BLE001
            text = f"Werkzeugliste konnte nicht gelesen werden: {exc}"
        set_text(self.tools_status_text, text)
