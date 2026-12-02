"""Datenrettungs-Tab: Kategorien, Optionen, Fortschritt."""

from __future__ import annotations

from pathlib import Path
from tkinter import messagebox, ttk
import tkinter as tk

from ..rescue import (
    CATEGORIES,
    CATEGORY_ORDER,
    DEFAULT_CATEGORIES,
    RescueOptions,
    RescueRunner,
)
from ..util import human_size, plural
from .widgets import ScrollableFrame


class RescueMixin:
    def _build_rescue_tab(self) -> None:
        outer = ttk.Frame(self.tab_rescue)
        outer.pack(fill="both", expand=True)
        actions = ttk.Frame(outer, style="Card.TFrame", padding=12)
        actions.pack(side="bottom", fill="x", pady=(8, 0))
        container = ScrollableFrame(outer)
        container.pack(side="top", fill="both", expand=True)
        self._rescue_scroller = container
        tab = container.inner
        tab.columnconfigure(0, weight=1)

        dest_card = ttk.Frame(tab, style="Card.TFrame", padding=12)
        dest_card.grid(row=0, column=0, sticky="ew")
        dest_card.columnconfigure(1, weight=1)
        ttk.Label(dest_card, text="Zielordner", style="CardTitle.TLabel").grid(row=0, column=0, sticky="w", padx=(0, 12))
        self.dest_var = tk.StringVar(value=self.settings.get("dest", str(Path.home() / "AndroRescue")))
        ttk.Entry(dest_card, textvariable=self.dest_var).grid(row=0, column=1, sticky="ew")
        ttk.Button(dest_card, text="Wählen …", command=self._choose_dest).grid(row=0, column=2, padx=(8, 0))
        ttk.Label(
            dest_card,
            text="Die App legt im Zielordner einen neuen Unterordner mit Datum und Gerätenamen an.",
            style="CardMuted.TLabel",
        ).grid(row=1, column=0, columnspan=3, sticky="w", pady=(6, 0))

        categories_card = ttk.Frame(tab, style="Card.TFrame", padding=12)
        categories_card.grid(row=1, column=0, sticky="ew", pady=10)
        ttk.Label(categories_card, text="Was sichern?", style="CardTitle.TLabel").grid(
            row=0, column=0, columnspan=5, sticky="w", pady=(0, 6)
        )
        saved = set(self.settings.get("categories") or DEFAULT_CATEGORIES)
        self.category_vars: dict[str, tk.BooleanVar] = {}
        for index, key in enumerate(CATEGORY_ORDER):
            category = CATEGORIES[key]
            label = category.label + (" *" if category.restricted else "")
            var = tk.BooleanVar(value=key in saved)
            self.category_vars[key] = var
            ttk.Checkbutton(
                categories_card,
                text=label,
                variable=var,
                style="Card.TCheckbutton",
            ).grid(row=1 + index // 5, column=index % 5, sticky="w", padx=(2, 12), pady=3)
        ttk.Label(
            categories_card,
            text="* Android/data ist ab Android 11 stark eingeschränkt. "
            "WhatsApp enthält Medien und msgstore-Datenbanken. "
            "Übergeordnete Ordner werden nicht doppelt gesichert.",
            style="CardMuted.TLabel",
            wraplength=1000,
        ).grid(row=1 + (len(CATEGORY_ORDER) + 4) // 5, column=0, columnspan=5, sticky="w", pady=(8, 0))

        options_card = ttk.Frame(tab, style="Card.TFrame", padding=12)
        options_card.grid(row=2, column=0, sticky="ew")
        ttk.Label(options_card, text="Optionen", style="CardTitle.TLabel").grid(
            row=0, column=0, columnspan=4, sticky="w", pady=(0, 6)
        )
        self.skip_var = tk.BooleanVar(value=self.settings.get("skip_existing", True))
        self.checksum_var = tk.BooleanVar(value=self.settings.get("checksums", True))
        self.fallback_var = tk.BooleanVar(value=self.settings.get("fallback", True))
        self.sms_var = tk.BooleanVar(value=self.settings.get("export_sms", True))
        self.contacts_var = tk.BooleanVar(value=self.settings.get("export_contacts", True))
        self.calllog_var = tk.BooleanVar(value=self.settings.get("export_calllog", True))
        self.apklist_var = tk.BooleanVar(value=self.settings.get("apk_list", True))
        self.apks_var = tk.BooleanVar(value=self.settings.get("include_apks", False))
        options = [
            ("Vorhandene Dateien überspringen", self.skip_var),
            ("SHA-256-Prüfsummen", self.checksum_var),
            ("Einzeldatei-Fallback", self.fallback_var),
            ("SMS / MMS exportieren", self.sms_var),
            ("Kontakte exportieren", self.contacts_var),
            ("Anrufliste exportieren", self.calllog_var),
            ("App-Liste exportieren", self.apklist_var),
            ("APK-Dateien sichern (eingeschränkt)", self.apks_var),
        ]
        for index, (label, var) in enumerate(options):
            ttk.Checkbutton(
                options_card,
                text=label,
                variable=var,
                style="Card.TCheckbutton",
            ).grid(row=1 + index // 4, column=index % 4, sticky="w", padx=(2, 18), pady=3)

        actions.columnconfigure(3, weight=1)
        self.rescue_start_btn = ttk.Button(
            actions, text="Datenrettung starten", style="Accent.TButton", command=self._start_rescue
        )
        self.rescue_start_btn.grid(row=0, column=0, sticky="w")
        self.rescue_stop_btn = ttk.Button(
            actions, text="Abbrechen", style="Danger.TButton", command=self._stop_rescue, state="disabled"
        )
        self.rescue_stop_btn.grid(row=0, column=1, padx=8, sticky="w")
        self.rescue_open_btn = ttk.Button(
            actions, text="Bericht öffnen", command=self._open_rescue_report, state="disabled"
        )
        self.rescue_open_btn.grid(row=0, column=2, padx=8, sticky="w")
        self.rescue_progress = ttk.Progressbar(actions, mode="determinate", maximum=100)
        self.rescue_progress.grid(row=0, column=3, sticky="ew", padx=(14, 0))

        self.rescue_stats_var = tk.StringVar(value="Noch keine Sicherung gestartet.")
        ttk.Label(actions, textvariable=self.rescue_stats_var, style="Card.TLabel").grid(
            row=1, column=0, columnspan=4, sticky="w", pady=(10, 0)
        )
        self.rescue_current_var = tk.StringVar(value="")
        ttk.Label(
            actions, textvariable=self.rescue_current_var, style="CardMuted.TLabel", wraplength=1000
        ).grid(row=2, column=0, columnspan=4, sticky="w", pady=(2, 0))

        ttk.Label(
            actions,
            text="Hinweis: Die Sicherung erfolgt lesend. Bei Abbruch bleiben bereits übertragene "
            "Dateien erhalten und ein erneuter Lauf kann fortsetzen.",
            style="CardMuted.TLabel",
            wraplength=1000,
        ).grid(row=3, column=0, columnspan=4, sticky="w", pady=(6, 0))

    def _set_rescue_running(self, running: bool, success: bool = False) -> None:
        self.rescue_start_btn.configure(state="disabled" if running else "normal")
        self.rescue_stop_btn.configure(state="normal" if running else "disabled")
        if running:
            self.rescue_progress.configure(mode="indeterminate")
            self.rescue_progress.start(12)
        else:
            self.rescue_progress.stop()
            self.rescue_progress.configure(mode="determinate", value=100 if success else 0)

    def _start_rescue(self) -> None:
        device = self._require_device()
        if not device:
            return
        if self._task_running:
            messagebox.showinfo("Bitte warten", "Es läuft bereits eine Aufgabe.", parent=self)
            return
        dest_text = self.dest_var.get().strip()
        if not dest_text:
            messagebox.showwarning("Zielordner", "Bitte einen Zielordner wählen.", parent=self)
            return
        dest = Path(dest_text).expanduser()
        try:
            dest.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            messagebox.showerror("Zielordner", f"Ordner kann nicht erstellt werden:\n{exc}", parent=self)
            return
        categories = [key for key in CATEGORY_ORDER if self.category_vars[key].get()]
        if not categories and not any(
            [self.sms_var.get(), self.contacts_var.get(), self.calllog_var.get(), self.apklist_var.get()]
        ):
            messagebox.showwarning("Auswahl", "Bitte mindestens einen Bereich oder Export auswählen.", parent=self)
            return
        options = RescueOptions(
            dest=dest,
            categories=categories,
            skip_existing=self.skip_var.get(),
            checksums=self.checksum_var.get(),
            fallback=self.fallback_var.get(),
            export_sms=self.sms_var.get(),
            export_contacts=self.contacts_var.get(),
            export_calllog=self.calllog_var.get(),
            export_apk_list=self.apklist_var.get(),
            include_apks=self.apks_var.get(),
            hardware_report=self.report,
        )
        self.settings["dest"] = str(dest)
        self._save_settings()
        self.stop_event.clear()
        self._set_rescue_running(True)
        self.rescue_stats_var.set("Starte Datenrettung …")
        self.rescue_current_var.set("")
        self._set_status("Datenrettung läuft …")
        self._log(f"Datenrettung gestartet: {dest}", "muted")
        adb = self.adb
        runner = RescueRunner(
            adb,
            device.serial,
            options,
            logger=lambda message, level="info": self.queue.put(("log", message, level)),
            progress=lambda data: self.queue.put(("progress", data)),
            stop_event=self.stop_event,
        )

        def work():
            return runner.run()

        if not self._run_task("rescue", work, on_done=self._rescue_done, on_error=self._rescue_error):
            self._set_rescue_running(False)

    def _stop_rescue(self) -> None:
        self.stop_event.set()
        self.rescue_stop_btn.configure(state="disabled")
        self._log("Abbruch angefordert – warte auf die aktuelle Datei …", "warn")

    def _on_rescue_progress(self, data: dict) -> None:
        files = data.get("files", 0)
        size = human_size(data.get("bytes", 0))
        skipped = data.get("skipped", 0)
        errors = data.get("errors", 0)
        self.rescue_stats_var.set(
            f"{files} {plural(files, 'Datei', 'Dateien')} · {size} · {skipped} übersprungen · {errors} Fehler"
        )
        current = str(data.get("current") or "")
        phase = data.get("phase", "")
        if phase == "report":
            self.rescue_current_var.set("Berichte werden geschrieben …")
        elif phase == "export":
            self.rescue_current_var.set(f"Export: {data.get('category', '')}")
        elif current:
            self.rescue_current_var.set(current[-120:])

    def _rescue_done(self, result) -> None:
        self.last_rescue = result
        self._set_rescue_running(False, success=not result.stopped)
        self.rescue_stats_var.set(
            f"Fertig: {result.files} {plural(result.files, 'Datei', 'Dateien')} · {human_size(result.bytes)}"
            + (f" · {result.skipped} übersprungen" if result.skipped else "")
            + (f" · {len(result.errors)} Fehler" if result.errors else "")
        )
        self.rescue_current_var.set(result.dest)
        self._set_status("Datenrettung abgebrochen" if result.stopped else "Datenrettung abgeschlossen")
        self.rescue_open_btn.configure(state="normal" if result.reports.get("html") else "disabled")
        for label, path in result.reports.items():
            self._add_report(f"Rettungsbericht ({label})", path)
        for label, path in result.exports.items():
            self._add_report(f"Export: {label}", path)
        self._log(f"Datenrettung beendet: {result.files} Dateien, {human_size(result.bytes)}", "ok")
        if result.stopped:
            message = "Die Sicherung wurde abgebrochen.\nBereits übertragene Dateien sind vollständig nutzbar."
        else:
            message = (
                f"{result.files} {plural(result.files, 'Datei', 'Dateien')} wurden gesichert "
                f"({human_size(result.bytes)}).\n"
                f"Ziel: {result.dest}"
            )
        if result.errors:
            message += f"\n\n{len(result.errors)} Dateien konnten nicht gelesen werden. Details stehen im Bericht."
        if self._ask_yes_no("Datenrettung", message + "\n\nBericht jetzt öffnen?"):
            self._open_rescue_report()

    def _rescue_error(self, exc) -> None:
        self._set_rescue_running(False)
        self.rescue_stats_var.set(f"Fehler: {exc}")
        self._log(f"Datenrettung fehlgeschlagen: {exc}", "error")
        messagebox.showerror("Datenrettung fehlgeschlagen", str(exc), parent=self)

    def _open_rescue_report(self) -> None:
        if self.last_rescue and self.last_rescue.reports.get("html"):
            self._open_path(self.last_rescue.reports["html"])
        elif self.last_rescue and self.last_rescue.dest:
            self._open_path(self.last_rescue.dest)
