"""Hardware-Check-Tab."""

from __future__ import annotations

import json
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
import tkinter as tk

from ..i18n import tr, tr_plural
from ..info import HardwareChecker, STATUS_LABELS, STATUS_SYMBOLS
from ..report import hardware_json, hardware_report_html, write_text
from ..util import now_stamp, safe_component
from .theme import ACCENT, AMBER, BLUE, CARD, MUTED, RED


class CheckMixin:
    def _build_check_tab(self) -> None:
        tab = self.tab_check
        tab.columnconfigure(0, weight=1)
        tab.rowconfigure(1, weight=1)

        toolbar = ttk.Frame(tab, style="Card.TFrame", padding=12)
        toolbar.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        self.check_start_btn = ttk.Button(
            toolbar, text=tr("Hardware-Check starten"), style="Accent.TButton", command=self.start_check
        )
        self.check_start_btn.pack(side="left")
        self.check_html_btn = ttk.Button(
            toolbar, text=tr("HTML speichern"), command=self._save_check_html, state="disabled"
        )
        self.check_html_btn.pack(side="left", padx=8)
        self.check_json_btn = ttk.Button(
            toolbar, text=tr("JSON speichern"), command=self._save_check_json, state="disabled"
        )
        self.check_json_btn.pack(side="left")
        self.check_open_btn = ttk.Button(
            toolbar, text=tr("Im Browser öffnen"), command=self._open_check_html, state="disabled"
        )
        self.check_open_btn.pack(side="left", padx=8)
        self.check_summary_var = tk.StringVar(value=tr("Noch kein Check durchgeführt."))
        ttk.Label(toolbar, textvariable=self.check_summary_var, style="CardMuted.TLabel").pack(
            side="left", padx=(16, 0)
        )

        paned = ttk.Panedwindow(tab, orient="vertical")
        paned.grid(row=1, column=0, sticky="nsew")
        upper = ttk.Frame(paned, style="Card.TFrame", padding=6)
        upper.rowconfigure(0, weight=1)
        upper.columnconfigure(0, weight=1)
        lower = ttk.Frame(paned, style="Card.TFrame", padding=10)
        lower.rowconfigure(1, weight=1)
        lower.columnconfigure(0, weight=1)
        paned.add(upper, weight=4)
        paned.add(lower, weight=1)

        self.check_tree = ttk.Treeview(
            upper,
            columns=("group", "title", "value", "status"),
            show="headings",
            selectmode="browse",
        )
        self.check_tree.heading("group", text=tr("Bereich"))
        self.check_tree.heading("title", text=tr("Prüfung"))
        self.check_tree.heading("value", text=tr("Wert"))
        self.check_tree.heading("status", text=tr("Status"))
        self.check_tree.column("group", width=150, stretch=False)
        self.check_tree.column("title", width=250, stretch=False)
        self.check_tree.column("value", width=430, stretch=True)
        self.check_tree.column("status", width=95, stretch=False)
        scroll = ttk.Scrollbar(upper, orient="vertical", command=self.check_tree.yview)
        self.check_tree.configure(yscrollcommand=scroll.set)
        self.check_tree.grid(row=0, column=0, sticky="nsew")
        scroll.grid(row=0, column=1, sticky="ns")
        self.check_tree.tag_configure("ok", foreground=ACCENT, background=CARD)
        self.check_tree.tag_configure("warn", foreground=AMBER, background=CARD)
        self.check_tree.tag_configure("fail", foreground=RED, background=CARD)
        self.check_tree.tag_configure("info", foreground=BLUE, background=CARD)
        self.check_tree.bind("<<TreeviewSelect>>", self._check_selected)

        ttk.Label(lower, text=tr("Details"), style="CardTitle.TLabel").grid(row=0, column=0, sticky="w")
        self.check_detail = tk.Text(
            lower,
            height=4,
            wrap="word",
            bg=CARD,
            fg=MUTED,
            relief="flat",
            padx=6,
            pady=5,
            font=(self.family, 9),
            state="disabled",
            highlightthickness=0,
        )
        self.check_detail.grid(row=1, column=0, sticky="nsew", pady=(4, 0))
        self._detail_map: dict[str, str] = {}
        if self.report is not None:
            self._render_report(self.report)

    def start_check(self) -> None:
        device = self._require_device()
        if not device:
            return
        if self._task_running:
            messagebox.showinfo(tr("Bitte warten"), tr("Es läuft bereits eine Aufgabe."), parent=self)
            return
        self.notebook.select(self.tab_check)
        self.check_tree.delete(*self.check_tree.get_children())
        self._detail_map.clear()
        self.check_summary_var.set(tr("Hardware-Check läuft …"))
        self._set_status(tr("Hardware-Check läuft …"))
        self._log(tr("Hardware-Check für {model} gestartet.", model=device.display_model), "muted")
        adb = self.adb
        serial = device.serial

        def work():
            checker = HardwareChecker(
                adb,
                serial,
                progress=lambda text: self.queue.put(("check_progress", text)),
            )
            return checker.collect()

        self._run_task("hardware_check", work, on_done=self._check_done, on_error=self._check_error)

    def _check_progress(self, text: str) -> None:
        self.check_summary_var.set(text)
        self._set_status(tr("Hardware-Check: {text}", text=text))

    @staticmethod
    def _count_text(word_key: str, plural_key: str, count: int) -> str:
        return f"{count} {tr_plural(count, word_key, plural_key)}"

    def _check_done(self, report) -> None:
        self.report = report
        self._render_report(report)
        counts = report.counts()
        self._set_status(tr("Hardware-Check: {verdict}", verdict=report.verdict))
        self._log(
            tr(
                "Hardware-Check fertig: {verdict} ({ok} OK, {warn}, {fail}).",
                verdict=report.verdict,
                ok=counts["ok"],
                warn=self._count_text("Hinweis", "Hinweise", counts["warn"]),
                fail=tr("{n} Fehler", n=counts["fail"]),
            ),
            "ok" if report.verdict_status == "ok" else "warn",
        )

    def _render_report(self, report) -> None:
        """Zeigt einen Bericht an (auch nach einem Sprachwechsel)."""
        self.check_tree.delete(*self.check_tree.get_children())
        self._detail_map.clear()
        for check in report.checks:
            symbol = STATUS_SYMBOLS.get(check.status, "i")
            label = f"{symbol} {tr(STATUS_LABELS.get(check.status, check.status))}"
            item = self.check_tree.insert(
                "",
                "end",
                values=(check.group, check.title, check.value, label),
                tags=(check.status,),
            )
            self._detail_map[item] = check.detail or f"{check.group} · {check.title}: {check.value}"
        counts = report.counts()
        summary = " · ".join(
            (
                f"{counts['ok']} OK",
                self._count_text("Hinweis", "Hinweise", counts["warn"]),
                tr("{n} Fehler", n=counts["fail"]),
                self._count_text("Info", "Infos", counts["info"]),
            )
        )
        self.check_summary_var.set(f"{summary} → {report.verdict}")
        for button in (self.check_html_btn, self.check_json_btn, self.check_open_btn):
            button.configure(state="normal")
        children = self.check_tree.get_children()
        if children:
            self.check_tree.selection_set(children[0])
            self._check_selected()

    def _check_error(self, exc) -> None:
        self.check_summary_var.set(tr("Fehler: {exc}", exc=exc))
        self._set_status(tr("Hardware-Check fehlgeschlagen"))
        self._log(tr("Hardware-Check fehlgeschlagen: {exc}", exc=exc), "error")
        messagebox.showerror(tr("Hardware-Check"), str(exc), parent=self)

    def _check_selected(self, _event=None) -> None:
        selection = self.check_tree.selection()
        if not selection:
            return
        item = selection[0]
        values = self.check_tree.item(item, "values")
        detail = self._detail_map.get(item, "")
        header = " · ".join(str(value) for value in values[:3])
        text = header + ("\n\n" + detail if detail else "")
        self.check_detail.configure(state="normal")
        self.check_detail.delete("1.0", "end")
        self.check_detail.insert("1.0", text)
        self.check_detail.configure(state="disabled")

    def _default_report_path(self, suffix: str) -> Path:
        folder = Path.home() / "AndroRescue" / "Berichte"
        folder.mkdir(parents=True, exist_ok=True)
        model = safe_component(self.report.model if self.report else "android", max_length=30)
        return folder / f"hardware_{model}_{now_stamp()}.{suffix}"

    def _save_check_html(self, open_after: bool = False) -> None:
        if not self.report:
            messagebox.showinfo(tr("Hardware-Check"), tr("Bitte zuerst einen Hardware-Check durchführen."), parent=self)
            return
        path = filedialog.asksaveasfilename(
            parent=self,
            title=tr("HTML-Bericht speichern"),
            defaultextension=".html",
            initialfile=self._default_report_path("html").name,
            initialdir=str(self._default_report_path("html").parent),
            filetypes=[("HTML", "*.html"), (tr("Alle Dateien"), "*")],
        )
        if not path:
            return
        try:
            write_text(path, hardware_report_html(self.report))
        except OSError as exc:
            messagebox.showerror(tr("Speichern"), str(exc), parent=self)
            return
        self.check_html_path = path
        self._add_report(tr("Hardware-Check (HTML)"), path)
        self._log(tr("Hardware-Bericht gespeichert: {path}", path=path), "ok")
        if open_after or self._ask_yes_no(tr("Bericht"), tr("HTML-Bericht jetzt öffnen?")):
            self._open_path(path)

    def _save_check_json(self) -> None:
        if not self.report:
            messagebox.showinfo(tr("Hardware-Check"), tr("Bitte zuerst einen Hardware-Check durchführen."), parent=self)
            return
        path = filedialog.asksaveasfilename(
            parent=self,
            title=tr("JSON-Bericht speichern"),
            defaultextension=".json",
            initialfile=self._default_report_path("json").name,
            initialdir=str(self._default_report_path("json").parent),
            filetypes=[("JSON", "*.json"), (tr("Alle Dateien"), "*")],
        )
        if not path:
            return
        try:
            write_text(path, json.dumps(hardware_json(self.report), indent=2, ensure_ascii=False))
        except OSError as exc:
            messagebox.showerror(tr("Speichern"), str(exc), parent=self)
            return
        self._add_report(tr("Hardware-Check (JSON)"), path)
        self._log(tr("Hardware-JSON gespeichert: {path}", path=path), "ok")
        if self._ask_yes_no(tr("Bericht"), tr("JSON-Datei im Texteditor öffnen?")):
            self._open_path(path)

    def _open_check_html(self) -> None:
        path = getattr(self, "check_html_path", "")
        if path and Path(path).is_file():
            self._open_path(path)
        elif self.report:
            self._save_check_html(open_after=True)
        else:
            messagebox.showinfo(tr("Hardware-Check"), tr("Bitte zuerst einen Hardware-Check durchführen."), parent=self)
