"""Werkzeuge: Fernbedienung, Diagnose, Neustart und WLAN-ADB."""

from __future__ import annotations

import threading
from pathlib import Path
from tkinter import filedialog, messagebox, simpledialog, ttk
import tkinter as tk

from ..i18n import tr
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
        ttk.Label(remote, text=tr("Fernbedienung"), style="CardTitle.TLabel").grid(
            row=0, column=0, columnspan=4, sticky="w", pady=(0, 6)
        )
        keys = [
            ("HOME", 3),
            (tr("ZURÜCK"), 4),
            ("ENTER", 66),
            ("POWER", 26),
            (tr("MENÜ"), 82),
            ("VOL +", 24),
            ("VOL −", 25),
            (tr("APP-WECHSEL"), 187),
        ]
        for index, (label, code) in enumerate(keys):
            ttk.Button(remote, text=label, command=lambda c=code, n=label: self._send_keyevent(c, n)).grid(
                row=1 + index // 4, column=index % 4, sticky="ew", padx=3, pady=3
            )
        ttk.Button(remote, text=tr("Entsperren (Menü + Wischen)"), command=self._unlock).grid(
            row=3, column=0, columnspan=4, sticky="ew", padx=3, pady=3
        )
        ttk.Label(remote, text=tr("Text senden (ASCII; Leerzeichen werden unterstützt)"), style="CardMuted.TLabel").grid(
            row=4, column=0, columnspan=4, sticky="w", pady=(8, 2)
        )
        self.text_var = tk.StringVar()
        text_entry = ttk.Entry(remote, textvariable=self.text_var)
        text_entry.grid(row=5, column=0, columnspan=3, sticky="ew", padx=(3, 3))
        text_entry.bind("<Return>", lambda _event: self._send_text())
        ttk.Button(remote, text=tr("Senden"), command=self._send_text).grid(row=5, column=3, sticky="ew", padx=3)

        ttk.Label(remote, text=tr("Tippen (x y)"), style="CardMuted.TLabel").grid(
            row=6, column=0, sticky="w", padx=3, pady=(8, 2)
        )
        self.tap_var = tk.StringVar(value="540 1200")
        ttk.Entry(remote, textvariable=self.tap_var, width=12).grid(row=7, column=0, sticky="ew", padx=3)
        ttk.Button(remote, text=tr("Tippen"), command=self._send_tap).grid(row=7, column=1, sticky="ew", padx=3)
        ttk.Label(remote, text=tr("Wischen (x1 y1 x2 y2 [ms])"), style="CardMuted.TLabel").grid(
            row=6, column=2, columnspan=2, sticky="w", padx=3, pady=(8, 2)
        )
        self.swipe_var = tk.StringVar(value="540 1800 540 600 350")
        ttk.Entry(remote, textvariable=self.swipe_var).grid(row=7, column=2, sticky="ew", padx=3)
        ttk.Button(remote, text=tr("Wischen"), command=self._send_swipe).grid(row=7, column=3, sticky="ew", padx=3)
        ttk.Label(
            remote,
            text=tr(
                "Eingaben werden per „adb shell input“ injiziert und funktionieren auch bei defektem Touch. "
                "Bei gesperrtem Gerät zuerst entsperren (PIN ggf. über Tippen eingeben)."
            ),
            style="CardMuted.TLabel",
            wraplength=480,
        ).grid(row=8, column=0, columnspan=4, sticky="w", padx=3, pady=(10, 0))

        logs = ttk.Frame(tab, style="Card.TFrame", padding=12)
        logs.grid(row=0, column=1, sticky="nsew", padx=(5, 0), pady=(0, 5))
        logs.columnconfigure(0, weight=1)
        logs.columnconfigure(1, weight=1)
        ttk.Label(logs, text=tr("Protokolle & Diagnose"), style="CardTitle.TLabel").grid(
            row=0, column=0, columnspan=2, sticky="w", pady=(0, 6)
        )
        self.logcat_btn = ttk.Button(logs, text=tr("Logcat aufzeichnen"), command=self._logcat_toggle)
        self.logcat_btn.grid(row=1, column=0, sticky="ew", padx=(0, 4), pady=3)
        ttk.Button(logs, text=tr("Bugreport erstellen"), command=self._bugreport).grid(
            row=1, column=1, sticky="ew", padx=(4, 0), pady=3
        )
        ttk.Button(logs, text=tr("Systemdump speichern"), command=self._dumpsys).grid(
            row=2, column=0, sticky="ew", padx=(0, 4), pady=3
        )
        ttk.Button(logs, text=tr("Abstürze (Dropbox)"), command=self._dropbox).grid(
            row=2, column=1, sticky="ew", padx=(4, 0), pady=3
        )
        ttk.Button(logs, text=tr("Screenshot"), command=self._screenshot).grid(
            row=3, column=0, sticky="ew", padx=(0, 4), pady=3
        )
        ttk.Button(logs, text=tr("Datenrettung öffnen"), command=lambda: self.notebook.select(self.tab_rescue)).grid(
            row=3, column=1, sticky="ew", padx=(4, 0), pady=3
        )
        self.logcat_status_var = tk.StringVar(value=tr("Logcat nicht aktiv."))
        ttk.Label(
            logs,
            textvariable=self.logcat_status_var,
            style="CardMuted.TLabel",
            wraplength=460,
        ).grid(row=4, column=0, columnspan=2, sticky="w", pady=(8, 0))
        ttk.Label(
            logs,
            text=tr(
                "Logcat und Bugreport helfen bei Bootloop, Abstürzen und unklaren Fehlern. "
                "Der Bugreport kann mehrere Minuten dauern und große Dateien erzeugen."
            ),
            style="CardMuted.TLabel",
            wraplength=460,
        ).grid(row=5, column=0, columnspan=2, sticky="w", pady=(8, 0))

        reboot = ttk.Frame(tab, style="Card.TFrame", padding=12)
        reboot.grid(row=1, column=0, sticky="nsew", padx=(0, 5), pady=(5, 0))
        ttk.Label(reboot, text=tr("Neustart"), style="CardTitle.TLabel").pack(anchor="w")
        ttk.Label(
            reboot,
            text=tr("Nur bei Bedarf. Ein Neustart trennt die ADB-Verbindung kurzzeitig."),
            style="CardMuted.TLabel",
        ).pack(anchor="w", pady=(2, 8))
        row = ttk.Frame(reboot, style="Card.TFrame")
        row.pack(fill="x")
        ttk.Button(row, text=tr("Normal"), command=lambda: self._reboot("normal")).pack(side="left", padx=(0, 5))
        ttk.Button(row, text="Recovery", command=lambda: self._reboot("recovery")).pack(side="left", padx=5)
        ttk.Button(row, text="Bootloader", command=lambda: self._reboot("bootloader")).pack(side="left", padx=5)

        wifi = ttk.Frame(tab, style="Card.TFrame", padding=12)
        wifi.grid(row=1, column=1, sticky="nsew", padx=(5, 0), pady=(5, 0))
        wifi.columnconfigure(1, weight=1)
        ttk.Label(wifi, text=tr("WLAN-ADB"), style="CardTitle.TLabel").grid(
            row=0, column=0, columnspan=3, sticky="w"
        )
        ttk.Label(
            wifi,
            text=tr("Android 11+: Entwickleroptionen → Drahtloses Debugging. Gerät und Rechner im selben WLAN."),
            style="CardMuted.TLabel",
            wraplength=460,
        ).grid(row=1, column=0, columnspan=3, sticky="w", pady=(2, 6))
        ttk.Label(wifi, text=tr("Adresse"), style="CardMuted.TLabel").grid(row=2, column=0, sticky="w")
        self.wifi_host_var = tk.StringVar(value="192.168.1.100:5555")
        ttk.Entry(wifi, textvariable=self.wifi_host_var).grid(row=2, column=1, columnspan=2, sticky="ew", pady=2)
        ttk.Label(wifi, text=tr("Pairing-Code"), style="CardMuted.TLabel").grid(row=3, column=0, sticky="w")
        self.wifi_code_var = tk.StringVar()
        ttk.Entry(wifi, textvariable=self.wifi_code_var, width=12).grid(row=3, column=1, sticky="w", pady=2)
        buttons = ttk.Frame(wifi, style="Card.TFrame")
        buttons.grid(row=4, column=0, columnspan=3, sticky="w", pady=(8, 0))
        ttk.Button(buttons, text=tr("Verbinden"), command=self._wifi_connect).pack(side="left", padx=(0, 5))
        ttk.Button(buttons, text=tr("Pairing"), command=self._wifi_pair).pack(side="left", padx=5)
        ttk.Button(buttons, text=tr("Trennen"), command=self._wifi_disconnect).pack(side="left", padx=5)

        blind = ttk.Frame(tab, style="Card.TFrame", padding=12)
        blind.grid(row=2, column=0, sticky="nsew", padx=(0, 5), pady=(5, 5))
        ttk.Label(blind, text=tr("Blindbedienung & Spiegelung"), style="CardTitle.TLabel").pack(anchor="w")
        ttk.Label(
            blind,
            text=tr(
                "scrcpy spiegelt den Bildschirm auf den Rechner. Im OTG-Modus wirkt es als "
                "USB-Tastatur/Maus – das funktioniert sogar ohne ADB-Freigabe."
            ),
            style="CardMuted.TLabel",
            wraplength=460,
            justify="left",
        ).pack(anchor="w", pady=(2, 8))
        scrcpy_row = ttk.Frame(blind, style="Card.TFrame")
        scrcpy_row.pack(fill="x")
        self.scrcpy_mirror_btn = ttk.Button(
            scrcpy_row, text=tr("Bildschirm spiegeln"), command=self._scrcpy
        )
        self.scrcpy_mirror_btn.pack(side="left", padx=(0, 5))
        self.scrcpy_otg_btn = ttk.Button(
            scrcpy_row, text=tr("OTG-Blindmodus"), command=self._scrcpy_otg
        )
        self.scrcpy_otg_btn.pack(side="left", padx=5)
        self.scrcpy_setup_btn = ttk.Button(
            scrcpy_row, text=tr("scrcpy einrichten"), command=self._scrcpy_setup
        )
        self.scrcpy_setup_btn.pack(side="left", padx=5)
        self.scrcpy_status_var = tk.StringVar(value=tr("scrcpy wird geprüft …"))
        ttk.Label(
            blind,
            textvariable=self.scrcpy_status_var,
            style="CardMuted.TLabel",
            wraplength=460,
            justify="left",
        ).pack(anchor="w", pady=(8, 0))
        ttk.Label(
            blind,
            text=tr(
                "OTG: Im scrcpy-Fenster tippen – PIN, dann Tab/Leertaste/Enter für den "
                "ADB-Dialog. Es wird kein Videobild übertragen."
            ),
            style="CardMuted.TLabel",
            wraplength=460,
            justify="left",
        ).pack(anchor="w", pady=(4, 0))

        fastboot_card = ttk.Frame(tab, style="Card.TFrame", padding=12)
        fastboot_card.grid(row=2, column=1, sticky="nsew", padx=(5, 0), pady=(5, 5))
        ttk.Label(fastboot_card, text=tr("Fastboot & USB"), style="CardTitle.TLabel").pack(anchor="w")
        ttk.Label(
            fastboot_card,
            text=tr(
                "Fastboot liest Bootloader-Informationen, wenn Android nicht mehr startet. "
                "Alle Abfragen hier sind lesend."
            ),
            style="CardMuted.TLabel",
            wraplength=460,
            justify="left",
        ).pack(anchor="w", pady=(2, 8))
        fastboot_row = ttk.Frame(fastboot_card, style="Card.TFrame")
        fastboot_row.pack(fill="x")
        self.fastboot_btn = ttk.Button(
            fastboot_row, text=tr("Fastboot-Info lesen"), command=self._fastboot_info
        )
        self.fastboot_btn.pack(side="left", padx=(0, 5))
        ttk.Button(
            fastboot_row, text=tr("USB-Diagnose"), command=self._usb_diagnose
        ).pack(side="left", padx=5)
        self.usb_status_var = tk.StringVar(value=tr("USB-Status wird geprüft …"))
        ttk.Label(
            fastboot_card,
            textvariable=self.usb_status_var,
            style="CardMuted.TLabel",
            wraplength=460,
            justify="left",
        ).pack(anchor="w", pady=(8, 0))
        ttk.Label(
            fastboot_card,
            text=tr(
                "Fastboot: Gerät ausschalten und mit Power + Lautstärke-Taste in den "
                "Bootloader starten. USB-Diagnose zeigt Kabel-, Treiber- und udev-Probleme."
            ),
            style="CardMuted.TLabel",
            wraplength=460,
            justify="left",
        ).pack(anchor="w", pady=(4, 0))

        mtp_card = ttk.Frame(tab, style="Card.TFrame", padding=12)
        mtp_card.grid(row=3, column=0, sticky="nsew", padx=(0, 5), pady=(5, 0))
        ttk.Label(mtp_card, text=tr("MTP & Bildschirmaufnahme"), style="CardTitle.TLabel").pack(anchor="w")
        ttk.Label(
            mtp_card,
            text=tr(
                "MTP greift auf Fotos und Dateien zu, wenn USB-Debugging aus ist. "
                "Die Aufnahme dokumentiert Fehlerbilder (max. 3 Minuten)."
            ),
            style="CardMuted.TLabel",
            wraplength=460,
            justify="left",
        ).pack(anchor="w", pady=(2, 8))
        mtp_row = ttk.Frame(mtp_card, style="Card.TFrame")
        mtp_row.pack(fill="x")
        ttk.Button(mtp_row, text=tr("MTP öffnen"), command=self._mtp_open).pack(side="left", padx=(0, 5))
        ttk.Button(mtp_row, text=tr("MTP einbinden …"), command=self._mtp_mount).pack(side="left", padx=5)
        ttk.Button(mtp_row, text=tr("Aufnahme"), command=self._screenrecord).pack(side="left", padx=5)
        self.mtp_status_var = tk.StringVar(value=tr("MTP-Status wird geprüft …"))
        ttk.Label(
            mtp_card,
            textvariable=self.mtp_status_var,
            style="CardMuted.TLabel",
            wraplength=460,
            justify="left",
        ).pack(anchor="w", pady=(8, 0))
        ttk.Label(
            mtp_card,
            text=tr(
                "Am Telefon USB-Modus „Dateiübertragung“ wählen und entsperren. "
                "Zum Einbinden wird simple-mtpfs oder jmtpfs benötigt."
            ),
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
        ttk.Label(head, text=tr("Externe Werkzeuge"), style="CardTitle.TLabel").pack(side="left")
        ttk.Button(head, text=tr("Aktualisieren"), command=self._refresh_external_tools).pack(side="right")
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
            text=tr(
                "Erkannt werden unter anderem Heimdall, MTKClient, EDL, signalbackup-tools, "
                "wa-crypt-tools, ALEAPP, MVT, TestDisk/PhotoRec und abe. Riskante Werkzeuge "
                "werden nur angezeigt, nicht automatisch gestartet."
            ),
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
                self._log(tr("{label} fehlgeschlagen: {text}", label=label, text=result.combined[:300]), "error")
                self._set_status(tr("Aktion fehlgeschlagen"))

        self._run_task("shell", work, on_done=done, busy=False)

    def _send_keyevent(self, code: int, label: str) -> None:
        self._shell(f"input keyevent {code}", tr("Taste {label}", label=label))

    def _send_text(self) -> None:
        text = self.text_var.get()
        if not text:
            return
        escaped = text.replace(" ", "%s")
        self._shell(f"input text {sh_quote(escaped)}", tr("Text gesendet ({n} Zeichen)", n=len(text)))
        self.text_var.set("")

    def _send_tap(self) -> None:
        try:
            x, y = [int(value) for value in self.tap_var.get().split()]
        except ValueError:
            messagebox.showwarning(tr("Tippen"), tr("Bitte zwei Zahlen eingeben: x y"), parent=self)
            return
        self._shell(f"input tap {x} {y}", tr("Tippe auf {x},{y}", x=x, y=y))

    def _send_swipe(self) -> None:
        try:
            values = [int(value) for value in self.swipe_var.get().split()]
            if len(values) not in (4, 5):
                raise ValueError
            x1, y1, x2, y2 = values[:4]
            duration = values[4] if len(values) == 5 else 350
        except ValueError:
            messagebox.showwarning(
                tr("Wischen"), tr("Bitte 4 oder 5 Zahlen eingeben: x1 y1 x2 y2 [ms]"), parent=self
            )
            return
        self._shell(f"input swipe {x1} {y1} {x2} {y2} {duration}", tr("Wischgeste ausgeführt"))

    def _unlock(self) -> None:
        width, height = self._screen_size()
        command = (
            f"input keyevent 82; input swipe {width // 2} {int(height * 0.82)} "
            f"{width // 2} {int(height * 0.30)} 350"
        )
        self._shell(command, tr("Entsperrgeste ausgeführt"))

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
            title=tr("Logcat speichern"),
            defaultextension=".txt",
            initialfile=default.name,
            initialdir=str(default.parent),
            filetypes=[("Text", "*.txt"), (tr("Alle Dateien"), "*")],
        )
        if not path:
            return
        try:
            process = self.adb.popen(["-s", device.serial, "logcat", "-v", "threadtime"])
        except Exception as exc:  # noqa: BLE001
            messagebox.showerror(tr("Logcat"), str(exc), parent=self)
            return
        self.logcat_process = process
        self.logcat_path = path
        self.logcat_btn.configure(text=tr("Logcat beenden"))
        self.logcat_status_var.set(tr("Logcat läuft → {path}", path=path))
        self._log(tr("Logcat gestartet: {path}", path=path), "muted")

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
            self._log(tr("Logcat wird beendet …"), "muted")

    def _logcat_progress(self, count: int) -> None:
        if self.logcat_path:
            self.logcat_status_var.set(tr("Logcat läuft · {n} Zeilen → {path}", n=count, path=self.logcat_path))

    def _logcat_done(self, path: str, error: str) -> None:
        self.logcat_process = None
        self.logcat_thread = None
        self.logcat_btn.configure(text=tr("Logcat aufzeichnen"))
        if error:
            self.logcat_status_var.set(tr("Logcat-Fehler: {error}", error=error))
            self._log(tr("Logcat-Fehler: {error}", error=error), "error")
        else:
            size = Path(path).stat().st_size if Path(path).exists() else 0
            self.logcat_status_var.set(tr("Logcat gespeichert: {path} ({size})", path=path, size=human_size(size)))
            self._log(tr("Logcat gespeichert: {path} ({size})", path=path, size=human_size(size)), "ok")
            self._add_report(tr("Logcat"), path)
        self.logcat_path = None

    def _bugreport(self) -> None:
        device = self._require_device()
        if not device:
            return
        default = self._diagnose_path("bugreport", "zip")
        path = filedialog.asksaveasfilename(
            parent=self,
            title=tr("Bugreport speichern"),
            defaultextension=".zip",
            initialfile=default.name,
            initialdir=str(default.parent),
            filetypes=[("ZIP", "*.zip"), (tr("Alle Dateien"), "*")],
        )
        if not path:
            return
        self._set_status(tr("Bugreport wird erstellt – das kann mehrere Minuten dauern …"))
        self._log(tr("Bugreport gestartet. Bitte das Gerät verbunden lassen."), "muted")
        adb = self.adb
        serial = device.serial

        def work():
            return adb.run_text(["-s", serial, "bugreport", path], timeout=3600)

        def done(result) -> None:
            target = Path(path)
            if target.exists() and target.stat().st_size > 0:
                self._set_status(tr("Bugreport erstellt"))
                self._log(
                    tr("Bugreport gespeichert: {path} ({size})", path=target, size=human_size(target.stat().st_size)),
                    "ok",
                )
                self._add_report(tr("Bugreport"), str(target))
                if self._ask_yes_no(tr("Bugreport"), tr("Ordner mit dem Bugreport öffnen?")):
                    self._open_path(str(target.parent))
            else:
                self._set_status(tr("Bugreport fehlgeschlagen"))
                self._log(tr("Bugreport fehlgeschlagen: {text}", text=result.combined[:500]), "error")
                messagebox.showerror(tr("Bugreport"), tr("Die Datei wurde nicht erstellt."), parent=self)

        self._run_task("bugreport", work, on_done=done)

    def _dumpsys(self) -> None:
        device = self._require_device()
        if not device:
            return
        default = self._diagnose_path("dumpsys", "txt")
        path = filedialog.asksaveasfilename(
            parent=self,
            title=tr("Systemdump speichern"),
            defaultextension=".txt",
            initialfile=default.name,
            initialdir=str(default.parent),
            filetypes=[("Text", "*.txt"), (tr("Alle Dateien"), "*")],
        )
        if not path:
            return
        self._set_status(tr("Systemdump wird geschrieben …"))
        adb = self.adb
        serial = device.serial

        def work():
            return adb.exec_out_to_file(serial, "dumpsys", path, timeout=600)

        def done(size) -> None:
            self._log(tr("Systemdump gespeichert: {path} ({size})", path=path, size=human_size(size)), "ok")
            self._set_status(tr("Systemdump gespeichert"))
            self._add_report(tr("Systemdump"), path)

        self._run_task("dumpsys", work, on_done=done)

    def _dropbox(self) -> None:
        device = self._require_device()
        if not device:
            return
        default = self._diagnose_path("abstuerze", "txt")
        path = filedialog.asksaveasfilename(
            parent=self,
            title=tr("Absturzprotokolle speichern"),
            defaultextension=".txt",
            initialfile=default.name,
            initialdir=str(default.parent),
            filetypes=[("Text", "*.txt"), (tr("Alle Dateien"), "*")],
        )
        if not path:
            return
        self._set_status(tr("Absturzprotokolle werden gelesen …"))
        adb = self.adb
        serial = device.serial

        def work():
            return adb.exec_out_to_file(serial, "dumpsys dropbox --print", path, timeout=600)

        def done(size) -> None:
            self._log(tr("Absturzprotokolle gespeichert: {path} ({size})", path=path, size=human_size(size)), "ok")
            self._set_status(tr("Absturzprotokolle gespeichert"))
            self._add_report(tr("Absturzprotokolle (Dropbox)"), path)
            if self._ask_yes_no(tr("Abstürze"), tr("Datei im Texteditor öffnen?")):
                self._open_path(path)

        self._run_task("dropbox", work, on_done=done)

    def _reboot(self, mode: str) -> None:
        device = self._require_device()
        if not device:
            return
        labels = {"normal": tr("Normal"), "recovery": "Recovery", "bootloader": "Bootloader"}
        if not self._ask_yes_no(
            tr("Neustart"),
            tr("{model} in den Modus „{mode}“ neu starten?", model=device.display_model, mode=labels.get(mode, mode)),
        ):
            return
        adb = self.adb
        serial = device.serial
        adb_mode = None if mode == "normal" else mode

        def work():
            adb.reboot(serial, adb_mode)
            return mode

        def done(value) -> None:
            self._log(tr("Neustart ausgelöst: {label}", label=labels.get(value, value)), "warn")
            self._set_status(tr("Neustart läuft – Gerät wird kurz getrennt."))
            self.after(5000, self.refresh_devices)

        self._run_task("reboot", work, on_done=done, busy=False)

    # --------------------------------------------------------------- WLAN-ADB
    def _wifi_connect(self) -> None:
        if not self.adb:
            messagebox.showwarning("ADB", tr("adb ist nicht eingerichtet."), parent=self)
            return
        host = self.wifi_host_var.get().strip()
        if not host:
            return
        adb = self.adb
        self._log(tr("WLAN-ADB: verbinde mit {host} …", host=host), "muted")

        def work():
            return adb.connect(host)

        def done(output) -> None:
            self._log(tr("WLAN-ADB: {output}", output=output), "ok" if "connected" in output.lower() else "warn")
            self.after(1500, self.refresh_devices)

        self._run_task("wifi_connect", work, on_done=done, busy=False)

    def _wifi_pair(self) -> None:
        if not self.adb:
            messagebox.showwarning("ADB", tr("adb ist nicht eingerichtet."), parent=self)
            return
        host = self.wifi_host_var.get().strip()
        code = self.wifi_code_var.get().strip()
        if not host or not code:
            messagebox.showwarning(tr("Pairing"), tr("Bitte Adresse und Pairing-Code eingeben."), parent=self)
            return
        adb = self.adb
        self._log(tr("WLAN-ADB: Pairing mit {host} …", host=host), "muted")

        def work():
            return adb.pair(host, code)

        def done(output) -> None:
            self._log(
                tr("Pairing: {output}", output=output or tr("keine Antwort")),
                "ok" if "success" in str(output).lower() else "warn",
            )

        self._run_task("wifi_pair", work, on_done=done, busy=False)

    def _wifi_disconnect(self) -> None:
        if not self.adb:
            return
        host = self.wifi_host_var.get().strip() or None
        adb = self.adb
        self._run_task("wifi_disconnect", lambda: adb.disconnect(host), on_done=lambda out: self._log(tr("WLAN-ADB: {output}", output=out), "muted"), busy=False)

    # ------------------------------------------------------- scrcpy/Spiegelung
    def _update_scrcpy_status(self) -> None:
        if not hasattr(self, "scrcpy_status_var"):
            return
        binary = find_scrcpy()
        if binary:
            self.scrcpy_status_var.set(tr("scrcpy bereit: {path}", path=binary))
        else:
            self.scrcpy_status_var.set(
                tr(
                    "scrcpy ist nicht installiert. „scrcpy einrichten“ lädt die offizielle "
                    "Version von GitHub nach (ohne Installation im System)."
                )
            )

    def _scrcpy_binary(self, download: bool = True) -> str | None:
        binary = find_scrcpy()
        if binary or not download:
            return binary
        if not self._ask_yes_no(
            tr("scrcpy fehlt"),
            tr(
                "Für Bildschirmspiegelung und OTG wird scrcpy benötigt. Jetzt die offizielle "
                "Version von GitHub herunterladen?"
            ),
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
            messagebox.showerror(tr("scrcpy"), tr("scrcpy konnte nicht gestartet werden."), parent=self)
            return
        self._log(tr("scrcpy gestartet: {model}", model=device.display_model), "ok")
        self._set_status(tr("scrcpy-Fenster geöffnet."))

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
                tr("OTG-Blindmodus"),
                tr(
                    "Kein Android-Gerät mit USB-Seriennummer gefunden.\n\n"
                    "Bitte Datenkabel prüfen und das Telefon am Rechner anschließen."
                ),
                parent=self,
            )
            return
        if len(candidates) > 1 and self.device is None:
            messagebox.showinfo(
                tr("OTG-Blindmodus"),
                tr("Mehrere Android-Geräte gefunden. Es wird das erste verwendet:\n{list}", list="\n".join(candidates)),
                parent=self,
            )
        command = scrcpy_command(
            binary,
            serial=serial,
            otg=True,
            window_title=tr("AndroRescue OTG – Tastatur für {serial}", serial=serial),
        )
        if launch_detached(command) is None:
            messagebox.showerror(tr("scrcpy"), tr("scrcpy konnte nicht gestartet werden."), parent=self)
            return
        self._log(
            tr(
                "OTG-Blindmodus gestartet – im scrcpy-Fenster tippen (PIN, dann Tab/Enter). "
                "Es wird kein Videobild übertragen."
            ),
            "ok",
        )
        self._set_status(tr("OTG-Blindmodus aktiv – Tastatureingaben gehen an das Telefon."))

    def _scrcpy_setup(self) -> None:
        if find_scrcpy():
            self._update_scrcpy_status()
            messagebox.showinfo(tr("scrcpy"), tr("scrcpy ist bereits eingerichtet."), parent=self)
            return
        self._log(tr("Lade scrcpy von GitHub …"), "muted")
        self._set_status(tr("scrcpy wird heruntergeladen …"))

        def work():
            return str(
                download_scrcpy(
                    lambda received, total: self.queue.put(
                        (
                            "status",
                            tr(
                                "scrcpy-Download: {percent} %",
                                percent=received * 100 // total,
                            )
                            if total
                            else tr("scrcpy-Download: {size}", size=human_size(received)),
                        )
                    )
                )
            )

        def done(path) -> None:
            self._update_scrcpy_status()
            self._set_status(tr("scrcpy eingerichtet"))
            self._log(tr("scrcpy installiert: {path}", path=path), "ok")

        def failed(exc) -> None:
            self._log(tr("scrcpy-Download fehlgeschlagen: {exc}", exc=exc), "error")
            messagebox.showerror(
                tr("scrcpy"),
                tr(
                    "Der Download ist fehlgeschlagen:\n{exc}\n\n"
                    "Alternativ scrcpy manuell von github.com/Genymobile/scrcpy installieren.",
                    exc=exc,
                ),
                parent=self,
            )

        self._run_task("scrcpy_setup", work, on_done=done, on_error=failed)

    # ---------------------------------------------------------- Fastboot & USB
    def _fastboot_info(self) -> None:
        adb_path = self.adb.path if self.adb else None
        fastboot = find_fastboot(adb_path)
        if not fastboot:
            messagebox.showwarning(
                tr("fastboot fehlt"),
                tr(
                    "fastboot wurde nicht gefunden.\n\n"
                    "Es ist Teil der Android Platform-Tools: „ADB einrichten“ lädt beide Werkzeuge."
                ),
                parent=self,
            )
            return
        self._set_status(tr("Fastboot wird abgefragt …"))
        self._log(tr("Fastboot: lesende Abfrage gestartet."), "muted")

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
                self._set_status(tr("Kein Fastboot-Gerät gefunden"))
                messagebox.showinfo(
                    tr("Fastboot"),
                    tr(
                        "Kein Gerät im Fastboot-/Bootloader-Modus gefunden.\n\n"
                        "Gerät ausschalten und mit Power + Lautstärke-Taste in den Bootloader "
                        "starten. Danach erneut versuchen."
                    ),
                    parent=self,
                )
                return
            variables = result.get("variables") or {}
            serial = result.get("serial") or devices[0].serial
            path = self._diagnose_path("fastboot", "txt")
            path.write_text(
                tr("AndroRescue – Fastboot-Info\nGerät: {serial}\n\n", serial=serial)
                + fastboot_info_text(variables)
                + "\n\n"
                + tr("Rohausgabe:\n")
                + (result.get("raw_vars") or result.get("raw") or ""),
                encoding="utf-8",
            )
            self._add_report(tr("Fastboot-Info"), str(path))
            self._log(
                tr("Fastboot-Info gelesen: {n} Variablen ({name})", n=len(variables), name=path.name),
                "ok",
            )
            self._set_status(tr("Fastboot-Info gespeichert"))
            preview = "\n".join(
                f"{key}: {value}" for key, value in list(sorted(variables.items()))[:8]
            )
            if self._ask_yes_no(
                tr("Fastboot-Info"),
                tr(
                    "Gerät: {serial}\n{n} Variablen gelesen.\n\n{preview}\n\nDatei öffnen?",
                    serial=serial,
                    n=len(variables),
                    preview=preview or tr("Keine Variablen gelesen."),
                ),
            ):
                self._open_path(str(path))

        self._run_task("fastboot_info", work, on_done=done)

    def _update_usb_status(self) -> None:
        if not hasattr(self, "usb_status_var"):
            return
        try:
            devices = usb_devices()
        except Exception as exc:  # noqa: BLE001
            self.usb_status_var.set(tr("USB-Status nicht lesbar: {exc}", exc=exc))
            return
        android = [item for item in devices if item.android]
        if android:
            names = ", ".join(item.label for item in android[:3])
            self.usb_status_var.set(
                tr("{n} USB-Geräte · Android erkannt: {names}", n=len(devices), names=names)
            )
        else:
            self.usb_status_var.set(
                tr("{n} USB-Geräte · kein bekanntes Android-Gerät sichtbar", n=len(devices))
            )

    def _usb_diagnose(self) -> None:
        adb = self.adb
        self._set_status(tr("USB-Diagnose läuft …"))

        def work():
            return usb_diagnostics(adb)

        def done(diagnostic) -> None:
            text = usb_report_text(diagnostic)
            path = self._diagnose_path("usb", "txt")
            path.write_text(text, encoding="utf-8")
            self._add_report(tr("USB-Diagnose"), str(path))
            self._update_usb_status()
            self._log(tr("USB-Diagnose gespeichert: {path}", path=path), "ok")
            self._set_status(tr("USB-Diagnose gespeichert"))
            if self._ask_yes_no(
                tr("USB-Diagnose"),
                tr(
                    "{n} USB-Geräte, {m} über ADB erreichbar.\n\nBericht öffnen?",
                    n=len(diagnostic.get("devices") or []),
                    m=len(diagnostic.get("adb_devices") or []),
                ),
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
                    tr("MTP"), tr("Ordner konnte nicht geöffnet werden:\n{path}", path=mounts[0]), parent=self
                )
            else:
                self._log(tr("MTP-Ordner geöffnet: {path}", path=mounts[0]), "ok")
            return
        backends = mtp_mount_backends()
        if backends:
            if self._ask_yes_no(
                tr("MTP"),
                tr(
                    "Kein MTP-Speicher automatisch eingebunden.\n\n"
                    "Verfügbar: {backend}\nJetzt einen Zielordner wählen und einbinden?",
                    backend=backends[0][0],
                ),
            ):
                self._mtp_mount()
        else:
            messagebox.showinfo(
                tr("MTP"),
                tr(
                    "Kein MTP-Speicher automatisch eingebunden.\n\n"
                    "Zum Einbinden wird unter Linux simple-mtpfs, jmtpfs oder aft benötigt "
                    "(GVFS-Dateimanager funktioniert ebenfalls).\n"
                    "Am Telefon USB-Modus „Dateiübertragung“ wählen und entsperren."
                ),
                parent=self,
            )

    def _mtp_mount(self) -> None:
        backends = mtp_mount_backends()
        if not backends:
            messagebox.showwarning(
                tr("MTP"),
                tr(
                    "Kein MTP-Werkzeug gefunden.\n\n"
                    "Unter Linux installieren: simple-mtpfs oder jmtpfs.\n"
                    "Am Telefon USB-Modus „Dateiübertragung“ wählen."
                ),
                parent=self,
            )
            return
        target = filedialog.askdirectory(
            parent=self,
            title=tr("Zielordner für MTP-Einbindung"),
            initialdir=str(Path.home()),
        )
        if not target:
            return
        backend = backends[0][0]
        self._set_status(tr("MTP wird eingebunden ({backend}) …", backend=backend))
        self._log(tr("MTP: {backend} → {target}", backend=backend, target=target), "muted")

        def work():
            return mount_mtp(backend, target)

        def done(output) -> None:
            self._log(tr("MTP eingebunden: {target}", target=target), "ok")
            self._set_status(tr("MTP eingebunden"))
            if hasattr(self, "mtp_status_var"):
                self.mtp_status_var.set(tr("Eingebunden: {target}", target=target))
            if self._ask_yes_no(tr("MTP"), tr("Ordner jetzt öffnen?")):
                if not open_path(target):
                    messagebox.showwarning(tr("MTP"), tr("Ordner konnte nicht geöffnet werden:\n{path}", path=target), parent=self)

        def failed(exc) -> None:
            self._set_status(tr("MTP-Einbindung fehlgeschlagen"))
            self._log(tr("MTP-Einbindung fehlgeschlagen: {exc}", exc=exc), "error")
            messagebox.showerror(
                tr("MTP"),
                tr(
                    "Einbinden fehlgeschlagen:\n{exc}\n\n"
                    "Prüfe, ob das Telefon entsperrt ist und USB-Modus „Dateiübertragung“ aktiv ist.",
                    exc=exc,
                ),
                parent=self,
            )

        self._run_task("mtp_mount", work, on_done=done, on_error=failed)

    def _screenrecord(self) -> None:
        device = self._require_device()
        if not device:
            return
        seconds = simpledialog.askinteger(
            tr("Bildschirmaufnahme"),
            tr("Dauer in Sekunden (1–180):"),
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
            title=tr("Bildschirmaufnahme speichern"),
            defaultextension=".mp4",
            initialfile=default.name,
            initialdir=str(default.parent),
            filetypes=[("Video", "*.mp4"), (tr("Alle Dateien"), "*")],
        )
        if not path:
            return
        adb = self.adb
        serial = device.serial
        remote = screenrecord_remote_name()
        self._set_status(tr("Bildschirmaufnahme läuft ({n} s) …", n=seconds))
        self._log(tr("Aufnahme gestartet ({n} s).", n=seconds), "muted")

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
                self._set_status(tr("Aufnahme fehlgeschlagen"))
                messagebox.showerror(tr("Aufnahme"), tr("Die Aufnahme wurde nicht übertragen."), parent=self)
                return
            self._set_status(tr("Aufnahme gespeichert"))
            self._log(tr("Aufnahme gespeichert: {path} ({size})", path=path, size=human_size(size)), "ok")
            self._add_report(tr("Bildschirmaufnahme"), path)
            if self._ask_yes_no(tr("Aufnahme"), tr("Aufnahme jetzt öffnen?")):
                self._open_path(path)

        def failed(exc) -> None:
            self._set_status(tr("Aufnahme fehlgeschlagen"))
            self._log(tr("Aufnahme fehlgeschlagen: {exc}", exc=exc), "error")
            messagebox.showerror(tr("Aufnahme"), tr("Fehler bei der Aufnahme:\n{exc}", exc=exc), parent=self)

        self._run_task("screenrecord", work, on_done=done, on_error=failed)

    # ------------------------------------------------------------ Werkzeugliste
    def _refresh_external_tools(self) -> None:
        if not hasattr(self, "tools_status_text"):
            return
        adb_path = self.adb.path if self.adb else None
        try:
            text = external_tools_text(adb_path)
        except Exception as exc:  # noqa: BLE001
            text = tr("Werkzeugliste konnte nicht gelesen werden: {exc}", exc=exc)
        set_text(self.tools_status_text, text)
