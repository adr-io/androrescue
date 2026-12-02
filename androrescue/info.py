"""Hardware-Check und Geräteinformationen über ADB (nur lesende Befehle)."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime, timezone

from .adb import Adb, AdbError, DeviceError
from .i18n import tr
from .parsers import (
    battery_health_label,
    battery_status_label,
    count_input_devices,
    parse_battery,
    parse_battery_sysfs,
    parse_camera_count,
    parse_df,
    parse_ipv4,
    parse_meminfo,
    parse_sensors,
    parse_thermal,
    parse_touchscreens,
    parse_uptime,
    parse_wm_size,
)
from .util import human_duration, human_size, iso_now, truncate

STATUS_ORDER = {"fail": 0, "warn": 1, "ok": 2, "info": 3}
STATUS_LABELS = {"ok": "OK", "warn": "Hinweis", "fail": "Fehler", "info": "Info"}
STATUS_SYMBOLS = {"ok": "✓", "warn": "!", "fail": "✕", "info": "i"}


@dataclass
class Check:
    group: str
    title: str
    value: str
    status: str = "info"
    detail: str = ""

    def as_dict(self) -> dict[str, str]:
        return {
            "group": self.group,
            "title": self.title,
            "value": self.value,
            "status": self.status,
            "detail": self.detail,
        }


@dataclass
class HardwareReport:
    generated: str
    serial: str
    model: str
    android: str
    checks: list[Check] = field(default_factory=list)
    raw: dict[str, str] = field(default_factory=dict)
    device: dict[str, str] = field(default_factory=dict)

    def counts(self) -> dict[str, int]:
        result = {"ok": 0, "warn": 0, "fail": 0, "info": 0}
        for check in self.checks:
            result[check.status] = result.get(check.status, 0) + 1
        return result

    @property
    def verdict(self) -> str:
        counts = self.counts()
        if counts["fail"]:
            count = counts["fail"]
            return tr("{n} kritischer Befund", n=count) if count == 1 else tr("{n} kritische Befunde", n=count)
        if counts["warn"]:
            count = counts["warn"]
            return tr("{n} Auffälligkeit", n=count) if count == 1 else tr("{n} Auffälligkeiten", n=count)
        return tr("Keine Auffälligkeiten")

    @property
    def verdict_status(self) -> str:
        counts = self.counts()
        if counts["fail"]:
            return "fail"
        if counts["warn"]:
            return "warn"
        return "ok"

    def sorted_checks(self) -> list[Check]:
        return sorted(self.checks, key=lambda c: (STATUS_ORDER.get(c.status, 9), c.group, c.title))

    def groups(self) -> list[tuple[str, list[Check]]]:
        order: list[str] = []
        mapping: dict[str, list[Check]] = {}
        for check in self.checks:
            if check.group not in mapping:
                mapping[check.group] = []
                order.append(check.group)
            mapping[check.group].append(check)
        return [(group, mapping[group]) for group in order]

    def as_dict(self) -> dict:
        return {
            "generated": self.generated,
            "serial": self.serial,
            "model": self.model,
            "android": self.android,
            "verdict": self.verdict,
            "counts": self.counts(),
            "device": self.device,
            "checks": [check.as_dict() for check in self.checks],
            "raw": self.raw,
        }


class HardwareChecker:
    """Sammelt Diagnosewerte mit kurzen Timeouts; einzelne Fehler stoppen nie alles."""

    def __init__(self, adb: Adb, serial: str, progress=None):
        self.adb = adb
        self.serial = serial
        self.progress = progress
        self.errors: list[str] = []
        self.raw: dict[str, str] = {}

    def _p(self, text: str) -> None:
        if self.progress:
            try:
                self.progress(text)
            except Exception:
                pass

    def _sh(self, key: str, command: str, timeout: float = 25.0) -> str:
        try:
            output = self.adb.shell_output(self.serial, command, timeout=timeout)
        except AdbError as exc:
            self.errors.append(f"{key}: {exc}")
            return ""
        self.raw[key] = truncate(output, 120_000)
        return output

    def collect(self) -> HardwareReport:
        self._p(tr("Gerätedaten lesen …"))
        props = {}
        try:
            props = self.adb.props(self.serial)
        except AdbError as exc:
            raise DeviceError(str(exc)) from exc
        if not props:
            raise DeviceError(
                tr(
                    "Es konnten keine Systemeigenschaften gelesen werden. "
                    "Ist das Gerät entsperrt und autorisiert?"
                )
            )
        self.raw["props"] = "\n".join(f"[{k}]: [{v}]" for k, v in sorted(props.items()))

        manufacturer = props.get("ro.product.manufacturer", "").strip()
        model = props.get("ro.product.model", "").strip()
        model_full = " ".join(part for part in (manufacturer, model) if part) or tr("Android-Gerät")
        release = props.get("ro.build.version.release", "?")
        sdk = props.get("ro.build.version.sdk", "?")
        build_id = props.get("ro.build.display.id", props.get("ro.build.id", "?"))
        fingerprint = props.get("ro.build.fingerprint", "")
        security_patch = props.get("ro.build.version.security_patch", "")
        if not security_patch:
            security_patch = props.get("ro.vendor.build.security_patch", "")

        checks: list[Check] = []

        def add(group: str, title: str, value: str, status: str = "info", detail: str = "") -> None:
            checks.append(Check(group, title, value, status, detail))

        def add_storage(group: str, title: str, row: dict | None, detail_prefix: str = "") -> None:
            if not row:
                add(group, title, tr("nicht ermittelbar"), "warn", detail_prefix)
                return
            percent = int(row.get("use_percent", 0))
            free = int(row.get("available_kb", 0)) * 1024
            used = int(row.get("used_kb", 0)) * 1024
            status = "ok"
            if percent >= 97:
                status = "fail"
            elif percent >= 90:
                status = "warn"
            detail = tr(
                "Belegt: {used} · Frei: {free} · Mount: {mount}",
                used=human_size(used),
                free=human_size(free),
                mount=row.get("mount"),
            )
            if detail_prefix:
                detail = detail_prefix + "\n" + detail
            add(
                group,
                title,
                tr("{percent} % belegt ({free} frei)", percent=percent, free=human_size(free)),
                status,
                detail,
            )

        # ---------------------------------------------------------------- Gerät
        self._p(tr("Gerätestatus …"))
        uptime = parse_uptime(self._sh("uptime", "cat /proc/uptime", timeout=10))
        kernel = self._sh("kernel", "uname -a", timeout=10) or props.get("ro.kernel.version", "")
        add(
            tr("Gerät"),
            tr("Modell"),
            model_full,
            "ok",
            tr("Gerät: {device}", device=props.get("ro.product.device", "?")),
        )
        add(tr("Gerät"), tr("Android-Version"), f"{release} (API {sdk})", "ok")
        add(
            tr("Gerät"),
            tr("Build"),
            build_id,
            "info",
            tr(
                "Typ: {type}\nFingerprint: {fingerprint}",
                type=props.get("ro.build.type", "?"),
                fingerprint=fingerprint,
            ),
        )
        add(
            tr("Gerät"),
            tr("Seriennummer"),
            props.get("ro.serialno", self.serial) or self.serial,
            "info",
            tr("ADB-Seriennummer: {serial}", serial=self.serial),
        )
        if uptime:
            add(tr("Gerät"), tr("Laufzeit"), human_duration(uptime), "info")
        if kernel:
            add(tr("Gerät"), tr("Kernel"), kernel.split(" #")[0], "info", kernel)
        add(tr("Gerät"), tr("Bootloader"), props.get("ro.bootloader", "?"), "info")

        # ---------------------------------------------------------------- Akku
        self._p(tr("Akku prüfen …"))
        battery_raw = self._sh("battery", "dumpsys battery", timeout=25)
        battery = parse_battery(battery_raw)
        sysfs_raw = self._sh(
            "battery_sysfs",
            "for f in cycle_count charge_full charge_full_design current_now voltage_now temp "
            "status health present; do v=$(cat /sys/class/power_supply/battery/$f 2>/dev/null); "
            "[ -n \"$v\" ] && echo \"$f=$v\"; done",
            timeout=15,
        )
        sysfs = parse_battery_sysfs(sysfs_raw)

        if battery:
            level = battery.get("level", "?")
            scale = battery.get("scale", "100")
            try:
                level_pct = int(float(level) / float(scale) * 100) if float(scale) else int(float(level))
            except (ValueError, ZeroDivisionError):
                level_pct = -1
            status_code = battery.get("status", "")
            status = "ok" if level_pct > 15 or level_pct < 0 else "warn"
            add(
                tr("Akku"),
                tr("Ladezustand"),
                f"{level_pct} %" if level_pct >= 0 else level,
                status,
                tr("Status: {status}", status=battery_status_label(status_code)),
            )
            add(
                tr("Akku"),
                tr("Zustand"),
                battery_health_label(battery.get("health")),
                self._battery_health_status(battery.get("health")),
                tr("Aus dumpsys battery (Herstellerangabe)."),
            )
            temperature_raw = battery.get("temperature", "")
            try:
                temperature = float(temperature_raw) / 10.0
            except ValueError:
                temperature = None
            if temperature is not None:
                temp_status = "ok"
                if temperature >= 45:
                    temp_status = "fail"
                elif temperature >= 40 or temperature <= 0:
                    temp_status = "warn"
                add(tr("Akku"), tr("Temperatur"), f"{temperature:.1f} °C", temp_status)
            try:
                voltage = int(float(battery.get("voltage", "0"))) / 1000.0
            except ValueError:
                voltage = 0.0
            if voltage:
                add(tr("Akku"), tr("Spannung"), f"{voltage:.2f} V", "ok")
            plugged = []
            if str(battery.get("ac_powered", "")).lower() == "true":
                plugged.append(tr("Netzteil"))
            if str(battery.get("usb_powered", "")).lower() == "true":
                plugged.append("USB")
            if str(battery.get("wireless_powered", "")).lower() == "true":
                plugged.append("Wireless")
            add(
                tr("Akku"),
                tr("Stromversorgung"),
                ", ".join(plugged) if plugged else tr("Akku"),
                "info",
                f"Charge counter: {battery.get('charge_counter', '?')}",
            )

            design = self._int(sysfs.get("charge_full_design"))
            full = self._int(sysfs.get("charge_full"))
            if design and full and design > 0:
                health_pct = round(full / design * 100)
                health_status = "ok" if health_pct >= 80 else "warn"
                if health_pct < 70:
                    health_status = "fail"
                add(
                    tr("Akku"),
                    tr("Kapazität (geschätzt)"),
                    f"{health_pct} %",
                    health_status,
                    f"full={full} µAh, design={design} µAh",
                )
            cycles = self._int(sysfs.get("cycle_count"))
            if cycles:
                add(
                    tr("Akku"),
                    tr("Ladezyklen"),
                    str(cycles),
                    "warn" if cycles > 800 else "ok",
                    tr("Herstellerzähler, nicht auf allen Geräten verfügbar."),
                )
            current = self._int(sysfs.get("current_now"))
            if current:
                add(tr("Akku"), tr("Stromstärke"), f"{current / 1000.0:.0f} mA", "info")
        else:
            add(
                tr("Akku"),
                tr("Akkudaten"),
                tr("nicht verfügbar"),
                "warn",
                tr("dumpsys battery lieferte keine Daten."),
            )

        # ------------------------------------------------------------- Speicher
        self._p(tr("Speicher prüfen …"))
        df_raw = self._sh("df", "df -k /data /sdcard /storage/emulated 2>/dev/null", timeout=25)
        df_rows = parse_df(df_raw)
        data_row = next((row for row in df_rows if str(row.get("mount")) == "/data"), None)
        emulated_row = next(
            (row for row in df_rows if "emulated" in str(row.get("mount")) or str(row.get("mount")) == "/sdcard"),
            None,
        )
        if not df_rows:
            add(tr("Speicher"), tr("Speicherbelegung"), tr("nicht ermittelbar"), "warn", tr("df lieferte keine Daten."))
        else:
            if data_row:
                add_storage(tr("Speicher"), tr("Datenspeicher (/data)"), data_row)
            if emulated_row and (not data_row or emulated_row.get("mount") != data_row.get("mount")):
                add_storage(tr("Speicher"), tr("Interner Speicher (/sdcard)"), emulated_row)
            if not data_row and not emulated_row:
                add_storage(tr("Speicher"), tr("Speicher"), df_rows[0])

        # ------------------------------------------------------------------ RAM
        self._p(tr("Arbeitsspeicher …"))
        mem = parse_meminfo(self._sh("meminfo", "cat /proc/meminfo", timeout=15))
        total_kb = mem.get("MemTotal", 0)
        available_kb = mem.get("MemAvailable", mem.get("MemFree", 0))
        if total_kb:
            free_pct = available_kb / total_kb * 100 if total_kb else 0
            ram_status = "ok" if free_pct >= 10 else "warn"
            if free_pct < 5:
                ram_status = "fail"
            swap_total = mem.get("SwapTotal", 0)
            detail = tr(
                "Verfügbar: {available} von {total}",
                available=human_size(available_kb * 1024),
                total=human_size(total_kb * 1024),
            )
            if swap_total:
                detail += "\n" + tr(
                    "Swap: {free} frei von {total}",
                    free=human_size(mem.get("SwapFree", 0) * 1024),
                    total=human_size(swap_total * 1024),
                )
            add(
                tr("Speicher"),
                tr("Arbeitsspeicher (RAM)"),
                tr("{percent} % frei", percent=f"{free_pct:.0f}"),
                ram_status,
                detail,
            )
        else:
            add(tr("Speicher"), tr("Arbeitsspeicher (RAM)"), tr("nicht ermittelbar"), "warn")

        # ------------------------------------------------------------------ CPU
        self._p(tr("Prozessor …"))
        cpuinfo = self._sh("cpuinfo", "cat /proc/cpuinfo", timeout=15)
        cores = len(re.findall(r"^processor\s*:", cpuinfo, flags=re.MULTILINE))
        cpu_max_raw = self._sh(
            "cpu_max",
            "for c in 0 4 7; do f=/sys/devices/system/cpu/cpu$c/cpufreq/cpuinfo_max_freq; "
            "[ -r \"$f\" ] && cat \"$f\"; done",
            timeout=15,
        )
        freqs = [int(value) for value in re.findall(r"\d+", cpu_max_raw)]
        soc = props.get("ro.soc.model", "") or props.get("ro.board.platform", "") or props.get("ro.hardware", "?")
        soc_manufacturer = props.get("ro.soc.manufacturer", "")
        soc_text = f"{soc_manufacturer} {soc}".strip() if soc_manufacturer else soc
        add(
            tr("Prozessor"),
            tr("SoC"),
            soc_text,
            "ok" if soc != "?" else "info",
            tr("Hardware: {hardware}", hardware=props.get("ro.hardware", "?")),
        )
        if cores:
            add(tr("Prozessor"), tr("Kerne"), str(cores), "ok")
        if freqs:
            add(tr("Prozessor"), tr("Max. Takt"), f"{max(freqs) / 1_000_000:.2f} GHz", "info")
        add(tr("Prozessor"), tr("ABI"), props.get("ro.product.cpu.abi", "?"), "info")

        # --------------------------------------------------------------- Display
        self._p(tr("Display …"))
        wm_raw = self._sh("wm", "wm size; wm density", timeout=15)
        wm = parse_wm_size(wm_raw)
        physical = wm.get("physical")
        override = wm.get("override")
        add(tr("Display"), tr("Auflösung"), physical or tr("nicht ermittelbar"), "ok" if physical else "warn")
        if wm.get("density_physical"):
            add(tr("Display"), tr("Dichte"), f"{wm['density_physical']} dpi", "info")
        if override and override != physical:
            add(
                tr("Display"),
                tr("Auflösung überschrieben"),
                override,
                "warn",
                tr("Eine Override-Auflösung kann auf eine Anpassung/Einstellung hindeuten."),
            )
        if wm.get("density_override"):
            add(tr("Display"), tr("Dichte überschrieben"), f"{wm['density_override']} dpi", "info")

        # -------------------------------------------------- Sensoren & Eingabe
        self._p(tr("Sensoren und Eingabegeräte …"))
        sensors_raw = self._sh(
            "sensors",
            "dumpsys sensorservice | grep -E \"type: android.sensor\" | head -80",
            timeout=30,
        )
        sensors = parse_sensors(sensors_raw)
        sensor_status = "ok" if len(sensors) >= 3 else ("warn" if sensors else "fail")
        add(
            tr("Sensoren & Eingabe"),
            tr("Sensoren"),
            tr("{n} erkannt", n=len(sensors)) if sensors else tr("keine erkannt"),
            sensor_status,
            ", ".join(sensors[:15]) if sensors else tr("sensorservice lieferte keine Sensortypen."),
        )
        input_raw = self._sh(
            "input",
            "dumpsys input | grep -E \"(Input )?Device [0-9]+:|Sources:\" | head -160",
            timeout=30,
        )
        touches = parse_touchscreens(input_raw)
        add(
            tr("Sensoren & Eingabe"),
            tr("Touchscreen"),
            ", ".join(touches[:3]) if touches else tr("nicht erkannt"),
            "ok" if touches else "warn",
            tr("Ein fehlender Eintrag kann auch an Berechtigungen liegen."),
        )
        input_count = count_input_devices(input_raw)
        if input_count:
            add(tr("Sensoren & Eingabe"), tr("Eingabegeräte"), str(input_count), "info")
        location_mode = self._sh("location_mode", "settings get secure location_mode", timeout=10)
        location_label = {
            "0": tr("Aus"),
            "1": tr("Nur Sensoren"),
            "2": tr("Energiesparen"),
            "3": tr("Hohe Genauigkeit"),
        }.get(location_mode.strip(), location_mode or tr("unbekannt"))
        add(tr("Sensoren & Eingabe"), tr("Standortmodus"), location_label, "info")

        # --------------------------------------------------------- Kamera/Audio
        self._p(tr("Kamera und Audio …"))
        features_raw = self._sh("features", "pm list features", timeout=25)
        features = {
            line.strip()[len("feature:"):]
            for line in features_raw.splitlines()
            if line.strip().startswith("feature:")
        }
        camera_raw = self._sh(
            "camera",
            "dumpsys media.camera | grep -E \"Camera ID|Number of camera devices\" | head -40",
            timeout=25,
        )
        cameras = parse_camera_count(camera_raw)
        if not cameras and "android.hardware.camera" in features:
            cameras = 1
        add(
            tr("Kamera & Audio"),
            tr("Kameras"),
            tr("{n} erkannt", n=cameras) if cameras else tr("keine erkannt"),
            "ok" if cameras else "warn",
            tr(
                "Blitz: {value}",
                value=tr("ja") if "android.hardware.camera.flash" in features else tr("nicht gemeldet"),
            ),
        )
        add(
            tr("Kamera & Audio"),
            tr("Mikrofon"),
            tr("Feature vorhanden") if "android.hardware.microphone" in features else tr("nicht gemeldet"),
            "ok" if "android.hardware.microphone" in features else "info",
        )
        add(
            tr("Kamera & Audio"),
            tr("Audioausgabe"),
            tr("Feature vorhanden") if "android.hardware.audio.output" in features else tr("nicht gemeldet"),
            "ok" if "android.hardware.audio.output" in features else "info",
        )

        # --------------------------------------------------------------- Netzwerk
        self._p(tr("Netzwerk …"))
        wifi_setting = self._sh("wifi_setting", "settings get global wifi_on", timeout=10).strip()
        airplane = self._sh("airplane", "settings get global airplane_mode_on", timeout=10).strip()
        bluetooth = self._sh("bluetooth", "settings get global bluetooth_on", timeout=10).strip()
        ip_raw = self._sh("ip", "ip -4 addr 2>/dev/null", timeout=15)
        ip_address = parse_ipv4(ip_raw)
        wifi_status = "ok" if wifi_setting == "1" else "info"
        if wifi_setting == "1" and not ip_address:
            wifi_status = "warn"
        add(
            tr("Netzwerk"),
            tr("WLAN"),
            tr("an") if wifi_setting == "1" else (tr("aus") if wifi_setting == "0" else tr("unbekannt")),
            wifi_status,
            tr("IPv4: {ip}", ip=ip_address or tr("keine")),
        )
        network_type = props.get("gsm.network.type", "")
        operator = props.get("gsm.operator.alpha", "")
        if network_type or operator:
            add(
                tr("Netzwerk"),
                tr("Mobilfunk"),
                tr("{operator} · {type}", operator=operator or tr("Netz"), type=network_type or tr("unbekannt")),
                "info",
            )
        add(
            tr("Netzwerk"),
            tr("Flugmodus"),
            tr("an") if airplane == "1" else (tr("aus") if airplane == "0" else tr("unbekannt")),
            "warn" if airplane == "1" else "info",
        )
        add(
            tr("Netzwerk"),
            tr("Bluetooth"),
            tr("an") if bluetooth == "1" else (tr("aus") if bluetooth == "0" else tr("unbekannt")),
            "info",
        )
        usb_state = self._sh("usb", "getprop sys.usb.state", timeout=10)
        add(tr("Netzwerk"), tr("USB-Modus"), usb_state or tr("unbekannt"), "info")

        # ---------------------------------------------------- System/Sicherheit
        self._p(tr("System und Sicherheit …"))
        patch_status = "info"
        patch_detail = ""
        if security_patch and re.match(r"\d{4}-\d{2}-\d{2}", security_patch):
            try:
                patch_date = datetime.strptime(security_patch[:10], "%Y-%m-%d").replace(tzinfo=timezone.utc)
                age_days = (datetime.now(timezone.utc) - patch_date).days
                patch_detail = tr("Alter: {n} Tage", n=age_days)
                if age_days > 730:
                    patch_status = "warn"
                elif age_days <= 365:
                    patch_status = "ok"
            except ValueError:
                pass
        add(
            tr("System & Sicherheit"),
            tr("Sicherheitspatch"),
            security_patch or tr("unbekannt"),
            patch_status,
            patch_detail,
        )
        selinux = self._sh("selinux", "getenforce", timeout=10)
        add(
            tr("System & Sicherheit"),
            tr("SELinux"),
            selinux or tr("unbekannt"),
            "warn" if selinux.lower() == "permissive" else ("ok" if selinux else "info"),
        )
        verified = props.get("ro.boot.verifiedbootstate", "")
        flash_locked = props.get("ro.boot.flash.locked", "")
        if verified or flash_locked:
            locked = flash_locked == "1" or verified == "green"
            add(
                tr("System & Sicherheit"),
                tr("Bootloader"),
                tr("gesperrt") if locked else tr("entsperrt"),
                "ok" if locked else "warn",
                f"verifiedbootstate={verified or '?'}, flash.locked={flash_locked or '?'}",
            )
        root_raw = self._sh(
            "root",
            "command -v su 2>/dev/null; ls /system/xbin/su /sbin/su /system/bin/su 2>/dev/null; "
            "ls -d /sbin/.magisk /data/adb/magisk 2>/dev/null",
            timeout=15,
        )
        root_found = bool(root_raw.strip()) or props.get("ro.debuggable") == "1" or "test-keys" in props.get(
            "ro.build.tags", ""
        )
        add(
            tr("System & Sicherheit"),
            tr("Root"),
            tr("vorhanden") if root_found else tr("nicht erkannt"),
            "warn" if root_found else "ok",
            tr("Root ermöglicht tiefergehende Rettung, reduziert aber die Sicherheit."),
        )
        crypto = props.get("ro.crypto.state", "")
        if crypto:
            add(
                tr("System & Sicherheit"),
                tr("Verschlüsselung"),
                tr("aktiv") if crypto == "encrypted" else crypto,
                "ok" if crypto == "encrypted" else "info",
            )
        dev_options = self._sh("dev_options", "settings get global development_settings_enabled", timeout=10)
        add(
            tr("System & Sicherheit"),
            tr("Entwickleroptionen"),
            tr("an") if dev_options.strip() == "1" else (tr("aus") if dev_options.strip() == "0" else tr("unbekannt")),
            "info",
        )
        lock_raw = self._sh(
            "lockscreen",
            "dumpsys window | grep -E \"mDreamingLockscreen|mShowingLockscreen|isStatusBarKeyguard\" | head -10",
            timeout=20,
        )
        lock_state = "unbekannt"
        if re.search(r"=true", lock_raw):
            lock_state = "gesperrt"
        elif re.search(r"=false", lock_raw):
            lock_state = "entsperrt"
        add(
            tr("System & Sicherheit"),
            tr("Sperrbildschirm"),
            tr(lock_state),
            "warn" if lock_state == "gesperrt" else "info",
            tr("Bei gesperrtem Gerät sind manche Datenquellen ggf. nicht erreichbar."),
        )

        # --------------------------------------------------------------- Thermik
        self._p(tr("Thermik …"))
        thermal_raw = self._sh(
            "thermal",
            "dumpsys thermalservice | grep -E \"Thermal Status|mValue=\" | head -80",
            timeout=25,
        )
        thermal = parse_thermal(thermal_raw)
        thermal_status_code = thermal.get("status")
        thermal_labels = {
            0: "Normal",
            1: "Leicht",
            2: "Mäßig",
            3: "Stark",
            4: "Kritisch",
            5: "Notfall",
            6: "Herunterfahren",
        }
        if thermal_status_code is not None:
            thermal_status = "ok"
            if int(thermal_status_code) >= 3:
                thermal_status = "fail"
            elif int(thermal_status_code) >= 2:
                thermal_status = "warn"
            add(
                tr("Thermik"),
                tr("Thermal-Status"),
                tr(thermal_labels.get(int(thermal_status_code), str(thermal_status_code))),
                thermal_status,
            )
        if thermal.get("max_temp") is not None:
            max_temp = float(thermal["max_temp"])
            temp_status = "ok" if max_temp < 60 else ("warn" if max_temp < 75 else "fail")
            add(tr("Thermik"), tr("Max. Temperatur"), f"{max_temp:.1f} °C", temp_status)
        if thermal_status_code is None and thermal.get("max_temp") is None:
            add(tr("Thermik"), tr("Thermaldienst"), tr("nicht verfügbar"), "info")

        report = HardwareReport(
            generated=iso_now(),
            serial=self.serial,
            model=model_full,
            android=f"{release} (API {sdk})",
            checks=checks,
            raw=self.raw,
            device={
                "manufacturer": manufacturer,
                "model": model,
                "device": props.get("ro.product.device", ""),
                "android": release,
                "sdk": sdk,
                "build": build_id,
                "fingerprint": fingerprint,
                "serial": props.get("ro.serialno", self.serial),
                "security_patch": security_patch,
                "abi": props.get("ro.product.cpu.abi", ""),
                "soc": soc_text,
            },
        )
        self._p(tr("Fertig."))
        return report

    @staticmethod
    def _battery_health_status(code: str | None) -> str:
        try:
            value = int(str(code))
        except (TypeError, ValueError):
            return "info"
        if value == 2:
            return "ok"
        if value in (3, 4, 5, 6):
            return "fail"
        return "warn"

    @staticmethod
    def _int(value: str | None) -> int:
        try:
            return int(str(value).strip())
        except (TypeError, ValueError):
            return 0


def quick_info(adb: Adb, serial: str, props: dict[str, str] | None = None) -> dict[str, str]:
    """Wenige, schnelle Abfragen für die Übersichtsseite."""
    props = props or adb.props(serial)
    battery = parse_battery(adb.shell_output(serial, "dumpsys battery", timeout=20))
    df_rows = parse_df(adb.shell_output(serial, "df -k /data /sdcard 2>/dev/null", timeout=20))
    wm = parse_wm_size(adb.shell_output(serial, "wm size; wm density", timeout=15))
    uptime = parse_uptime(adb.shell_output(serial, "cat /proc/uptime", timeout=10))
    mem = parse_meminfo(adb.shell_output(serial, "cat /proc/meminfo", timeout=10))

    storage = next((row for row in df_rows if "emulated" in str(row.get("mount"))), None)
    if storage is None and df_rows:
        storage = df_rows[0]
    level = battery.get("level", "")
    scale = battery.get("scale", "100")
    level_text = ""
    if level:
        try:
            level_text = f"{int(float(level) / float(scale or 100) * 100)} %"
        except (ValueError, ZeroDivisionError):
            level_text = f"{level} %"
    temperature = ""
    try:
        temperature = f"{float(battery.get('temperature', '0')) / 10.0:.1f} °C"
    except ValueError:
        pass
    ram_total = mem.get("MemTotal", 0)
    ram_available = mem.get("MemAvailable", mem.get("MemFree", 0))
    storage_text = ""
    if storage:
        storage_text = tr(
            "{percent} % belegt · {free} frei",
            percent=storage.get("use_percent"),
            free=human_size(int(storage.get("available_kb", 0)) * 1024),
        )

    return {
        "model": " ".join(
            part
            for part in (
                props.get("ro.product.manufacturer", ""),
                props.get("ro.product.model", ""),
            )
            if part
        )
        or tr("Android-Gerät"),
        "device": props.get("ro.product.device", ""),
        "android": f"{props.get('ro.build.version.release', '?')} (API {props.get('ro.build.version.sdk', '?')})",
        "build": props.get("ro.build.display.id", ""),
        "patch": props.get("ro.build.version.security_patch", ""),
        "serial": props.get("ro.serialno", serial),
        "storage": storage_text,
        "battery": level_text,
        "battery_temp": temperature,
        "battery_health": battery_health_label(battery.get("health")),
        "resolution": wm.get("physical") or "",
        "density": str(wm.get("density_physical") or ""),
        "uptime": human_duration(uptime) if uptime else "",
        "ram": (
            tr(
                "{available} frei von {total}",
                available=human_size(ram_available * 1024),
                total=human_size(ram_total * 1024),
            )
            if ram_total
            else ""
        ),
        "bootloader": props.get("ro.bootloader", ""),
        "security_patch": props.get("ro.build.version.security_patch", ""),
        "updated": datetime.now().strftime("%H:%M:%S"),
    }
