"""Eingebaute Funktionsprüfung – läuft auch in der gefrorenen App ohne Testdateien."""

from __future__ import annotations

import sys
import tempfile
from pathlib import Path

from .info import Check, HardwareReport, STATUS_LABELS
from .extras import (
    TOOL_CATALOG,
    choose_scrcpy_asset,
    parse_fastboot_devices,
    parse_fastboot_getvar,
    parse_usb_sysfs,
    scrcpy_command,
)
from .parsers import (
    parse_battery,
    parse_camera_count,
    parse_content_rows,
    parse_devices,
    parse_df,
    parse_getprop,
    parse_meminfo,
    parse_sensors,
    parse_touchscreens,
    parse_wm_size,
)
from .report import hardware_report_html, rescue_report_html
from .rescue import RescueResult
from .util import APP_VERSION, human_size, safe_relpath


def _report(name: str, condition: bool, detail: str = "") -> tuple[str, bool, str]:
    return name, bool(condition), detail


def run_selfcheck(verbose: bool = True) -> int:
    results: list[tuple[str, bool, str]] = []

    devices = parse_devices(
        "List of devices attached\n"
        "ABC123 device usb:1-1 product:panther model:Pixel_7 device:panther transport_id:1\n"
        "XYZ unauthorized usb:1-2 transport_id:2\n"
        "???????????? no permissions (missing udev rules); see [http://example]\n"
    )
    results.append(_report("ADB-Geräteliste", len(devices) == 3 and devices[0].model == "Pixel_7", str(devices)))
    results.append(_report("Gerätestatus", devices[1].state_de == "Nicht autorisiert"))

    battery = parse_battery(
        "Current Battery Service state:\n  AC powered: false\n  USB powered: true\n"
        "  level: 87\n  scale: 100\n  status: 2\n  health: 2\n  voltage: 4301\n  temperature: 291\n"
    )
    results.append(_report("Akku-Parser", battery.get("level") == "87" and battery.get("temperature") == "291"))

    df = parse_df(
        "Filesystem     1K-blocks     Used Available Use% Mounted on\n"
        "/dev/block/dm-4 115343360 73400320  41943040  64% /data\n"
        "/dev/block/dm-5 115343360 73400320  41943040  64% /storage/emulated\n"
    )
    results.append(_report("Speicher-Parser", len(df) == 2 and df[0]["use_percent"] == 64))

    mem = parse_meminfo("MemTotal: 8000000 kB\nMemAvailable: 2000000 kB\nSwapTotal: 0 kB\n")
    results.append(_report("RAM-Parser", mem.get("MemAvailable") == 2_000_000))

    wm = parse_wm_size("Physical size: 1080x2400\nOverride size: 720x1600\nPhysical density: 420\n")
    results.append(_report("Display-Parser", wm["physical"] == "1080x2400" and wm["override"] == "720x1600"))

    props = parse_getprop("[ro.product.model]: [Pixel 7]\n[ro.build.version.sdk]: [34]\n")
    results.append(_report("getprop-Parser", props.get("ro.product.model") == "Pixel 7"))

    sms_raw = (
        "Row: 0 _id=1, address=+491701234567, date=1700000000000, type=1, read=1, "
        "body=Hallo, das ist ein Test\nmit zweiter Zeile\n"
        "Row: 1 _id=2, address=+491709999999, date=1700000100000, type=2, read=1, body=Antwort\n"
    )
    rows = parse_content_rows(sms_raw, ["_id", "address", "date", "type", "read", "body"])
    results.append(
        _report(
            "SMS-Parser",
            len(rows) == 2 and rows[0]["body"] == "Hallo, das ist ein Test\nmit zweiter Zeile",
            repr(rows[0]) if rows else "keine Zeilen",
        )
    )

    sensors = parse_sensors(
        "0x0000) accel | Bosch | type: android.sensor.accelerometer(1)\n"
        "0x0001) gyro | Bosch | type: android.sensor.gyroscope(4)\n"
    )
    results.append(_report("Sensor-Parser", len(sensors) == 2 and "accelerometer" in sensors))

    touch = parse_touchscreens(
        "  Input Device 3: touchscreen\n    Sources: 0x00001002\n"
        "  Device 4: himax-touchscreen\n    Sources: 0x00001002\n"
        "  Device 5: gpio_keys\n    Sources: 0x00000001\n"
    )
    results.append(
        _report(
            "Touchscreen-Parser",
            touch == ["touchscreen", "himax-touchscreen"],
            str(touch),
        )
    )

    cameras = parse_camera_count("Number of camera devices: 3\nCamera ID: 0\nCamera ID: 1\n")
    results.append(_report("Kamera-Parser", cameras == 3))

    unsafe = safe_relpath("../../etc/passwd")
    results.append(_report("Pfad-Sicherheit", unsafe.as_posix() == "etc/passwd", unsafe.as_posix()))
    results.append(_report("Größenformat", human_size(1536) == "1,5 KB", human_size(1536)))

    report = HardwareReport(
        generated="2026-01-01T12:00:00+01:00",
        serial="ABC123",
        model="Testgerät",
        android="14 (API 34)",
        checks=[
            Check("Gerät", "Modell", "Testgerät", "ok"),
            Check("Akku", "Temperatur", "41,0 °C", "warn", "Testdetail"),
            Check("Speicher", "Frei", "0 B", "fail"),
        ],
        device={"serial": "ABC123"},
    )
    html = hardware_report_html(report)
    results.append(_report("Hardware-Bericht", "<html" in html and "Testgerät" in html and "Hinweis" in html))
    results.append(_report("Status-Labels", STATUS_LABELS["fail"] == "Fehler"))

    result = RescueResult(
        dest="/tmp/AndroRescue_Test",
        device={"model": "Testgerät", "android": "14", "adb_serial": "ABC123"},
        files=2,
        bytes=2048,
        categories={"dcim": {"label": "Kamera", "files": 2, "bytes": 2048, "skipped": 0, "errors": 0, "status": "fertig"}},
    )
    rescue_html = rescue_report_html(result)
    results.append(_report("Rettungs-Bericht", "Datenrettung abgeschlossen" in rescue_html and "Kamera" in rescue_html))

    with tempfile.TemporaryDirectory() as temp:
        path = Path(temp) / "test.html"
        path.write_text(html, encoding="utf-8")
        results.append(_report("Dateisystem", path.exists() and path.stat().st_size > 100))

    try:
        import tkinter  # noqa: F401

        gui_ok, gui_detail = True, "Tkinter verfügbar"
    except Exception as exc:  # noqa: BLE001
        gui_ok, gui_detail = False, f"Tkinter fehlt: {exc}"
    results.append(_report("GUI (Tkinter)", gui_ok, gui_detail))

    try:
        from .adb import find_adb, Adb

        adb_path = find_adb()
        if adb_path:
            version = Adb(adb_path).version()
            results.append(_report("ADB", True, version))
        else:
            # Kein Fehler: Platform-Tools lassen sich direkt in der App nachladen.
            results.append(_report("ADB", True, "nicht im PATH – kann in der App heruntergeladen werden"))
    except Exception as exc:  # noqa: BLE001
        results.append(_report("ADB", False, str(exc)))

    fastboot_devices = parse_fastboot_devices(
        "List of devices attached\nABC123\tfastboot\nXYZ\tfastbootd\n"
    )
    fastboot_vars = parse_fastboot_getvar(
        "(bootloader) product: test\n(bootloader) current-slot: a\n"
        "finished. total time: 0.001s\n"
    )
    results.append(
        _report(
            "Fastboot-Parser",
            len(fastboot_devices) == 2 and fastboot_vars.get("current-slot") == "a",
        )
    )

    otg_command = scrcpy_command("/opt/scrcpy", serial="ABC123", otg=True, record="/tmp/x.mp4")
    results.append(
        _report(
            "scrcpy-OTG",
            "--otg" in otg_command and "--record" not in otg_command,
            " ".join(otg_command),
        )
    )
    asset = choose_scrcpy_asset(
        [{"name": "scrcpy-linux-x86_64-v5.0.1.tar.gz"}], "linux", "x86_64"
    )
    results.append(_report("scrcpy-Download", bool(asset), (asset or {}).get("name", "")))
    results.append(
        _report(
            "Werkzeugkatalog",
            len(TOOL_CATALOG) >= 15 and any(tool.key == "scrcpy" for tool in TOOL_CATALOG),
            f"{len(TOOL_CATALOG)} Werkzeuge",
        )
    )

    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        entry = root / "1-4"
        entry.mkdir()
        (entry / "idVendor").write_text("04e8\n", encoding="utf-8")
        (entry / "idProduct").write_text("6860\n", encoding="utf-8")
        (entry / "busnum").write_text("1\n", encoding="utf-8")
        (entry / "devnum").write_text("9\n", encoding="utf-8")
        (entry / "serial").write_text("TEST123\n", encoding="utf-8")
        usb = parse_usb_sysfs(root)
        results.append(
            _report(
                "USB-Diagnose",
                len(usb) == 1 and usb[0].android and usb[0].vid_pid == "04e8:6860",
                usb[0].label if usb else "kein Gerät",
            )
        )

    failures = sum(1 for _, ok, _ in results if not ok)
    if verbose:
        encoding = (getattr(sys.stdout, "encoding", None) or "utf-8").lower()
        unicode_ok = encoding.replace("-", "") in {"utf8", "utf8mb4", "cp65001"}
        for name, ok, detail in results:
            symbol = ("✓" if ok else "✗") if unicode_ok else ("[OK]" if ok else "[FEHLER]")
            line = f"  {symbol} {name}"
            if detail:
                line += f" – {detail}"
            print(line)
        print()
        if failures:
            print(f"Selbsttest: {failures} von {len(results)} Prüfungen fehlgeschlagen.")
        else:
            print(f"Selbsttest: alle {len(results)} Prüfungen erfolgreich (AndroRescue {APP_VERSION}).")
    return 1 if failures else 0
