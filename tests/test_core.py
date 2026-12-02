"""Unit-Tests für Parser, Hilfsfunktionen und Berichte (ohne Gerät)."""

from __future__ import annotations

import json
import sys
from datetime import datetime
from pathlib import Path

import pytest

from androrescue import parsers, report
from androrescue.info import Check, HardwareReport, HardwareChecker, quick_info
from androrescue.rescue import CATEGORIES, CATEGORY_ORDER, DEFAULT_CATEGORIES, RescueResult
from androrescue.util import (
    human_duration,
    human_size,
    parse_bool,
    safe_component,
    safe_relpath,
    sh_quote,
    truncate,
)


# --------------------------------------------------------------------- Parser
DEVICES = """List of devices attached
R58M12345\tdevice product:beyond1lte model:SM_G973F device:beyond1 transport:usb
0123456789ABCDEF\tunauthorized usb:1-1 transport_id:2
emulator-5554\toffline
deadbeef\tno permissions (user in plugdev group; are your udev rules wrong?); see [http://developer.android.com/tools/device.html]
"""


def test_parse_devices_states_and_labels():
    devices = parsers.parse_devices(DEVICES)
    assert [device.serial for device in devices] == [
        "R58M12345",
        "0123456789ABCDEF",
        "emulator-5554",
        "deadbeef",
    ]
    ready = devices[0]
    assert ready.ready
    assert ready.model == "SM_G973F"
    assert "SM G973F" in ready.label or "SM_G973F" in ready.label
    assert devices[1].state == "unauthorized"
    assert not devices[1].ready
    assert "autorisiert" in devices[1].state_de.lower()
    assert devices[2].state == "offline"
    assert devices[3].state == "no permissions"


def test_parse_devices_ignores_header_and_empty_lines():
    assert parsers.parse_devices("List of devices attached\n\n") == []
    assert parsers.parse_devices("") == []


def test_parse_battery_and_sysfs():
    battery = parsers.parse_battery(
        """
Current Battery Service state:
  AC powered: false
  USB powered: true
  status: 2
  health: 2
  level: 87
  scale: 100
  voltage: 4201
  temperature: 315
  technology: Li-ion
"""
    )
    assert battery["level"] == "87"
    assert battery["health"] == "2"
    assert parsers.battery_health_label(battery["health"]) == "Gut"
    assert "geladen" in parsers.battery_status_label(battery["status"])

    sysfs = parsers.parse_battery_sysfs("capacity=90\nstatus=Charging\nhealth=Good\n")
    assert sysfs["capacity"] == "90"
    assert sysfs["status"] == "Charging"


def test_parse_df_and_meminfo():
    df_rows = parsers.parse_df(
        """Filesystem     1K-blocks     Used Available Use% Mounted on
/dev/block/dm-4 116431448 54231232  62200216  47% /data
/dev/block/dm-5  11643144  3123120   8520024  27% /storage/emulated
"""
    )
    assert len(df_rows) == 2
    assert df_rows[0]["available_kb"] == 62200216
    assert int(df_rows[0]["use_percent"]) == 47

    mem = parsers.parse_meminfo(
        """MemTotal:        7845120 kB
MemFree:          512000 kB
MemAvailable:    3010560 kB
"""
    )
    assert mem["MemTotal"] == 7845120
    assert mem["MemAvailable"] == 3010560


def test_parse_getprop_rejoins_multiline_value():
    props = parsers.parse_getprop(
        """[ro.product.model]: [Pixel 7]
[ro.build.fingerprint]: [google/panther/panther:14/AP1A.240505.004/1:user/release-keys]
[persist.sys.timezone]: [Europe/Berlin]
"""
    )
    assert props["ro.product.model"] == "Pixel 7"
    assert props["ro.build.fingerprint"].endswith("release-keys")


def test_parse_wm_size_and_density():
    wm = parsers.parse_wm_size(
        """Physical size: 1080x2400
Override size: 720x1600
Physical density: 420
Override density: 320
"""
    )
    assert wm["physical"] == "1080x2400"
    assert wm["override"] == "720x1600"
    assert wm["density_physical"] == "420"
    assert wm["density_override"] == "320"


def test_parse_content_rows_tolerates_commas_and_newlines():
    raw = (
        "Row: 0 _id=1, address=+491234, date=1700000000000, type=1, read=1, "
        "body=Hallo, Welt!\n"
        "Row: 1 _id=2, address=+495555, date=1700000100000, type=2, read=0, "
        "body=Mehrzeilige\nNachricht\n"
    )
    rows = parsers.parse_content_rows(raw, ["_id", "address", "date", "type", "read", "body"])
    assert len(rows) == 2
    assert rows[0]["body"] == "Hallo, Welt!"
    assert rows[1]["body"] == "Mehrzeilige\nNachricht"
    assert parsers.sms_type_label(rows[0]["type"]) == "Empfangen"
    assert parsers.sms_type_label(rows[1]["type"]) == "Gesendet"


def test_parse_thermal_sensors_and_touch():
    thermal = parsers.parse_thermal(
        """Thermal Status: 2
Temperature{mValue=38.5, mType=0, mName=CPU}
Temperature{mValue=41.2, mType=0, mName=GPU}
"""
    )
    assert thermal["status"] == 2
    assert thermal["max_temp"] == 41.2
    assert len(thermal["temperatures"]) == 2

    sensors = parsers.parse_sensors(
        "0x00000000) android.sensor.accelerometer | Bosch\n"
        "0x00000001) android.sensor.magnetometer | AKM\n"
        "0x00000002) android.sensor.proximity | ST\n"
    )
    assert sensors == ["accelerometer", "magnetometer", "proximity"]
    touch = (
        "Input Device 0: touchscreen\n"
        "  Sources: 0x00001002\n"
        "Input Device 1: gpio-keys\n"
        "  Sources: 0x00000001\n"
    )
    assert parsers.parse_touchscreens(touch) == ["touchscreen"]
    assert parsers.count_input_devices(touch) == 2

    samsung_touch = (
        "Input Reader State (Nums of device: 2):\n"
        "  Device 3: himax-touchscreen\n"
        "    Sources: 0x00001002\n"
        "  Device 4: gpio_keys\n"
        "    Sources: 0x00000001\n"
    )
    assert parsers.parse_touchscreens(samsung_touch) == ["himax-touchscreen"]
    assert parsers.count_input_devices(samsung_touch) == 2
    assert parsers.parse_camera_count("Camera ID: 0\nCamera ID: 1\n") == 2


def test_parse_network_uptime_and_features():
    assert parsers.parse_ipv4("3: wlan0    inet 192.168.1.42/24 brd 192.168.1.255") == "192.168.1.42"
    assert parsers.parse_uptime("12345.67 98765.43") == 12345
    features = parsers.parse_pm_features("feature:android.hardware.camera\nfeature:android.hardware.nfc\n")
    assert "android.hardware.camera" in features
    assert parsers.parse_wifi_enabled("Wi-Fi is enabled") is True
    assert parsers.parse_wifi_enabled("Wi-Fi is disabled") is False
    assert parsers.parse_wifi_enabled("unknown") is None
    assert parsers.parse_dumpsys_boolean("Secure: true", "Secure") is True


def test_parse_packages_with_paths():
    packages = parsers.parse_packages_with_paths(
        "package:/data/app/~~abc==/com.example.app-1/base.apk=com.example.app\n"
        "package:/system/priv-app/Settings/Settings.apk=com.android.settings\n"
        "not a package line\n"
    )
    assert packages == [
        ("com.example.app", "/data/app/~~abc==/com.example.app-1/base.apk"),
        ("com.android.settings", "/system/priv-app/Settings/Settings.apk"),
    ]


# ---------------------------------------------------------------------- Util
def test_human_size_and_duration_german():
    assert human_size(0) == "0 B"
    assert human_size(1024) == "1,0 KB"
    assert human_size(1024**2 * 3.5) == "3,5 MB"
    assert human_size(None) == "–"
    assert human_duration(0) == "0 Sek"
    assert human_duration(90) == "1 Min 30 Sek"
    assert human_duration(3661) == "1 Std 1 Min"
    assert human_duration(90000) == "1 T 1 Std"


def test_safe_component_and_relpath():
    assert safe_component('Pixel 7: "Test"') == "Pixel 7_ _Test_"
    assert safe_component("CON") == "_CON"
    assert safe_component("") == "unbenannt"
    assert safe_component("a" * 200, max_length=30) == "a" * 30

    assert safe_relpath("/sdcard/DCIM/Camera/IMG_1.jpg") == Path("sdcard", "DCIM", "Camera", "IMG_1.jpg")
    assert safe_relpath("../../etc/passwd") == Path("etc", "passwd")
    assert safe_relpath("C:/Windows/system32") == Path("Windows", "system32")
    with pytest.raises(ValueError):
        safe_relpath("..")


def test_sh_quote_and_helpers():
    assert sh_quote("hello") == "'hello'"
    assert sh_quote("it's") == "'it'\\''s'"
    assert truncate("a" * 100, 40).endswith("(gekürzt)")
    assert len(truncate("a" * 100, 40)) <= 40
    assert parse_bool("YES") is True
    assert parse_bool("0") is False
    assert parse_bool("vielleicht") is False


# ------------------------------------------------------------------- Berichte
def _sample_report() -> HardwareReport:
    return HardwareReport(
        generated="2026-01-01T10:00:05+01:00",
        serial="ABC123",
        model="Pixel 7",
        android="14",
        device={"serial": "ABC123", "build": "AP1A", "security_patch": "2025-12-01"},
        checks=[
            Check("Akku", "Ladestand", "87 %", "ok", "Akku ist in gutem Zustand."),
            Check("Akku", "Temperatur", "41,2 °C", "warn", "Etwas warm."),
            Check("Speicher", "Frei", "12 GB", "ok"),
            Check("System", "Sicherheitspatch", "2025-12-01", "info"),
        ],
    )


def test_hardware_report_counts_and_verdict():
    report_model = _sample_report()
    counts = report_model.counts()
    assert counts["ok"] == 2
    assert counts["warn"] == 1
    assert counts["info"] == 1
    assert counts["fail"] == 0
    assert report_model.verdict_status in {"ok", "warn"}
    assert "Auffälligkeit" in report_model.verdict


def test_hardware_json_and_html_are_complete():
    report_model = _sample_report()
    data = report.hardware_json(report_model)
    assert data["model"] == "Pixel 7"
    assert data["counts"]["ok"] == 2
    assert len(data["checks"]) == 4
    assert json.dumps(data, ensure_ascii=False)

    html = report.hardware_report_html(report_model)
    assert html.lstrip().lower().startswith("<!doctype html>")
    assert "Pixel 7" in html
    assert "Ladestand" in html
    assert "&" not in html.split("<body", 1)[0]


def test_rescue_report_html_contains_exports_and_errors():
    result = RescueResult(
        dest="/tmp/AndroRescue_test",
        files=2,
        bytes=2048,
        skipped=1,
        errors=[{"path": "/sdcard/DCIM/defekt.jpg", "error": "Permission denied", "category": "dcim"}],
        exports={"sms": "/tmp/AndroRescue_test/exports/sms.csv"},
        reports={},
    )
    html = report.rescue_report_html(result)
    assert "AndroRescue" in html
    assert "sms.csv" in html or "exports" in html
    assert "Permission denied" in html
    assert "2" in html


def test_rescue_categories_are_consistent():
    assert len(CATEGORY_ORDER) == len(set(CATEGORY_ORDER))
    assert set(CATEGORY_ORDER) == set(CATEGORIES)
    assert set(DEFAULT_CATEGORIES) <= set(CATEGORY_ORDER)
    for key in CATEGORY_ORDER:
        category = CATEGORIES[key]
        assert category.key == key
        assert category.label
        if key != "extsd":
            assert category.paths
            assert all(path.startswith("/sdcard/") for path in category.paths)
    assert CATEGORIES["appdata"].restricted


class _EmptyAdb:
    """Gerät, das nur Systemeigenschaften liefert – alle anderen Abfragen leer."""

    def props(self, serial: str) -> dict[str, str]:
        return {
            "ro.product.manufacturer": "Test",
            "ro.product.model": "Leergerät",
            "ro.product.device": "empty",
            "ro.build.version.release": "14",
            "ro.build.version.sdk": "34",
            "ro.build.display.id": "TEST.1",
            "ro.serialno": serial,
        }

    def shell_output(self, serial: str, command: str, timeout: float = 60.0, default: str = "") -> str:
        return default


def test_hardware_checker_survives_empty_device():
    report_model = HardwareChecker(_EmptyAdb(), "EMPTY123").collect()
    assert report_model.model == "Test Leergerät"
    assert report_model.android == "14 (API 34)"
    assert report_model.serial == "EMPTY123"
    assert report_model.checks
    assert report_model.counts()["warn"] > 0
    html = report.hardware_report_html(report_model)
    assert "Leergerät" in html


def test_quick_info_with_empty_device():
    info = quick_info(_EmptyAdb(), "EMPTY123")
    assert info["model"] == "Test Leergerät"
    assert info["android"] == "14 (API 34)"
    assert info["battery_health"] == "Unbekannt"
    assert info["serial"] == "EMPTY123"


# --------------------------------------------------------------- Zusatzwerkzeuge
def test_fastboot_parsers():
    from androrescue.extras import parse_fastboot_devices, parse_fastboot_getvar

    devices = parse_fastboot_devices(
        "List of devices attached\n"
        "R58M12345\tfastboot\n"
        "ABC123\tfastbootd\n"
        "\n"
    )
    assert [device.serial for device in devices] == ["R58M12345", "ABC123"]
    assert devices[1].state == "fastbootd"

    variables = parse_fastboot_getvar(
        "(bootloader) product: beyond1\n"
        "(bootloader) current-slot: a\n"
        "(bootloader) secure: yes\n"
        "finished. total time: 0.001s\n"
    )
    assert variables["product"] == "beyond1"
    assert variables["current-slot"] == "a"
    assert "finished. total time: 0.001s" not in variables


@pytest.mark.skipif(sys.platform != "linux", reason="sysfs ist Linux-spezifisch")
def test_usb_sysfs_parsing(tmp_path):
    from androrescue.extras import parse_usb_sysfs

    device = tmp_path / "1-4"
    device.mkdir()
    (device / "idVendor").write_text("04e8\n", encoding="utf-8")
    (device / "idProduct").write_text("6860\n", encoding="utf-8")
    (device / "busnum").write_text("1\n", encoding="utf-8")
    (device / "devnum").write_text("9\n", encoding="utf-8")
    (device / "manufacturer").write_text("SAMSUNG\n", encoding="utf-8")
    (device / "product").write_text("SAMSUNG_Android\n", encoding="utf-8")
    (device / "serial").write_text("R9PR201RSRJ\n", encoding="utf-8")
    interface = device / "1-4:1.0"
    interface.mkdir()
    (interface / "bInterfaceClass").write_text("ff\n", encoding="utf-8")
    (interface / "bInterfaceSubClass").write_text("42\n", encoding="utf-8")

    devices = parse_usb_sysfs(tmp_path)
    assert len(devices) == 1
    assert devices[0].android
    assert devices[0].vid_pid == "04e8:6860"
    assert devices[0].location == "1/9"
    assert "SAMSUNG_Android" in devices[0].label


def test_scrcpy_asset_selection():
    from androrescue.extras import choose_scrcpy_asset

    assets = [
        {"name": "scrcpy-linux-aarch64-v5.0.1.tar.gz"},
        {"name": "scrcpy-linux-x86_64-v5.0.1.tar.gz"},
        {"name": "scrcpy-win64-v5.0.1.zip"},
    ]
    linux = choose_scrcpy_asset(assets, "linux", "x86_64")
    assert linux and linux["name"] == "scrcpy-linux-x86_64-v5.0.1.tar.gz"
    windows = choose_scrcpy_asset(assets, "win32", "AMD64")
    assert windows and windows["name"] == "scrcpy-win64-v5.0.1.zip"


def test_scrcpy_command_otg_has_no_record():
    from androrescue.extras import scrcpy_command

    command = scrcpy_command("/usr/bin/scrcpy", serial="ABC", otg=True, record="/tmp/x.mp4")
    assert "--otg" in command
    assert "--serial" in command and "ABC" in command
    assert "--record" not in command


def test_fastboot_getvars_uses_serial_flag(monkeypatch):
    from androrescue import extras

    captured = {}

    class Result:
        stdout = ""
        stderr = "(bootloader) product: test\n"

    def fake(args, timeout=30.0):
        captured["args"] = args
        return Result()

    monkeypatch.setattr(extras, "_run_capture", fake)
    variables, _raw = extras.fastboot_getvars("/usr/bin/fastboot", "ABC123")
    assert captured["args"] == ["/usr/bin/fastboot", "-s", "ABC123", "getvar", "all"]
    assert variables["product"] == "test"


def test_gui_scrcpy_uses_tools_implementation():
    """Regression: OverviewMixin darf die neue scrcpy-Logik nicht überschreiben."""
    from androrescue.gui.app import App
    from androrescue.gui.tools_tab import ToolsMixin

    assert App._scrcpy is ToolsMixin._scrcpy
    assert App._scrcpy_otg is ToolsMixin._scrcpy_otg
    assert App._scrcpy_setup is ToolsMixin._scrcpy_setup


def test_cli_global_device_before_and_after_subcommand():
    from androrescue.cli import build_parser

    parser = build_parser()
    assert parser.parse_args(["--device", "ABC", "info"]).device == "ABC"
    assert parser.parse_args(["info", "--device", "ABC"]).device == "ABC"
    assert parser.parse_args(["info"]).device is None


def test_mtp_status_text_reports_capability(monkeypatch):
    from androrescue import extras

    monkeypatch.setattr(extras, "gvfs_mtp_mounts", lambda: [])
    monkeypatch.setattr(extras, "mtp_mount_backends", lambda: [])
    monkeypatch.setattr(extras, "mtp_backends", lambda: [])
    assert "Kein MTP-Werkzeug" in extras.mtp_status_text()

    monkeypatch.setattr(extras, "mtp_backends", lambda: [("mtp-detect", "/usr/bin/mtp-detect")])
    assert "Nur Diagnose" in extras.mtp_status_text()

    monkeypatch.setattr(
        extras, "mtp_mount_backends", lambda: [("simple-mtpfs", "/usr/bin/simple-mtpfs")]
    )
    assert "Bereit" in extras.mtp_status_text()

    monkeypatch.setattr(
        extras, "gvfs_mtp_mounts", lambda: [Path("/run/user/1000/gvfs/mtp:host=test")]
    )
    assert "Eingebunden:" in extras.mtp_status_text()
