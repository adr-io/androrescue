"""Berichte-Tab: gespeicherte Berichte und Exporte öffnen."""

from __future__ import annotations

from pathlib import Path
from tkinter import messagebox, ttk
import tkinter as tk

from ..i18n import tr
from ..util import open_path


class ReportsMixin:
    def _build_reports_tab(self) -> None:
        tab = self.tab_reports
        tab.columnconfigure(0, weight=1)
        tab.rowconfigure(1, weight=1)

        toolbar = ttk.Frame(tab, style="Card.TFrame", padding=12)
        toolbar.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        ttk.Button(toolbar, text=tr("Ausgewählten Bericht öffnen"), style="Accent.TButton", command=self._open_selected_report).pack(
            side="left"
        )
        ttk.Button(toolbar, text=tr("Ordner öffnen"), command=self._open_report_folder).pack(side="left", padx=8)
        ttk.Button(toolbar, text=tr("Liste leeren"), command=self._clear_reports).pack(side="left")
        ttk.Button(
            toolbar,
            text=tr("Zielordner öffnen"),
            command=self._open_rescue_folder,
        ).pack(side="right")

        frame = ttk.Frame(tab, style="Card.TFrame", padding=6)
        frame.grid(row=1, column=0, sticky="nsew")
        frame.rowconfigure(0, weight=1)
        frame.columnconfigure(0, weight=1)
        self.reports_tree = ttk.Treeview(frame, columns=("title", "path"), show="headings", selectmode="browse")
        self.reports_tree.heading("title", text=tr("Bericht"))
        self.reports_tree.heading("path", text=tr("Pfad"))
        self.reports_tree.column("title", width=260, stretch=False)
        self.reports_tree.column("path", width=720, stretch=True)
        scroll = ttk.Scrollbar(frame, orient="vertical", command=self.reports_tree.yview)
        self.reports_tree.configure(yscrollcommand=scroll.set)
        self.reports_tree.grid(row=0, column=0, sticky="nsew")
        scroll.grid(row=0, column=1, sticky="ns")
        self.reports_tree.bind("<Double-1>", lambda _event: self._open_selected_report())

        ttk.Label(
            tab,
            text=tr(
                "Hier erscheinen Berichte, Screenshots und Diagnosedateien dieser Sitzung. "
                "Die Dateien bleiben unabhängig von AndroRescue erhalten."
            ),
            style="Muted.TLabel",
        ).grid(row=2, column=0, sticky="w", pady=(8, 0))

    def _selected_report(self) -> str | None:
        selection = self.reports_tree.selection()
        if not selection:
            return None
        return self.report_paths.get(selection[0])

    def _open_selected_report(self) -> None:
        path = self._selected_report()
        if not path:
            messagebox.showinfo(tr("Berichte"), tr("Bitte zuerst einen Bericht auswählen."), parent=self)
            return
        self._open_path(path)

    def _open_report_folder(self) -> None:
        path = self._selected_report()
        if not path:
            messagebox.showinfo(tr("Berichte"), tr("Bitte zuerst einen Bericht auswählen."), parent=self)
            return
        self._open_path(str(Path(path).parent))

    def _open_rescue_folder(self) -> None:
        if self.last_rescue and self.last_rescue.dest:
            self._open_path(self.last_rescue.dest)
            return
        dest = self.dest_var.get().strip() if hasattr(self, "dest_var") else ""
        if dest and Path(dest).exists():
            self._open_path(dest)
        else:
            messagebox.showinfo(tr("Zielordner"), tr("Es wurde noch keine Sicherung erstellt."), parent=self)

    def _clear_reports(self) -> None:
        self.reports_tree.delete(*self.reports_tree.get_children())
        self.report_paths.clear()
