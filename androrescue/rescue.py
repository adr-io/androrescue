"""Datenrettung: Medien, App-Daten, SMS/Kontakte/Anrufliste – sicher und wiederaufsetzbar."""

from __future__ import annotations

import csv
import hashlib
import json
import os
import posixpath
import re
import tarfile
import threading
import time
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path, PurePosixPath

from .adb import Adb, AdbError, DeviceError, OperationCancelled
from .i18n import tr, tr_plural
from .info import HardwareReport
from .parsers import (
    call_type_label,
    parse_content_rows,
    parse_packages_with_paths,
    sms_type_label,
)
from .util import (
    datetime_from_ms,
    free_space,
    human_size,
    iso_now,
    now_stamp,
    safe_component,
    safe_relpath,
    sh_quote,
)


@dataclass(frozen=True)
class Category:
    key: str
    label: str
    paths: tuple[str, ...]
    description: str = ""
    default: bool = False
    restricted: bool = False


CATEGORY_ORDER = [
    "dcim",
    "pictures",
    "screenshots",
    "downloads",
    "documents",
    "music",
    "movies",
    "whatsapp",
    "telegram",
    "signal",
    "recordings",
    "android_media",
    "appdata",
    "obb",
    "extsd",
]

CATEGORIES: dict[str, Category] = {
    "dcim": Category("dcim", "Kamera (DCIM)", ("/sdcard/DCIM",), "Fotos und Videos der Kamera", True),
    "pictures": Category("pictures", "Bilder", ("/sdcard/Pictures",), "Screenshots, Downloads, Alben", True),
    "screenshots": Category(
        "screenshots",
        "Screenshots",
        ("/sdcard/Pictures/Screenshots", "/sdcard/DCIM/Screenshots"),
        "Nur Screenshots (falls nicht schon enthalten)",
        False,
    ),
    "downloads": Category(
        "downloads",
        "Downloads",
        ("/sdcard/Download", "/sdcard/Downloads"),
        "Heruntergeladene Dateien",
        True,
    ),
    "documents": Category(
        "documents",
        "Dokumente",
        ("/sdcard/Documents", "/sdcard/Dokumente"),
        "PDFs, Office-Dateien usw.",
        True,
    ),
    "music": Category("music", "Musik", ("/sdcard/Music",), "Audiodateien", False),
    "movies": Category("movies", "Videos", ("/sdcard/Movies",), "Filme und Videos", False),
    "whatsapp": Category(
        "whatsapp",
        "WhatsApp",
        ("/sdcard/Android/media/com.whatsapp/WhatsApp", "/sdcard/WhatsApp"),
        "Medien, Datenbanken (msgstore) und Backups",
        True,
    ),
    "telegram": Category(
        "telegram",
        "Telegram",
        ("/sdcard/Telegram", "/sdcard/Android/media/org.telegram.messenger"),
        "Telegram-Downloads und Medien",
        False,
    ),
    "signal": Category(
        "signal",
        "Signal",
        ("/sdcard/Signal", "/sdcard/Android/media/org.thoughtcrime.securesms"),
        "Signal-Anhänge (Nachrichten-DB ist verschlüsselt)",
        False,
    ),
    "recordings": Category(
        "recordings",
        "Aufnahmen",
        (
            "/sdcard/Recordings",
            "/sdcard/SoundRecorder",
            "/sdcard/MIUI/sound_recorder",
            "/sdcard/Record",
        ),
        "Sprachmemos und Diktate",
        True,
    ),
    "android_media": Category(
        "android_media",
        "Android/media (alle Apps)",
        ("/sdcard/Android/media",),
        "Medien vieler Apps (kann sehr groß sein)",
        False,
    ),
    "appdata": Category(
        "appdata",
        "Android/data (App-Daten)",
        ("/sdcard/Android/data",),
        "Nur eingeschränkt lesbar (Android 11+)",
        False,
        restricted=True,
    ),
    "obb": Category("obb", "Android/obb", ("/sdcard/Android/obb",), "Spiel- und App-Erweiterungen", False),
    "extsd": Category(
        "extsd",
        "Externe SD-Karte",
        (),
        "Alle Dateien einer eingelegten microSD",
        False,
    ),
}

DEFAULT_CATEGORIES = [key for key in CATEGORY_ORDER if CATEGORIES[key].default]


@dataclass
class RescueOptions:
    dest: Path
    categories: list[str] = field(default_factory=lambda: list(DEFAULT_CATEGORIES))
    skip_existing: bool = True
    checksums: bool = True
    fallback: bool = True
    export_sms: bool = True
    export_contacts: bool = True
    export_calllog: bool = True
    export_apk_list: bool = True
    include_apks: bool = False
    hardware_report: HardwareReport | None = None


@dataclass
class RescueResult:
    started: str = field(default_factory=iso_now)
    finished: str = ""
    dest: str = ""
    device: dict[str, str] = field(default_factory=dict)
    files: int = 0
    bytes: int = 0
    skipped: int = 0
    errors: list[dict[str, str]] = field(default_factory=list)
    categories: dict[str, dict] = field(default_factory=dict)
    exports: dict[str, str] = field(default_factory=dict)
    reports: dict[str, str] = field(default_factory=dict)
    logs: list[str] = field(default_factory=list)
    stopped: bool = False

    def as_dict(self) -> dict:
        return {
            "started": self.started,
            "finished": self.finished,
            "dest": self.dest,
            "device": self.device,
            "files": self.files,
            "bytes": self.bytes,
            "skipped": self.skipped,
            "errors": self.errors,
            "categories": self.categories,
            "exports": self.exports,
            "reports": self.reports,
            "stopped": self.stopped,
        }


class RescueRunner:
    def __init__(
        self,
        adb: Adb,
        serial: str,
        options: RescueOptions,
        logger=None,
        progress=None,
        stop_event: threading.Event | None = None,
    ):
        self.adb = adb
        self.serial = serial
        self.options = options
        self.logger = logger
        self.progress = progress
        self.stop_event = stop_event or threading.Event()
        self.result = RescueResult()
        self.cancelled = False
        self._manifest = None
        self._log_file = None
        self._error_file = None
        self._last_progress = 0.0
        self._manifest_counter = 0
        self.model = tr("Android-Gerät")

    # ------------------------------------------------------------------ Ausgabe
    def _log(self, message: str, level: str = "info") -> None:
        stamp = datetime.now().strftime("%H:%M:%S")
        line = f"[{stamp}] {message}"
        self.result.logs.append(line)
        if self._log_file:
            try:
                self._log_file.write(line + "\n")
                self._log_file.flush()
            except (OSError, ValueError):
                pass
        if self.logger:
            try:
                self.logger(message, level)
            except TypeError:
                self.logger(message)
            except Exception:
                pass

    def _error(self, remote: str, message: str, category: str = "") -> None:
        entry = {"path": remote, "error": message, "category": category}
        if len(self.result.errors) < 5000:
            self.result.errors.append(entry)
        if self._error_file:
            try:
                self._error_file.write(f"{category}\t{remote}\t{message}\n")
                self._error_file.flush()
            except OSError:
                pass
        self._log(tr("Fehler: {remote} – {message}", remote=remote, message=message), "error")

    def _emit(self, phase: str, category: str = "", current: str = "", force: bool = False) -> None:
        now = time.monotonic()
        if not force and now - self._last_progress < 0.25:
            return
        self._last_progress = now
        if self.progress:
            try:
                self.progress(
                    {
                        "phase": phase,
                        "category": category,
                        "current": current,
                        "files": self.result.files,
                        "bytes": self.result.bytes,
                        "skipped": self.result.skipped,
                        "errors": len(self.result.errors),
                    }
                )
            except Exception:
                pass

    # --------------------------------------------------------------------- Lauf
    def run(self) -> RescueResult:
        self.result.started = iso_now()
        self._log(tr("Starte Datenrettung …"))
        self.adb.ensure_ready(self.serial)
        props = self.adb.props(self.serial)
        manufacturer = props.get("ro.product.manufacturer", "").strip()
        model = props.get("ro.product.model", "").strip()
        self.model = " ".join(part for part in (manufacturer, model) if part) or tr("Android-Gerät")

        base = Path(self.options.dest).expanduser()
        base.mkdir(parents=True, exist_ok=True)
        folder = f"AndroRescue_{now_stamp()}_{safe_component(self.model, max_length=40)}_{safe_component(self.serial, max_length=24)}"
        dest = base / folder
        suffix = 2
        while dest.exists():
            dest = base / f"{folder}_{suffix}"
            suffix += 1
        dest.mkdir(parents=True)
        self.result.dest = str(dest)
        self.result.device = {
            "model": self.model,
            "model_raw": model,
            "manufacturer": manufacturer,
            "serial": props.get("ro.serialno", self.serial),
            "adb_serial": self.serial,
            "android": props.get("ro.build.version.release", ""),
            "sdk": props.get("ro.build.version.sdk", ""),
            "build": props.get("ro.build.display.id", ""),
            "fingerprint": props.get("ro.build.fingerprint", ""),
            "security_patch": props.get("ro.build.version.security_patch", ""),
            "abi": props.get("ro.product.cpu.abi", ""),
            "soc": props.get("ro.soc.model", props.get("ro.board.platform", "")),
        }

        (dest / "meta").mkdir(exist_ok=True)
        (dest / "exports").mkdir(exist_ok=True)
        (dest / "apks").mkdir(exist_ok=True)
        with open(dest / "meta" / "device.json", "w", encoding="utf-8") as handle:
            json.dump(self.result.device, handle, indent=2, ensure_ascii=False)
        with open(dest / "meta" / "options.json", "w", encoding="utf-8") as handle:
            json.dump(
                {
                    "categories": self.options.categories,
                    "skip_existing": self.options.skip_existing,
                    "checksums": self.options.checksums,
                    "fallback": self.options.fallback,
                    "export_sms": self.options.export_sms,
                    "export_contacts": self.options.export_contacts,
                    "export_calllog": self.options.export_calllog,
                    "include_apks": self.options.include_apks,
                },
                handle,
                indent=2,
                ensure_ascii=False,
            )

        self._log_file = open(dest / "androrescue.log", "w", encoding="utf-8")
        self._error_file = open(dest / "errors.log", "w", encoding="utf-8")
        self._manifest = open(dest / "manifest.jsonl", "w", encoding="utf-8")

        free = free_space(dest)
        if free and free < 100 * 1024 * 1024:
            raise DeviceError(
                tr(
                    "Zu wenig freier Speicher am Zielort ({size}). Bitte anderes Laufwerk wählen.",
                    size=human_size(free),
                )
            )
        if free and free < 1024**3:
            self._log(
                tr("Warnung: Nur {size} frei. Große Sicherungen können fehlschlagen.", size=human_size(free)),
                "warn",
            )
        self._log(tr("Zielordner: {dest}", dest=dest))
        self._log(tr("Gerät: {model} ({serial})", model=self.model, serial=self.serial))

        try:
            self._export_data(dest)
            jobs = self._build_jobs()
            if not jobs:
                self._log(
                    tr("Keine passenden Datenordner gefunden – es werden nur Exporte erstellt."), "warn"
                )
            for job in jobs:
                if self.cancelled or self.stop_event.is_set():
                    break
                self._process_job(job)
            if self.stop_event.is_set():
                self.cancelled = True
                self.result.stopped = True
                self._log(tr("Vorgang abgebrochen – bereits gesicherte Dateien bleiben erhalten."), "warn")
            self._write_reports(dest)
        except OperationCancelled:
            self.cancelled = True
            self.result.stopped = True
            self._log(tr("Vorgang abgebrochen."), "warn")
            self._write_reports(dest)
        except Exception as exc:  # noqa: BLE001 - Abschlussbericht soll trotzdem entstehen
            self._log(tr("Unerwarteter Fehler: {exc}", exc=exc), "error")
            self._write_reports(dest)
            raise
        else:
            self._log(
                tr(
                    "Fertig: {n} {unit}, {size}",
                    n=self.result.files,
                    unit=tr_plural(self.result.files, "Datei", "Dateien"),
                    size=human_size(self.result.bytes),
                )
                + (tr(", {n} übersprungen", n=self.result.skipped) if self.result.skipped else "")
                + (tr(", {n} Fehler", n=len(self.result.errors)) if self.result.errors else ""),
                "ok",
            )
        finally:
            self.result.finished = iso_now()
            for handle in (self._manifest, self._log_file, self._error_file):
                try:
                    if handle:
                        handle.close()
                except OSError:
                    pass
        return self.result

    # ------------------------------------------------------------------ Exporte
    def _query(self, uri: str, projection: str, sort: str | None = None, timeout: float = 45.0) -> str:
        command = f"content query --uri {sh_quote(uri)} --projection {projection}"
        if sort:
            command += f" --sort {sh_quote(sort)}"
        result = self.adb.shell(self.serial, command, timeout=timeout)
        return result.stdout

    def _export_data(self, dest: Path) -> None:
        if self.options.export_sms:
            self._export_sms(dest)
        if self.options.export_contacts:
            self._export_contacts(dest)
        if self.options.export_calllog:
            self._export_calllog(dest)
        if self.options.export_apk_list or self.options.include_apks:
            self._export_apks(dest)

    def _write_csv(self, path: Path, header: list[str], rows: list[list[str]]) -> Path:
        with open(path, "w", encoding="utf-8-sig", newline="") as handle:
            writer = csv.writer(handle, lineterminator="\r\n")
            writer.writerow(header)
            writer.writerows(rows)
        return path

    def _export_sms(self, dest: Path) -> None:
        self._log(tr("Exportiere SMS/MMS-Nachrichten …"))
        self._emit("export", "SMS", force=True)
        try:
            raw = self._query(
                "content://sms",
                "_id:address:date:type:read:body",
                sort="date ASC",
            )
        except AdbError as exc:
            self._error("content://sms", str(exc), "SMS")
            return
        if "error" in raw.lower() and "row:" not in raw.lower():
            self._error("content://sms", raw.strip()[:300] or tr("Provider nicht lesbar"), "SMS")
            return
        rows_raw = parse_content_rows(raw, ["_id", "address", "date", "type", "read", "body"])
        rows = [
            [
                row.get("_id", ""),
                row.get("address", ""),
                datetime_from_ms(row.get("date")),
                sms_type_label(row.get("type")),
                tr("ja") if row.get("read", "") in {"1", "true"} else tr("nein"),
                row.get("body", ""),
            ]
            for row in rows_raw
        ]
        path = self._write_csv(
            dest / "exports" / "sms.csv",
            [tr("ID"), tr("Nummer"), tr("Datum"), tr("Richtung"), tr("Gelesen"), tr("Text")],
            rows,
        )
        self.result.exports["sms"] = str(path)
        self._log(tr("{n} SMS/MMS exportiert.", n=len(rows)), "ok")

    def _export_contacts(self, dest: Path) -> None:
        self._log(tr("Exportiere Kontakte …"))
        self._emit("export", "Kontakte", force=True)
        try:
            raw = self._query(
                "content://com.android.contacts/data/phones",
                "display_name:data1:data2",
            )
        except AdbError as exc:
            self._error("content://com.android.contacts", str(exc), "Kontakte")
            return
        if "error" in raw.lower() and "row:" not in raw.lower() and raw.strip():
            self._error("content://com.android.contacts", raw.strip()[:300], "Kontakte")
            return
        parsed = parse_content_rows(raw, ["display_name", "data1", "data2"])
        phone_types = {
            "1": tr("Privat"),
            "2": tr("Mobil"),
            "3": tr("Arbeit"),
            "4": tr("Fax"),
            "5": tr("Fax Arbeit"),
            "6": tr("Pager"),
        }
        seen: set[tuple[str, str]] = set()
        rows: list[list[str]] = []
        for row in parsed:
            name = row.get("display_name", "").strip()
            number = row.get("data1", "").strip()
            if not number:
                continue
            key = (name, number)
            if key in seen:
                continue
            seen.add(key)
            rows.append([name, number, phone_types.get(row.get("data2", ""), row.get("data2", ""))])
        path = self._write_csv(
            dest / "exports" / "kontakte.csv",
            [tr("Name"), tr("Nummer"), tr("Typ")],
            rows,
        )
        self.result.exports["contacts"] = str(path)
        self._log(tr("{n} Kontaktnummern exportiert.", n=len(rows)), "ok")

    def _export_calllog(self, dest: Path) -> None:
        self._log(tr("Exportiere Anrufliste …"))
        self._emit("export", "Anrufliste", force=True)
        try:
            raw = self._query(
                "content://call_log/calls",
                "_id:number:date:duration:type:name",
                sort="date ASC",
            )
        except AdbError as exc:
            self._error("content://call_log/calls", str(exc), "Anrufliste")
            return
        if "error" in raw.lower() and "row:" not in raw.lower() and raw.strip():
            self._error("content://call_log/calls", raw.strip()[:300], "Anrufliste")
            return
        parsed = parse_content_rows(raw, ["_id", "number", "date", "duration", "type", "name"])
        rows = [
            [
                row.get("_id", ""),
                row.get("number", ""),
                datetime_from_ms(row.get("date")),
                row.get("duration", ""),
                call_type_label(row.get("type")),
                row.get("name", ""),
            ]
            for row in parsed
        ]
        path = self._write_csv(
            dest / "exports" / "anrufliste.csv",
            [tr("ID"), tr("Nummer"), tr("Datum"), tr("Dauer (s)"), tr("Typ"), tr("Name")],
            rows,
        )
        self.result.exports["calllog"] = str(path)
        self._log(tr("{n} Anrufe exportiert.", n=len(rows)), "ok")

    def _export_apks(self, dest: Path) -> None:
        self._log(tr("Lese installierte Apps …"))
        self._emit("export", "Apps", force=True)
        try:
            raw = self.adb.shell_output(
                self.serial,
                "pm list packages -f -3",
                timeout=45,
            )
        except AdbError as exc:
            self._error("pm list packages", str(exc), "Apps")
            return
        packages = parse_packages_with_paths(raw)
        if not packages:
            self._log(tr("Keine Drittanbieter-Apps gefunden oder Liste nicht lesbar."), "warn")
            return
        path = self._write_csv(
            dest / "exports" / "apps.csv",
            [tr("Paket"), tr("APK-Pfad")],
            [[package, apk_path] for package, apk_path in sorted(packages)],
        )
        self.result.exports["apps"] = str(path)
        self._log(tr("{n} Apps gefunden.", n=len(packages)), "ok")
        if not self.options.include_apks:
            return
        self._log(tr("Sichere APK-Dateien (kann bei neueren Android-Versionen eingeschränkt sein) …"))
        pulled = 0
        failed = 0
        for package, apk_path in sorted(packages):
            if self.cancelled or self.stop_event.is_set():
                break
            target = dest / "apks" / f"{safe_component(package)}.apk"
            if self.options.skip_existing and target.exists() and target.stat().st_size > 0:
                continue
            try:
                self.adb.exec_out_to_file(
                    self.serial,
                    f"cat {sh_quote(apk_path)}",
                    target,
                    timeout=300,
                    stop_event=self.stop_event,
                )
                pulled += 1
            except OperationCancelled:
                break
            except (AdbError, OSError) as exc:
                failed += 1
                self._error(apk_path, str(exc), "APK")
        self._log(
            tr(
                "APK-Sicherung: {pulled} gesichert, {failed} nicht lesbar.",
                pulled=pulled,
                failed=failed,
            ),
            "ok" if failed == 0 else "warn",
        )

    # ------------------------------------------------------------------ Kategorien
    def _build_jobs(self) -> list[dict]:
        selected = [key for key in CATEGORY_ORDER if key in self.options.categories and key in CATEGORIES]
        entries: list[dict] = []
        for key in selected:
            category = CATEGORIES[key]
            if key == "extsd":
                for root in self._external_roots():
                    entries.append(
                        {
                            "category": key,
                            "label": tr("SD-Karte ({root})", root=root),
                            "root": root,
                            "paths": ["."],
                            "prefix": f"extsd/{safe_component(Path(root).name)}",
                        }
                    )
                continue
            existing = [path for path in category.paths if self._exists(path)]
            if not existing:
                self._log(tr("{label}: keine Daten gefunden.", label=tr(category.label)), "info")
                continue
            for path in existing:
                entries.append(
                    {
                        "category": key,
                        "label": category.label,
                        "root": "/sdcard",
                        "paths": [path],
                        "prefix": key,
                    }
                )

        # Übergeordnete Pfade haben Vorrang, damit nichts doppelt übertragen wird.
        all_paths = sorted({path for entry in entries if entry["root"] == "/sdcard" for path in entry["paths"]}, key=len)
        keep: list[str] = []
        for path in all_paths:
            if any(path == parent or path.startswith(parent.rstrip("/") + "/") for parent in keep):
                continue
            keep.append(path)

        jobs: list[dict] = []
        for entry in entries:
            if entry["root"] == "/sdcard":
                entry["paths"] = [path for path in entry["paths"] if path in keep]
                if not entry["paths"]:
                    self._log(
                        tr(
                            "{label}: bereits durch einen übergeordneten Ordner abgedeckt.",
                            label=tr(entry["label"]),
                        ),
                        "info",
                    )
                    continue
            key = entry["category"]
            if key not in self.result.categories:
                self.result.categories[key] = {
                    "label": entry["label"],
                    "files": 0,
                    "bytes": 0,
                    "skipped": 0,
                    "errors": 0,
                    "status": "läuft",
                }
            jobs.append(entry)
        return jobs

    def _external_roots(self) -> list[str]:
        raw = self.adb.shell_output(self.serial, "ls /storage 2>/dev/null", timeout=15)
        roots: list[str] = []
        for name in raw.splitlines():
            name = name.strip()
            if not name or name in {"emulated", "self", "sdcard0", "sdcard1"}:
                continue
            path = f"/storage/{name}"
            if self._exists(path):
                roots.append(path)
        return roots

    def _exists(self, path: str) -> bool:
        try:
            return self.adb.shell_ok(self.serial, f"[ -e {sh_quote(path)} ]", timeout=15)
        except AdbError:
            return False

    def _process_job(self, job: dict) -> None:
        label = job["label"]
        category = job["category"]
        self._log(tr("Sichere {label} …", label=tr(label)))
        self._emit("scan", category, label, force=True)
        paths = job["paths"]
        prefix = job["prefix"]
        root = job["root"]
        ok = False
        try:
            ok = self._stream_tar(root, paths, prefix, category)
        except OperationCancelled:
            raise
        except Exception as exc:  # noqa: BLE001
            self._log(
                tr("Tar-Übertragung für {label} fehlgeschlagen: {exc}", label=tr(label), exc=exc), "warn"
            )
            ok = False
        if not ok and self.options.fallback and not self.cancelled:
            self._log(tr("Wechsle für {label} auf Einzeldatei-Modus …", label=tr(label)), "warn")
            try:
                self._fallback_files(root, paths, prefix, category)
            except OperationCancelled:
                raise
        stats = self.result.categories.get(category)
        if stats:
            if stats["errors"]:
                stats["status"] = "teilweise"
            elif self.cancelled:
                stats["status"] = "abgebrochen"
            else:
                stats["status"] = "fertig"

    def _record_file(self, remote: str, local: Path, size: int, category: str, checksum: str) -> None:
        self.result.files += 1
        self.result.bytes += size
        stats = self.result.categories.setdefault(
            category, {"label": category, "files": 0, "bytes": 0, "skipped": 0, "errors": 0, "status": "läuft"}
        )
        stats["files"] += 1
        stats["bytes"] += size
        if self._manifest:
            entry = {
                "remote": remote,
                "local": str(local.relative_to(Path(self.result.dest))),
                "size": size,
                "sha256": checksum,
                "category": category,
                "time": iso_now(),
            }
            self._manifest.write(json.dumps(entry, ensure_ascii=False) + "\n")
            self._manifest_counter += 1
            if self._manifest_counter % 25 == 0:
                self._manifest.flush()

    def _record_skip(self, category: str) -> None:
        self.result.skipped += 1
        stats = self.result.categories.get(category)
        if stats:
            stats["skipped"] += 1

    def _stream_tar(self, root: str, paths: list[str], prefix: str, category: str) -> bool:
        relative_paths: list[str] = []
        for path in paths:
            if path in (".", root):
                relative_paths.append(".")
            elif path.startswith(root.rstrip("/") + "/"):
                relative_paths.append(path[len(root.rstrip("/")) + 1:])
            else:
                relative_paths.append(path.lstrip("/"))
        command = f"cd {sh_quote(root)} && tar -cf - " + " ".join(sh_quote(p) for p in relative_paths)
        self._log(tr("Befehl: {command}", command=command))
        proc = self.adb.popen(["-s", self.serial, "exec-out", command])
        stderr_chunks: list[bytes] = []

        def drain() -> None:
            try:
                while True:
                    chunk = proc.stderr.read(65536)
                    if not chunk:
                        break
                    stderr_chunks.append(chunk)
            except Exception:
                pass

        thread = threading.Thread(target=drain, daemon=True)
        thread.start()
        files_before = self.result.files
        tar_error: Exception | None = None
        try:
            with tarfile.open(fileobj=proc.stdout, mode="r|") as archive:
                for member in archive:
                    if self.stop_event.is_set():
                        self.cancelled = True
                        proc.kill()
                        raise OperationCancelled(tr("Vorgang abgebrochen."))
                    if not member.isfile():
                        continue
                    try:
                        self._handle_member(archive, member, root, prefix, category)
                    except OperationCancelled:
                        raise
                    except Exception as exc:  # noqa: BLE001
                        self._error(member.name, str(exc), category)
                        stats = self.result.categories.get(category)
                        if stats:
                            stats["errors"] += 1
                    if self.result.files % 10 == 0:
                        self._emit("transfer", category, member.name)
        except (tarfile.TarError, EOFError, OSError) as exc:
            tar_error = exc
            self._log(tr("Tar-Stream beendet: {exc}", exc=exc), "warn")
        finally:
            try:
                if proc.stdout:
                    proc.stdout.close()
            except Exception:
                pass
            if self.cancelled:
                try:
                    proc.kill()
                except Exception:
                    pass
            try:
                returncode = proc.wait(timeout=30)
            except Exception:
                proc.kill()
                returncode = -1
            thread.join(timeout=2)
            try:
                proc.stderr.close()
            except Exception:
                pass
        stderr_text = b"".join(stderr_chunks).decode("utf-8", "replace").strip()
        if stderr_text:
            for line in stderr_text.splitlines()[:20]:
                self._log(f"tar: {line}", "warn")
        transferred = self.result.files - files_before
        self._log(
            tr(
                "{category}: {n} {unit} über Tar übertragen.",
                category=category,
                n=transferred,
                unit=tr_plural(transferred, "Datei", "Dateien"),
            )
        )
        if tar_error is not None:
            return False
        return transferred > 0 or (returncode == 0 and not stderr_text)

    def _handle_member(
        self,
        archive: tarfile.TarFile,
        member: tarfile.TarInfo,
        root: str,
        prefix: str,
        category: str,
    ) -> None:
        name = member.name
        if name.startswith("./"):
            name = name[2:]
        if name.startswith("/"):
            name = name.lstrip("/")
        try:
            relative = safe_relpath(name)
        except ValueError:
            self._error(member.name, tr("Unsicherer Dateiname übersprungen"), category)
            return
        target = Path(self.result.dest) / "files" / prefix / relative
        if self.options.skip_existing and target.exists():
            try:
                if target.stat().st_size == member.size:
                    self._record_skip(category)
                    return
            except OSError:
                pass
        source = None
        digest = hashlib.sha256() if self.options.checksums else None
        temp = target.with_name(target.name + ".part")
        target.parent.mkdir(parents=True, exist_ok=True)
        try:
            source = archive.extractfile(member)
            if source is None:
                return
            with open(temp, "wb") as handle:
                written = 0
                while True:
                    if self.stop_event.is_set():
                        raise OperationCancelled("Vorgang abgebrochen.")
                    chunk = source.read(1024 * 1024)
                    if not chunk:
                        break
                    handle.write(chunk)
                    written += len(chunk)
                    if digest:
                        digest.update(chunk)
                    if written % (8 * 1024 * 1024) < 1024 * 1024:
                        self._emit("transfer", category, member.name)
            if written != member.size:
                raise IOError(
                    tr("Größe unvollständig ({written} von {total} Bytes)", written=written, total=member.size)
                )
            os.replace(temp, target)
            try:
                if member.mtime:
                    os.utime(target, (member.mtime, member.mtime))
            except OSError:
                pass
            remote = posixpath.join(root, name.lstrip("/"))
            self._record_file(remote, target, written, category, digest.hexdigest() if digest else "")
        finally:
            if source is not None:
                try:
                    source.close()
                except Exception:
                    pass
            if temp.exists():
                try:
                    temp.unlink()
                except OSError:
                    pass

    def _fallback_files(self, root: str, paths: list[str], prefix: str, category: str) -> None:
        command = "find " + " ".join(sh_quote(path) for path in paths) + " -type f -print0 2>/dev/null"
        try:
            raw = self.adb.exec_out(self.serial, command, timeout=300)
        except AdbError as exc:
            self._log(tr("Dateiliste nicht lesbar: {exc}", exc=exc), "warn")
            return
        entries = [item for item in raw.split(b"\0") if item]
        self._log(
            tr(
                "{n} {unit} gefunden (Einzeldatei-Modus).",
                n=len(entries),
                unit=tr_plural(len(entries), "Datei", "Dateien"),
            )
        )
        for index, item in enumerate(entries, start=1):
            if self.cancelled or self.stop_event.is_set():
                self.cancelled = True
                raise OperationCancelled(tr("Vorgang abgebrochen."))
            remote = item.decode("utf-8", "replace")
            if not remote:
                continue
            try:
                if remote.startswith(root.rstrip("/") + "/"):
                    relative_raw = remote[len(root.rstrip("/")) + 1:]
                else:
                    relative_raw = PurePosixPath(remote).name
                relative = safe_relpath(relative_raw)
                target = Path(self.result.dest) / "files" / prefix / relative
                if self.options.skip_existing and target.exists() and target.stat().st_size > 0:
                    self._record_skip(category)
                    continue
                callback = lambda written, name=remote: self._emit("transfer", category, name)
                size = self.adb.exec_out_to_file(
                    self.serial,
                    f"cat {sh_quote(remote)}",
                    target,
                    timeout=1800,
                    callback=callback,
                    stop_event=self.stop_event,
                )
                checksum = hashlib.sha256(target.read_bytes()).hexdigest() if self.options.checksums and size < 64 * 1024 * 1024 else ""
                self._record_file(remote, target, size, category, checksum)
                self._emit("transfer", category, remote, force=index % 5 == 0)
            except OperationCancelled:
                self.cancelled = True
                raise
            except (AdbError, OSError, ValueError) as exc:
                stats = self.result.categories.get(category)
                if stats:
                    stats["errors"] += 1
                self._error(remote, str(exc), category)

    # ------------------------------------------------------------------ Berichte
    def _write_reports(self, dest: Path) -> None:
        self._emit("report", force=True)
        from .report import rescue_report_html, write_text

        self.result.finished = iso_now()
        html = rescue_report_html(self.result, self.options.hardware_report)
        html_path = dest / "Bericht.html"
        write_text(html_path, html)
        self.result.reports["html"] = str(html_path)
        json_path = dest / "rescue.json"
        write_text(
            json_path,
            json.dumps(self.result.as_dict(), indent=2, ensure_ascii=False),
        )
        self.result.reports["json"] = str(json_path)
        if self.options.hardware_report:
            from .report import hardware_json, hardware_report_html

            hardware_html = dest / "reports" / "hardware.html"
            hardware_json_path = dest / "reports" / "hardware.json"
            hardware_html.parent.mkdir(exist_ok=True)
            write_text(hardware_html, hardware_report_html(self.options.hardware_report))
            write_text(hardware_json_path, json.dumps(hardware_json(self.options.hardware_report), indent=2, ensure_ascii=False))
            self.result.reports["hardware_html"] = str(hardware_html)
            self.result.reports["hardware_json"] = str(hardware_json_path)
        self._log(tr("Bericht geschrieben: {path}", path=html_path), "ok")
