"""Android Platform-Tools bei Bedarf von Google herunterladen."""

from __future__ import annotations

import os
import shutil
import ssl
import sys
import tempfile
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

from .util import data_dir

PLATFORM_TOOLS_URLS = {
    "linux": "https://dl.google.com/android/repository/platform-tools-latest-linux.zip",
    "win32": "https://dl.google.com/android/repository/platform-tools-latest-windows.zip",
    "darwin": "https://dl.google.com/android/repository/platform-tools-latest-darwin.zip",
}


def platform_tools_url() -> str | None:
    if sys.platform.startswith("win"):
        return PLATFORM_TOOLS_URLS["win32"]
    if sys.platform == "darwin":
        return PLATFORM_TOOLS_URLS["darwin"]
    if sys.platform.startswith("linux"):
        return PLATFORM_TOOLS_URLS["linux"]
    return None


def target_adb_path() -> Path:
    name = "adb.exe" if sys.platform.startswith("win") else "adb"
    return data_dir() / "platform-tools" / name


def download_platform_tools(progress=None, timeout: float = 45.0) -> Path:
    """Lädt die offiziellen Platform-Tools herunter und entpackt sie.

    ``progress(received, total)`` wird während des Downloads aufgerufen.
    Rückgabe: Pfad zur ausführbaren adb-Datei.
    """
    existing = target_adb_path()
    if existing.is_file():
        return existing
    url = platform_tools_url()
    if not url:
        raise RuntimeError("Für dieses Betriebssystem sind keine Platform-Tools hinterlegt.")

    downloads = data_dir() / "downloads"
    downloads.mkdir(parents=True, exist_ok=True)
    archive = downloads / Path(url).name
    temp_archive = archive.with_suffix(archive.suffix + ".part")

    request = urllib.request.Request(url, headers={"User-Agent": "AndroRescue/1.0"})
    context = ssl.create_default_context()
    try:
        with urllib.request.urlopen(request, timeout=timeout, context=context) as response:
            total = int(response.headers.get("Content-Length") or 0)
            received = 0
            with open(temp_archive, "wb") as handle:
                while True:
                    chunk = response.read(256 * 1024)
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
            f"Download der Platform-Tools fehlgeschlagen: {exc}. "
            "Bitte Internetverbindung prüfen oder adb manuell installieren."
        ) from exc
    os.replace(temp_archive, archive)

    extract_dir = Path(tempfile.mkdtemp(prefix="androrescue-pt-", dir=str(data_dir())))
    try:
        with zipfile.ZipFile(archive) as bundle:
            names = bundle.namelist()
            if not any(name.endswith("/adb") or name.endswith("/adb.exe") for name in names):
                raise RuntimeError("Das heruntergeladene Archiv enthält kein adb.")
            bundle.extractall(extract_dir)
        source = extract_dir / "platform-tools"
        if not source.is_dir():
            raise RuntimeError("Unerwartete Archivstruktur der Platform-Tools.")
        destination = data_dir() / "platform-tools"
        if destination.exists():
            shutil.rmtree(destination, ignore_errors=True)
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(source), str(destination))
    finally:
        shutil.rmtree(extract_dir, ignore_errors=True)

    adb_path = target_adb_path()
    if not adb_path.is_file():
        raise RuntimeError("adb wurde nach dem Entpacken nicht gefunden.")
    try:
        adb_path.chmod(0o755)
        for name in ("fastboot", "adb"):
            candidate = adb_path.parent / name
            if candidate.exists():
                candidate.chmod(0o755)
    except OSError:
        pass
    return adb_path
