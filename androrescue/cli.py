"""Kommandozeilen-Schnittstelle von AndroRescue."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path

from .adb import Adb, AdbError, AdbNotFound, DeviceError, find_adb, state_hint
from .extras import (
    download_scrcpy,
    external_tools_text,
    fastboot_devices,
    fastboot_getvars,
    find_fastboot,
    find_scrcpy,
    gvfs_mtp_mounts,
    mount_mtp,
    mtp_backends,
    mtp_mount_backends,
    scrcpy_command,
    screenrecord_remote_name,
    tool_rows,
    unmount_mtp,
    usb_diagnostics,
    usb_report_text,
)
from .info import HardwareChecker, quick_info
from .parsers import DeviceEntry
from .rescue import CATEGORIES, CATEGORY_ORDER, DEFAULT_CATEGORIES, RescueOptions, RescueRunner
from .util import (
    APP_NAME,
    APP_TAGLINE,
    APP_VERSION,
    data_dir,
    human_size,
    now_stamp,
    open_path,
    sh_quote,
    which,
)

UDEV_HINT = """Linux – USB-Zugriff erlauben:
  sudo cp packaging/99-androrescue.rules /etc/udev/rules.d/
  sudo udevadm control --reload-rules && sudo udevadm trigger
  Danach ab- und wieder anmelden (oder Gerät neu einstecken).
  Alternativ: adb als root starten (nicht empfohlen)."""


def _print_table(headers: list[str], rows: list[list[str]]) -> None:
    if not rows:
        print("  (keine Einträge)")
        return
    widths = [len(header) for header in headers]
    for row in rows:
        for index, value in enumerate(row):
            widths[index] = max(widths[index], len(str(value)))
    line = "  ".join(header.ljust(widths[index]) for index, header in enumerate(headers))
    print(line)
    print("  ".join("-" * width for width in widths))
    for row in rows:
        print("  ".join(str(value).ljust(widths[index]) for index, value in enumerate(row)))


def _adb_from_args(args) -> Adb:
    return Adb(getattr(args, "adb", None))


def _pick_device(adb: Adb, requested: str | None) -> DeviceEntry:
    devices = adb.devices()
    if requested:
        for device in devices:
            if device.serial == requested:
                if not device.ready:
                    raise DeviceError(f"Gerät {requested} ist nicht bereit: {device.state_de}. {state_hint(device.state)}")
                return device
        raise DeviceError(f"Gerät {requested} nicht gefunden.")
    ready = [device for device in devices if device.ready]
    if len(ready) == 1:
        return ready[0]
    if not ready:
        details = "\n".join(f"  · {device.serial}: {device.state_de}" for device in devices)
        raise DeviceError(
            "Kein einsatzbereites Gerät gefunden."
            + ("\nGefundene Geräte:\n" + details if details else "")
            + "\nBitte USB-Debugging aktivieren, Kabel prüfen und ggf. die Autorisierung bestätigen."
        )
    details = "\n".join(f"  · {device.serial}: {device.model} ({device.state_de})" for device in ready)
    raise DeviceError("Mehrere Geräte gefunden. Bitte --device <Seriennummer> angeben:\n" + details)


def cmd_devices(args) -> int:
    adb = _adb_from_args(args)
    devices = adb.devices()
    if not devices:
        print("Keine Android-Geräte gefunden.")
        print("Tipps: USB-Debugging aktivieren, Kabel/Port wechseln, ADB-Server neu starten.")
        return 2
    _print_table(
        ["Seriennummer", "Status", "Modell", "Produkt", "Transport"],
        [[device.serial, device.state_de, device.display_model, device.product, device.transport_id] for device in devices],
    )
    for device in devices:
        if not device.ready:
            print(f"\n{device.serial}: {state_hint(device.state)}")
    return 0


def cmd_info(args) -> int:
    adb = _adb_from_args(args)
    device = _pick_device(adb, args.device)
    props = adb.props(device.serial)
    info = quick_info(adb, device.serial, props)
    rows = [
        ["Modell", info["model"]],
        ["Gerät", info.get("device", "")],
        ["Android", info["android"]],
        ["Build", info.get("build", "")],
        ["Sicherheitspatch", info.get("security_patch", "")],
        ["Seriennummer", info.get("serial", "")],
        ["ADB-Seriennummer", device.serial],
        ["Speicher", info.get("storage", "")],
        ["RAM", info.get("ram", "")],
        ["Akku", info.get("battery", "")],
        ["Akkutemperatur", info.get("battery_temp", "")],
        ["Akku-Zustand", info.get("battery_health", "")],
        ["Display", f"{info.get('resolution', '?')} · {info.get('density', '?')} dpi"],
        ["Laufzeit", info.get("uptime", "")],
        ["Bootloader", info.get("bootloader", "")],
    ]
    _print_table(["Eigenschaft", "Wert"], rows)
    if args.json:
        payload = {"device": device.__dict__, "quick": info, "props": props}
        path = Path(args.json).expanduser()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"\nJSON gespeichert: {path}")
    return 0


def cmd_check(args) -> int:
    adb = _adb_from_args(args)
    device = _pick_device(adb, args.device)
    last = [""]

    def progress(text: str) -> None:
        if text != last[0]:
            print(f"  … {text}", file=sys.stderr)
            last[0] = text

    report = HardwareChecker(adb, device.serial, progress=progress).collect()
    print()
    _print_table(
        ["Status", "Bereich", "Prüfung", "Wert"],
        [
            [
                {"ok": "OK", "warn": "HINWEIS", "fail": "FEHLER", "info": "INFO"}.get(check.status, check.status),
                check.group,
                check.title,
                check.value[:80],
            ]
            for check in report.sorted_checks()
        ],
    )
    counts = report.counts()
    print(
        f"\nGesamt: {counts['ok']} OK · {counts['warn']} Hinweise · {counts['fail']} Fehler "
        f"· {counts['info']} Infos → {report.verdict}"
    )

    from .report import hardware_json, hardware_report_html, write_text

    html_path = None
    if args.html is not None:
        html_path = Path(args.html).expanduser() if args.html else Path.cwd() / f"hardware_check_{now_stamp()}.html"
        write_text(html_path, hardware_report_html(report))
        print(f"HTML-Bericht: {html_path}")
    if args.json is not None:
        json_path = Path(args.json).expanduser() if args.json else Path.cwd() / f"hardware_check_{now_stamp()}.json"
        write_text(json_path, json.dumps(hardware_json(report), indent=2, ensure_ascii=False))
        print(f"JSON-Bericht: {json_path}")
    if args.open:
        if html_path is None:
            html_path = Path.cwd() / f"hardware_check_{now_stamp()}.html"
            write_text(html_path, hardware_report_html(report))
        open_path(html_path)
    return 0


def _parse_categories(args) -> list[str]:
    if args.all:
        return list(CATEGORY_ORDER)
    selected: list[str] = []
    for item in args.category or []:
        for key in item.split(","):
            key = key.strip()
            if key and key in CATEGORIES and key not in selected:
                selected.append(key)
    return selected or list(DEFAULT_CATEGORIES)


def _progress_printer():
    state = {"last": 0.0, "phase": "", "active": False}

    def printer(data: dict) -> None:
        now = time.monotonic()
        phase = data.get("phase", "")
        if phase != state["phase"] or now - state["last"] > 2.5 or phase in ("report",):
            state["last"] = now
            state["phase"] = phase
            line = (
                f"  {data.get('files', 0)} Dateien · {human_size(data.get('bytes', 0))}"
                f" · {data.get('skipped', 0)} übersprungen · {data.get('errors', 0)} Fehler"
            )
            if data.get("current"):
                current = str(data["current"])
                line += f" · {current[-60:]}"
            print("\r" + line.ljust(120), end="", file=sys.stderr, flush=True)
            state["active"] = True

    def finish() -> None:
        if state["active"]:
            print(file=sys.stderr)

    return printer, finish


def cmd_rescue(args) -> int:
    adb = _adb_from_args(args)
    device = _pick_device(adb, args.device)
    categories = _parse_categories(args)
    dest = Path(args.dest).expanduser()
    dest.mkdir(parents=True, exist_ok=True)

    hardware = None
    if args.with_check:
        print("Hardware-Check für Bericht …", file=sys.stderr)
        hardware = HardwareChecker(adb, device.serial).collect()

    options = RescueOptions(
        dest=dest,
        categories=categories,
        skip_existing=not args.overwrite,
        checksums=not args.no_checksum,
        fallback=not args.no_fallback,
        export_sms=not args.no_sms,
        export_contacts=not args.no_contacts,
        export_calllog=not args.no_calllog,
        export_apk_list=True,
        include_apks=args.apks,
        hardware_report=hardware,
    )

    def logger(message: str, level: str = "info") -> None:
        prefixes = {"warn": "! ", "error": "✗ ", "ok": "✓ ", "info": "  "}
        if level in ("warn", "error") or args.verbose:
            print(prefixes.get(level, "  ") + message, file=sys.stderr)

    printer, finish = _progress_printer()
    runner = RescueRunner(adb, device.serial, options, logger=logger, progress=printer)
    try:
        result = runner.run()
    finally:
        finish()

    print()
    print(f"Zielordner: {result.dest}")
    print(f"Gesichert:  {result.files} Dateien · {human_size(result.bytes)}")
    if result.skipped:
        print(f"Übersprungen: {result.skipped}")
    if result.errors:
        print(f"Fehler:     {len(result.errors)} (siehe errors.log)")
    if result.stopped:
        print("Hinweis: Der Vorgang wurde abgebrochen; die Teilsicherung ist vollständig nutzbar.")
    for label, path in result.reports.items():
        print(f"Bericht ({label}): {path}")
    for label, path in result.exports.items():
        print(f"Export ({label}): {path}")
    if args.open and result.reports.get("html"):
        open_path(result.reports["html"])
    return 0


def cmd_export(args) -> int:
    adb = _adb_from_args(args)
    device = _pick_device(adb, args.device)
    dest = Path(args.dest).expanduser()
    dest.mkdir(parents=True, exist_ok=True)
    wanted = {item.strip() for item in (args.what or "").split(",") if item.strip()}
    options = RescueOptions(
        dest=dest,
        categories=[],
        export_sms="sms" in wanted,
        export_contacts="contacts" in wanted or "kontakte" in wanted,
        export_calllog="calllog" in wanted or "anrufe" in wanted,
        export_apk_list="apps" in wanted or "apks" in wanted,
        include_apks=args.apks,
    )
    printer, finish = _progress_printer()

    def logger(message: str, level: str = "info") -> None:
        if level in ("warn", "error", "ok") or args.verbose:
            print(("! " if level == "warn" else "✗ " if level == "error" else "✓ " if level == "ok" else "  ") + message, file=sys.stderr)

    runner = RescueRunner(adb, device.serial, options, logger=logger, progress=printer)
    try:
        result = runner.run()
    finally:
        finish()
    print(f"Zielordner: {result.dest}")
    for label, path in result.exports.items():
        print(f"{label}: {path}")
    return 0


def _auto_file(prefix: str, suffix: str, out: str | None) -> Path:
    if out:
        path = Path(out).expanduser()
        if path.is_dir():
            return path / f"{prefix}_{now_stamp()}{suffix}"
        return path
    return Path.cwd() / f"{prefix}_{now_stamp()}{suffix}"


def cmd_screenshot(args) -> int:
    adb = _adb_from_args(args)
    device = _pick_device(adb, args.device)
    target = _auto_file("screenshot", ".png", args.out)
    target.parent.mkdir(parents=True, exist_ok=True)
    size = adb.exec_out_to_file(device.serial, "screencap -p", target, timeout=60)
    print(f"Screenshot gespeichert: {target} ({human_size(size)})")
    if size < 2048:
        print("Hinweis: Die Datei ist sehr klein. Bei gesperrtem Bildschirm kann Android Screenshots blockieren.")
    if args.open:
        open_path(target)
    return 0


def cmd_logcat(args) -> int:
    adb = _adb_from_args(args)
    device = _pick_device(adb, args.device)
    target = _auto_file("logcat", ".txt", args.out)
    target.parent.mkdir(parents=True, exist_ok=True)
    process = adb.popen(["-s", device.serial, "logcat", "-v", "threadtime"], stderr=subprocess.STDOUT)
    started = time.monotonic()
    print(f"Logcat läuft → {target}  (Strg+C beendet)")
    count = 0
    try:
        with open(target, "w", encoding="utf-8", errors="replace") as handle:
            assert process.stdout is not None
            while True:
                line = process.stdout.readline()
                if line:
                    handle.write(line.decode("utf-8", "replace"))
                    handle.flush()
                    count += 1
                elif process.poll() is not None:
                    break
                if args.duration and time.monotonic() - started >= args.duration:
                    break
    except KeyboardInterrupt:
        print("\nBeende Logcat …")
    finally:
        try:
            process.terminate()
            process.wait(timeout=5)
        except Exception:
            try:
                process.kill()
            except Exception:
                pass
    print(f"Logcat gespeichert: {target} ({count} Zeilen)")
    if args.open:
        open_path(target)
    return 0


def cmd_bugreport(args) -> int:
    adb = _adb_from_args(args)
    device = _pick_device(adb, args.device)
    target = _auto_file("bugreport", ".zip", args.out)
    target.parent.mkdir(parents=True, exist_ok=True)
    print(f"Erstelle Bugreport (kann einige Minuten dauern): {target}")
    try:
        process = subprocess.run(
            [adb.path, "-s", device.serial, "bugreport", str(target)],
            timeout=3600,
            check=False,
        )
    except subprocess.TimeoutExpired:
        print("Fehler: Bugreport nach 60 Minuten abgebrochen.", file=sys.stderr)
        return 1
    if process.returncode != 0 or not target.exists():
        print("Fehler: Bugreport konnte nicht erstellt werden.", file=sys.stderr)
        return 1
    print(f"Bugreport gespeichert: {target} ({human_size(target.stat().st_size)})")
    if args.open:
        open_path(target.parent)
    return 0


def cmd_reboot(args) -> int:
    adb = _adb_from_args(args)
    device = _pick_device(adb, args.device)
    mode = {"normal": None, "recovery": "recovery", "bootloader": "bootloader"}[args.mode]
    if not args.yes:
        answer = input(f"{device.display_model} wirklich neu starten ({args.mode})? [j/N] ").strip().lower()
        if answer not in {"j", "ja", "y", "yes"}:
            print("Abgebrochen.")
            return 0
    adb.reboot(device.serial, mode)
    print("Neustart ausgelöst.")
    return 0


def cmd_doctor(args) -> int:
    print(f"{APP_NAME} {APP_VERSION} – {APP_TAGLINE}\n")
    print(f"Python:      {sys.version.split()[0]}")
    print(f"Plattform:   {sys.platform}")
    print(f"Datenordner: {data_dir()}")
    print(f"scrcpy:      {find_scrcpy() or 'nicht installiert (optional; „scrcpy --download“)'}")
    fastboot = find_fastboot(find_adb(getattr(args, "adb", None)))
    print(f"fastboot:    {fastboot or 'nicht gefunden (Teil der Platform-Tools)'}")
    backends = mtp_backends()
    print(
        "MTP:         "
        + (", ".join(name for name, _ in backends) if backends else "kein Werkzeug gefunden (simple-mtpfs/jmtpfs)")
    )
    adb = None
    try:
        adb = _adb_from_args(args)
        print(f"adb:         {adb.path}")
        print(f"Version:     {adb.version()}")
        devices = adb.devices()
        print(f"Geräte:      {len(devices)}")
        for device in devices:
            print(f"  · {device.serial}: {device.state_de} · {device.display_model}")
        if not devices:
            print("\n" + UDEV_HINT)
    except AdbNotFound as exc:
        print(f"adb:         NICHT GEFUNDEN – {exc}")
        if args.download:
            from .setup_adb import download_platform_tools

            print("\nLade Platform-Tools von Google …")

            def progress(received: int, total: int) -> None:
                if total:
                    print(
                        f"\r  {received * 100 // total} % ({human_size(received)} / {human_size(total)})",
                        end="",
                        flush=True,
                    )
                else:
                    print(f"\r  {human_size(received)}", end="", flush=True)

            try:
                path = download_platform_tools(progress)
                print(f"\nInstalliert: {path}")
                print(f"Version: {Adb(str(path)).version()}")
                adb = Adb(str(path))
            except RuntimeError as exc:
                print(f"\nFehler: {exc}")
                return 1
        else:
            print("\nMit „androrescue doctor --download“ können die Platform-Tools installiert werden.")
            print(UDEV_HINT)
    try:
        import tkinter

        print(f"Tkinter:     verfügbar (Tk {tkinter.TkVersion})")
    except Exception as exc:  # noqa: BLE001
        print(f"Tkinter:     fehlt ({exc}) – GUI nicht verfügbar")
    if args.usb:
        print()
        print(usb_report_text(usb_diagnostics(adb)))
    return 0


def cmd_tools(args) -> int:
    adb_path = find_adb(getattr(args, "adb", None))
    rows = tool_rows(adb_path)
    _print_table(
        ["Status", "Werkzeug", "Zweck"],
        [
            [
                "OK" if path else "–",
                tool.name + (f" [{tool.risk}]" if tool.risk != "safe" else ""),
                tool.purpose,
            ]
            for tool, path in rows
        ],
    )
    missing = [tool for tool, path in rows if not path]
    if missing:
        print("\nNicht gefunden: " + ", ".join(tool.name for tool in missing))
        print("AndroRescue erkennt diese Werkzeuge automatisch, sobald sie im PATH liegen.")
        print("scrcpy kann über „androrescue scrcpy --download“ nachgeladen werden.")
    usb = usb_diagnostics(Adb(adb_path) if adb_path else None)
    print()
    print(usb_report_text(usb))
    if args.json:
        payload = {
            "tools": [
                {
                    "key": tool.key,
                    "name": tool.name,
                    "path": path,
                    "purpose": tool.purpose,
                    "risk": tool.risk,
                    "url": tool.url,
                }
                for tool, path in rows
            ],
            "usb": {
                "devices": [device.__dict__ for device in usb["devices"]],
                "adb_devices": [device.__dict__ for device in usb["adb_devices"]],
                "udev_rule": usb["udev_rule"],
                "plugdev": usb["plugdev"],
            },
        }
        _write_json(Path(args.json).expanduser(), payload)
    return 0


def cmd_usb(args) -> int:
    try:
        adb = _adb_from_args(args)
    except AdbNotFound:
        adb = None
    diagnostic = usb_diagnostics(adb)
    print(usb_report_text(diagnostic))
    if args.json:
        payload = {
            "platform": diagnostic["platform"],
            "devices": [device.__dict__ for device in diagnostic["devices"]],
            "adb_devices": [device.__dict__ for device in diagnostic["adb_devices"]],
            "adb_error": diagnostic["adb_error"],
            "udev_rule": diagnostic["udev_rule"],
            "plugdev": diagnostic["plugdev"],
            "user": diagnostic["user"],
        }
        _write_json(Path(args.json).expanduser(), payload)
    return 0


def cmd_fastboot(args) -> int:
    adb_path = find_adb(getattr(args, "adb", None))
    fastboot = find_fastboot(adb_path)
    if not fastboot:
        print(
            "fastboot wurde nicht gefunden. Es ist Teil der Android Platform-Tools:\n"
            "  androrescue doctor --download\n"
            "oder https://developer.android.com/tools/releases/platform-tools",
            file=sys.stderr,
        )
        return 1
    devices, raw = fastboot_devices(fastboot)
    print(f"fastboot: {fastboot}")
    if not devices:
        print("Kein Gerät im Fastboot-/Bootloader-Modus gefunden.")
        if raw:
            print(raw)
        print("Tipp: Gerät ausschalten und mit Power + Lautstärke-Taste in den Bootloader starten.")
        return 2
    _print_table(
        ["Seriennummer", "Status"],
        [[device.serial, device.state] for device in devices],
    )
    serial = args.device
    if not serial:
        if len(devices) > 1:
            print("\nMehrere Geräte. Bitte --device <Seriennummer> angeben.", file=sys.stderr)
            return 2
        serial = devices[0].serial
    if args.info or args.out or args.json:
        variables, raw_vars = fastboot_getvars(fastboot, serial)
        if variables:
            print()
            _print_table(["Variable", "Wert"], [[key, value[:100]] for key, value in sorted(variables.items())])
        else:
            print("\nKeine Fastboot-Variablen gelesen.")
            if raw_vars:
                print(raw_vars[:4000])
        if args.out:
            path = Path(args.out).expanduser()
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(raw_vars + "\n", encoding="utf-8")
            print(f"Rohausgabe gespeichert: {path}")
        if args.json:
            path = Path(args.json).expanduser()
            _write_json(path, {"device": serial, "variables": variables, "raw": raw_vars})
    return 0


def cmd_scrcpy(args) -> int:
    binary = find_scrcpy()
    if not binary and args.download:
        print("Lade scrcpy von GitHub …")
        try:
            binary = str(download_scrcpy(_print_download_progress))
        except RuntimeError as exc:
            print(f"Fehler: {exc}", file=sys.stderr)
            return 1
        print(f"\nscrcpy installiert: {binary}")
    if not binary:
        print(
            "scrcpy wurde nicht gefunden. Installation:\n"
            "  androrescue scrcpy --download\n"
            "oder https://github.com/Genymobile/scrcpy",
            file=sys.stderr,
        )
        return 1
    serial = args.device
    if not args.otg:
        adb = _adb_from_args(args)
        device = _pick_device(adb, args.device)
        serial = device.serial
    elif not serial:
        # OTG braucht die USB-Seriennummer, nicht die ADB-Transport-ID.
        try:
            from .extras import usb_devices

            candidates = [item.serial for item in usb_devices() if item.android and item.serial]
            if len(candidates) == 1:
                serial = candidates[0]
            elif candidates:
                print(
                    "Mehrere Android-Geräte am USB. Bitte --device <Seriennummer> angeben: "
                    + ", ".join(candidates),
                    file=sys.stderr,
                )
                return 2
        except Exception:  # noqa: BLE001
            pass
    if args.record and args.otg:
        print("Hinweis: --record ist im OTG-Modus nicht möglich (kein Videobild).", file=sys.stderr)
    command = scrcpy_command(
        binary,
        serial=serial,
        otg=args.otg,
        record=args.record,
        window_title="AndroRescue – scrcpy",
    )
    print("Starte: " + " ".join(command))
    try:
        return subprocess.run(command, check=False).returncode
    except KeyboardInterrupt:
        return 130
    except OSError as exc:
        print(f"scrcpy konnte nicht gestartet werden: {exc}", file=sys.stderr)
        return 1


def cmd_record(args) -> int:
    adb = _adb_from_args(args)
    device = _pick_device(adb, args.device)
    seconds = max(1, min(int(args.seconds), 180))
    target = _auto_file("aufnahme", ".mp4", args.out)
    target.parent.mkdir(parents=True, exist_ok=True)
    remote = screenrecord_remote_name()
    print(f"Bildschirmaufnahme läuft ({seconds} s) …")
    try:
        result = adb.shell(
            device.serial,
            f"screenrecord --time-limit {seconds} --bit-rate 8000000 {sh_quote(remote)}",
            timeout=seconds + 60,
        )
        if not result.ok:
            print(f"Fehler: {result.combined or 'screenrecord fehlgeschlagen'}", file=sys.stderr)
            return 1
        adb.pull(device.serial, remote, target, timeout=900)
    finally:
        try:
            adb.shell(device.serial, f"rm -f {sh_quote(remote)}", timeout=30)
        except AdbError:
            pass
    if not target.exists():
        print("Fehler: Aufnahme wurde nicht übertragen.", file=sys.stderr)
        return 1
    print(f"Aufnahme gespeichert: {target} ({human_size(target.stat().st_size)})")
    if args.open:
        open_path(target)
    return 0


def cmd_mtp(args) -> int:
    if args.unmount:
        try:
            print(unmount_mtp(args.unmount))
        except RuntimeError as exc:
            print(f"Fehler: {exc}", file=sys.stderr)
            return 1
        return 0
    if args.mount:
        backends = mtp_mount_backends()
        backend = args.backend
        if not backend:
            backend = backends[0][0] if backends else "simple-mtpfs"
        try:
            print(mount_mtp(backend, args.mount))
        except RuntimeError as exc:
            print(f"Fehler: {exc}", file=sys.stderr)
            print(
                "Installation unter Linux: simple-mtpfs (Debian/Ubuntu: simple-mtpfs, Arch: simple-mtpfs).",
                file=sys.stderr,
            )
            return 1
        return 0
    mounts = gvfs_mtp_mounts()
    backends = mtp_backends()
    print("MTP-Speicher (ohne ADB)")
    print("=" * 50)
    if mounts:
        print("Bereits eingebunden:")
        for mount in mounts:
            print(f"  · {mount}")
    else:
        print("Kein automatisch eingebundener MTP-Speicher gefunden.")
    if backends:
        print("\nVerfügbare Werkzeuge:")
        for name, path in backends:
            marker = "" if name in {"simple-mtpfs", "jmtpfs", "aft"} else " (nur Diagnose)"
            print(f"  · {name}: {path}{marker}")
    else:
        print("\nKein MTP-Werkzeug gefunden (simple-mtpfs, jmtpfs, aft).")
    if backends and not mtp_mount_backends():
        print(
            "\nZum Einbinden wird zusätzlich simple-mtpfs, jmtpfs oder aft benötigt.\n"
            "Alternativ MTP im Dateimanager über GVFS öffnen."
        )
    print(
        "\nBeispiele:\n"
        "  androrescue mtp --mount ~/MTP --backend simple-mtpfs\n"
        "  androrescue mtp --unmount ~/MTP\n"
        "  androrescue mtp --open\n\n"
        "Am Telefon USB-Modus „Dateiübertragung“ wählen und entsperren."
    )
    if args.open:
        if mounts:
            print(f"\nÖffne: {mounts[0]}")
            if not open_path(mounts[0]):
                print("Konnte den Ordner nicht öffnen.", file=sys.stderr)
                return 1
        else:
            print("Kein eingebundener MTP-Ordner zum Öffnen vorhanden.", file=sys.stderr)
            return 2
    return 0


def _write_json(path: Path, payload) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"JSON gespeichert: {path}")


def _print_download_progress(received: int, total: int) -> None:
    if total:
        print(
            f"\r  {received * 100 // total} % ({human_size(received)} / {human_size(total)})",
            end="",
            flush=True,
        )
    else:
        print(f"\r  {human_size(received)}", end="", flush=True)


def cmd_selftest(args) -> int:
    from .selfcheck import run_selfcheck

    return run_selfcheck(verbose=True)


def cmd_version(args) -> int:
    print(f"{APP_NAME} {APP_VERSION}")
    print(APP_TAGLINE)
    return 0


def cmd_gui(args) -> int:
    try:
        from .gui import launch

        return launch(adb_path=args.adb, device=args.device)
    except ImportError as exc:
        print(f"GUI nicht verfügbar: {exc}", file=sys.stderr)
        print("Bitte Tkinter installieren (Linux: python3-tk).", file=sys.stderr)
        return 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="androrescue",
        description=f"{APP_NAME} {APP_VERSION} – {APP_TAGLINE}",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Beispiele:\n"
            "  androrescue devices\n"
            "  androrescue check --html\n"
            "  androrescue rescue --dest ~/Rettung --all\n"
            "  androrescue rescue --dest ~/Rettung --category dcim,whatsapp --apks\n"
            "  androrescue gui\n"
        ),
    )
    parser.add_argument("--adb", help="Pfad zur adb-Datei")
    parser.add_argument("--device", "-s", help="Seriennummer des Geräts")
    parser.add_argument("--verbose", "-v", action="store_true", help="Ausführliche Ausgaben")
    parser.add_argument("--version", action="version", version=f"{APP_NAME} {APP_VERSION}")
    sub = parser.add_subparsers(dest="command")

    gui = sub.add_parser("gui", help="Grafische Oberfläche starten")
    gui.set_defaults(func=cmd_gui)

    devices = sub.add_parser("devices", help="Angeschlossene Geräte anzeigen")
    devices.set_defaults(func=cmd_devices)

    doctor = sub.add_parser("doctor", help="Umgebung, ADB, USB und Treiber prüfen")
    doctor.add_argument("--download", action="store_true", help="Platform-Tools herunterladen, falls adb fehlt")
    doctor.add_argument("--usb", action="store_true", help="Ausführliche USB-Diagnose anzeigen")
    doctor.set_defaults(func=cmd_doctor)

    info = sub.add_parser("info", help="Geräteübersicht anzeigen")
    info.add_argument("--json", metavar="DATEI", help="Geräteinformationen als JSON speichern")
    info.set_defaults(func=cmd_info)

    check = sub.add_parser("check", help="Hardware-Check durchführen")
    check.add_argument("--html", nargs="?", const="", metavar="DATEI", help="HTML-Bericht speichern")
    check.add_argument("--json", nargs="?", const="", metavar="DATEI", help="JSON-Bericht speichern")
    check.add_argument("--open", action="store_true", help="HTML-Bericht im Browser öffnen")
    check.set_defaults(func=cmd_check)

    rescue = sub.add_parser("rescue", help="Daten sichern und Bericht erstellen")
    rescue.add_argument("--dest", required=True, metavar="ORDNER", help="Zielordner für die Sicherung")
    rescue.add_argument("--category", action="append", metavar="KEY", help="Kategorie(n), z. B. dcim,whatsapp")
    rescue.add_argument("--all", action="store_true", help="Alle Kategorien sichern")
    rescue.add_argument("--no-sms", action="store_true", help="Keine SMS exportieren")
    rescue.add_argument("--no-contacts", action="store_true", help="Keine Kontakte exportieren")
    rescue.add_argument("--no-calllog", action="store_true", help="Keine Anrufliste exportieren")
    rescue.add_argument("--apks", action="store_true", help="APK-Dateien zusätzlich sichern (oft eingeschränkt)")
    rescue.add_argument("--no-checksum", action="store_true", help="Keine SHA-256-Prüfsummen berechnen")
    rescue.add_argument("--no-fallback", action="store_true", help="Keinen Einzeldatei-Modus verwenden")
    rescue.add_argument("--overwrite", action="store_true", help="Vorhandene Dateien erneut laden")
    rescue.add_argument("--with-check", action="store_true", help="Hardware-Check in den Bericht aufnehmen")
    rescue.add_argument("--open", action="store_true", help="Bericht nach Abschluss öffnen")
    rescue.set_defaults(func=cmd_rescue)

    export = sub.add_parser("export", help="Nur SMS, Kontakte, Anrufe oder App-Liste exportieren")
    export.add_argument("--dest", required=True, metavar="ORDNER", help="Zielordner")
    export.add_argument(
        "--what",
        default="sms,contacts,calllog,apps",
        help="Kommagetrennt: sms,contacts,calllog,apps (Standard: alle)",
    )
    export.add_argument("--apks", action="store_true", help="APK-Dateien sichern")
    export.set_defaults(func=cmd_export)

    screenshot = sub.add_parser("screenshot", help="Screenshot vom Gerät speichern")
    screenshot.add_argument("--out", metavar="DATEI", help="Zieldatei oder Zielordner")
    screenshot.add_argument("--open", action="store_true", help="Screenshot öffnen")
    screenshot.set_defaults(func=cmd_screenshot)

    logcat = sub.add_parser("logcat", help="Logcat aufzeichnen (Diagnose)")
    logcat.add_argument("--out", metavar="DATEI", help="Zieldatei oder Zielordner")
    logcat.add_argument("--duration", type=int, default=0, metavar="SEKUNDEN", help="Aufnahmedauer (0 = bis Strg+C)")
    logcat.add_argument("--open", action="store_true", help="Datei öffnen")
    logcat.set_defaults(func=cmd_logcat)

    bugreport = sub.add_parser("bugreport", help="Vollständigen Android-Bugreport erstellen")
    bugreport.add_argument("--out", metavar="DATEI", help="Zieldatei oder Zielordner")
    bugreport.add_argument("--open", action="store_true", help="Ordner öffnen")
    bugreport.set_defaults(func=cmd_bugreport)

    reboot = sub.add_parser("reboot", help="Gerät neu starten")
    reboot.add_argument("--mode", choices=["normal", "recovery", "bootloader"], default="normal")
    reboot.add_argument("--yes", action="store_true", help="Ohne Rückfrage")
    reboot.set_defaults(func=cmd_reboot)

    tools = sub.add_parser("tools", help="Externe Werkzeuge und USB-Geräte anzeigen")
    tools.add_argument("--json", metavar="DATEI", help="Status als JSON speichern")
    tools.set_defaults(func=cmd_tools)

    usb = sub.add_parser("usb", help="USB- und ADB-Verbindung diagnostizieren")
    usb.add_argument("--json", metavar="DATEI", help="Diagnose als JSON speichern")
    usb.set_defaults(func=cmd_usb)

    fastboot = sub.add_parser("fastboot", help="Fastboot-Geräte und Bootloader-Info (lesend)")
    fastboot.add_argument("--info", action="store_true", help="Alle Fastboot-Variablen ausgeben")
    fastboot.add_argument("--out", metavar="DATEI", help="Rohausgabe speichern")
    fastboot.add_argument("--json", metavar="DATEI", help="Variablen als JSON speichern")
    fastboot.set_defaults(func=cmd_fastboot)

    scrcpy = sub.add_parser("scrcpy", help="scrcpy starten (Spiegelung oder OTG-Blindmodus)")
    scrcpy.add_argument("--otg", action="store_true", help="OTG-Modus ohne ADB (nur Tastatur/Maus)")
    scrcpy.add_argument("--record", metavar="DATEI", help="Spiegelung aufzeichnen")
    scrcpy.add_argument("--download", action="store_true", help="scrcpy bei Bedarf herunterladen")
    scrcpy.set_defaults(func=cmd_scrcpy)

    record = sub.add_parser("record", help="Bildschirmaufnahme erstellen (max. 3 Minuten)")
    record.add_argument("--seconds", type=int, default=60, metavar="SEKUNDEN", help="Dauer (1–180)")
    record.add_argument("--out", metavar="DATEI", help="Zieldatei oder Zielordner")
    record.add_argument("--open", action="store_true", help="Aufnahme öffnen")
    record.set_defaults(func=cmd_record)

    mtp = sub.add_parser("mtp", help="MTP-Speicher einbinden oder öffnen (ohne ADB)")
    mtp.add_argument("--mount", metavar="ORDNER", help="MTP-Speicher in diesen Ordner einbinden")
    mtp.add_argument("--unmount", metavar="ORDNER", help="Eingebundenen MTP-Speicher auswerfen")
    mtp.add_argument("--backend", help="simple-mtpfs, jmtpfs oder aft")
    mtp.add_argument("--open", action="store_true", help="Eingebundenen Ordner öffnen")
    mtp.set_defaults(func=cmd_mtp)

    selftest = sub.add_parser("selftest", help="Eingebaute Funktionsprüfung")
    selftest.set_defaults(func=cmd_selftest)

    version = sub.add_parser("version", help="Version anzeigen")
    version.set_defaults(func=cmd_version)

    # Globale Optionen zusätzlich hinter dem Unterbefehl erlauben, z. B.
    # „androrescue info --device SERIENNUMMER“. SUPPRESS verhindert, dass ein
    # bereits vor dem Unterbefehl gesetzter Wert überschrieben wird.
    for subparser in sub.choices.values():
        subparser.add_argument("--adb", default=argparse.SUPPRESS, help=argparse.SUPPRESS)
        subparser.add_argument("--device", "-s", default=argparse.SUPPRESS, help=argparse.SUPPRESS)
        subparser.add_argument("--verbose", "-v", action="store_true", default=argparse.SUPPRESS, help=argparse.SUPPRESS)
    return parser


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:  # noqa: BLE001 - z. B. windowed EXE ohne Konsole
            pass
    parser = build_parser()
    args = parser.parse_args(argv)
    if not getattr(args, "command", None):
        args.command = "gui"
        args.func = cmd_gui
    try:
        return int(args.func(args) or 0)
    except AdbNotFound as exc:
        print(f"ADB nicht gefunden: {exc}", file=sys.stderr)
        print("Tipp: androrescue doctor --download", file=sys.stderr)
        return 1
    except (AdbError, DeviceError) as exc:
        print(f"Fehler: {exc}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("\nAbgebrochen.", file=sys.stderr)
        return 130
    except BrokenPipeError:
        return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
