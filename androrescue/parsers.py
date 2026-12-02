"""Reine Parser für ADB-/Android-Ausgaben (ohne Seiteneffekte, gut testbar)."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from .i18n import tr

STATE_LABELS = {
    "device": "Verbunden",
    "unauthorized": "Nicht autorisiert",
    "offline": "Offline",
    "recovery": "Recovery",
    "sideload": "Sideload",
    "bootloader": "Bootloader",
    "fastboot": "Fastboot",
    "no permissions": "Keine USB-Berechtigung",
    "authorizing": "Autorisierung läuft",
    "connecting": "Verbinde …",
    "unknown": "Unbekannt",
}


@dataclass
class DeviceEntry:
    serial: str
    state: str
    model: str = ""
    product: str = ""
    device: str = ""
    transport_id: str = ""
    extra: dict[str, str] = field(default_factory=dict)

    @property
    def ready(self) -> bool:
        return self.state == "device"

    @property
    def state_de(self) -> str:
        return tr(STATE_LABELS.get(self.state, self.state))

    @property
    def display_model(self) -> str:
        name = self.model or self.device or self.product or tr("Android-Gerät")
        return name.replace("_", " ").strip()

    @property
    def label(self) -> str:
        return f"{self.display_model} · {self.serial} [{self.state_de}]"


def parse_devices(text: str) -> list[DeviceEntry]:
    """Parst die Ausgabe von ``adb devices -l``."""
    devices: list[DeviceEntry] = []
    for raw_line in (text or "").splitlines():
        line = raw_line.strip()
        if not line:
            continue
        if line.startswith("*") or line.lower().startswith("list of devices"):
            continue
        if line.lower().startswith("adb server") or "daemon" in line.lower():
            continue
        if "no permissions" in line.lower():
            serial = line.split()[0] if line.split() else "?"
            devices.append(DeviceEntry(serial=serial, state="no permissions", extra={"raw": line}))
            continue
        parts = line.split()
        if len(parts) < 2:
            continue
        serial, state = parts[0], parts[1]
        if state.startswith("(") or ":" in state:
            continue
        entry = DeviceEntry(serial=serial, state=state)
        for token in parts[2:]:
            if ":" not in token:
                continue
            key, value = token.split(":", 1)
            entry.extra[key] = value
            if key == "model":
                entry.model = value
            elif key == "product":
                entry.product = value
            elif key == "device":
                entry.device = value
            elif key == "transport_id":
                entry.transport_id = value
        devices.append(entry)
    return devices


def parse_battery(text: str) -> dict[str, str]:
    """Parst ``dumpsys battery`` in ein Dict (Schlüssel kleingeschrieben)."""
    result: dict[str, str] = {}
    for line in (text or "").splitlines():
        if ":" not in line:
            continue
        key, value = line.split(":", 1)
        key = key.strip().lower().replace(" ", "_")
        if not re.fullmatch(r"[a-z][a-z0-9_]*", key):
            continue
        result[key] = value.strip()
    return result


def parse_battery_sysfs(text: str) -> dict[str, str]:
    """Parst ``key=value``-Zeilen aus /sys/class/power_supply/battery."""
    result: dict[str, str] = {}
    for line in (text or "").splitlines():
        if "=" not in line:
            continue
        key, value = line.split("=", 1)
        key, value = key.strip(), value.strip()
        if key and value and value.lower() not in {"null", "none"}:
            result[key] = value
    return result


def parse_df(text: str) -> list[dict[str, object]]:
    """Parst ``df -k`` (Toybox/GNU) in strukturierte Einträge."""
    rows: list[dict[str, object]] = []
    for line in (text or "").splitlines():
        line = line.strip()
        if not line or line.lower().startswith("filesystem"):
            continue
        parts = line.split()
        if len(parts) < 6:
            continue
        mount = parts[-1]
        use = parts[-2]
        if not re.fullmatch(r"\d+%", use):
            continue
        try:
            blocks = int(parts[-5])
            used = int(parts[-4])
            available = int(parts[-3])
        except ValueError:
            continue
        fs = " ".join(parts[:-5])
        rows.append(
            {
                "filesystem": fs,
                "blocks_kb": blocks,
                "used_kb": used,
                "available_kb": available,
                "use_percent": int(use.rstrip("%")),
                "mount": mount,
            }
        )
    return rows


def parse_meminfo(text: str) -> dict[str, int]:
    """Parst /proc/meminfo (Werte in kB)."""
    result: dict[str, int] = {}
    for line in (text or "").splitlines():
        match = re.match(r"^([A-Za-z_()0-9]+):\s*(\d+)", line)
        if match:
            result[match.group(1)] = int(match.group(2))
    return result


def parse_getprop(text: str) -> dict[str, str]:
    """Parst die Ausgabe von ``getprop``."""
    result: dict[str, str] = {}
    for line in (text or "").splitlines():
        match = re.match(r"^\[([^\]]+)\]:\s*\[(.*)\]\s*$", line)
        if match:
            result[match.group(1)] = match.group(2)
        elif line.strip() and ":" not in line:
            continue
    return result


def parse_wm_size(text: str) -> dict[str, str | None]:
    """Parst ``wm size`` und ``wm density``."""
    result: dict[str, str | None] = {
        "physical": None,
        "override": None,
        "density_physical": None,
        "density_override": None,
    }
    for match in re.finditer(r"(Physical|Override) size:\s*(\d+x\d+)", text or ""):
        result["physical" if match.group(1) == "Physical" else "override"] = match.group(2)
    for match in re.finditer(r"(Physical|Override) density:\s*(\d+)", text or ""):
        result["density_physical" if match.group(1) == "Physical" else "density_override"] = match.group(2)
    return result


_CONTENT_ROW_RE = re.compile(r"^Row:\s*\d+\s*(.*)$")


def parse_content_rows(text: str, keys: list[str] | tuple[str, ...]) -> list[dict[str, str]]:
    """Parst ``content query``-Ausgaben.

    Android liefert Zeilen wie ``Row: 0 _id=1, address=+49..., body=Text``.
    Mehrzeilige Felder (z. B. SMS-Body) werden wieder zusammengeführt.
    """
    if not keys:
        return []
    key_pattern = re.compile(r"(?:^|,\s*)(" + "|".join(re.escape(k) for k in keys) + r")=")
    logical_rows: list[str] = []
    current: str | None = None
    for line in (text or "").splitlines():
        match = _CONTENT_ROW_RE.match(line)
        if match:
            if current is not None:
                logical_rows.append(current)
            current = match.group(1)
            continue
        if current is not None:
            current += "\n" + line
    if current is not None:
        logical_rows.append(current)

    rows: list[dict[str, str]] = []
    for body in logical_rows:
        matches = list(key_pattern.finditer(body))
        if not matches:
            continue
        row: dict[str, str] = {}
        for index, match in enumerate(matches):
            start = match.end()
            end = matches[index + 1].start() if index + 1 < len(matches) else len(body)
            value = body[start:end]
            if index + 1 < len(matches):
                value = value.rstrip(", ")
            else:
                value = value.rstrip("\n")
            row[match.group(1)] = value
        if row:
            rows.append(row)
    return rows


def parse_thermal(text: str) -> dict[str, object]:
    status_match = re.search(r"Thermal Status:\s*(-?\d+)", text or "")
    status = int(status_match.group(1)) if status_match else None
    temps = [float(value) for value in re.findall(r"mValue=(-?\d+(?:\.\d+)?)", text or "")]
    return {
        "status": status,
        "max_temp": max(temps) if temps else None,
        "temperatures": temps[:60],
    }


def parse_sensors(text: str) -> list[str]:
    """Liefert die eindeutigen Sensor-Typen aus ``dumpsys sensorservice``."""
    found = re.findall(r"android\.sensor\.([a-z0-9_]+)", text or "", flags=re.IGNORECASE)
    seen: list[str] = []
    for item in found:
        name = item.lower()
        if name not in seen:
            seen.append(name)
    return seen


def parse_touchscreens(text: str) -> list[str]:
    """Findet Touchscreen-Eingabegeräte in ``dumpsys input``.

    Android-Versionen und Hersteller formatieren die Geräteblöcke
    unterschiedlich: ``Input Device 3: ...`` (älter) oder ``Device 3: ...``
    (u. a. Samsung/Android 12).
    """
    names: list[str] = []
    blocks = re.split(r"\n(?=\s*(?:Input\s+)?Device\s+\d+:)", text or "")
    for block in blocks:
        name_match = re.search(r"(?:Input\s+)?Device\s+\d+:\s*(.*)", block)
        if not name_match:
            continue
        name = name_match.group(1).strip()
        sources_match = re.search(r"Sources:\s*(0x[0-9a-fA-F]+)", block)
        is_touch = False
        if sources_match:
            try:
                is_touch = bool(int(sources_match.group(1), 16) & 0x00001000)
            except ValueError:
                is_touch = False
        if is_touch or "touch" in name.lower():
            names.append(name or "Touchscreen")
    return names


def count_input_devices(text: str) -> int:
    return len(
        re.findall(
            r"^\s*(?:Input\s+)?Device\s+\d+:",
            text or "",
            flags=re.MULTILINE,
        )
    )


def parse_camera_count(text: str) -> int:
    ids = {int(value) for value in re.findall(r"Camera ID:\s*(\d+)", text or "")}
    number_match = re.search(r"Number of camera devices:\s*(\d+)", text or "")
    number = int(number_match.group(1)) if number_match else 0
    if ids:
        return max(number, len(ids), max(ids) + 1)
    return number


def parse_uptime(text: str) -> int:
    match = re.search(r"(\d+(?:\.\d+)?)", text or "")
    return int(float(match.group(1))) if match else 0


def parse_ipv4(text: str) -> str:
    for match in re.finditer(r"inet\s+(\d+\.\d+\.\d+\.\d+)", text or ""):
        value = match.group(1)
        if not value.startswith("127."):
            return value
    return ""


def parse_pm_features(text: str) -> set[str]:
    result: set[str] = set()
    for line in (text or "").splitlines():
        line = line.strip()
        if line.startswith("feature:"):
            result.add(line[len("feature:"):].strip())
    return result


def parse_packages_with_paths(text: str) -> list[tuple[str, str]]:
    """Parst ``pm list packages -f`` → [(Paketname, APK-Pfad)]."""
    result: list[tuple[str, str]] = []
    for line in (text or "").splitlines():
        line = line.strip()
        if not line.startswith("package:"):
            continue
        payload = line[len("package:"):]
        if "=" not in payload:
            continue
        path, package = payload.rsplit("=", 1)
        if package and path:
            result.append((package.strip(), path.strip()))
    return result


def parse_wifi_enabled(text: str) -> bool | None:
    if re.search(r"Wi-?Fi is enabled", text or "", flags=re.IGNORECASE):
        return True
    if re.search(r"Wi-?Fi is disabled", text or "", flags=re.IGNORECASE):
        return False
    return None


def parse_dumpsys_boolean(text: str, key: str) -> bool | None:
    match = re.search(rf"{re.escape(key)}:\s*(true|false)", text or "", flags=re.IGNORECASE)
    if match:
        return match.group(1).lower() == "true"
    return None


def battery_health_label(code: str | int | None) -> str:
    mapping = {
        1: "Unbekannt",
        2: "Gut",
        3: "Überhitzt",
        4: "Defekt",
        5: "Überspannung",
        6: "Fehler (nicht spezifiziert)",
        7: "Zu kalt",
    }
    try:
        return tr(mapping.get(int(str(code)), f"Code {code}"))
    except (TypeError, ValueError):
        return tr("Unbekannt")


def battery_status_label(code: str | int | None) -> str:
    mapping = {
        1: "Unbekannt",
        2: "Wird geladen (AC)",
        3: "Entlädt",
        4: "Nicht laden",
        5: "Voll",
        6: "Wird geladen (USB)",
        7: "Wird geladen (Wireless)",
    }
    try:
        return tr(mapping.get(int(str(code)), f"Code {code}"))
    except (TypeError, ValueError):
        return tr("Unbekannt")


def call_type_label(value: str | int | None) -> str:
    mapping = {
        1: "Eingehend",
        2: "Ausgehend",
        3: "Verpasst",
        4: "Mailbox",
        5: "Abgelehnt",
        6: "Blockiert",
        7: "Entgangen",
    }
    try:
        return tr(mapping.get(int(str(value)), str(value)))
    except (TypeError, ValueError):
        return str(value)


def sms_type_label(value: str | int | None) -> str:
    mapping = {
        1: "Empfangen",
        2: "Gesendet",
        3: "Entwurf",
        4: "Postausgang",
        5: "Fehlgeschlagen",
        6: "Warteschlange",
    }
    try:
        return tr(mapping.get(int(str(value)), str(value)))
    except (TypeError, ValueError):
        return str(value)
