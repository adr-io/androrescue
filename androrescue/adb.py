"""Dünne, robuste Hülle um die Android Debug Bridge (adb)."""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import threading
import time
from dataclasses import dataclass
from pathlib import Path

from .i18n import tr
from .parsers import DeviceEntry, parse_devices, parse_getprop
from .util import data_dir, is_windows, sh_quote

ADB_NAME = "adb.exe" if is_windows() else "adb"


class AdbError(RuntimeError):
    """Allgemeiner ADB-Fehler mit benutzerfreundlicher Meldung."""


class AdbNotFound(AdbError):
    """adb wurde nicht gefunden."""


class DeviceError(AdbError):
    """Das Gerät ist nicht erreichbar oder der Befehl ist fehlgeschlagen."""


class OperationCancelled(Exception):
    """Vom Benutzer abgebrochener Vorgang."""


@dataclass
class CmdResult:
    stdout: str = ""
    stderr: str = ""
    returncode: int = 0

    @property
    def ok(self) -> bool:
        return self.returncode == 0

    @property
    def combined(self) -> str:
        return (self.stdout + "\n" + self.stderr).strip()

    def __str__(self) -> str:  # pragma: no cover - nur Debug
        return f"rc={self.returncode} stdout={self.stdout!r} stderr={self.stderr!r}"


def find_adb(explicit: str | None = None) -> str | None:
    """Sucht adb an allen üblichen Stellen (inkl. mitgelieferter Tools)."""
    candidates: list[Path] = []
    if explicit:
        candidates.append(Path(explicit).expanduser())
    env_path = os.environ.get("ANDRORESCUE_ADB")
    if env_path:
        candidates.append(Path(env_path).expanduser())
    managed = data_dir() / "platform-tools" / ADB_NAME
    candidates.append(managed)
    if getattr(sys, "frozen", False):
        candidates.append(Path(sys.executable).resolve().parent / "platform-tools" / ADB_NAME)
        candidates.append(Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent)) / "platform-tools" / ADB_NAME)
    found = shutil.which("adb")
    if found:
        candidates.append(Path(found))
    if is_windows():
        local = os.environ.get("LOCALAPPDATA")
        if local:
            candidates.append(Path(local) / "Android" / "Sdk" / "platform-tools" / "adb.exe")
            candidates.append(Path(local) / "Android" / "platform-tools" / "adb.exe")
        candidates.append(Path.home() / "AppData" / "Local" / "Android" / "Sdk" / "platform-tools" / "adb.exe")
    elif sys.platform == "darwin":
        candidates.append(Path.home() / "Library" / "Android" / "sdk" / "platform-tools" / "adb")
    else:
        candidates.extend(
            [
                Path("/usr/bin/adb"),
                Path("/usr/local/bin/adb"),
                Path("/opt/android-sdk/platform-tools/adb"),
                Path("/opt/android/platform-tools/adb"),
                Path.home() / "Android" / "Sdk" / "platform-tools" / "adb",
                Path.home() / "platform-tools" / "adb",
            ]
        )
    for candidate in candidates:
        try:
            if candidate.is_file() and (is_windows() or os.access(candidate, os.X_OK)):
                return str(candidate.resolve())
        except OSError:
            continue
    return None


def translate_error(raw: str) -> str:
    """Übersetzt typische ADB-Fehler in hilfreiche deutsche Meldungen."""
    text = (raw or "").strip()
    lower = text.lower()
    if "device unauthorized" in lower or "unauthorized" in lower:
        return tr(
            "Gerät nicht autorisiert. Bitte auf dem Gerät „USB-Debugging zulassen“ bestätigen. "
            "Bei defektem Display: OTG-Maus anschließen oder Tastatur + Enter nutzen."
        )
    if "device offline" in lower:
        return tr(
            "Gerät ist offline. USB-Kabel prüfen, „adb kill-server && adb start-server“ ausführen "
            "und das Gerät neu anschließen."
        )
    if "no devices/emulators found" in lower or "device 'none' not found" in lower:
        return tr("Kein Gerät gefunden. USB-Debugging aktiviert? Kabel und Modus (Dateiübertragung/PTP) prüfen.")
    if "more than one device" in lower:
        return tr("Mehrere Geräte angeschlossen. Bitte ein Gerät auswählen.")
    if "insufficient permissions" in lower or "permission denied" in lower:
        return tr("Keine ausreichenden Rechte. Unter Linux udev-Regeln installieren, ggf. ist Root nötig.")
    if "closed" in lower or "connection reset" in lower:
        return tr("Verbindung zum Gerät wurde unterbrochen. Kabel/Port prüfen und erneut versuchen.")
    if "no such file or directory" in lower or "not found" in lower:
        return text
    if "failed to authenticate" in lower:
        return tr("ADB-Authentifizierung fehlgeschlagen. Auf dem Gerät den RSA-Schlüssel bestätigen.")
    return text or tr("Unbekannter ADB-Fehler.")


class Adb:
    """Repräsentiert eine ausführbare adb-Installation."""

    def __init__(self, path: str | None = None):
        resolved = find_adb(path)
        if not resolved:
            raise AdbNotFound(
                tr(
                    "adb wurde nicht gefunden. Bitte Android Platform-Tools installieren "
                    "oder in der App unter „ADB einrichten“ herunterladen."
                )
            )
        self.path = resolved

    # ------------------------------------------------------------------ Basis
    def run_text(self, args: list[str], timeout: float = 60.0) -> CmdResult:
        try:
            proc = subprocess.run(
                [self.path, *args],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                timeout=timeout,
                text=True,
                encoding="utf-8",
                errors="replace",
            )
        except subprocess.TimeoutExpired as exc:
            raise AdbError(
                tr("ADB-Zeitüberschreitung nach {timeout} s: {args}", timeout=int(timeout), args=" ".join(args))
            ) from exc
        except FileNotFoundError as exc:
            raise AdbNotFound(tr("adb nicht ausführbar: {path}", path=self.path)) from exc
        except (OSError, PermissionError) as exc:
            raise AdbError(tr("adb konnte nicht gestartet werden: {exc}", exc=exc)) from exc
        return CmdResult(proc.stdout or "", proc.stderr or "", proc.returncode)

    def popen(self, args: list[str], stderr: int = subprocess.PIPE) -> subprocess.Popen:
        try:
            return subprocess.Popen(
                [self.path, *args],
                stdout=subprocess.PIPE,
                stderr=stderr,
                bufsize=0,
            )
        except FileNotFoundError as exc:
            raise AdbNotFound(tr("adb nicht ausführbar: {path}", path=self.path)) from exc
        except OSError as exc:
            raise AdbError(tr("adb konnte nicht gestartet werden: {exc}", exc=exc)) from exc

    def version(self) -> str:
        result = self.run_text(["version"], timeout=15)
        if not result.ok:
            raise AdbError(translate_error(result.combined))
        for line in result.stdout.splitlines():
            if "Version" in line or "version" in line:
                return line.strip()
        return result.stdout.strip().splitlines()[0] if result.stdout.strip() else "adb"

    def start_server(self) -> None:
        result = self.run_text(["start-server"], timeout=25)
        if not result.ok:
            raise AdbError(translate_error(result.combined))

    def kill_server(self) -> None:
        self.run_text(["kill-server"], timeout=15)

    # ----------------------------------------------------------------- Geräte
    def devices(self) -> list[DeviceEntry]:
        result = self.run_text(["devices", "-l"], timeout=25)
        if not result.ok:
            raise AdbError(translate_error(result.combined))
        return parse_devices(result.stdout)

    def get_state(self, serial: str) -> str:
        result = self.run_text(["-s", serial, "get-state"], timeout=15)
        return result.stdout.strip() if result.ok else "unknown"

    def ensure_ready(self, serial: str) -> None:
        for device in self.devices():
            if device.serial == serial:
                if device.state == "device":
                    return
                raise DeviceError(
                    tr(
                        "Gerät ist nicht bereit (Status: {state}). {hint}",
                        state=device.state_de,
                        hint=state_hint(device.state),
                    )
                )
        raise DeviceError(tr("Gerät {serial} wurde nicht gefunden.", serial=serial))

    # ------------------------------------------------------------------ Shell
    def shell(self, serial: str, command: str, timeout: float = 60.0, check: bool = False) -> CmdResult:
        result = self.run_text(["-s", serial, "shell", command], timeout=timeout)
        if check and (not result.ok or result.stderr.strip().lower().startswith("error")):
            raise DeviceError(translate_error(result.combined))
        return result

    def shell_output(self, serial: str, command: str, timeout: float = 60.0, default: str = "") -> str:
        try:
            result = self.shell(serial, command, timeout=timeout)
        except AdbError:
            return default
        if not result.ok and not result.stdout.strip():
            return default
        return result.stdout.strip()

    def shell_ok(self, serial: str, command: str, timeout: float = 30.0) -> bool:
        try:
            result = self.shell(serial, command, timeout=timeout)
            return result.ok
        except AdbError:
            return False

    def getprop(self, serial: str, key: str) -> str:
        return self.shell_output(serial, f"getprop {sh_quote(key)}", timeout=15)

    def props(self, serial: str) -> dict[str, str]:
        return parse_getprop(self.shell_output(serial, "getprop", timeout=30))

    # ------------------------------------------------------------- Dateitransfer
    def exec_out(self, serial: str, command: str, timeout: float = 120.0) -> bytes:
        proc = self.popen(["-s", serial, "exec-out", command])
        try:
            stdout, stderr = proc.communicate(timeout=timeout)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.communicate()
            raise AdbError(tr("Zeitüberschreitung beim Lesen vom Gerät."))
        if proc.returncode != 0:
            message = (stderr or b"").decode("utf-8", "replace")
            raise DeviceError(translate_error(message))
        return stdout or b""

    def exec_out_to_file(
        self,
        serial: str,
        command: str,
        local_path: str | Path,
        timeout: float = 3600.0,
        callback=None,
        stop_event: threading.Event | None = None,
    ) -> int:
        """Streamt ``adb exec-out <command>`` in eine lokale Datei (atomar)."""
        target = Path(local_path)
        target.parent.mkdir(parents=True, exist_ok=True)
        temp = target.with_name(target.name + ".part")
        try:
            if temp.exists():
                temp.unlink()
        except OSError:
            pass
        proc = self.popen(["-s", serial, "exec-out", command])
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

        drain_thread = threading.Thread(target=drain, daemon=True)
        drain_thread.start()
        started = time.monotonic()
        written = 0
        try:
            with open(temp, "wb") as handle:
                while True:
                    if stop_event is not None and stop_event.is_set():
                        proc.kill()
                        raise OperationCancelled(tr("Vorgang abgebrochen."))
                    if timeout and time.monotonic() - started > timeout:
                        proc.kill()
                        raise AdbError(tr("Zeitüberschreitung beim Herunterladen."))
                    chunk = proc.stdout.read(1024 * 1024)
                    if not chunk:
                        break
                    handle.write(chunk)
                    written += len(chunk)
                    if callback:
                        callback(written)
            returncode = proc.wait()
            drain_thread.join(timeout=2)
        except Exception:
            try:
                proc.kill()
            except Exception:
                pass
            try:
                if temp.exists():
                    temp.unlink()
            except OSError:
                pass
            raise
        stderr_text = b"".join(stderr_chunks).decode("utf-8", "replace")
        if returncode != 0:
            try:
                temp.unlink()
            except OSError:
                pass
            raise DeviceError(translate_error(stderr_text))
        os.replace(temp, target)
        return written

    def pull(self, serial: str, remote: str, local: str | Path, timeout: float = 900.0) -> CmdResult:
        result = self.run_text(["-s", serial, "pull", remote, str(local)], timeout=timeout)
        if not result.ok:
            raise DeviceError(translate_error(result.combined))
        return result

    # -------------------------------------------------------------- Fernsteuerung
    def reboot(self, serial: str, mode: str | None = None) -> None:
        args = ["-s", serial, "reboot"]
        if mode:
            args.append(mode)
        result = self.run_text(args, timeout=20)
        if not result.ok:
            raise AdbError(translate_error(result.combined))

    def connect(self, host_port: str) -> str:
        return self.run_text(["connect", host_port], timeout=20).combined

    def disconnect(self, host_port: str | None = None) -> str:
        args = ["disconnect"]
        if host_port:
            args.append(host_port)
        return self.run_text(args, timeout=15).combined

    def pair(self, host_port: str, code: str) -> str:
        try:
            proc = subprocess.run(
                [self.path, "pair", host_port, code],
                input="\n",
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                timeout=45,
                text=True,
                encoding="utf-8",
                errors="replace",
            )
        except subprocess.TimeoutExpired as exc:
            raise AdbError(tr("Zeitüberschreitung beim Pairing.")) from exc
        return (proc.stdout + "\n" + proc.stderr).strip()


def state_hint(state: str) -> str:
    hints = {
        "device": tr("Gerät ist verbunden und einsatzbereit."),
        "unauthorized": tr(
            "Auf dem Gerät den Dialog „USB-Debugging zulassen“ bestätigen. "
            "Display defekt? OTG-Maus anschließen, entsperren und Dialog antippen. "
            "Alternativ in den Recovery-Modus wechseln (dort ist oft kein Debugging nötig)."
        ),
        "offline": tr(
            "Gerät antwortet nicht. Kabel/anderen USB-Port testen, ADB-Server neu starten "
            "und USB-Modus auf „Dateiübertragung“ stellen."
        ),
        "recovery": tr(
            "Gerät ist im Recovery-Modus. Daten unter /sdcard lassen sich meist direkt sichern. "
            "ADB ist dort oft ohne Autorisierung nutzbar."
        ),
        "sideload": tr(
            "Sideload-Modus: Hierüber lassen sich nur Updates installieren, keine Daten sichern. "
            "Bitte in Recovery/System wechseln."
        ),
        "bootloader": tr("Bootloader/Fastboot: Datenrettung ist hier nicht möglich; Fastboot-Befehle nutzen."),
        "no permissions": tr(
            "Linux: udev-Regeln für das Gerät installieren (siehe Hilfe) und neu anmelden. "
            "Windows: passenden USB-Treiber installieren."
        ),
        "authorizing": tr("Autorisierung läuft – bitte auf dem Gerät bestätigen."),
    }
    return hints.get(state, tr("Unbekannter Gerätestatus."))


def run_simple(args: list[str], timeout: float = 30.0) -> CmdResult:
    """Führt adb ohne Seriennummer aus (z. B. für connect/pair)."""
    adb = Adb()
    return adb.run_text(args, timeout=timeout)
