"""Externe Helfer, USB-Diagnose, Fastboot, MTP und scrcpy.

AndroRescue liefert bewusst keine fremden Binärdateien mit. Dieses Modul
erkennt vorhandene Werkzeuge, startet sie kontrolliert und kann scrcpy auf
Wunsch direkt von GitHub nachladen. Alle Fastboot-Abfragen sind lesend.
"""

from __future__ import annotations

import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import urllib.error
import urllib.request
import zipfile
from dataclasses import dataclass, field
from pathlib import Path

from .i18n import tr
from .util import data_dir, is_linux, is_windows, which

# ---------------------------------------------------------------------------
# Bekannte Android-Hersteller (USB Vendor IDs)
# ---------------------------------------------------------------------------

ANDROID_VENDORS: dict[str, str] = {
    "18d1": "Google / Nexus / Pixel",
    "04e8": "Samsung",
    "2717": "Xiaomi / Redmi / POCO",
    "12d1": "Huawei / Honor",
    "2a70": "OnePlus",
    "22d9": "Oppo",
    "2d95": "Vivo / iQOO / Realme",
    "22b8": "Motorola",
    "1004": "LG",
    "0bb4": "HTC",
    "0b05": "Asus",
    "2ae5": "Fairphone",
    "2e04": "Nokia / Nothing",
    "1ebf": "Wiko",
    "1bbb": "Alcatel / TCL",
    "0e8d": "MediaTek",
    "05c6": "Qualcomm",
    "413c": "Dell",
    "19d2": "ZTE",
    "0fce": "Sony / Sony Ericsson",
}


def android_vendor(vendor_id: str) -> str | None:
    return ANDROID_VENDORS.get(str(vendor_id).lower())


# ---------------------------------------------------------------------------
# Katalog externer Werkzeuge
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class ExternalTool:
    key: str
    name: str
    purpose: str
    url: str
    commands: tuple[str, ...] = ()
    risk: str = "safe"
    note: str = ""


TOOL_CATALOG: tuple[ExternalTool, ...] = (
    ExternalTool(
        "adb",
        "adb (Android Platform-Tools)",
        "Geräteverbindung, Shell, Dateien sichern, Diagnose",
        "https://developer.android.com/tools/releases/platform-tools",
        ("adb",),
    ),
    ExternalTool(
        "fastboot",
        "fastboot",
        "Bootloader-Info, Partitionen und Neustarts (lesende Abfragen)",
        "https://developer.android.com/tools/releases/platform-tools",
        ("fastboot",),
    ),
    ExternalTool(
        "scrcpy",
        "scrcpy",
        "Bildschirmspiegelung, Fernsteuerung und OTG-Blindmodus",
        "https://github.com/Genymobile/scrcpy",
        ("scrcpy",),
    ),
    ExternalTool(
        "simple-mtpfs",
        "simple-mtpfs",
        "MTP-Speicher unter Linux einbinden (ohne ADB)",
        "https://github.com/phatina/simple-mtpfs",
        ("simple-mtpfs",),
        note="Benötigt FUSE. Nützlich, wenn USB-Debugging aus ist.",
    ),
    ExternalTool(
        "jmtpfs",
        "jmtpfs",
        "Alternative zum Einbinden von MTP-Speicher unter Linux",
        "https://github.com/kiorky/jmtpfs",
        ("jmtpfs",),
        note="Benötigt FUSE.",
    ),
    ExternalTool(
        "aft",
        "Android File Transfer (aft)",
        "MTP-Dateitransfer unter Linux",
        "https://github.com/Who8MyLunch/Android-File-Transfer-for-Linux",
        ("aft",),
    ),
    ExternalTool(
        "gvfs",
        "GVFS / gio",
        "MTP-Geräte im Dateimanager einbinden",
        "https://wiki.gnome.org/Projects/gvfs",
        ("gio", "gvfs-mount"),
        note="Auf vielen Linux-Desktops bereits vorhanden.",
    ),
    ExternalTool(
        "heimdall",
        "Heimdall",
        "Samsung Download-Mode: PIT lesen, Firmware schreiben",
        "https://github.com/Benjamin-Dobell/Heimdall",
        ("heimdall",),
        risk="advanced",
        note="Schreibende Funktionen können das Gerät unbrauchbar machen. Nur lesend verwenden.",
    ),
    ExternalTool(
        "mtkclient",
        "MTKClient",
        "MediaTek-Bootloader, Partitionen lesen/schreiben",
        "https://github.com/bkerler/mtkclient",
        ("mtk", "mtkclient"),
        risk="risky",
        note="Kann Schutzmechanismen umgehen und Daten zerstören. Nur für erfahrene Anwender.",
    ),
    ExternalTool(
        "edl",
        "EDL (Qualcomm)",
        "Qualcomm-EDL-Modus, Partitionen lesen/schreiben",
        "https://github.com/bkerler/edl",
        ("edl",),
        risk="risky",
        note="Benötigt passende Firehose-Loader. Falsche Nutzung kann das Gerät löschen.",
    ),
    ExternalTool(
        "signalbackup-tools",
        "signalbackup-tools",
        "Signal-Backups mit Passphrase entschlüsseln",
        "https://github.com/bepaald/signalbackup-tools",
        ("signalbackup-tools",),
        risk="advanced",
        note="Benötigt das Backup und die 30-stellige Passphrase.",
    ),
    ExternalTool(
        "wa-crypt-tools",
        "wa-crypt-tools",
        "WhatsApp-Crypt-Backups mit Key entschlüsseln",
        "https://github.com/ElDavoo/wa-crypt-tools",
        ("wa-crypt-tools", "wacrypt"),
        risk="advanced",
        note="Der Key liegt normalerweise nur in den App-Daten (Root nötig).",
    ),
    ExternalTool(
        "aleapp",
        "ALEAPP",
        "Forensische Auswertung von Android-Dumps",
        "https://github.com/abrignoni/ALEAPP",
        ("aleapp",),
        risk="advanced",
    ),
    ExternalTool(
        "mvt",
        "MVT",
        "Mobile Verification Toolkit: Indikatoren und Spuren prüfen",
        "https://github.com/mvt-project/mvt",
        ("mvt-android", "mvt"),
        risk="advanced",
    ),
    ExternalTool(
        "testdisk",
        "TestDisk",
        "Partitionen und Datenträger prüfen/wiederherstellen",
        "https://www.cgsecurity.org/wiki/TestDisk",
        ("testdisk",),
        risk="advanced",
    ),
    ExternalTool(
        "photorec",
        "PhotoRec",
        "Dateien aus Images und Datenträgern carven",
        "https://www.cgsecurity.org/wiki/PhotoRec",
        ("photorec",),
        risk="advanced",
    ),
    ExternalTool(
        "abe",
        "Android Backup Extractor",
        "Alte adb-Backups (.ab) entpacken",
        "https://github.com/nelenkov/android-backup-extractor",
        ("abe", "adb-backup-extractor"),
        risk="advanced",
    ),
    ExternalTool(
        "payload-dumper-go",
        "payload-dumper-go",
        "OTA-Updatepakete entpacken (Firmware-Analyse)",
        "https://github.com/ssut/payload-dumper-go",
        ("payload-dumper-go",),
        risk="advanced",
    ),
)


def _executable(name: str) -> str | None:
    if is_windows() and not name.lower().endswith(".exe"):
        found = which(name + ".exe")
        if found:
            return found
    return which(name)


def find_fastboot(adb_path: str | None = None) -> str | None:
    """Sucht fastboot neben adb, in den Platform-Tools und im PATH."""
    name = "fastboot.exe" if is_windows() else "fastboot"
    candidates: list[Path] = []
    if adb_path:
        candidates.append(Path(adb_path).expanduser().parent / name)
    candidates.append(data_dir() / "platform-tools" / name)
    if getattr(sys, "frozen", False):
        candidates.append(Path(sys.executable).resolve().parent / "platform-tools" / name)
        candidates.append(
            Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent)) / "platform-tools" / name
        )
    found = shutil.which("fastboot")
    if found:
        candidates.append(Path(found))
    if is_windows():
        local = os.environ.get("LOCALAPPDATA")
        if local:
            candidates.append(Path(local) / "Android" / "Sdk" / "platform-tools" / name)
    elif sys.platform == "darwin":
        candidates.append(Path.home() / "Library" / "Android" / "sdk" / "platform-tools" / name)
    else:
        candidates.extend(
            [
                Path("/usr/bin/fastboot"),
                Path("/usr/local/bin/fastboot"),
                Path("/opt/android-sdk/platform-tools/fastboot"),
                Path("/opt/android/platform-tools/fastboot"),
                Path.home() / "Android" / "Sdk" / "platform-tools" / "fastboot",
            ]
        )
    for candidate in candidates:
        try:
            if candidate.is_file() and (is_windows() or os.access(candidate, os.X_OK)):
                return str(candidate.resolve())
        except OSError:
            continue
    return None


def find_external(tool: ExternalTool | str, adb_path: str | None = None) -> str | None:
    if isinstance(tool, str):
        tool = next((item for item in TOOL_CATALOG if item.key == tool), None)  # type: ignore[assignment]
        if tool is None:
            return None
    if tool.key == "scrcpy":
        return find_scrcpy()
    if tool.key == "fastboot":
        return find_fastboot(adb_path)
    if tool.key == "adb":
        from .adb import find_adb

        return find_adb(adb_path)
    for command in tool.commands:
        path = _executable(command)
        if path:
            return path
    return None


def tool_rows(adb_path: str | None = None) -> list[tuple[ExternalTool, str | None]]:
    return [(tool, find_external(tool, adb_path)) for tool in TOOL_CATALOG]


def external_tools_text(adb_path: str | None = None) -> str:
    lines = [tr("Externe Werkzeuge"), "=" * 60]
    for tool, path in tool_rows(adb_path):
        marker = "✓" if path else "–"
        risk = {"safe": "", "advanced": tr(" [erweitert]"), "risky": tr(" [riskant]")}.get(tool.risk, "")
        status = path or tr("nicht gefunden")
        lines.append(f"{marker} {tool.name}{risk}")
        lines.append(f"    {tr(tool.purpose)}")
        lines.append("    " + tr("Status: {status}", status=status))
        if tool.note:
            lines.append("    " + tr("Hinweis: {note}", note=tr(tool.note)))
        lines.append(f"    {tool.url}")
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


# ---------------------------------------------------------------------------
# Fastboot
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class FastbootDevice:
    serial: str
    state: str = "fastboot"


def parse_fastboot_devices(text: str) -> list[FastbootDevice]:
    devices: list[FastbootDevice] = []
    seen: set[str] = set()
    for raw in (text or "").splitlines():
        line = raw.strip()
        if not line or line.lower().startswith("list of devices"):
            continue
        if line.startswith("(") or line.lower().startswith("finished"):
            continue
        parts = line.split()
        if len(parts) < 2:
            continue
        serial, state = parts[0], parts[1]
        if serial in seen:
            continue
        seen.add(serial)
        devices.append(FastbootDevice(serial=serial, state=state))
    return devices


def parse_fastboot_getvar(text: str) -> dict[str, str]:
    """Parst ``fastboot getvar all`` (Ausgabe erfolgt meist auf stderr)."""
    values: dict[str, str] = {}
    for raw in (text or "").splitlines():
        line = raw.strip()
        if not line:
            continue
        line = re.sub(r"^\((?:bootloader|fastboot)\)\s*", "", line, flags=re.I)
        if line.lower().startswith("finished"):
            continue
        if ":" not in line:
            continue
        key, value = line.split(":", 1)
        key = key.strip()
        value = value.strip()
        if not key or key.lower() == "all":
            continue
        if key not in values and value:
            values[key] = value
    return values


def _run_capture(args: list[str], timeout: float = 30.0) -> subprocess.CompletedProcess:
    return subprocess.run(
        args,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        timeout=timeout,
        text=True,
        encoding="utf-8",
        errors="replace",
    )


def fastboot_devices(path: str, timeout: float = 20.0) -> tuple[list[FastbootDevice], str]:
    result = _run_capture([path, "devices"], timeout=timeout)
    text = (result.stdout or "") + "\n" + (result.stderr or "")
    return parse_fastboot_devices(text), text.strip()


def fastboot_getvars(
    path: str, serial: str | None = None, timeout: float = 45.0
) -> tuple[dict[str, str], str]:
    args = [path]
    if serial:
        args.extend(["-s", serial])
    args.extend(["getvar", "all"])
    result = _run_capture(args, timeout=timeout)
    text = (result.stdout or "") + "\n" + (result.stderr or "")
    return parse_fastboot_getvar(text), text.strip()


def fastboot_info_text(variables: dict[str, str]) -> str:
    if not variables:
        return tr("Keine Fastboot-Variablen gelesen.")
    lines = []
    for key in sorted(variables):
        lines.append(f"{key}: {variables[key]}")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# USB-Diagnose
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class UsbDevice:
    bus: str = ""
    device: str = ""
    vendor_id: str = ""
    product_id: str = ""
    vendor: str = ""
    product: str = ""
    serial: str = ""
    interfaces: tuple[str, ...] = field(default_factory=tuple)
    android: bool = False

    @property
    def vid_pid(self) -> str:
        return f"{self.vendor_id}:{self.product_id}"

    @property
    def label(self) -> str:
        name = " ".join(part for part in (self.vendor, self.product) if part).strip()
        return name or self.vid_pid

    @property
    def location(self) -> str:
        if self.bus and self.device:
            return f"{self.bus}/{self.device}"
        return self.bus or "?"


def _read_text(path: Path, default: str = "") -> str:
    try:
        return path.read_text(encoding="utf-8", errors="replace").strip()
    except OSError:
        return default


def parse_usb_sysfs(base: str | Path = "/sys/bus/usb/devices") -> list[UsbDevice]:
    root = Path(base)
    if not root.is_dir():
        return []
    devices: list[UsbDevice] = []
    for entry in sorted(root.iterdir()):
        if not entry.is_dir() or not (entry / "idVendor").is_file():
            continue
        vendor_id = _read_text(entry / "idVendor").lower()
        product_id = _read_text(entry / "idProduct").lower()
        interfaces: list[str] = []
        for child in sorted(entry.iterdir()):
            if not child.is_dir() or ":" not in child.name:
                continue
            cls = _read_text(child / "bInterfaceClass")
            sub = _read_text(child / "bInterfaceSubClass")
            driver = ""
            try:
                driver = Path(os.readlink(child / "driver")).name
            except OSError:
                driver = ""
            parts = [part for part in (cls, sub) if part]
            summary = "/".join(parts) if parts else "?"
            if driver:
                summary += f" ({driver})"
            interfaces.append(summary)
        devices.append(
            UsbDevice(
                bus=_read_text(entry / "busnum"),
                device=_read_text(entry / "devnum"),
                vendor_id=vendor_id,
                product_id=product_id,
                vendor=_read_text(entry / "manufacturer"),
                product=_read_text(entry / "product"),
                serial=_read_text(entry / "serial"),
                interfaces=tuple(interfaces),
                android=android_vendor(vendor_id) is not None,
            )
        )
    devices.sort(key=lambda item: (int(item.bus or 0), int(item.device or 0), item.vid_pid))
    return devices


_LSUSB_RE = re.compile(
    r"Bus\s+(\d+)\s+Device\s+(\d+):\s+ID\s+([0-9a-fA-F]{4}):([0-9a-fA-F]{4})\s*(.*)"
)


def _parse_lsusb(text: str) -> list[UsbDevice]:
    devices: list[UsbDevice] = []
    for line in (text or "").splitlines():
        match = _LSUSB_RE.search(line)
        if not match:
            continue
        bus, device, vid, pid, description = match.groups()
        vendor, _, product = description.strip().partition(" ")
        devices.append(
            UsbDevice(
                bus=bus.lstrip("0") or "0",
                device=device.lstrip("0") or "0",
                vendor_id=vid.lower(),
                product_id=pid.lower(),
                vendor=vendor,
                product=product,
                android=android_vendor(vid) is not None,
            )
        )
    return devices


def _usb_windows() -> list[UsbDevice]:
    command = (
        "Get-CimInstance Win32_PnPEntity | Where-Object { $_.DeviceID -like 'USB*' } | "
        "Select-Object Name,Manufacturer,DeviceID,Status | ConvertTo-Json -Compress"
    )
    try:
        result = _run_capture(["powershell", "-NoProfile", "-Command", command], timeout=20)
        payload = json.loads(result.stdout or "[]")
    except Exception:  # noqa: BLE001
        return []
    if isinstance(payload, dict):
        payload = [payload]
    devices: list[UsbDevice] = []
    for item in payload if isinstance(payload, list) else []:
        device_id = str(item.get("DeviceID") or "")
        match = re.search(r"VID_([0-9A-Fa-f]{4})&PID_([0-9A-Fa-f]{4})", device_id)
        if not match:
            continue
        vid, pid = match.group(1).lower(), match.group(2).lower()
        name = str(item.get("Name") or "")
        serial = device_id.rsplit("\\", 1)[-1] if "\\" in device_id else ""
        if not serial or "&" in serial or serial.upper().startswith("VID_"):
            serial = ""
        devices.append(
            UsbDevice(
                vendor_id=vid,
                product_id=pid,
                vendor=str(item.get("Manufacturer") or ""),
                product=name,
                serial=serial,
                android=android_vendor(vid) is not None,
            )
        )
    return devices


def usb_devices() -> list[UsbDevice]:
    if is_linux():
        devices = parse_usb_sysfs()
        if devices:
            return devices
    lsusb = which("lsusb")
    if lsusb:
        try:
            result = _run_capture([lsusb], timeout=15)
            devices = _parse_lsusb(result.stdout)
            if devices:
                return devices
        except Exception:  # noqa: BLE001
            pass
    if is_windows():
        return _usb_windows()
    return []


def _udev_rule_installed() -> bool:
    candidates = [
        Path("/etc/udev/rules.d/99-androrescue.rules"),
        Path("/usr/lib/udev/rules.d/99-androrescue.rules"),
        Path("/lib/udev/rules.d/99-androrescue.rules"),
    ]
    return any(path.is_file() for path in candidates)


def _in_plugdev() -> bool | None:
    if not is_linux():
        return None
    try:
        import grp

        group = grp.getgrnam("plugdev")
        return os.getgid() == group.gr_gid or os.getgid() in os.getgroups()
    except (KeyError, OSError, AttributeError):
        return None


def usb_diagnostics(adb=None) -> dict:
    devices = usb_devices()
    adb_devices = []
    adb_error = ""
    if adb is not None:
        try:
            adb_devices = adb.devices()
        except Exception as exc:  # noqa: BLE001
            adb_error = str(exc)
    return {
        "platform": sys.platform,
        "devices": devices,
        "adb_devices": adb_devices,
        "adb_error": adb_error,
        "udev_rule": _udev_rule_installed() if is_linux() else None,
        "plugdev": _in_plugdev(),
        "user": os.environ.get("USER") or os.environ.get("USERNAME") or "",
    }


def usb_report_text(diagnostic: dict) -> str:
    devices: list[UsbDevice] = diagnostic.get("devices") or []
    adb_devices = diagnostic.get("adb_devices") or []
    android_devices = [device for device in devices if device.android]
    lines = [
        tr("USB-Diagnose"),
        "=" * 60,
        tr("Plattform: {platform}", platform=diagnostic.get("platform", sys.platform)),
        tr("USB-Geräte gesamt: {n}", n=len(devices)),
        "",
    ]
    if devices:
        for device in devices:
            marker = "★ Android" if device.android else ""
            lines.append(
                f"  · {device.location:<8} {device.vid_pid:<9} {device.label} {marker}".rstrip()
            )
            if device.serial:
                lines.append("      " + tr("Seriennummer: {serial}", serial=device.serial))
            if device.interfaces:
                lines.append(f"      Interfaces:  {', '.join(device.interfaces)}")
    else:
        lines.append("  " + tr("(keine USB-Geräte gelesen)"))
    lines.append("")
    lines.append(tr("ADB-Status"))
    lines.append("-" * 60)
    if adb_devices:
        for device in adb_devices:
            serial = getattr(device, "serial", str(device))
            state = getattr(device, "state_de", getattr(device, "state", "?"))
            model = getattr(device, "display_model", "")
            lines.append(f"  · {serial}: {state}" + (f" · {model}" if model else ""))
    else:
        lines.append("  " + tr("(kein Gerät über ADB erreichbar)"))
    if diagnostic.get("adb_error"):
        lines.append("  " + tr("Fehler: {error}", error=diagnostic["adb_error"]))
    lines.append("")
    if diagnostic.get("udev_rule") is not None:
        lines.append(tr("Linux-Rechte"))
        lines.append("-" * 60)
        lines.append(
            "  "
            + tr(
                "udev-Regel: {state}",
                state=tr("installiert") if diagnostic.get("udev_rule") else tr("nicht gefunden"),
            )
        )
        plugdev = diagnostic.get("plugdev")
        lines.append(
            "  "
            + tr(
                "Benutzer in plugdev: {state}",
                state=tr("ja") if plugdev else tr("nein") if plugdev is False else tr("unbekannt"),
            )
        )
        if not diagnostic.get("udev_rule") or diagnostic.get("plugdev") is False:
            lines.append("  → sudo cp packaging/99-androrescue.rules /etc/udev/rules.d/")
            lines.append("    sudo udevadm control --reload-rules && sudo udevadm trigger")
        lines.append("")
    lines.append(tr("Hinweise"))
    lines.append("-" * 60)
    if not devices:
        lines.append("  " + tr("Kein USB-Gerät sichtbar: Datenkabel (kein Nur-Ladekabel), anderen Port"))
        lines.append(
            "  " + tr("und USB-Modus „Dateiübertragung“ prüfen. Bei Dock/Hub direkt am Rechner testen.")
        )
    elif not android_devices:
        lines.append("  " + tr("Es ist kein bekanntes Android-Gerät am USB-Bus sichtbar."))
        lines.append("  " + tr("Kabel/Port wechseln, Telefon entsperren und USB-Modus umstellen."))
        unknown = [d for d in devices if d.vid_pid and not d.android]
        if unknown:
            lines.append(
                "  " + tr("Falls ein Telefon dabei ist: Vendor-ID in packaging/99-androrescue.rules ergänzen:")
            )
            for device in unknown:
                lines.append(f"    {device.vid_pid}  ({device.label})")
    elif not adb_devices:
        lines.append("  " + tr("Android-Gerät am USB, aber nicht über ADB erreichbar."))
        lines.append("  " + tr("→ USB-Debugging in den Entwickleroptionen einschalten."))
        lines.append("  " + tr("→ Am Telefon „USB-Debugging zulassen“ bestätigen."))
        lines.append("  " + tr("→ Bei defektem Display: USB-Tastatur/Maus per OTG oder scrcpy --otg."))
    else:
        unauthorized = [
            getattr(device, "state", "") == "unauthorized" for device in adb_devices
        ]
        if any(unauthorized):
            lines.append("  " + tr("Gerät ist nicht autorisiert: Dialog am Telefon bestätigen."))
            lines.append(
                "  " + tr("Bei schwarzem Display hilft eine OTG-Tastatur (Tab/Enter) oder scrcpy --otg.")
            )
        else:
            lines.append(
                "  " + tr("Gerät ist über ADB erreichbar. Hardware-Check und Datenrettung können starten.")
            )
    return "\n".join(lines).rstrip() + "\n"


# ---------------------------------------------------------------------------
# MTP
# ---------------------------------------------------------------------------


MTP_COMMANDS: tuple[tuple[str, str], ...] = (
    ("simple-mtpfs", "simple-mtpfs"),
    ("jmtpfs", "jmtpfs"),
    ("aft", "aft"),
    ("mtp-detect", "mtp-detect"),
)

MTP_MOUNTABLE: tuple[str, ...] = ("simple-mtpfs", "jmtpfs", "aft")


def mtp_backends() -> list[tuple[str, str]]:
    found: list[tuple[str, str]] = []
    for key, command in MTP_COMMANDS:
        path = _executable(command)
        if path:
            found.append((key, path))
    return found


def mtp_mount_backends() -> list[tuple[str, str]]:
    """Nur Werkzeuge, mit denen sich MTP wirklich einbinden lässt."""
    return [(key, path) for key, path in mtp_backends() if key in MTP_MOUNTABLE]


def gvfs_mtp_mounts() -> list[Path]:
    if not is_linux():
        return []
    try:
        base = Path(f"/run/user/{os.getuid()}/gvfs")
    except AttributeError:
        return []
    if not base.is_dir():
        return []
    return sorted(
        [entry for entry in base.iterdir() if entry.is_dir() and entry.name.startswith("mtp:")]
    )


def mtp_status_text() -> str:
    """Kurzer Status für die Oberfläche: eingebunden, bereit oder nur Diagnose."""
    mounts = gvfs_mtp_mounts()
    if mounts:
        return tr("Eingebunden: {target}", target=mounts[0])
    if mtp_mount_backends():
        return tr("Bereit zum Einbinden – Telefon entsperren und USB-Modus „Dateiübertragung“ wählen.")
    if mtp_backends():
        return tr("Nur Diagnose verfügbar – für Dateizugriff simple-mtpfs oder jmtpfs installieren.")
    return tr("Kein MTP-Werkzeug gefunden – simple-mtpfs oder jmtpfs installieren.")


def mount_mtp(backend: str, mountpoint: str | Path, timeout: float = 60.0) -> str:
    path = find_external(backend) if backend in MTP_MOUNTABLE else None
    if not path:
        raise RuntimeError(
            tr("Zum Einbinden geeignetes MTP-Werkzeug „{backend}“ wurde nicht gefunden.", backend=backend)
        )
    target = Path(mountpoint).expanduser()
    target.mkdir(parents=True, exist_ok=True)
    if backend in {"simple-mtpfs", "jmtpfs"}:
        args = [path, str(target)]
    elif backend == "aft":
        args = [path, "mount", str(target)]
    else:
        raise RuntimeError(tr("Einbinden mit „{backend}“ wird nicht unterstützt.", backend=backend))
    result = _run_capture(args, timeout=timeout)
    output = ((result.stdout or "") + "\n" + (result.stderr or "")).strip()
    if result.returncode != 0:
        raise RuntimeError(
            output or tr("{backend} ist mit Fehlercode {code} beendet.", backend=backend, code=result.returncode)
        )
    return output or tr("Eingebunden: {target}", target=target)


def unmount_mtp(mountpoint: str | Path, timeout: float = 30.0) -> str:
    target = str(Path(mountpoint).expanduser())
    commands = []
    if which("fusermount"):
        commands.append(["fusermount", "-u", target])
    if which("umount"):
        commands.append(["umount", target])
    errors: list[str] = []
    for command in commands:
        try:
            result = _run_capture(command, timeout=timeout)
        except Exception as exc:  # noqa: BLE001
            errors.append(str(exc))
            continue
        if result.returncode == 0:
            return tr("Ausgehängt: {target}", target=target)
        errors.append(((result.stderr or "") + (result.stdout or "")).strip())
    raise RuntimeError("; ".join(filter(None, errors)) or tr("Auswerfen fehlgeschlagen."))


# ---------------------------------------------------------------------------
# scrcpy
# ---------------------------------------------------------------------------

SCRCPY_FALLBACK_VERSION = "v5.0.1"
SCRCPY_RELEASES_API = "https://api.github.com/repos/Genymobile/scrcpy/releases/latest"


def scrcpy_managed_binary() -> Path | None:
    folder = data_dir() / "scrcpy"
    if not folder.is_dir():
        return None
    name = "scrcpy.exe" if is_windows() else "scrcpy"
    candidates = [
        folder / name,
        *sorted(folder.glob(f"*/{name}")),
        *sorted(folder.glob(f"*/*/{name}")),
    ]
    for candidate in candidates:
        if candidate.is_file() and (is_windows() or os.access(candidate, os.X_OK)):
            return candidate
    return None


def find_scrcpy() -> str | None:
    managed = scrcpy_managed_binary()
    if managed:
        return str(managed)
    return _executable("scrcpy")


def choose_scrcpy_asset(
    assets: list[dict], system: str | None = None, machine: str | None = None
) -> dict | None:
    system = system or sys.platform
    machine = (machine or platform.machine()).lower()
    if system.startswith("linux"):
        prefix, suffix = "scrcpy-linux-", ".tar.gz"
        arch = "aarch64" if machine in {"aarch64", "arm64"} else "x86_64"
    elif system.startswith("win"):
        prefix, suffix = "scrcpy-win", ".zip"
        arch = "win64" if machine in {"amd64", "x86_64", "arm64"} else "win32"
    elif system == "darwin":
        prefix, suffix = "scrcpy-macos-", ".tar.gz"
        arch = "aarch64" if machine in {"aarch64", "arm64"} else "x86_64"
    else:
        return None
    for asset in assets:
        name = str(asset.get("name") or "")
        if not name.startswith(prefix) or not name.endswith(suffix):
            continue
        if arch in name:
            return asset
    for asset in assets:
        name = str(asset.get("name") or "")
        if name.startswith(prefix) and name.endswith(suffix):
            return asset
    return None


def _latest_scrcpy_assets(timeout: float = 30.0) -> list[dict]:
    request = urllib.request.Request(
        SCRCPY_RELEASES_API,
        headers={"User-Agent": "AndroRescue/1.0", "Accept": "application/vnd.github+json"},
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        payload = json.load(response)
    assets = payload.get("assets")
    return assets if isinstance(assets, list) else []


def _fallback_scrcpy_asset(system: str, machine: str) -> dict:
    version = SCRCPY_FALLBACK_VERSION
    if system.startswith("linux"):
        arch = "aarch64" if machine in {"aarch64", "arm64"} else "x86_64"
        name = f"scrcpy-linux-{arch}-{version}.tar.gz"
    elif system.startswith("win"):
        name = f"scrcpy-win64-{version}.zip"
    elif system == "darwin":
        arch = "aarch64" if machine in {"aarch64", "arm64"} else "x86_64"
        name = f"scrcpy-macos-{arch}-{version}.tar.gz"
    else:
        raise RuntimeError(tr("Für dieses Betriebssystem ist scrcpy nicht verfügbar."))
    return {
        "name": name,
        "browser_download_url": f"https://github.com/Genymobile/scrcpy/releases/download/{version}/{name}",
    }


def _safe_extract_tar(archive: Path, target: Path) -> None:
    with tarfile.open(archive) as bundle:
        try:
            bundle.extractall(target, filter="data")
        except TypeError:  # Python < 3.12
            for member in bundle.getmembers():
                destination = (target / member.name).resolve()
                if not str(destination).startswith(str(target.resolve())):
                    raise RuntimeError(tr("Unsicheres Archivmitglied in scrcpy-Archiv."))
            bundle.extractall(target)


def _safe_extract_zip(archive: Path, target: Path) -> None:
    with zipfile.ZipFile(archive) as bundle:
        for member in bundle.namelist():
            destination = (target / member).resolve()
            if not str(destination).startswith(str(target.resolve())):
                raise RuntimeError(tr("Unsicheres Archivmitglied in scrcpy-Archiv."))
        bundle.extractall(target)


def download_scrcpy(progress=None, timeout: float = 60.0) -> Path:
    """Lädt die offizielle scrcpy-Version von GitHub und entpackt sie."""
    existing = scrcpy_managed_binary()
    if existing:
        return existing
    system = sys.platform
    machine = platform.machine().lower()
    try:
        assets = _latest_scrcpy_assets(timeout=timeout)
        asset = choose_scrcpy_asset(assets, system, machine)
    except Exception:  # noqa: BLE001
        asset = None
    if not asset:
        asset = _fallback_scrcpy_asset(system, machine)
    url = str(asset.get("browser_download_url") or "")
    name = str(asset.get("name") or Path(url).name)
    if not url:
        raise RuntimeError(tr("Kein scrcpy-Download gefunden."))

    downloads = data_dir() / "downloads"
    downloads.mkdir(parents=True, exist_ok=True)
    archive = downloads / name
    temp_archive = archive.with_suffix(archive.suffix + ".part")
    request = urllib.request.Request(url, headers={"User-Agent": "AndroRescue/1.0"})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            total = int(response.headers.get("Content-Length") or 0)
            received = 0
            with open(temp_archive, "wb") as handle:
                while True:
                    chunk = response.read(128 * 1024)
                    if not chunk:
                        break
                    handle.write(chunk)
                    received += len(chunk)
                    if progress:
                        try:
                            progress(received, total)
                        except Exception:
                            pass
    except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, OSError) as exc:
        try:
            temp_archive.unlink()
        except OSError:
            pass
        raise RuntimeError(
            tr(
                "scrcpy-Download fehlgeschlagen: {exc}. Bitte Internetverbindung prüfen.",
                exc=exc,
            )
        ) from exc
    os.replace(temp_archive, archive)

    extract_dir = Path(tempfile.mkdtemp(prefix="androrescue-scrcpy-", dir=str(data_dir())))
    try:
        if name.endswith(".zip"):
            _safe_extract_zip(archive, extract_dir)
        else:
            _safe_extract_tar(archive, extract_dir)
        binary_name = "scrcpy.exe" if is_windows() else "scrcpy"
        found = next(
            (
                path
                for path in extract_dir.rglob(binary_name)
                if path.is_file() and path.name == binary_name
            ),
            None,
        )
        if not found:
            raise RuntimeError(tr("scrcpy wurde im Archiv nicht gefunden."))
        target_root = data_dir() / "scrcpy"
        target_root.mkdir(parents=True, exist_ok=True)
        destination = target_root / found.parent.name
        if destination.exists():
            shutil.rmtree(destination, ignore_errors=True)
        shutil.move(str(found.parent), str(destination))
        binary = destination / binary_name
        if not is_windows():
            binary.chmod(0o755)
        return binary
    finally:
        shutil.rmtree(extract_dir, ignore_errors=True)


def scrcpy_command(
    binary: str,
    serial: str | None = None,
    otg: bool = False,
    record: str | Path | None = None,
    window_title: str | None = None,
) -> list[str]:
    command = [binary]
    if otg:
        command.append("--otg")
    if serial:
        command.extend(["--serial", str(serial)])
    if record and not otg:
        command.extend(["--record", str(record)])
    if window_title:
        command.extend(["--window-title", str(window_title)])
    return command


# ---------------------------------------------------------------------------
# Sonstiges
# ---------------------------------------------------------------------------


def screenrecord_remote_name() -> str:
    from .util import now_stamp

    return f"/sdcard/androrescue_aufnahme_{now_stamp()}.mp4"


def short_path(path: str | None) -> str:
    if not path:
        return tr("nicht gefunden")
    return path
