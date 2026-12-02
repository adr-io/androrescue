"""Übersichts-Tab mit Schnellinformationen und Schnellaktionen."""

from __future__ import annotations

from pathlib import Path
from tkinter import ttk
import tkinter as tk

from ..info import quick_info
from ..util import human_size, now_stamp
from .theme import CARD, MUTED, set_text


class OverviewMixin:
    def _build_overview_tab(self) -> None:
        tab = self.tab_overview
        tab.columnconfigure(0, weight=3)
        tab.columnconfigure(1, weight=2)
        tab.rowconfigure(0, weight=1)

        left = ttk.Frame(tab, style="Card.TFrame", padding=12)
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 10))
        left.rowconfigure(1, weight=1)
        left.columnconfigure(0, weight=1)
        header = ttk.Frame(left, style="Card.TFrame")
        header.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        ttk.Label(header, text="Geräteübersicht", style="CardTitle.TLabel").pack(side="left")
        ttk.Button(header, text="Aktualisieren", command=self._refresh_quick_info).pack(side="right")

        tree_frame = ttk.Frame(left, style="Card.TFrame")
        tree_frame.grid(row=1, column=0, sticky="nsew")
        tree_frame.rowconfigure(0, weight=1)
        tree_frame.columnconfigure(0, weight=1)
        self.overview_tree = ttk.Treeview(
            tree_frame,
            columns=("prop", "value"),
            show="headings",
            selectmode="browse",
        )
        self.overview_tree.heading("prop", text="Eigenschaft")
        self.overview_tree.heading("value", text="Wert")
        self.overview_tree.column("prop", width=165, stretch=False)
        self.overview_tree.column("value", width=380, stretch=True)
        scroll = ttk.Scrollbar(tree_frame, orient="vertical", command=self.overview_tree.yview)
        self.overview_tree.configure(yscrollcommand=scroll.set)
        self.overview_tree.grid(row=0, column=0, sticky="nsew")
        scroll.grid(row=0, column=1, sticky="ns")
        self.overview_tree.tag_configure("odd", background="#0f1a2f")
        self.overview_tree.tag_configure("even", background=CARD)
        self.overview_tree.tag_configure("warn", foreground="#fbbf24", background=CARD)

        right = ttk.Frame(tab)
        right.grid(row=0, column=1, sticky="nsew")
        right.columnconfigure(0, weight=1)
        right.rowconfigure(1, weight=1)

        actions = ttk.Frame(right, style="Card.TFrame", padding=12)
        actions.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        ttk.Label(actions, text="Schnellaktionen", style="CardTitle.TLabel").pack(anchor="w", pady=(0, 8))
        ttk.Button(actions, text="Hardware-Check starten", style="Accent.TButton", command=self._overview_start_check).pack(
            fill="x", pady=3
        )
        ttk.Button(actions, text="Datenrettung öffnen", command=lambda: self.notebook.select(self.tab_rescue)).pack(
            fill="x", pady=3
        )
        ttk.Button(actions, text="Screenshot speichern", command=self._screenshot).pack(fill="x", pady=3)
        ttk.Button(actions, text="Bildschirm spiegeln (scrcpy)", command=self._scrcpy).pack(fill="x", pady=3)
        ttk.Button(actions, text="Hilfe & Anleitung", command=self._show_help).pack(fill="x", pady=3)

        help_card = ttk.Frame(right, style="Card.TFrame", padding=12)
        help_card.grid(row=1, column=0, sticky="nsew")
        help_card.rowconfigure(1, weight=1)
        help_card.columnconfigure(0, weight=1)
        ttk.Label(help_card, text="Nächste Schritte", style="CardTitle.TLabel").grid(
            row=0, column=0, columnspan=2, sticky="w"
        )
        self.help_text = tk.Text(
            help_card,
            wrap="word",
            bg=CARD,
            fg=MUTED,
            relief="flat",
            padx=8,
            pady=6,
            font=(self.family, 10),
            height=14,
            highlightthickness=0,
            state="disabled",
        )
        help_scroll = ttk.Scrollbar(help_card, orient="vertical", command=self.help_text.yview)
        self.help_text.configure(yscrollcommand=help_scroll.set)
        self.help_text.grid(row=1, column=0, sticky="nsew", pady=(8, 0))
        help_scroll.grid(row=1, column=1, sticky="ns", pady=(8, 0))
        set_text(
            self.help_text,
            "Noch kein Gerät geladen.\n\n"
            "Schließe ein Android-Gerät per USB an, aktiviere USB-Debugging und bestätige "
            "die Autorisierung. Danach erscheinen hier Modell, Akku, Speicher und Systemstatus.",
        )

    def _overview_start_check(self) -> None:
        self.notebook.select(self.tab_check)
        self.start_check()

    def _clear_overview(self) -> None:
        if hasattr(self, "overview_tree"):
            self.overview_tree.delete(*self.overview_tree.get_children())

    def _refresh_quick_info(self) -> None:
        if self._quick_loading or not self.adb or not self.device or not self.device.ready:
            return
        self._quick_loading = True
        self._set_status("Lese Geräteinformationen …")
        adb = self.adb
        serial = self.device.serial

        def work():
            return serial, quick_info(adb, serial)

        self._run_task("quickinfo", work, on_done=self._show_quick_info, on_error=self._quick_error, busy=False)

    def _show_quick_info(self, payload) -> None:
        self._quick_loading = False
        serial, info = payload
        if not self.device or self.device.serial != serial:
            return
        self.quick = info
        self.overview_tree.delete(*self.overview_tree.get_children())
        rows = [
            ("Modell", info.get("model")),
            ("Gerät", info.get("device")),
            ("Android", info.get("android")),
            ("Build", info.get("build")),
            ("Sicherheitspatch", info.get("security_patch")),
            ("Seriennummer", info.get("serial")),
            ("Speicher", info.get("storage")),
            ("RAM", info.get("ram")),
            ("Akku", info.get("battery")),
            ("Akkutemperatur", info.get("battery_temp")),
            ("Akku-Zustand", info.get("battery_health")),
            ("Display", f"{info.get('resolution') or '–'} · {info.get('density') or '–'} dpi"),
            ("Laufzeit", info.get("uptime")),
            ("Bootloader", info.get("bootloader")),
            ("Aktualisiert", info.get("updated")),
        ]
        for index, (label, value) in enumerate(rows):
            self.overview_tree.insert(
                "",
                "end",
                values=(label, value or "–"),
                tags=("odd" if index % 2 else "even",),
            )
        self._set_status(f"{info.get('model', 'Gerät')} · {info.get('android', '')}")
        self._log(
            f"Gerät: {info.get('model')} · Android {info.get('android')} · Akku {info.get('battery') or '?'}",
            "muted",
        )

    def _quick_error(self, exc) -> None:
        self._quick_loading = False
        self._set_status("Geräteinformationen nicht lesbar")
        self._log(f"Geräteinformationen: {exc}", "warn")

    def _screenshot(self) -> None:
        device = self._require_device()
        if not device:
            return
        folder = Path.home() / "AndroRescue" / "Screenshots"
        folder.mkdir(parents=True, exist_ok=True)
        target = folder / f"screenshot_{now_stamp()}.png"
        self._set_status("Screenshot wird erstellt …")
        adb = self.adb

        def work():
            return adb.exec_out_to_file(device.serial, "screencap -p", target, timeout=90)

        def done(size) -> None:
            self._log(f"Screenshot gespeichert: {target} ({human_size(size)})", "ok")
            self._add_report("Screenshot", str(target))
            self._set_status("Screenshot gespeichert")
            if size < 2048:
                self._log(
                    "Screenshot ist sehr klein – bei gesperrtem Bildschirm blockiert Android oft die Aufnahme.",
                    "warn",
                )
            if self._ask_yes_no("Screenshot", f"Screenshot ansehen?\n{target}"):
                self._open_path(str(target))

        self._run_task("screenshot", work, on_done=done)
