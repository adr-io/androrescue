"""HTML-/JSON-Berichte für Hardware-Check und Datenrettung."""

from __future__ import annotations

import html
import os
from datetime import datetime
from pathlib import Path

from .i18n import tr
from .info import STATUS_LABELS, HardwareReport
from .rescue import RescueResult
from .util import APP_NAME, APP_VERSION, human_size

CSS = """
:root{--bg:#f6f7fb;--card:#fff;--ink:#14213d;--muted:#667085;--line:#e4e7ec;
--ok:#067647;--okbg:#ecfdf3;--warn:#b54708;--warnbg:#fffaeb;--fail:#b42318;--failbg:#fef3f2;
--info:#175cd3;--infobg:#eff8ff;--brand:#0f766e;--brand2:#115e59}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.55 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,Helvetica,Arial,sans-serif}
header{background:linear-gradient(135deg,#0b1220,#134e4a);color:#e6fffb;padding:26px 32px}
header .brand{font-size:26px;font-weight:800;letter-spacing:-.5px}
header .brand span{color:#5eead4}
header .sub{opacity:.8;margin-top:4px;font-size:14px}
main{max-width:1080px;margin:0 auto;padding:26px 20px 60px}
.hero{background:var(--card);border:1px solid var(--line);border-radius:16px;padding:22px 24px;margin-bottom:20px;box-shadow:0 2px 10px rgba(16,24,40,.04)}
.hero h1{margin:0 0 6px;font-size:25px;letter-spacing:-.4px}
.hero .meta{color:var(--muted);font-size:14px}
.badge{display:inline-block;padding:5px 11px;border-radius:999px;font-weight:700;font-size:13px;margin-top:12px}
.badge.ok{color:var(--ok);background:var(--okbg)}
.badge.warn{color:var(--warn);background:var(--warnbg)}
.badge.fail{color:var(--fail);background:var(--failbg)}
.badge.info{color:var(--info);background:var(--infobg)}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:12px;margin:18px 0 26px}
.card{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:16px 18px}
.card .num{font-size:24px;font-weight:800;letter-spacing:-.5px}
.card .lbl{color:var(--muted);font-size:13px;margin-top:2px}
.card.ok .num{color:var(--ok)} .card.warn .num{color:var(--warn)} .card.fail .num{color:var(--fail)} .card.info .num{color:var(--info)}
h2{font-size:19px;margin:30px 0 10px;letter-spacing:-.2px}
h3{font-size:16px;margin:20px 0 8px}
table{width:100%;border-collapse:collapse;background:var(--card);border:1px solid var(--line);border-radius:14px;overflow:hidden}
th,td{text-align:left;padding:10px 12px;border-bottom:1px solid var(--line);vertical-align:top;font-size:14px}
th{background:#f9fafb;color:#475467;font-size:12px;text-transform:uppercase;letter-spacing:.5px}
tr:last-child td{border-bottom:0}
td.num{white-space:nowrap;font-variant-numeric:tabular-nums}
.small{color:var(--muted);font-size:12px;margin-top:3px;white-space:pre-line}
.pill{display:inline-block;min-width:22px;text-align:center;padding:2px 8px;border-radius:999px;font-size:12px;font-weight:700}
.pill.ok{color:var(--ok);background:var(--okbg)} .pill.warn{color:var(--warn);background:var(--warnbg)}
.pill.fail{color:var(--fail);background:var(--failbg)} .pill.info{color:var(--info);background:var(--infobg)}
.note{background:var(--card);border:1px solid var(--line);border-left:4px solid var(--brand);border-radius:10px;padding:14px 16px;margin:10px 0}
.note.warn{border-left-color:#f79009;background:#fffcf5}
.note.fail{border-left-color:#f04438;background:#fff8f7}
.note ul{margin:8px 0 0 18px;padding:0}
.note li{margin:4px 0}
a{color:var(--brand);text-decoration:none;font-weight:600}
a:hover{text-decoration:underline}
.grid2{display:grid;grid-template-columns:1fr 1fr;gap:14px}
.kv{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:16px 18px}
.kv div{display:flex;justify-content:space-between;gap:18px;padding:5px 0;border-bottom:1px dashed #eef0f3;font-size:14px}
.kv div:last-child{border-bottom:0}
.kv b{font-weight:650;text-align:right}
footer{margin-top:38px;color:var(--muted);font-size:12px;text-align:center}
details{margin:12px 0}
summary{cursor:pointer;font-weight:650;color:var(--brand)}
code{background:#eef2f6;padding:1px 5px;border-radius:5px;font-size:13px}
@media (max-width:760px){.grid2{grid-template-columns:1fr}header{padding:20px}main{padding:16px}}
@media print{body{background:#fff}header{background:#0b1220}table{break-inside:auto}.hero,.card,table{box-shadow:none}}
"""


def write_text(path: str | Path, content: str) -> Path:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")
    return target


def _esc(value: object) -> str:
    return html.escape("" if value is None else str(value))


def _page(title: str, subtitle: str, body: str) -> str:
    footer_note = tr(
        "Erstellt mit {app} {version} · Alle Abfragen erfolgten ausschließlich lesend über ADB.",
        app=APP_NAME,
        version=APP_VERSION,
    )
    return f"""<!doctype html>
<html lang="de">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{_esc(title)} – {APP_NAME}</title>
<style>{CSS}</style>
</head>
<body>
<header>
  <div class="brand">Andro<span>Rescue</span></div>
  <div class="sub">{_esc(subtitle)}</div>
</header>
<main>
{body}
<footer>
  {footer_note}<br>
  {tr("Bitte nur Geräte auswerten, für die eine Berechtigung vorliegt.")}
</footer>
</main>
</body>
</html>"""


def hardware_json(report: HardwareReport) -> dict:
    return report.as_dict()


def hardware_report_html(report: HardwareReport) -> str:
    counts = report.counts()
    cards = f"""
<div class="cards">
  <div class="card ok"><div class="num">{counts.get('ok', 0)}</div><div class="lbl">OK</div></div>
  <div class="card warn"><div class="num">{counts.get('warn', 0)}</div><div class="lbl">{tr('Hinweise')}</div></div>
  <div class="card fail"><div class="num">{counts.get('fail', 0)}</div><div class="lbl">{tr('Fehler')}</div></div>
  <div class="card info"><div class="num">{counts.get('info', 0)}</div><div class="lbl">{tr('Informationen')}</div></div>
</div>"""

    device_rows = [
        (tr("Modell"), report.model),
        ("Android", report.android),
        (tr("ADB-Seriennummer"), report.serial),
        (tr("Geräte-Seriennummer"), report.device.get("serial", "")),
        ("Build", report.device.get("build", "")),
        (tr("Sicherheitspatch"), report.device.get("security_patch", "")),
        ("ABI", report.device.get("abi", "")),
        ("SoC", report.device.get("soc", "")),
        (tr("Erstellt"), report.generated),
    ]
    device_kv = "".join(
        f"<div><span>{_esc(label)}</span><b>{_esc(value or '–')}</b></div>" for label, value in device_rows
    )

    group_html: list[str] = []
    for group, checks in report.groups():
        rows = []
        for check in checks:
            detail = f'<div class="small">{_esc(check.detail)}</div>' if check.detail else ""
            pill = f'<span class="pill {check.status}">{_esc(tr(STATUS_LABELS.get(check.status, check.status)))}</span>'
            rows.append(
                f"<tr><td>{_esc(check.title)}{detail}</td><td>{_esc(check.value)}</td><td>{pill}</td></tr>"
            )
        group_html.append(
            f"<h2>{_esc(group)}</h2><table><thead><tr><th>{tr('Prüfung')}</th><th>{tr('Wert')}</th>"
            f"<th>{tr('Status')}</th></tr></thead>"
            f"<tbody>{''.join(rows)}</tbody></table>"
        )

    note_reliability = tr(
        "Die Werte stammen aus Android-Diagnosediensten und Herstellerangaben. "
        "Ein defektes Display, Mikrofon oder Lautsprecher lässt sich damit nicht immer "
        "sicher erkennen. Für Akku, Speicher, Temperatur, Sensoren und Systemzustand "
        "liefert der Check aber belastbare Anhaltspunkte."
    )
    note_root = tr(
        "Ein <b>Root</b>-Hinweis ist kein Fehler – für Datenrettung kann Root sogar hilfreich sein. "
        "Ein <b>entsperrter Bootloader</b> oder <b>SELinux permissive</b> ist dagegen ein "
        "Sicherheitshinweis."
    )
    note_privacy = tr(
        "Dieser Bericht kann Seriennummern, Sensor- und Netzwerkinformationen enthalten. "
        "Bitte nicht ungeschützt weitergeben oder veröffentlichen."
    )
    meta_hw = tr(
        "Android {android} · Seriennummer {serial} · {generated}",
        android=_esc(report.android),
        serial=_esc(report.serial),
        generated=_esc(report.generated),
    )

    body = f"""
<section class="hero">
  <h1>{tr('Hardware-Check: {model}', model=_esc(report.model))}</h1>
  <div class="meta">{meta_hw}</div>
  <div class="badge {report.verdict_status}">{_esc(report.verdict)}</div>
</section>
{cards}
<div class="grid2">
  <div class="kv">{device_kv}</div>
  <div class="note">
    <strong>{tr('Hinweis zur Aussagekraft')}</strong>
    <p>{note_reliability}</p>
    <p>{note_root}</p>
  </div>
</div>
{''.join(group_html)}
<div class="note warn">
  <strong>{tr('Datenschutz')}</strong>
  <p>{note_privacy}</p>
</div>
"""
    return _page(
        tr("Hardware-Check {model}", model=report.model),
        tr("Diagnosebericht · Hardware & System"),
        body,
    )


def _relative(path: str, base: str) -> str:
    try:
        return os.path.relpath(path, base).replace(os.sep, "/")
    except (ValueError, OSError):
        return Path(path).name


def _duration(started: str, finished: str) -> str:
    try:
        begin = datetime.fromisoformat(started)
        end = datetime.fromisoformat(finished or started)
        seconds = max(0, int((end - begin).total_seconds()))
        if seconds < 60:
            return tr("{n} Sekunden", n=seconds)
        return tr("{m} Minuten {s} Sekunden", m=seconds // 60, s=seconds % 60)
    except (ValueError, TypeError):
        return "–"


def rescue_report_html(result: RescueResult, hardware: HardwareReport | None = None) -> str:
    status_text = tr("Datenrettung abgebrochen") if result.stopped else tr("Datenrettung abgeschlossen")
    badge = "warn" if result.stopped else "ok"
    if result.stopped:
        pass
    elif result.errors:
        badge = "warn"
    dest_name = Path(result.dest).name if result.dest else "–"

    cards = f"""
<div class="cards">
  <div class="card ok"><div class="num">{result.files}</div><div class="lbl">{tr('Dateien gesichert')}</div></div>
  <div class="card info"><div class="num">{human_size(result.bytes)}</div><div class="lbl">{tr('Datenmenge')}</div></div>
  <div class="card info"><div class="num">{result.skipped}</div><div class="lbl">{tr('Übersprungen')}</div></div>
  <div class="card {'fail' if result.errors else 'ok'}"><div class="num">{len(result.errors)}</div><div class="lbl">{tr('Fehler')}</div></div>
</div>"""

    category_rows = []
    for key, stats in result.categories.items():
        label = stats.get("label", key)
        status = stats.get("status", "")
        category_rows.append(
            "<tr>"
            f"<td>{_esc(tr(label))}<div class=\"small\">{_esc(key)}</div></td>"
            f"<td class=\"num\">{int(stats.get('files', 0))}</td>"
            f"<td class=\"num\">{human_size(int(stats.get('bytes', 0)))}</td>"
            f"<td class=\"num\">{int(stats.get('skipped', 0))}</td>"
            f"<td class=\"num\">{int(stats.get('errors', 0))}</td>"
            f"<td>{_esc(tr(status))}</td>"
            "</tr>"
        )
    if not category_rows:
        category_rows.append(
            f'<tr><td colspan="6">{tr("Keine Kategorien ausgewählt oder keine Daten gefunden.")}</td></tr>'
        )

    export_rows = []
    for key, path in result.exports.items():
        label = tr(
            {
                "sms": "SMS / MMS",
                "contacts": "Kontakte",
                "calllog": "Anrufliste",
                "apps": "App-Liste",
            }.get(key, key)
        )
        href = _relative(path, result.dest) if result.dest else Path(path).name
        export_rows.append(f'<tr><td>{_esc(label)}</td><td><a href="{_esc(href)}">{_esc(Path(path).name)}</a></td></tr>')
    exports_html = (
        "<table><thead><tr><th>" + tr("Export") + "</th><th>" + tr("Datei") + "</th></tr></thead><tbody>"
        + "".join(export_rows)
        + "</tbody></table>"
        if export_rows
        else f'<div class="note">{tr("Es wurden keine SMS-, Kontakt- oder Anruflisten exportiert.")}</div>'
    )

    error_html = ""
    if result.errors:
        shown = result.errors[:250]
        rows = "".join(
            f"<tr><td>{_esc(error.get('category', ''))}</td><td>{_esc(error.get('path', ''))}</td>"
            f"<td>{_esc(error.get('error', ''))}</td></tr>"
            for error in shown
        )
        more_text = tr(
            "Es werden die ersten {shown} von {total} Fehlern angezeigt. "
            "Vollständige Liste: <code>errors.log</code>.",
            shown=len(shown),
            total=len(result.errors),
        )
        more = (
            f"<p class=\"small\">{more_text}</p>"
            if len(result.errors) > len(shown)
            else ""
        )
        error_html = f"""
<h2>{tr('Nicht gesicherte Dateien')}</h2>
<table><thead><tr><th>{tr('Bereich')}</th><th>{tr('Pfad')}</th><th>{tr('Fehler')}</th></tr></thead><tbody>{rows}</tbody></table>
{more}
"""

    hardware_html = ""
    if hardware:
        hardware_html = f"""
<div class="note">
  <strong>{tr('Hardware-Check')}</strong>
  <p>{tr('Gerät: {model} · Ergebnis: <b>{verdict}</b>', model=_esc(hardware.model), verdict=_esc(hardware.verdict))}</p>
  <p><a href="reports/hardware.html">{tr('Zum vollständigen Hardware-Bericht')}</a></p>
</div>"""

    note_all_readonly = tr(
        "Alle Zugriffe erfolgten lesend. Auf dem Gerät wurden keine Daten verändert oder gelöscht."
    )
    note_manifest = tr(
        "<code>manifest.jsonl</code> enthält jede gesicherte Datei inklusive Größe und optional "
        "SHA-256-Prüfsumme."
    )
    note_whatsapp = tr(
        "Bei WhatsApp ist die Datenbank <code>msgstore.db.crypt*</code> ohne den zugehörigen "
        "Schlüssel aus den App-Daten (in der Regel nur mit Root) nicht entschlüsselbar. "
        "Die Medien bleiben nutzbar."
    )
    note_android11 = tr(
        "Ab Android 11 sind <code>Android/data</code> und einige App-Ordner für ADB stark "
        "eingeschränkt. Fehlende Dateien sind oft kein Defekt, sondern eine Systembeschränkung."
    )
    note_display_help = tr(
        "Bei einem defekten Display hilft <b>scrcpy</b> zur Fernsteuerung; bei defektem Touch "
        "können Eingaben über die Werkzeuge der App injiziert werden."
    )

    notes = f"""
<div class="note">
  <strong>{tr('Gut zu wissen')}</strong>
  <ul>
    <li>{note_all_readonly}</li>
    <li>{note_manifest}</li>
    <li>{note_whatsapp}</li>
    <li>{note_android11}</li>
    <li>{note_display_help}</li>
  </ul>
</div>"""

    meta_dest = tr(
        "Ziel: <code>{dest}</code> · Dauer: {duration}",
        dest=_esc(dest_name),
        duration=_esc(_duration(result.started, result.finished)),
    )
    badge_text = (
        tr("Abgebrochen – Teilsicherung")
        if result.stopped
        else (tr("Mit Hinweisen") if result.errors else tr("Erfolgreich"))
    )
    rescue_head = (
        f"<thead><tr><th>{tr('Bereich')}</th><th>{tr('Dateien')}</th><th>{tr('Größe')}</th>"
        f"<th>{tr('Übersprungen')}</th><th>{tr('Fehler')}</th><th>{tr('Status')}</th></tr></thead>"
    )

    body = f"""
<section class="hero">
  <h1>{_esc(status_text)}</h1>
  <div class="meta">{_esc(result.device.get('model', tr('Android-Gerät')))} · Android {_esc(result.device.get('android', '?'))}
    · ADB {_esc(result.device.get('adb_serial', ''))}</div>
  <div class="meta">{meta_dest}</div>
  <div class="badge {badge}">{badge_text}</div>
</section>
{cards}
{hardware_html}
<h2>{tr('Gesicherte Bereiche')}</h2>
<table>
  {rescue_head}
  <tbody>{''.join(category_rows)}</tbody>
</table>
<h2>{tr('Exporte (SMS, Kontakte, Anrufe, Apps)')}</h2>
{exports_html}
{error_html}
{notes}
"""
    return _page(tr("Datenrettungsbericht"), tr("Sicherung & Export · lesend über ADB"), body)
