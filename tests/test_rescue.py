"""Integrationstests der Datenrettung mit einem simulierten ADB-Gerät."""

from __future__ import annotations

import io
import json
import tarfile
from pathlib import Path

from androrescue.adb import CmdResult
from androrescue.rescue import RescueOptions, RescueRunner

PROPS = {
    "ro.product.manufacturer": "TestHersteller",
    "ro.product.model": "TestPhone 1",
    "ro.product.device": "testphone",
    "ro.serialno": "SERIAL123",
    "ro.build.version.release": "14",
    "ro.build.version.sdk": "34",
    "ro.build.display.id": "AP1A.240505.004",
    "ro.build.fingerprint": "test/testphone:14/AP1A/1:user/release-keys",
    "ro.build.version.security_patch": "2025-12-01",
    "ro.product.cpu.abi": "arm64-v8a",
    "ro.soc.model": "TestSoC",
}

SMS_OUTPUT = (
    "Row: 0 _id=1, address=+491234, date=1700000000000, type=1, read=1, body=Hallo Welt\n"
)
CONTACTS_OUTPUT = "Row: 0 display_name=Anna, data1=+49111, data2=2\n"
CALLLOG_OUTPUT = (
    "Row: 0 _id=1, number=+49111, date=1700000000000, duration=42, type=1, name=Anna\n"
)
PACKAGES_OUTPUT = (
    "package:/data/app/~~abc==/com.example.app-1/base.apk=com.example.app\n"
)


def _tar_bytes(files: dict[str, bytes]) -> bytes:
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w") as archive:
        for name, data in files.items():
            info = tarfile.TarInfo(name.lstrip("/"))
            info.size = len(data)
            info.mtime = 1700000000
            archive.addfile(info, io.BytesIO(data))
    return buffer.getvalue()


class FakeProcess:
    def __init__(self, payload: bytes = b"", returncode: int = 0):
        self.stdout = io.BytesIO(payload)
        self.stderr = io.BytesIO(b"")
        self.returncode = returncode
        self.killed = False

    def wait(self, timeout=None):
        return self.returncode

    def poll(self):
        return self.returncode

    def kill(self):
        self.killed = True


class FakeAdb:
    """Minimales ADB-Double für RescueRunner."""

    def __init__(self, tar_payload: bytes | None = None, existing: set[str] | None = None):
        self.tar_payload = tar_payload
        self.existing = existing or {"/sdcard/DCIM"}
        self.files = {
            "/sdcard/DCIM/photo.jpg": b"\xff\xd8fake-jpeg-data",
            "/sdcard/DCIM/sub/video.mp4": b"fake-video-bytes",
        }
        self.processes: list[FakeProcess] = []
        self.commands: list[str] = []

    # -- von RescueRunner genutzt ---------------------------------------
    def ensure_ready(self, serial: str) -> None:
        assert serial == "SERIAL123"

    def props(self, serial: str) -> dict[str, str]:
        return dict(PROPS)

    def shell_output(self, serial: str, command: str, timeout: float = 60.0, default: str = "") -> str:
        self.commands.append(command)
        if command.startswith("ls /storage"):
            return ""
        if "pm list packages" in command:
            return PACKAGES_OUTPUT
        return default

    def shell(self, serial: str, command: str, timeout: float = 60.0, check: bool = False) -> CmdResult:
        self.commands.append(command)
        if "content://sms" in command:
            return CmdResult(stdout=SMS_OUTPUT)
        if "com.android.contacts" in command:
            return CmdResult(stdout=CONTACTS_OUTPUT)
        if "call_log" in command:
            return CmdResult(stdout=CALLLOG_OUTPUT)
        return CmdResult(stdout="")

    def shell_ok(self, serial: str, command: str, timeout: float = 30.0) -> bool:
        self.commands.append(command)
        return any(f"[ -e '{path}' ]" in command for path in self.existing)

    def popen(self, args, stderr=-1):
        command = args[-1] if args else ""
        self.commands.append(command)
        payload = self.tar_payload
        if payload is None:
            payload = _tar_bytes(
                {
                    path.removeprefix("/sdcard/"): data
                    for path, data in self.files.items()
                }
            )
        process = FakeProcess(payload)
        self.processes.append(process)
        return process

    def exec_out(self, serial: str, command: str, timeout: float = 120.0) -> bytes:
        self.commands.append(command)
        if command.startswith("find "):
            return b"\0".join(path.encode() for path in self.files) + b"\0"
        return b""

    def exec_out_to_file(self, serial, command, local_path, timeout=3600.0, callback=None, stop_event=None) -> int:
        self.commands.append(command)
        path = Path(local_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        data = b"fallback-data"
        path.write_bytes(data)
        if callback:
            callback(len(data))
        return len(data)


def _options(tmp_path: Path, **overrides) -> RescueOptions:
    values = dict(
        dest=tmp_path,
        categories=["dcim"],
        skip_existing=True,
        checksums=True,
        fallback=True,
        export_sms=True,
        export_contacts=True,
        export_calllog=True,
        export_apk_list=True,
        include_apks=False,
    )
    values.update(overrides)
    return RescueOptions(**values)


def test_rescue_tar_end_to_end(tmp_path):
    adb = FakeAdb()
    runner = RescueRunner(adb, "SERIAL123", _options(tmp_path))
    result = runner.run()

    dest = Path(result.dest)
    assert dest.is_dir()
    assert result.files == 2
    assert result.bytes == sum(len(data) for data in adb.files.values())
    assert result.stopped is False
    assert result.errors == []
    assert result.device["model"] == "TestHersteller TestPhone 1"
    assert result.device["android"] == "14"

    photo = dest / "files" / "dcim" / "DCIM" / "photo.jpg"
    video = dest / "files" / "dcim" / "DCIM" / "sub" / "video.mp4"
    assert photo.read_bytes() == adb.files["/sdcard/DCIM/photo.jpg"]
    assert video.read_bytes() == adb.files["/sdcard/DCIM/sub/video.mp4"]

    manifest = [
        json.loads(line)
        for line in (dest / "manifest.jsonl").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    assert len(manifest) == 2
    assert all(len(entry["sha256"]) == 64 for entry in manifest)
    assert {entry["remote"] for entry in manifest} == {
        "/sdcard/DCIM/photo.jpg",
        "/sdcard/DCIM/sub/video.mp4",
    }

    assert (dest / "exports" / "sms.csv").is_file()
    assert (dest / "exports" / "kontakte.csv").is_file()
    assert (dest / "exports" / "anrufliste.csv").is_file()
    assert (dest / "exports" / "apps.csv").is_file()
    assert (dest / "Bericht.html").is_file()
    assert (dest / "rescue.json").is_file()
    assert (dest / "errors.log").is_file()
    assert result.reports["html"].endswith("Bericht.html")

    saved = json.loads((dest / "rescue.json").read_text(encoding="utf-8"))
    assert saved["files"] == 2
    assert saved["categories"]["dcim"]["status"] == "fertig"

    sms = (dest / "exports" / "sms.csv").read_text(encoding="utf-8-sig")
    assert "Hallo Welt" in sms
    contacts = (dest / "exports" / "kontakte.csv").read_text(encoding="utf-8-sig")
    assert "Anna" in contacts and "+49111" in contacts


def test_rescue_skips_identical_existing_file(tmp_path):
    adb = FakeAdb()
    first = RescueRunner(adb, "SERIAL123", _options(tmp_path)).run()
    dest = Path(first.dest)

    runner = RescueRunner(adb, "SERIAL123", _options(tmp_path))
    runner.result.dest = str(dest)
    runner.result.categories["dcim"] = {
        "label": "DCIM",
        "files": 0,
        "bytes": 0,
        "skipped": 0,
        "errors": 0,
        "status": "läuft",
    }
    data = adb.files["/sdcard/DCIM/photo.jpg"]
    archive = tarfile.open(
        fileobj=io.BytesIO(_tar_bytes({"DCIM/photo.jpg": data})), mode="r:"
    )
    member = archive.getmember("DCIM/photo.jpg")
    runner._handle_member(archive, member, "/sdcard", "dcim", "dcim")
    archive.close()

    assert runner.result.files == 0
    assert runner.result.skipped == 1
    assert runner.result.categories["dcim"]["skipped"] == 1


def test_rescue_fallback_when_tar_is_broken(tmp_path):
    adb = FakeAdb(tar_payload=b"das ist kein tar-archiv")
    runner = RescueRunner(adb, "SERIAL123", _options(tmp_path))
    result = runner.run()

    dest = Path(result.dest)
    assert result.files == 2
    assert any("cat '/sdcard/DCIM/photo.jpg'" in command for command in adb.commands)
    assert (dest / "files" / "dcim" / "DCIM" / "photo.jpg").read_bytes() == b"fallback-data"
    assert (dest / "files" / "dcim" / "DCIM" / "sub" / "video.mp4").is_file()


def test_rescue_cancel_before_transfer(tmp_path):
    import threading

    adb = FakeAdb()
    stop = threading.Event()
    stop.set()
    runner = RescueRunner(adb, "SERIAL123", _options(tmp_path), stop_event=stop)
    result = runner.run()

    assert result.stopped is True
    assert result.files == 0
    assert (Path(result.dest) / "Bericht.html").is_file()
    assert (Path(result.dest) / "rescue.json").is_file()
