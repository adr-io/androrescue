"""Plattformübergreifende Hilfsfunktionen für AndroRescue."""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import unicodedata
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath

APP_NAME = "AndroRescue"
APP_VERSION = "1.1.1"
APP_TAGLINE = "Android-Datenrettung & Hardware-Check"
APP_ID = "androrescue"

_IS_WINDOWS = sys.platform.startswith("win")
_IS_MAC = sys.platform == "darwin"


def is_windows() -> bool:
    return _IS_WINDOWS


def is_linux() -> bool:
    return sys.platform.startswith("linux")


def is_frozen() -> bool:
    return bool(getattr(sys, "frozen", False))


def _env_path(name: str) -> Path | None:
    value = os.environ.get(name)
    return Path(value).expanduser() if value else None


def config_dir() -> Path:
    """Verzeichnis für Einstellungen (wird nicht automatisch erstellt)."""
    if _IS_WINDOWS:
        base = _env_path("APPDATA") or Path.home() / "AppData" / "Roaming"
        return base / APP_NAME
    if _IS_MAC:
        return Path.home() / "Library" / "Application Support" / APP_NAME
    return (_env_path("XDG_CONFIG_HOME") or Path.home() / ".config") / APP_NAME


def data_dir() -> Path:
    """Verzeichnis für heruntergeladene Tools und dauerhafte Daten."""
    if _IS_WINDOWS:
        base = _env_path("LOCALAPPDATA") or Path.home() / "AppData" / "Local"
        return base / APP_NAME
    if _IS_MAC:
        return Path.home() / "Library" / "Application Support" / APP_NAME
    return (_env_path("XDG_DATA_HOME") or Path.home() / ".local" / "share") / APP_NAME


def cache_dir() -> Path:
    if _IS_WINDOWS:
        base = _env_path("TEMP") or Path.home() / "AppData" / "Local" / "Temp"
        return base / APP_NAME
    if _IS_MAC:
        return Path.home() / "Library" / "Caches" / APP_NAME
    return (_env_path("XDG_CACHE_HOME") or Path.home() / ".cache") / APP_NAME


def ensure_dir(path: str | Path) -> Path:
    p = Path(path).expanduser()
    p.mkdir(parents=True, exist_ok=True)
    return p


def resource_path(relative: str) -> Path:
    """Pfad zu einer mitgelieferten Ressource (funktioniert auch in PyInstaller)."""
    if is_frozen():
        base = Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent))
    else:
        base = Path(__file__).resolve().parent.parent
    return base / relative


def human_size(num: float | int | None, decimals: int = 1) -> str:
    if num is None:
        return "–"
    try:
        value = float(num)
    except (TypeError, ValueError):
        return "–"
    if value < 0:
        return "–"
    units = ["B", "KB", "MB", "GB", "TB", "PB"]
    index = 0
    while value >= 1024.0 and index < len(units) - 1:
        value /= 1024.0
        index += 1
    if index == 0:
        return f"{int(value)} B"
    text = f"{value:.{decimals}f}".replace(".", ",")
    return f"{text} {units[index]}"


def human_duration(seconds: float | int | None) -> str:
    if seconds is None:
        return "–"
    seconds = max(0, int(seconds))
    days, rest = divmod(seconds, 86400)
    hours, rest = divmod(rest, 3600)
    minutes, secs = divmod(rest, 60)
    if days:
        return f"{days} T {hours} Std"
    if hours:
        return f"{hours} Std {minutes} Min"
    if minutes:
        return f"{minutes} Min {secs} Sek"
    return f"{secs} Sek"


def human_count(num: int) -> str:
    return f"{num:,}".replace(",", ".")


def now_stamp() -> str:
    return datetime.now().strftime("%Y-%m-%d_%H-%M-%S")


def iso_now() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


def datetime_from_ms(ms: str | int | None) -> str:
    try:
        value = int(str(ms))
    except (TypeError, ValueError):
        return ""
    if value <= 0:
        return ""
    try:
        return datetime.fromtimestamp(value / 1000.0).strftime("%Y-%m-%d %H:%M:%S")
    except (OverflowError, OSError, ValueError):
        return ""


_INVALID_CHARS = re.compile(r'[\x00-\x1f\x7f<>:"/\\|?*]')
_WINDOWS_RESERVED = {
    "CON", "PRN", "AUX", "NUL",
    *(f"COM{i}" for i in range(1, 10)),
    *(f"LPT{i}" for i in range(1, 10)),
}


def safe_component(name: object, fallback: str = "unbenannt", max_length: int = 120) -> str:
    """Macht aus einem Gerätenamen einen sicheren Dateinamen."""
    text = unicodedata.normalize("NFC", str(name))
    text = _INVALID_CHARS.sub("_", text).strip().rstrip(". ")
    if not text:
        text = fallback
    stem = text.split(".")[0].upper()
    if stem in _WINDOWS_RESERVED:
        text = "_" + text
    return text[:max_length]


def safe_relpath(name: str) -> Path:
    """Wandelt einen (Android-/Tar-)Pfad in einen sicheren relativen Host-Pfad um.

    Absolute Pfade, Laufwerksangaben und '..'-Segmente werden entfernt.
    """
    raw = str(name).replace("\\", "/")
    parts: list[str] = []
    for part in PurePosixPath(raw).parts:
        if part in ("", ".", "/"):
            continue
        if part == "..":
            continue
        if re.fullmatch(r"[A-Za-z]:", part):
            continue
        cleaned = safe_component(part)
        if cleaned not in ("", ".", ".."):
            parts.append(cleaned)
    if not parts:
        raise ValueError(f"Unsicherer oder leerer Pfad: {name!r}")
    return Path(*parts)


def sh_quote(value: str) -> str:
    """Quoting für die Android-Shell (POSIX)."""
    return "'" + str(value).replace("'", "'\\''") + "'"


def free_space(path: str | Path) -> int:
    try:
        return shutil.disk_usage(str(path)).free
    except OSError:
        return 0


def which(command: str) -> str | None:
    return shutil.which(command)


def open_path(path: str | Path) -> bool:
    """Öffnet Datei/Ordner mit dem Standardprogramm des Systems."""
    target = str(Path(path).expanduser())
    try:
        if _IS_WINDOWS:
            os.startfile(target)  # type: ignore[attr-defined]
            return True
        if _IS_MAC:
            cmd = ["open", target]
        else:
            cmd = ["xdg-open", target]
        subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return True
    except Exception:
        return False


def launch_detached(cmd: list[str]) -> subprocess.Popen | None:
    try:
        kwargs = {}
        if _IS_WINDOWS:
            kwargs["creationflags"] = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
        return subprocess.Popen(
            cmd,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=not _IS_WINDOWS,
            **kwargs,
        )
    except Exception:
        return None


def truncate(text: str, limit: int = 4000) -> str:
    if text is None:
        return ""
    if len(text) <= limit:
        return text
    return text[: max(0, limit - 20)] + "\n… (gekürzt)"


def plural(count: int, singular: str, plural_form: str | None = None) -> str:
    if count == 1:
        return singular
    return plural_form or (singular + "en")


def parse_bool(value: object) -> bool:
    return str(value).strip().lower() in {"1", "true", "yes", "on", "enabled"}


def format_seconds_short(seconds: int) -> str:
    if seconds < 60:
        return f"{seconds}s"
    if seconds < 3600:
        return f"{seconds // 60}min"
    return f"{seconds // 3600}h {seconds % 3600 // 60}min"
