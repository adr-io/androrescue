"""Zweisprachige Oberflächentexte (DE/EN).

Konzept: Deutsch ist Quellsprache und Fallback. ``tr("deutscher Text")``
liefert im Sprachmodus ``de`` den Text unverändert zurück und im
Sprachmodus ``en`` die Übersetzung aus :data:`EN` (falls vorhanden,
sonst ebenfalls den deutschen Text). Dadurch funktionieren neue
Stellen immer sofort – eine fehlende Übersetzung ist nur kosmetisch.

Platzhalter folgen ``str.format``::

    tr("{n} Dateien gesichert.", n=3)

Für mehrsprachige Pluralformen gibt es :func:`tr_plural`, für lange
Hilfetexte :func:`tr_text`.
"""

from __future__ import annotations

LANGS = ("de", "en")
LANG_LABELS = {"de": "Deutsch", "en": "English"}
DEFAULT_LANG = "de"

_lang = DEFAULT_LANG


def get_language() -> str:
    """Aktuell aktiver Sprachcode (``de`` oder ``en``)."""
    return _lang


def set_language(code: str) -> None:
    """Sprachcode setzen; unbekannte Codes fallen auf Deutsch zurück."""
    global _lang
    _lang = code if code in LANGS else DEFAULT_LANG


def tr(message: str, **kwargs: object) -> str:
    """Übersetzt ``message`` (deutscher Quelltext) in die aktive Sprache."""
    result = message
    if _lang == "en":
        result = EN.get(message, message)
    if kwargs:
        try:
            result = result.format(**kwargs)
        except (KeyError, IndexError, ValueError):
            pass
    return result


def tr_plural(count: int, singular: str, plural_form: str) -> str:
    """Liefert das übersetzte Wort für ``count`` (1 → Singular)."""
    return tr(singular if count == 1 else plural_form)


def tr_text(key: str) -> str:
    """Liefert einen langen Text aus :data:`TEXTS` in der aktiven Sprache."""
    entry = TEXTS.get(key)
    if not entry:
        return key
    return entry.get(_lang) or entry["de"]


# ---------------------------------------------------------------------------
# Übersetzungstabelle: deutscher Quelltext → englischer Text
# ---------------------------------------------------------------------------
EN: dict[str, str] = {
    # --- Allgemeine Oberfläche ---
    "Android-Datenrettung & Hardware-Check": "Android data rescue & hardware check",
    "ADB …": "ADB …",
    "ADB einrichten": "Set up ADB",
    "Hilfe": "Help",
    "Gerät": "Device",
    "Aktualisieren": "Refresh",
    "Kein Gerät verbunden": "No device connected",
    "Bereit.": "Ready.",
    "Sprache": "Language",
    "Protokoll speichern": "Save log",
    "Leeren": "Clear",
    "Protokoll": "Log",
    "Übersicht": "Overview",
    "Datenrettung": "Data rescue",
    "Hardware-Check": "Hardware check",
    "Werkzeuge": "Tools",
    "Berichte": "Reports",
    "ADB bereit": "ADB ready",
    "ADB fehlt": "ADB missing",
    "Kein Gerät": "No device",
    "Kein Gerät gefunden": "No device found",
    "Kein Android-Gerät gefunden.": "No Android device found.",
    "Suche angeschlossene Geräte …": "Searching for connected devices …",
    "{n} Gerät(e) gefunden, {ready} einsatzbereit.": "{n} device(s) found, {ready} ready.",
    "Gerätesuche: {message}": "Device search: {message}",
    "Status:": "Status:",
    "Status: {state}\n\n{hint}\n\nWeitere Schritte findest du unter „Hilfe“ oben rechts.": (
        "Status: {state}\n\n{hint}\n\nMore steps can be found under “Help” in the top right."
    ),
    "adb wurde nicht gefunden. Bitte zuerst „ADB einrichten“ oben rechts öffnen.": (
        "adb was not found. Please open “Set up ADB” in the top right first."
    ),
    "Bitte ein Gerät anschließen und autorisieren.": "Please connect and authorize a device.",
    "Gerät nicht bereit": "Device not ready",
    "Bitte warten": "Please wait",
    "Es läuft bereits eine Aufgabe. Bitte kurz warten.": (
        "A task is already running. Please wait a moment."
    ),
    "Es läuft bereits eine Aufgabe.": "A task is already running.",
    "ADB-Download: {percent} %": "ADB download: {percent} %",
    "ADB-Download: {size}": "ADB download: {size}",
    "Interner Fehler ({name}): {exc}": "Internal error ({name}): {exc}",
    "Fehler": "Error",
    "Fehler: {exc}": "Error: {exc}",
    "Öffnen": "Open",
    "Konnte nicht geöffnet werden:\n{path}": "Could not be opened:\n{path}",
    "Zielordner wählen": "Choose destination folder",
    "Speichern": "Save",
    "Protokoll gespeichert: {path}": "Log saved: {path}",
    "Aufgabe läuft": "Task running",
    "Es läuft noch eine Aufgabe. Trotzdem beenden?\n"
    "Eine laufende Sicherung wird abgebrochen (Teildaten bleiben erhalten).": (
        "A task is still running. Quit anyway?\n"
        "A running rescue will be aborted (partial data is kept)."
    ),
    "Ja": "Yes",
    "Nein": "No",
    "Schließen": "Close",
    "Alle Dateien": "All files",
    "Sprache geändert.": "Language changed.",
    "Sprache kann während einer laufenden Aufgabe nicht geändert werden. Bitte kurz warten.": (
        "Language cannot be changed while a task is running. Please wait a moment."
    ),
    # --- ADB-Dialog ---
    "AndroRescue benötigt die Android Platform-Tools. Sie werden von Google "
    "bereitgestellt und nicht mit dieser App ausgeliefert.": (
        "AndroRescue needs the Android Platform-Tools. They are provided by Google "
        "and are not shipped with this app."
    ),
    "Gefunden:": "Found:",
    "adb wurde nicht gefunden.": "adb was not found.",
    "Du kannst die offiziellen Platform-Tools jetzt herunterladen oder eine "
    "vorhandene adb-Datei auswählen.": (
        "You can download the official Platform-Tools now or choose an existing adb file."
    ),
    "Download läuft …": "Download in progress …",
    "Lade Android Platform-Tools von dl.google.com …": (
        "Downloading Android Platform-Tools from dl.google.com …"
    ),
    "Platform-Tools herunterladen": "Download Platform-Tools",
    "adb-Datei auswählen …": "Choose adb file …",
    "Linux: Bei „keine Berechtigung“ zusätzlich die udev-Regeln installieren (siehe Hilfe).": (
        "Linux: If you see “no permissions”, also install the udev rules (see Help)."
    ),
    "Installiert: {path}": "Installed: {path}",
    "Platform-Tools installiert: {path}": "Platform-Tools installed: {path}",
    "Download fehlgeschlagen": "Download failed",
    "ADB-Download fehlgeschlagen: {exc}": "ADB download failed: {exc}",
    "adb auswählen": "Choose adb",
    "adb ausgewählt: {path}": "adb selected: {path}",
    # --- Hilfe-Dialog ---
    "Hilfe – AndroRescue": "Help – AndroRescue",
    "Hilfe & Anleitung": "Help & guide",
    "udev-Befehl kopieren": "Copy udev command",
    "udev-Befehl in die Zwischenablage kopiert.": "udev command copied to the clipboard.",
    # --- Übersicht ---
    "Geräteübersicht": "Device overview",
    "Eigenschaft": "Property",
    "Wert": "Value",
    "Schnellaktionen": "Quick actions",
    "Hardware-Check starten": "Start hardware check",
    "Datenrettung öffnen": "Open data rescue",
    "Screenshot speichern": "Save screenshot",
    "Bildschirm spiegeln (scrcpy)": "Mirror screen (scrcpy)",
    "Nächste Schritte": "Next steps",
    "Lese Geräteinformationen …": "Reading device information …",
    "Geräteinformationen nicht lesbar": "Device information not readable",
    "Geräteinformationen: {exc}": "Device information: {exc}",
    "Modell": "Model",
    "Sicherheitspatch": "Security patch",
    "Seriennummer": "Serial number",
    "Speicher": "Storage",
    "RAM": "RAM",
    "Akku": "Battery",
    "Akkutemperatur": "Battery temp.",
    "Akku-Zustand": "Battery health",
    "Display": "Display",
    "Laufzeit": "Uptime",
    "Aktualisiert": "Updated",
    "Screenshot wird erstellt …": "Creating screenshot …",
    "Screenshot gespeichert": "Screenshot saved",
    "Screenshot gespeichert: {path} ({size})": "Screenshot saved: {path} ({size})",
    "Screenshot ist sehr klein – bei gesperrtem Bildschirm blockiert Android oft die Aufnahme.": (
        "Screenshot is very small – with a locked screen Android often blocks the capture."
    ),
    "Screenshot ansehen?\n{path}": "View the screenshot?\n{path}",
    # --- Datenrettung ---
    "Zielordner": "Destination folder",
    "Wählen …": "Choose …",
    "Die App legt im Zielordner einen neuen Unterordner mit Datum und Gerätenamen an.": (
        "The app creates a new subfolder with date and device name inside the destination folder."
    ),
    "Was sichern?": "What to back up?",
    "* Android/data ist ab Android 11 stark eingeschränkt. "
    "WhatsApp enthält Medien und msgstore-Datenbanken. "
    "Übergeordnete Ordner werden nicht doppelt gesichert.": (
        "* Android/data is heavily restricted from Android 11. "
        "WhatsApp includes media and msgstore databases. "
        "Parent folders are not backed up twice."
    ),
    "Optionen": "Options",
    "Vorhandene Dateien überspringen": "Skip existing files",
    "SHA-256-Prüfsummen": "SHA-256 checksums",
    "Einzeldatei-Fallback": "Per-file fallback",
    "SMS / MMS exportieren": "Export SMS / MMS",
    "Kontakte exportieren": "Export contacts",
    "Anrufliste exportieren": "Export call log",
    "App-Liste exportieren": "Export app list",
    "APK-Dateien sichern (eingeschränkt)": "Back up APK files (restricted)",
    "Datenrettung starten": "Start data rescue",
    "Abbrechen": "Cancel",
    "Bericht öffnen": "Open report",
    "Noch keine Sicherung gestartet.": "No backup started yet.",
    "Hinweis: Die Sicherung erfolgt lesend. Bei Abbruch bleiben bereits übertragene "
    "Dateien erhalten und ein erneuter Lauf kann fortsetzen.": (
        "Note: The backup is read-only. If cancelled, files already transferred are kept "
        "and a new run can resume."
    ),
    "Bitte einen Zielordner wählen.": "Please choose a destination folder.",
    "Ordner kann nicht erstellt werden:\n{exc}": "Cannot create folder:\n{exc}",
    "Auswahl": "Selection",
    "Bitte mindestens einen Bereich oder Export auswählen.": (
        "Please select at least one area or export."
    ),
    "Starte Datenrettung …": "Starting data rescue …",
    "Datenrettung läuft …": "Data rescue running …",
    "Datenrettung gestartet: {dest}": "Data rescue started: {dest}",
    "Abbruch angefordert – warte auf die aktuelle Datei …": (
        "Cancellation requested – waiting for the current file …"
    ),
    "{n} Datei · {size} · {skipped} übersprungen · {errors} Fehler": (
        "{n} file · {size} · {skipped} skipped · {errors} errors"
    ),
    "{n} Dateien · {size} · {skipped} übersprungen · {errors} Fehler": (
        "{n} files · {size} · {skipped} skipped · {errors} errors"
    ),
    "Berichte werden geschrieben …": "Writing reports …",
    "Export: {name}": "Export: {name}",
    "Datenrettung abgebrochen": "Data rescue aborted",
    "Datenrettung abgeschlossen": "Data rescue completed",
    "Rettungsbericht ({label})": "Rescue report ({label})",
    "Datenrettung beendet: {n} Dateien, {size}": "Data rescue finished: {n} files, {size}",
    "Die Sicherung wurde abgebrochen.\nBereits übertragene Dateien sind vollständig nutzbar.": (
        "The backup was aborted.\nFiles already transferred are fully usable."
    ),
    "1 Datei wurde gesichert ({size}).\nZiel: {dest}": (
        "1 file was backed up ({size}).\nDestination: {dest}"
    ),
    "{n} Dateien wurden gesichert ({size}).\nZiel: {dest}": (
        "{n} files were backed up ({size}).\nDestination: {dest}"
    ),
    "{n} Dateien konnten nicht gelesen werden. Details stehen im Bericht.": (
        "{n} files could not be read. Details are in the report."
    ),
    "\n\nBericht jetzt öffnen?": "\n\nOpen the report now?",
    "Datenrettung fehlgeschlagen: {exc}": "Data rescue failed: {exc}",
    "Datenrettung fehlgeschlagen": "Data rescue failed",
    # --- Hardware-Check ---
    "HTML speichern": "Save HTML",
    "JSON speichern": "Save JSON",
    "Im Browser öffnen": "Open in browser",
    "Noch kein Check durchgeführt.": "No check performed yet.",
    "Bereich": "Group",
    "Prüfung": "Test",
    "Details": "Details",
    "Hardware-Check läuft …": "Hardware check running …",
    "Hardware-Check für {model} gestartet.": "Hardware check started for {model}.",
    "Hardware-Check: {text}": "Hardware check: {text}",
    "Hardware-Check: {verdict}": "Hardware check: {verdict}",
    "Hinweis": "Warning",
    "Hinweise": "Warnings",
    "Infos": "Info",
    "Info": "Info",
    "Hardware-Check fertig:": "Hardware check finished:",
    "Hardware-Check fehlgeschlagen": "Hardware check failed",
    "Hardware-Check fehlgeschlagen: {exc}": "Hardware check failed: {exc}",
    "Bitte zuerst einen Hardware-Check durchführen.": (
        "Please perform a hardware check first."
    ),
    "HTML-Bericht speichern": "Save HTML report",
    "JSON-Bericht speichern": "Save JSON report",
    "Hardware-Bericht gespeichert: {path}": "Hardware report saved: {path}",
    "Bericht": "Report",
    "HTML-Bericht jetzt öffnen?": "Open the HTML report now?",
    "Hardware-JSON gespeichert: {path}": "Hardware JSON saved: {path}",
    "JSON-Datei im Texteditor öffnen?": "Open the JSON file in a text editor?",
    "Hardware-Check (HTML)": "Hardware check (HTML)",
    "Hardware-Check (JSON)": "Hardware check (JSON)",
    # --- Werkzeuge ---
    "Fernbedienung": "Remote control",
    "ZURÜCK": "BACK",
    "MENÜ": "MENU",
    "APP-WECHSEL": "APP SWITCH",
    "Entsperren (Menü + Wischen)": "Unlock (Menu + swipe)",
    "Text senden (ASCII; Leerzeichen werden unterstützt)": (
        "Send text (ASCII; spaces supported)"
    ),
    "Senden": "Send",
    "Tippen (x y)": "Tap (x y)",
    "Tippen": "Tap",
    "Wischen (x1 y1 x2 y2 [ms])": "Swipe (x1 y1 x2 y2 [ms])",
    "Wischen": "Swipe",
    "Eingaben werden per „adb shell input“ injiziert und funktionieren auch bei defektem Touch. "
    "Bei gesperrtem Gerät zuerst entsperren (PIN ggf. über Tippen eingeben).": (
        "Input is injected via “adb shell input” and works even with broken touch. "
        "On a locked device unlock first (enter the PIN via Tap if needed)."
    ),
    "Protokolle & Diagnose": "Logs & diagnostics",
    "Logcat aufzeichnen": "Record logcat",
    "Logcat beenden": "Stop logcat",
    "Bugreport erstellen": "Create bugreport",
    "Systemdump speichern": "Save system dump",
    "Abstürze (Dropbox)": "Crashes (Dropbox)",
    "Logcat nicht aktiv.": "Logcat not active.",
    "Logcat und Bugreport helfen bei Bootloop, Abstürzen und unklaren Fehlern. "
    "Der Bugreport kann mehrere Minuten dauern und große Dateien erzeugen.": (
        "Logcat and bugreport help with bootloops, crashes and unclear errors. "
        "The bugreport can take several minutes and create large files."
    ),
    "Neustart": "Restart",
    "Nur bei Bedarf. Ein Neustart trennt die ADB-Verbindung kurzzeitig.": (
        "Only when needed. A restart briefly drops the ADB connection."
    ),
    "WLAN-ADB": "Wi-Fi ADB",
    "Android 11+: Entwickleroptionen → Drahtloses Debugging. Gerät und Rechner im selben WLAN.": (
        "Android 11+: Developer options → Wireless debugging. Device and computer on the same Wi-Fi."
    ),
    "Adresse": "Address",
    "Pairing-Code": "Pairing code",
    "Verbinden": "Connect",
    "Trennen": "Disconnect",
    "Blindbedienung & Spiegelung": "Blind control & mirroring",
    "scrcpy spiegelt den Bildschirm auf den Rechner. Im OTG-Modus wirkt es als "
    "USB-Tastatur/Maus – das funktioniert sogar ohne ADB-Freigabe.": (
        "scrcpy mirrors the screen to the computer. In OTG mode it acts as a USB keyboard/mouse – "
        "this works even without ADB authorization."
    ),
    "Bildschirm spiegeln": "Mirror screen",
    "OTG-Blindmodus": "OTG blind mode",
    "scrcpy einrichten": "Set up scrcpy",
    "scrcpy wird geprüft …": "Checking scrcpy …",
    "OTG: Im scrcpy-Fenster tippen – PIN, dann Tab/Leertaste/Enter für den "
    "ADB-Dialog. Es wird kein Videobild übertragen.": (
        "OTG: Type in the scrcpy window – PIN, then Tab/Space/Enter for the ADB dialog. "
        "No video is transmitted."
    ),
    "Fastboot & USB": "Fastboot & USB",
    "Fastboot liest Bootloader-Informationen, wenn Android nicht mehr startet. "
    "Alle Abfragen hier sind lesend.": (
        "Fastboot reads bootloader information when Android no longer boots. "
        "All queries here are read-only."
    ),
    "Fastboot-Info lesen": "Read fastboot info",
    "USB-Diagnose": "USB diagnostics",
    "USB-Status wird geprüft …": "Checking USB status …",
    "Fastboot: Gerät ausschalten und mit Power + Lautstärke-Taste in den "
    "Bootloader starten. USB-Diagnose zeigt Kabel-, Treiber- und udev-Probleme.": (
        "Fastboot: Power off the device and boot into the bootloader with Power + Volume. "
        "USB diagnostics shows cable, driver and udev problems."
    ),
    "MTP & Bildschirmaufnahme": "MTP & screen recording",
    "MTP greift auf Fotos und Dateien zu, wenn USB-Debugging aus ist. "
    "Die Aufnahme dokumentiert Fehlerbilder (max. 3 Minuten).": (
        "MTP accesses photos and files when USB debugging is off. "
        "The recording documents error states (max. 3 minutes)."
    ),
    "MTP öffnen": "Open MTP",
    "MTP einbinden …": "Mount MTP …",
    "Aufnahme": "Recording",
    "MTP-Status wird geprüft …": "Checking MTP status …",
    "Am Telefon USB-Modus „Dateiübertragung“ wählen und entsperren. "
    "Zum Einbinden wird simple-mtpfs oder jmtpfs benötigt.": (
        "On the phone choose USB mode “File transfer” and unlock. "
        "Mounting requires simple-mtpfs or jmtpfs."
    ),
    "Externe Werkzeuge": "External tools",
    "Erkannt werden unter anderem Heimdall, MTKClient, EDL, signalbackup-tools, "
    "wa-crypt-tools, ALEAPP, MVT, TestDisk/PhotoRec und abe. Riskante Werkzeuge "
    "werden nur angezeigt, nicht automatisch gestartet.": (
        "Detected tools include Heimdall, MTKClient, EDL, signalbackup-tools, "
        "wa-crypt-tools, ALEAPP, MVT, TestDisk/PhotoRec and abe. Risky tools are "
        "only listed, never started automatically."
    ),
    "Taste {label}": "Key {label}",
    "Text gesendet ({n} Zeichen)": "Text sent ({n} characters)",
    "Tippe auf {x},{y}": "Tap at {x},{y}",
    "Wischgeste ausgeführt": "Swipe performed",
    "Entsperrgeste ausgeführt": "Unlock gesture performed",
    "Aktion fehlgeschlagen": "Action failed",
    "{label} fehlgeschlagen: {text}": "{label} failed: {text}",
    "Bitte zwei Zahlen eingeben: x y": "Please enter two numbers: x y",
    "Bitte 4 oder 5 Zahlen eingeben: x1 y1 x2 y2 [ms]": (
        "Please enter 4 or 5 numbers: x1 y1 x2 y2 [ms]"
    ),
    "Logcat speichern": "Save logcat",
    "Logcat läuft → {path}": "Logcat running → {path}",
    "Logcat gestartet: {path}": "Logcat started: {path}",
    "Logcat wird beendet …": "Stopping logcat …",
    "Logcat läuft · {n} Zeilen → {path}": "Logcat running · {n} lines → {path}",
    "Logcat-Fehler: {error}": "Logcat error: {error}",
    "Logcat gespeichert: {path} ({size})": "Logcat saved: {path} ({size})",
    "Bugreport speichern": "Save bugreport",
    "Bugreport wird erstellt – das kann mehrere Minuten dauern …": (
        "Creating bugreport – this can take several minutes …"
    ),
    "Bugreport gestartet. Bitte das Gerät verbunden lassen.": (
        "Bugreport started. Please keep the device connected."
    ),
    "Bugreport erstellt": "Bugreport created",
    "Bugreport gespeichert: {path} ({size})": "Bugreport saved: {path} ({size})",
    "Ordner mit dem Bugreport öffnen?": "Open the bugreport folder?",
    "Bugreport fehlgeschlagen": "Bugreport failed",
    "Bugreport fehlgeschlagen: {text}": "Bugreport failed: {text}",
    "Die Datei wurde nicht erstellt.": "The file was not created.",
    "Systemdump wird geschrieben …": "Writing system dump …",
    "Systemdump gespeichert: {path} ({size})": "System dump saved: {path} ({size})",
    "Systemdump gespeichert": "System dump saved",
    "Absturzprotokolle werden gelesen …": "Reading crash logs …",
    "Absturzprotokolle gespeichert: {path} ({size})": "Crash logs saved: {path} ({size})",
    "Absturzprotokolle gespeichert": "Crash logs saved",
    "Absturzprotokolle speichern": "Save crash logs",
    "Absturzprotokolle (Dropbox)": "Crash logs (Dropbox)",
    "Abstürze": "Crashes",
    "Datei im Texteditor öffnen?": "Open the file in a text editor?",
    "Neustart ausgelöst: {label}": "Restart triggered: {label}",
    "Neustart läuft – Gerät wird kurz getrennt.": "Restart running – device will briefly disconnect.",
    "{model} in den Modus „{mode}“ neu starten?": "Restart {model} in “{mode}” mode?",
    "adb ist nicht eingerichtet.": "adb is not set up.",
    "WLAN-ADB: verbinde mit {host} …": "Wi-Fi ADB: connecting to {host} …",
    "WLAN-ADB: {output}": "Wi-Fi ADB: {output}",
    "WLAN-ADB: Pairing mit {host} …": "Wi-Fi ADB: pairing with {host} …",
    "Bitte Adresse und Pairing-Code eingeben.": "Please enter address and pairing code.",
    "Pairing: {output}": "Pairing: {output}",
    "keine Antwort": "no response",
    "scrcpy bereit: {path}": "scrcpy ready: {path}",
    "scrcpy ist nicht installiert. „scrcpy einrichten“ lädt die offizielle "
    "Version von GitHub nach (ohne Installation im System).": (
        "scrcpy is not installed. “Set up scrcpy” downloads the official version "
        "from GitHub (without installing it system-wide)."
    ),
    "scrcpy fehlt": "scrcpy missing",
    "Für Bildschirmspiegelung und OTG wird scrcpy benötigt. Jetzt die offizielle "
    "Version von GitHub herunterladen?": (
        "Screen mirroring and OTG require scrcpy. Download the official version from GitHub now?"
    ),
    "scrcpy gestartet: {model}": "scrcpy started: {model}",
    "scrcpy-Fenster geöffnet.": "scrcpy window opened.",
    "scrcpy konnte nicht gestartet werden.": "scrcpy could not be started.",
    "Kein Android-Gerät mit USB-Seriennummer gefunden.\n\n"
    "Bitte Datenkabel prüfen und das Telefon am Rechner anschließen.": (
        "No Android device with USB serial number found.\n\n"
        "Please check the data cable and connect the phone to the computer."
    ),
    "Mehrere Android-Geräte gefunden. Es wird das erste verwendet:\n{list}": (
        "Multiple Android devices found. Using the first one:\n{list}"
    ),
    "AndroRescue OTG – Tastatur für {serial}": "AndroRescue OTG – keyboard for {serial}",
    "OTG-Blindmodus gestartet – im scrcpy-Fenster tippen (PIN, dann Tab/Enter). "
    "Es wird kein Videobild übertragen.": (
        "OTG blind mode started – type in the scrcpy window (PIN, then Tab/Enter). "
        "No video is transmitted."
    ),
    "OTG-Blindmodus aktiv – Tastatureingaben gehen an das Telefon.": (
        "OTG blind mode active – keyboard input goes to the phone."
    ),
    "scrcpy ist bereits eingerichtet.": "scrcpy is already set up.",
    "Lade scrcpy von GitHub …": "Downloading scrcpy from GitHub …",
    "scrcpy wird heruntergeladen …": "Downloading scrcpy …",
    "scrcpy-Download: {percent} %": "scrcpy download: {percent} %",
    "scrcpy-Download: {size}": "scrcpy download: {size}",
    "scrcpy eingerichtet": "scrcpy set up",
    "scrcpy installiert: {path}": "scrcpy installed: {path}",
    "scrcpy-Download fehlgeschlagen: {exc}": "scrcpy download failed: {exc}",
    "Der Download ist fehlgeschlagen:\n{exc}\n\n"
    "Alternativ scrcpy manuell von github.com/Genymobile/scrcpy installieren.": (
        "The download failed:\n{exc}\n\n"
        "Alternatively install scrcpy manually from github.com/Genymobile/scrcpy."
    ),
    "fastboot fehlt": "fastboot missing",
    "fastboot wurde nicht gefunden.\n\n"
    "Es ist Teil der Android Platform-Tools: „ADB einrichten“ lädt beide Werkzeuge.": (
        "fastboot was not found.\n\n"
        "It is part of the Android Platform-Tools: “Set up ADB” downloads both tools."
    ),
    "Fastboot wird abgefragt …": "Querying fastboot …",
    "Fastboot: lesende Abfrage gestartet.": "Fastboot: read-only query started.",
    "Kein Fastboot-Gerät gefunden": "No fastboot device found",
    "Kein Gerät im Fastboot-/Bootloader-Modus gefunden.\n\n"
    "Gerät ausschalten und mit Power + Lautstärke-Taste in den Bootloader "
    "starten. Danach erneut versuchen.": (
        "No device found in fastboot/bootloader mode.\n\n"
        "Power off the device and boot into the bootloader with Power + Volume. Then try again."
    ),
    "Rohausgabe:\n": "Raw output:\n",
    "Fastboot-Info gelesen: {n} Variablen ({name})": (
        "Fastboot info read: {n} variables ({name})"
    ),
    "Fastboot-Info gespeichert": "Fastboot info saved",
    "Gerät: {serial}\n{n} Variablen gelesen.\n\n{preview}\n\nDatei öffnen?": (
        "Device: {serial}\n{n} variables read.\n\n{preview}\n\nOpen the file?"
    ),
    "Keine Variablen gelesen.": "No variables read.",
    "USB-Status nicht lesbar: {exc}": "USB status not readable: {exc}",
    "{n} USB-Geräte · Android erkannt: {names}": "{n} USB devices · Android detected: {names}",
    "{n} USB-Geräte · kein bekanntes Android-Gerät sichtbar": (
        "{n} USB devices · no known Android device visible"
    ),
    "USB-Diagnose läuft …": "USB diagnostics running …",
    "USB-Diagnose gespeichert: {path}": "USB diagnostics saved: {path}",
    "USB-Diagnose gespeichert": "USB diagnostics saved",
    "{n} USB-Geräte, {m} über ADB erreichbar.\n\nBericht öffnen?": (
        "{n} USB devices, {m} reachable via ADB.\n\nOpen the report?"
    ),
    "Kein MTP-Speicher automatisch eingebunden.\n\n"
    "Verfügbar: {backend}\nJetzt einen Zielordner wählen und einbinden?": (
        "No MTP storage mounted automatically.\n\n"
        "Available: {backend}\nChoose a target folder and mount now?"
    ),
    "Kein MTP-Speicher automatisch eingebunden.\n\n"
    "Zum Einbinden wird unter Linux simple-mtpfs, jmtpfs oder aft benötigt "
    "(GVFS-Dateimanager funktioniert ebenfalls).\n"
    "Am Telefon USB-Modus „Dateiübertragung“ wählen und entsperren.": (
        "No MTP storage mounted automatically.\n\n"
        "Mounting under Linux requires simple-mtpfs, jmtpfs or aft "
        "(GVFS file managers also work).\n"
        "On the phone choose USB mode “File transfer” and unlock."
    ),
    "Kein MTP-Werkzeug gefunden.\n\n"
    "Unter Linux installieren: simple-mtpfs oder jmtpfs.\n"
    "Am Telefon USB-Modus „Dateiübertragung“ wählen.": (
        "No MTP tool found.\n\n"
        "Install under Linux: simple-mtpfs or jmtpfs.\n"
        "On the phone choose USB mode “File transfer”."
    ),
    "Zielordner für MTP-Einbindung": "Target folder for MTP mount",
    "MTP wird eingebunden ({backend}) …": "Mounting MTP ({backend}) …",
    "MTP eingebunden: {target}": "MTP mounted: {target}",
    "MTP eingebunden": "MTP mounted",
    "Eingebunden: {target}": "Mounted: {target}",
    "Ordner jetzt öffnen?": "Open the folder now?",
    "Ordner konnte nicht geöffnet werden:\n{path}": "Folder could not be opened:\n{path}",
    "MTP-Einbindung fehlgeschlagen": "MTP mount failed",
    "MTP-Einbindung fehlgeschlagen: {exc}": "MTP mount failed: {exc}",
    "Einbinden fehlgeschlagen:\n{exc}\n\n"
    "Prüfe, ob das Telefon entsperrt ist und USB-Modus „Dateiübertragung“ aktiv ist.": (
        "Mounting failed:\n{exc}\n\n"
        "Check that the phone is unlocked and USB mode “File transfer” is active."
    ),
    "Bildschirmaufnahme": "Screen recording",
    "Dauer in Sekunden (1–180):": "Duration in seconds (1–180):",
    "Bildschirmaufnahme speichern": "Save screen recording",
    "Bildschirmaufnahme läuft ({n} s) …": "Screen recording running ({n} s) …",
    "Aufnahme gestartet ({n} s).": "Recording started ({n} s).",
    "Aufnahme fehlgeschlagen": "Recording failed",
    "Die Aufnahme wurde nicht übertragen.": "The recording was not transferred.",
    "Aufnahme gespeichert": "Recording saved",
    "Aufnahme gespeichert: {path} ({size})": "Recording saved: {path} ({size})",
    "Aufnahme jetzt öffnen?": "Open the recording now?",
    "Fehler bei der Aufnahme:\n{exc}": "Error during recording:\n{exc}",
    "Werkzeugliste konnte nicht gelesen werden: {exc}": (
        "Tool list could not be read: {exc}"
    ),
    # --- Berichte-Tab ---
    "Ausgewählten Bericht öffnen": "Open selected report",
    "Ordner öffnen": "Open folder",
    "Liste leeren": "Clear list",
    "Zielordner öffnen": "Open destination folder",
    "Pfad": "Path",
    "Hier erscheinen Berichte, Screenshots und Diagnosedateien dieser Sitzung. "
    "Die Dateien bleiben unabhängig von AndroRescue erhalten.": (
        "Reports, screenshots and diagnostic files from this session appear here. "
        "The files remain available independently of AndroRescue."
    ),
    "Bitte zuerst einen Bericht auswählen.": "Please select a report first.",
    "Es wurde noch keine Sicherung erstellt.": "No backup has been created yet.",
    "Systemdump": "System dump",
    "Bugreport": "Bugreport",
    "Logcat": "Logcat",
    "Screenshot": "Screenshot",
    "USB-Diagnose-Bericht": "USB diagnostics report",
    # GUI-Nachträge
    "Normal": "Normal",
    "Pairing": "Pairing",
    "scrcpy": "scrcpy",
    "MTP": "MTP",
    "Fastboot": "Fastboot",
    "Fastboot-Info": "Fastboot info",
    "Status": "Status",
    "MTP: {backend} → {target}": "MTP: {backend} → {target}",
    "MTP-Ordner geöffnet: {path}": "MTP folder opened: {path}",
    "Aufnahme fehlgeschlagen: {exc}": "Recording failed: {exc}",
    "AndroRescue – Fastboot-Info\nGerät: {serial}\n\n": (
        "AndroRescue – fastboot info\nDevice: {serial}\n\n"
    ),
    "Fertig: {stats}": "Done: {stats}",
    "{n} übersprungen": "{n} skipped",
    "{n} Fehler": "{n} errors",
    "Gerät: {model} · Android {android} · Akku {battery}": (
        "Device: {model} · Android {android} · battery {battery}"
    ),
    "Hardware-Check fertig: {verdict} ({ok} OK, {warn}, {fail}).": (
        "Hardware check finished: {verdict} ({ok} OK, {warn}, {fail})."
    ),
    "Status: {state}\n\n{hint}": "Status: {state}\n\n{hint}",
    "Tkinter-Oberfläche konnte nicht geladen werden: {exc}": (
        "Tkinter GUI could not be loaded: {exc}"
    ),
    "Datei": "file",
    "Dateien": "files",
    "übersprungen": "skipped",
    # --- Backend: Datenrettung (rescue.py) ---
    "Android-Gerät": "Android device",
    "Fehler: {remote} – {message}": "Error: {remote} – {message}",
    "Zu wenig freier Speicher am Zielort ({size}). Bitte anderes Laufwerk wählen.": (
        "Not enough free space at the destination ({size}). Please choose a different drive."
    ),
    "Warnung: Nur {size} frei. Große Sicherungen können fehlschlagen.": (
        "Warning: only {size} free. Large backups may fail."
    ),
    "Zielordner: {dest}": "Destination folder: {dest}",
    "Gerät: {model} ({serial})": "Device: {model} ({serial})",
    "Keine passenden Datenordner gefunden – es werden nur Exporte erstellt.": (
        "No matching data folders found – only exports will be created."
    ),
    "Vorgang abgebrochen – bereits gesicherte Dateien bleiben erhalten.": (
        "Operation aborted – files already backed up are kept."
    ),
    "Vorgang abgebrochen.": "Operation aborted.",
    "Unerwarteter Fehler: {exc}": "Unexpected error: {exc}",
    "Fertig: {n} {unit}, {size}": "Done: {n} {unit}, {size}",
    ", {n} übersprungen": ", {n} skipped",
    ", {n} Fehler": ", {n} errors",
    "Exportiere SMS/MMS-Nachrichten …": "Exporting SMS/MMS messages …",
    "{n} SMS/MMS exportiert.": "{n} SMS/MMS exported.",
    "ja": "yes",
    "nein": "no",
    "ID": "ID",
    "Nummer": "Number",
    "Datum": "Date",
    "Richtung": "Direction",
    "Gelesen": "Read",
    "Text": "Text",
    "Exportiere Kontakte …": "Exporting contacts …",
    "Privat": "Private",
    "Mobil": "Mobile",
    "Arbeit": "Work",
    "Fax": "Fax",
    "Fax Arbeit": "Fax (work)",
    "Pager": "Pager",
    "Name": "Name",
    "Typ": "Type",
    "{n} Kontaktnummern exportiert.": "{n} contact numbers exported.",
    "Exportiere Anrufliste …": "Exporting call log …",
    "Dauer (s)": "Duration (s)",
    "{n} Anrufe exportiert.": "{n} calls exported.",
    "Lese installierte Apps …": "Reading installed apps …",
    "Keine Drittanbieter-Apps gefunden oder Liste nicht lesbar.": (
        "No third-party apps found or list not readable."
    ),
    "Paket": "Package",
    "APK-Pfad": "APK path",
    "{n} Apps gefunden.": "{n} apps found.",
    "Sichere APK-Dateien (kann bei neueren Android-Versionen eingeschränkt sein) …": (
        "Backing up APK files (may be restricted on newer Android versions) …"
    ),
    "APK-Sicherung: {pulled} gesichert, {failed} nicht lesbar.": (
        "APK backup: {pulled} saved, {failed} not readable."
    ),
    "SD-Karte ({root})": "SD card ({root})",
    "{label}: keine Daten gefunden.": "{label}: no data found.",
    "{label}: bereits durch einen übergeordneten Ordner abgedeckt.": (
        "{label}: already covered by a parent folder."
    ),
    "Sichere {label} …": "Backing up {label} …",
    "Tar-Übertragung für {label} fehlgeschlagen: {exc}": (
        "Tar transfer for {label} failed: {exc}"
    ),
    "Wechsle für {label} auf Einzeldatei-Modus …": (
        "Falling back to per-file mode for {label} …"
    ),
    "Befehl: {command}": "Command: {command}",
    "Tar-Stream beendet: {exc}": "Tar stream ended: {exc}",
    "{category}: {n} {unit} über Tar übertragen.": (
        "{category}: {n} {unit} transferred via tar."
    ),
    "Unsicherer Dateiname übersprungen": "Unsafe file name skipped",
    "Größe unvollständig ({written} von {total} Bytes)": (
        "Size incomplete ({written} of {total} bytes)"
    ),
    "Dateiliste nicht lesbar: {exc}": "File list not readable: {exc}",
    "{n} {unit} gefunden (Einzeldatei-Modus).": "{n} {unit} found (per-file mode).",
    "Bericht geschrieben: {path}": "Report written: {path}",
    "läuft": "running",
    "fertig": "finished",
    "teilweise": "partial",
    "abgebrochen": "aborted",
    # --- Backend: Kategorie-Labels/-Beschreibungen (rescue.py, GUI) ---
    "Kamera (DCIM)": "Camera (DCIM)",
    "Fotos und Videos der Kamera": "Camera photos and videos",
    "Bilder": "Pictures",
    "Screenshots, Downloads, Alben": "Screenshots, downloads, albums",
    "Screenshots": "Screenshots",
    "Nur Screenshots (falls nicht schon enthalten)": "Screenshots only (if not already included)",
    "Downloads": "Downloads",
    "Heruntergeladene Dateien": "Downloaded files",
    "Dokumente": "Documents",
    "PDFs, Office-Dateien usw.": "PDFs, office files etc.",
    "Musik": "Music",
    "Audiodateien": "Audio files",
    "Videos": "Videos",
    "Filme und Videos": "Movies and videos",
    "WhatsApp": "WhatsApp",
    "Medien, Datenbanken (msgstore) und Backups": "Media, databases (msgstore) and backups",
    "Telegram": "Telegram",
    "Telegram-Downloads und Medien": "Telegram downloads and media",
    "Signal": "Signal",
    "Signal-Anhänge (Nachrichten-DB ist verschlüsselt)": "Signal attachments (message DB is encrypted)",
    "Aufnahmen": "Recordings",
    "Sprachmemos und Diktate": "Voice memos and dictations",
    "Android/media (alle Apps)": "Android/media (all apps)",
    "Medien vieler Apps (kann sehr groß sein)": "Media of many apps (can be very large)",
    "Android/data (App-Daten)": "Android/data (app data)",
    "Nur eingeschränkt lesbar (Android 11+)": "Only partially readable (Android 11+)",
    "Android/obb": "Android/obb",
    "Spiel- und App-Erweiterungen": "Game and app extensions",
    "Externe SD-Karte": "External SD card",
    "Alle Dateien einer eingelegten microSD": "All files of an inserted microSD",
    # --- Backend: ADB (adb.py) ---
    "Gerät nicht autorisiert. Bitte auf dem Gerät „USB-Debugging zulassen“ bestätigen. "
    "Bei defektem Display: OTG-Maus anschließen oder Tastatur + Enter nutzen.": (
        "Device not authorized. Please confirm “Allow USB debugging” on the device. "
        "Broken display? Connect an OTG mouse or use keyboard + Enter."
    ),
    "Gerät ist offline. USB-Kabel prüfen, „adb kill-server && adb start-server“ ausführen "
    "und das Gerät neu anschließen.": (
        "Device is offline. Check the USB cable, run “adb kill-server && adb start-server” "
        "and reconnect the device."
    ),
    "Kein Gerät gefunden. USB-Debugging aktiviert? Kabel und Modus (Dateiübertragung/PTP) prüfen.": (
        "No device found. USB debugging enabled? Check cable and mode (file transfer/PTP)."
    ),
    "Mehrere Geräte angeschlossen. Bitte ein Gerät auswählen.": (
        "Multiple devices connected. Please select one device."
    ),
    "Keine ausreichenden Rechte. Unter Linux udev-Regeln installieren, ggf. ist Root nötig.": (
        "Insufficient permissions. Install udev rules under Linux; root may be required."
    ),
    "Verbindung zum Gerät wurde unterbrochen. Kabel/Port prüfen und erneut versuchen.": (
        "Connection to the device was interrupted. Check cable/port and try again."
    ),
    "ADB-Authentifizierung fehlgeschlagen. Auf dem Gerät den RSA-Schlüssel bestätigen.": (
        "ADB authentication failed. Confirm the RSA key on the device."
    ),
    "Unbekannter ADB-Fehler.": "Unknown ADB error.",
    "adb wurde nicht gefunden. Bitte Android Platform-Tools installieren "
    "oder in der App unter „ADB einrichten“ herunterladen.": (
        "adb was not found. Please install the Android Platform-Tools or download it in the "
        "app under “Set up ADB”."
    ),
    "ADB-Zeitüberschreitung nach {timeout} s: {args}": "ADB timeout after {timeout} s: {args}",
    "adb nicht ausführbar: {path}": "adb not executable: {path}",
    "adb konnte nicht gestartet werden: {exc}": "adb could not be started: {exc}",
    "Zeitüberschreitung beim Lesen vom Gerät.": "Timeout while reading from the device.",
    "Zeitüberschreitung beim Herunterladen.": "Timeout while downloading.",
    "Zeitüberschreitung beim Pairing.": "Timeout while pairing.",
    "Gerät ist nicht bereit (Status: {state}). {hint}": "Device is not ready (state: {state}). {hint}",
    "Gerät {serial} wurde nicht gefunden.": "Device {serial} was not found.",
    "Gerät ist verbunden und einsatzbereit.": "Device is connected and ready.",
    "Auf dem Gerät den Dialog „USB-Debugging zulassen“ bestätigen. "
    "Display defekt? OTG-Maus anschließen, entsperren und Dialog antippen. "
    "Alternativ in den Recovery-Modus wechseln (dort ist oft kein Debugging nötig).": (
        "Confirm the “Allow USB debugging” dialog on the device. "
        "Broken display? Connect an OTG mouse, unlock and tap the dialog. "
        "Alternatively switch to recovery mode (debugging is often not required there)."
    ),
    "Gerät antwortet nicht. Kabel/anderen USB-Port testen, ADB-Server neu starten "
    "und USB-Modus auf „Dateiübertragung“ stellen.": (
        "Device is not responding. Try the cable/another USB port, restart the ADB server "
        "and set USB mode to “File transfer”."
    ),
    "Gerät ist im Recovery-Modus. Daten unter /sdcard lassen sich meist direkt sichern. "
    "ADB ist dort oft ohne Autorisierung nutzbar.": (
        "Device is in recovery mode. Data under /sdcard can usually be backed up directly. "
        "ADB is often usable there without authorization."
    ),
    "Sideload-Modus: Hierüber lassen sich nur Updates installieren, keine Daten sichern. "
    "Bitte in Recovery/System wechseln.": (
        "Sideload mode: only updates can be installed this way, not data backed up. "
        "Please switch to recovery/system."
    ),
    "Bootloader/Fastboot: Datenrettung ist hier nicht möglich; Fastboot-Befehle nutzen.": (
        "Bootloader/fastboot: data rescue is not possible here; use fastboot commands."
    ),
    "Linux: udev-Regeln für das Gerät installieren (siehe Hilfe) und neu anmelden. "
    "Windows: passenden USB-Treiber installieren.": (
        "Linux: install udev rules for the device (see Help) and log in again. "
        "Windows: install the appropriate USB driver."
    ),
    "Autorisierung läuft – bitte auf dem Gerät bestätigen.": (
        "Authorization pending – please confirm on the device."
    ),
    "Unbekannter Gerätestatus.": "Unknown device state.",
    # --- Backend: Parser/Status-Labels (parsers.py) ---
    "Verbunden": "Connected",
    "Nicht autorisiert": "Not authorized",
    "Offline": "Offline",
    "Recovery": "Recovery",
    "Sideload": "Sideload",
    "Keine USB-Berechtigung": "No USB permission",
    "Autorisierung läuft": "Authorizing",
    "Verbinde …": "Connecting …",
    "Unbekannt": "Unknown",
    "Gut": "Good",
    "Überhitzt": "Overheated",
    "Defekt": "Dead",
    "Überspannung": "Overvoltage",
    "Fehler (nicht spezifiziert)": "Failure (unspecified)",
    "Zu kalt": "Too cold",
    "Wird geladen (AC)": "Charging (AC)",
    "Entlädt": "Discharging",
    "Nicht laden": "Not charging",
    "Voll": "Full",
    "Wird geladen (USB)": "Charging (USB)",
    "Wird geladen (Wireless)": "Charging (wireless)",
    "Eingehend": "Incoming",
    "Ausgehend": "Outgoing",
    "Verpasst": "Missed",
    "Mailbox": "Voicemail",
    "Abgelehnt": "Rejected",
    "Blockiert": "Blocked",
    "Entgangen": "Not answered",
    "Empfangen": "Received",
    "Gesendet": "Sent",
    "Entwurf": "Draft",
    "Postausgang": "Outbox",
    "Fehlgeschlagen": "Failed",
    "Warteschlange": "Queued",
    # --- Backend: Hardware-Check (info.py) ---
    "{n} kritischer Befund": "{n} critical finding",
    "{n} kritische Befunde": "{n} critical findings",
    "{n} Auffälligkeit": "{n} issue",
    "{n} Auffälligkeiten": "{n} issues",
    "Keine Auffälligkeiten": "No issues",
    "Gerätedaten lesen …": "Reading device data …",
    "Es konnten keine Systemeigenschaften gelesen werden. Ist das Gerät entsperrt und autorisiert?": (
        "No system properties could be read. Is the device unlocked and authorized?"
    ),
    "Gerätestatus …": "Device status …",
    "nicht ermittelbar": "not determinable",
    "Belegt: {used} · Frei: {free} · Mount: {mount}": "Used: {used} · Free: {free} · Mount: {mount}",
    "{percent} % belegt ({free} frei)": "{percent} % used ({free} free)",
    "Gerät: {device}": "Device: {device}",
    "Android-Version": "Android version",
    "Typ: {type}\nFingerprint: {fingerprint}": "Type: {type}\nFingerprint: {fingerprint}",
    "ADB-Seriennummer: {serial}": "ADB serial number: {serial}",
    "Kernel": "Kernel",
    "Build": "Build",
    "Bootloader": "Bootloader",
    "Akku prüfen …": "Checking battery …",
    "Ladezustand": "Charge level",
    "Status: {status}": "Status: {status}",
    "Zustand": "Health",
    "Aus dumpsys battery (Herstellerangabe).": "From dumpsys battery (vendor value).",
    "Temperatur": "Temperature",
    "Spannung": "Voltage",
    "Netzteil": "AC power",
    "Stromversorgung": "Power source",
    "Kapazität (geschätzt)": "Capacity (estimated)",
    "Ladezyklen": "Charge cycles",
    "Herstellerzähler, nicht auf allen Geräten verfügbar.": (
        "Vendor counter, not available on all devices."
    ),
    "Stromstärke": "Current",
    "Akkudaten": "Battery data",
    "nicht verfügbar": "not available",
    "dumpsys battery lieferte keine Daten.": "dumpsys battery returned no data.",
    "Speicher prüfen …": "Checking storage …",
    "Speicherbelegung": "Storage usage",
    "df lieferte keine Daten.": "df returned no data.",
    "Datenspeicher (/data)": "Data storage (/data)",
    "Interner Speicher (/sdcard)": "Internal storage (/sdcard)",
    "Arbeitsspeicher …": "Working memory …",
    "Arbeitsspeicher (RAM)": "Working memory (RAM)",
    "Verfügbar: {available} von {total}": "Available: {available} of {total}",
    "Swap: {free} frei von {total}": "Swap: {free} free of {total}",
    "{percent} % frei": "{percent} % free",
    "Prozessor …": "Processor …",
    "Prozessor": "Processor",
    "Hardware: {hardware}": "Hardware: {hardware}",
    "Kerne": "Cores",
    "Max. Takt": "Max. clock",
    "ABI": "ABI",
    "SoC": "SoC",
    "Display …": "Display …",
    "Auflösung": "Resolution",
    "Dichte": "Density",
    "Auflösung überschrieben": "Resolution overridden",
    "Eine Override-Auflösung kann auf eine Anpassung/Einstellung hindeuten.": (
        "An override resolution can indicate an adjustment/setting."
    ),
    "Dichte überschrieben": "Density overridden",
    "Sensoren und Eingabegeräte …": "Sensors and input devices …",
    "Sensoren & Eingabe": "Sensors & input",
    "Sensoren": "Sensors",
    "{n} erkannt": "{n} detected",
    "keine erkannt": "none detected",
    "sensorservice lieferte keine Sensortypen.": "sensorservice returned no sensor types.",
    "Touchscreen": "Touchscreen",
    "nicht erkannt": "not detected",
    "Ein fehlender Eintrag kann auch an Berechtigungen liegen.": (
        "A missing entry can also be caused by permissions."
    ),
    "Eingabegeräte": "Input devices",
    "Standortmodus": "Location mode",
    "Aus": "Off",
    "Nur Sensoren": "Sensors only",
    "Energiesparen": "Battery saving",
    "Hohe Genauigkeit": "High accuracy",
    "unbekannt": "unknown",
    "Kamera und Audio …": "Camera and audio …",
    "Kamera & Audio": "Camera & audio",
    "Kameras": "Cameras",
    "Blitz: {value}": "Flash: {value}",
    "nicht gemeldet": "not reported",
    "Feature vorhanden": "Feature present",
    "Mikrofon": "Microphone",
    "Audioausgabe": "Audio output",
    "Netzwerk …": "Network …",
    "Netzwerk": "Network",
    "WLAN": "Wi-Fi",
    "an": "on",
    "aus": "off",
    "IPv4: {ip}": "IPv4: {ip}",
    "keine": "none",
    "Mobilfunk": "Mobile network",
    "{operator} · {type}": "{operator} · {type}",
    "Netz": "Network",
    "Flugmodus": "Airplane mode",
    "Bluetooth": "Bluetooth",
    "USB-Modus": "USB mode",
    "System und Sicherheit …": "System and security …",
    "System & Sicherheit": "System & security",
    "Alter: {n} Tage": "Age: {n} days",
    "SELinux": "SELinux",
    "gesperrt": "locked",
    "entsperrt": "unlocked",
    "Root": "Root",
    "vorhanden": "present",
    "Root ermöglicht tiefergehende Rettung, reduziert aber die Sicherheit.": (
        "Root enables deeper rescue, but reduces security."
    ),
    "Verschlüsselung": "Encryption",
    "aktiv": "active",
    "Entwickleroptionen": "Developer options",
    "Sperrbildschirm": "Lock screen",
    "Bei gesperrtem Gerät sind manche Datenquellen ggf. nicht erreichbar.": (
        "On a locked device some data sources may not be reachable."
    ),
    "Thermik …": "Thermals …",
    "Thermik": "Thermals",
    "Thermal-Status": "Thermal status",
    "Leicht": "Light",
    "Mäßig": "Moderate",
    "Stark": "Severe",
    "Kritisch": "Critical",
    "Notfall": "Emergency",
    "Herunterfahren": "Shutdown",
    "Max. Temperatur": "Max. temperature",
    "Thermaldienst": "Thermal service",
    "Fertig.": "Done.",
    "{percent} % belegt · {free} frei": "{percent} % used · {free} free",
    "{available} frei von {total}": "{available} free of {total}",
    # --- Backend: Berichte (report.py) ---
    "Erstellt mit {app} {version} · Alle Abfragen erfolgten ausschließlich lesend über ADB.": (
        "Created with {app} {version} · All queries were exclusively read-only via ADB."
    ),
    "Bitte nur Geräte auswerten, für die eine Berechtigung vorliegt.": (
        "Only analyze devices you are authorized to access."
    ),
    "Informationen": "Information",
    "ADB-Seriennummer": "ADB serial number",
    "Geräte-Seriennummer": "Device serial number",
    "Erstellt": "Created",
    "{n} Sekunden": "{n} seconds",
    "{m} Minuten {s} Sekunden": "{m} minutes {s} seconds",
    "Dateien gesichert": "Files backed up",
    "Datenmenge": "Data volume",
    "Übersprungen": "Skipped",
    "Keine Kategorien ausgewählt oder keine Daten gefunden.": (
        "No categories selected or no data found."
    ),
    "Kontakte": "Contacts",
    "Anrufliste": "Call log",
    "App-Liste": "App list",
    "Export": "Export",
    "Es wurden keine SMS-, Kontakt- oder Anruflisten exportiert.": (
        "No SMS, contact or call log exports were created."
    ),
    "Es werden die ersten {shown} von {total} Fehlern angezeigt. "
    "Vollständige Liste: <code>errors.log</code>.": (
        "Showing the first {shown} of {total} errors. Full list: <code>errors.log</code>."
    ),
    "Nicht gesicherte Dateien": "Files not backed up",
    "Hardware-Check: {model}": "Hardware check: {model}",
    "Android {android} · Seriennummer {serial} · {generated}": (
        "Android {android} · serial number {serial} · {generated}"
    ),
    "Hinweis zur Aussagekraft": "Note on reliability",
    "Die Werte stammen aus Android-Diagnosediensten und Herstellerangaben. "
    "Ein defektes Display, Mikrofon oder Lautsprecher lässt sich damit nicht immer "
    "sicher erkennen. Für Akku, Speicher, Temperatur, Sensoren und Systemzustand "
    "liefert der Check aber belastbare Anhaltspunkte.": (
        "The values come from Android diagnostic services and vendor information. A broken "
        "display, microphone or speaker cannot always be detected reliably this way. For "
        "battery, storage, temperature, sensors and system state the check provides solid "
        "indicators."
    ),
    "Ein <b>Root</b>-Hinweis ist kein Fehler – für Datenrettung kann Root sogar hilfreich sein. "
    "Ein <b>entsperrter Bootloader</b> oder <b>SELinux permissive</b> ist dagegen ein "
    "Sicherheitshinweis.": (
        "A <b>root</b> note is not an error – for data rescue root can even help. A "
        "<b>bootloader</b> that is <b>unlocked</b> or <b>SELinux permissive</b> is a "
        "security warning."
    ),
    "Datenschutz": "Privacy",
    "Dieser Bericht kann Seriennummern, Sensor- und Netzwerkinformationen enthalten. "
    "Bitte nicht ungeschützt weitergeben oder veröffentlichen.": (
        "This report can contain serial numbers, sensor and network information. Do not "
        "share or publish it unprotected."
    ),
    "Diagnosebericht · Hardware & System": "Diagnostics report · hardware & system",
    "Hardware-Check {model}": "Hardware check {model}",
    "Zum vollständigen Hardware-Bericht": "Open the full hardware report",
    "Gerät: {model} · Ergebnis: <b>{verdict}</b>": "Device: {model} · result: <b>{verdict}</b>",
    "Gut zu wissen": "Good to know",
    "Alle Zugriffe erfolgten lesend. Auf dem Gerät wurden keine Daten verändert oder gelöscht.": (
        "All access was read-only. No data was modified or deleted on the device."
    ),
    "<code>manifest.jsonl</code> enthält jede gesicherte Datei inklusive Größe und optional "
    "SHA-256-Prüfsumme.": (
        "<code>manifest.jsonl</code> lists every backed-up file including size and optional "
        "SHA-256 checksum."
    ),
    "Bei WhatsApp ist die Datenbank <code>msgstore.db.crypt*</code> ohne den zugehörigen "
    "Schlüssel aus den App-Daten (in der Regel nur mit Root) nicht entschlüsselbar. "
    "Die Medien bleiben nutzbar.": (
        "For WhatsApp, the database <code>msgstore.db.crypt*</code> cannot be decrypted without "
        "the matching key from the app data (usually root only). The media remains usable."
    ),
    "Ab Android 11 sind <code>Android/data</code> und einige App-Ordner für ADB stark "
    "eingeschränkt. Fehlende Dateien sind oft kein Defekt, sondern eine Systembeschränkung.": (
        "From Android 11, <code>Android/data</code> and some app folders are heavily restricted "
        "for ADB. Missing files are often not a defect but a system limitation."
    ),
    "Bei einem defekten Display hilft <b>scrcpy</b> zur Fernsteuerung; bei defektem Touch "
    "können Eingaben über die Werkzeuge der App injiziert werden.": (
        "With a broken display, <b>scrcpy</b> helps for remote control; with broken touch, "
        "input can be injected via the app's tools."
    ),
    "Datenrettungsbericht": "Data rescue report",
    "Sicherung & Export · lesend über ADB": "Backup & export · read-only via ADB",
    "Abgebrochen – Teilsicherung": "Aborted – partial backup",
    "Mit Hinweisen": "With warnings",
    "Erfolgreich": "Successful",
    "Gesicherte Bereiche": "Backed-up areas",
    "Größe": "Size",
    "Exporte (SMS, Kontakte, Anrufe, Apps)": "Exports (SMS, contacts, calls, apps)",
    "Ziel: <code>{dest}</code> · Dauer: {duration}": "Destination: <code>{dest}</code> · duration: {duration}",
    # --- Backend: Externe Werkzeuge / USB / MTP (extras.py) ---
    " [erweitert]": " [advanced]",
    " [riskant]": " [risky]",
    "nicht gefunden": "not found",
    "Hinweis: {note}": "Note: {note}",
    "Geräteverbindung, Shell, Dateien sichern, Diagnose": (
        "Device connection, shell, backing up files, diagnostics"
    ),
    "Bootloader-Info, Partitionen und Neustarts (lesende Abfragen)": (
        "Bootloader info, partitions and reboots (read-only queries)"
    ),
    "Bildschirmspiegelung, Fernsteuerung und OTG-Blindmodus": (
        "Screen mirroring, remote control and OTG blind mode"
    ),
    "MTP-Speicher unter Linux einbinden (ohne ADB)": "Mount MTP storage under Linux (without ADB)",
    "Benötigt FUSE. Nützlich, wenn USB-Debugging aus ist.": "Requires FUSE. Useful when USB debugging is off.",
    "Alternative zum Einbinden von MTP-Speicher unter Linux": "Alternative for mounting MTP storage under Linux",
    "Benötigt FUSE.": "Requires FUSE.",
    "MTP-Dateitransfer unter Linux": "MTP file transfer under Linux",
    "MTP-Geräte im Dateimanager einbinden": "Mount MTP devices in the file manager",
    "Auf vielen Linux-Desktops bereits vorhanden.": "Already present on many Linux desktops.",
    "Samsung Download-Mode: PIT lesen, Firmware schreiben": "Samsung download mode: read PIT, write firmware",
    "Schreibende Funktionen können das Gerät unbrauchbar machen. Nur lesend verwenden.": (
        "Write functions can render the device unusable. Use read-only only."
    ),
    "MediaTek-Bootloader, Partitionen lesen/schreiben": "MediaTek bootloader, read/write partitions",
    "Kann Schutzmechanismen umgehen und Daten zerstören. Nur für erfahrene Anwender.": (
        "Can bypass protection mechanisms and destroy data. For experienced users only."
    ),
    "Qualcomm-EDL-Modus, Partitionen lesen/schreiben": "Qualcomm EDL mode, read/write partitions",
    "Benötigt passende Firehose-Loader. Falsche Nutzung kann das Gerät löschen.": (
        "Requires matching Firehose loaders. Incorrect use can wipe the device."
    ),
    "Signal-Backups mit Passphrase entschlüsseln": "Decrypt Signal backups with a passphrase",
    "Benötigt das Backup und die 30-stellige Passphrase.": "Requires the backup and the 30-character passphrase.",
    "WhatsApp-Crypt-Backups mit Key entschlüsseln": "Decrypt WhatsApp crypt backups with a key",
    "Der Key liegt normalerweise nur in den App-Daten (Root nötig).": (
        "The key is usually only in the app data (root required)."
    ),
    "Forensische Auswertung von Android-Dumps": "Forensic analysis of Android dumps",
    "Mobile Verification Toolkit: Indikatoren und Spuren prüfen": (
        "Mobile Verification Toolkit: check indicators and traces"
    ),
    "Partitionen und Datenträger prüfen/wiederherstellen": "Check/restore partitions and drives",
    "Dateien aus Images und Datenträgern carven": "Carve files from images and drives",
    "Alte adb-Backups (.ab) entpacken": "Unpack old adb backups (.ab)",
    "OTA-Updatepakete entpacken (Firmware-Analyse)": "Unpack OTA update packages (firmware analysis)",
    "Keine Fastboot-Variablen gelesen.": "No fastboot variables read.",
    "Plattform: {platform}": "Platform: {platform}",
    "USB-Geräte gesamt: {n}": "USB devices total: {n}",
    "Seriennummer: {serial}": "Serial number: {serial}",
    "(keine USB-Geräte gelesen)": "(no USB devices read)",
    "ADB-Status": "ADB status",
    "(kein Gerät über ADB erreichbar)": "(no device reachable via ADB)",
    "Fehler: {error}": "Error: {error}",
    "Linux-Rechte": "Linux permissions",
    "udev-Regel: {state}": "udev rule: {state}",
    "installiert": "installed",
    "Benutzer in plugdev: {state}": "User in plugdev: {state}",
    "Kein USB-Gerät sichtbar: Datenkabel (kein Nur-Ladekabel), anderen Port": (
        "No USB device visible: check the data cable (not a charge-only cable), another port"
    ),
    "und USB-Modus „Dateiübertragung“ prüfen. Bei Dock/Hub direkt am Rechner testen.": (
        "and USB mode “File transfer”. With a dock/hub test directly on the computer."
    ),
    "Es ist kein bekanntes Android-Gerät am USB-Bus sichtbar.": (
        "No known Android device is visible on the USB bus."
    ),
    "Kabel/Port wechseln, Telefon entsperren und USB-Modus umstellen.": (
        "Change cable/port, unlock the phone and switch the USB mode."
    ),
    "Falls ein Telefon dabei ist: Vendor-ID in packaging/99-androrescue.rules ergänzen:": (
        "If a phone is among them: add the vendor ID to packaging/99-androrescue.rules:"
    ),
    "Android-Gerät am USB, aber nicht über ADB erreichbar.": (
        "Android device on USB, but not reachable via ADB."
    ),
    "→ USB-Debugging in den Entwickleroptionen einschalten.": (
        "→ Switch on USB debugging in the developer options."
    ),
    "→ Am Telefon „USB-Debugging zulassen“ bestätigen.": (
        "→ Confirm “Allow USB debugging” on the phone."
    ),
    "→ Bei defektem Display: USB-Tastatur/Maus per OTG oder scrcpy --otg.": (
        "→ Broken display: USB keyboard/mouse via OTG or scrcpy --otg."
    ),
    "Gerät ist nicht autorisiert: Dialog am Telefon bestätigen.": (
        "Device is not authorized: confirm the dialog on the phone."
    ),
    "Bei schwarzem Display hilft eine OTG-Tastatur (Tab/Enter) oder scrcpy --otg.": (
        "With a black screen an OTG keyboard (Tab/Enter) or scrcpy --otg helps."
    ),
    "Gerät ist über ADB erreichbar. Hardware-Check und Datenrettung können starten.": (
        "Device is reachable via ADB. Hardware check and data rescue can start."
    ),
    "Bereit zum Einbinden – Telefon entsperren und USB-Modus „Dateiübertragung“ wählen.": (
        "Ready to mount – unlock the phone and choose USB mode “File transfer”."
    ),
    "Nur Diagnose verfügbar – für Dateizugriff simple-mtpfs oder jmtpfs installieren.": (
        "Only diagnostics available – install simple-mtpfs or jmtpfs for file access."
    ),
    "Kein MTP-Werkzeug gefunden – simple-mtpfs oder jmtpfs installieren.": (
        "No MTP tool found – install simple-mtpfs or jmtpfs."
    ),
    "Zum Einbinden geeignetes MTP-Werkzeug „{backend}“ wurde nicht gefunden.": (
        "No MTP tool suitable for mounting (“{backend}”) was found."
    ),
    "Einbinden mit „{backend}“ wird nicht unterstützt.": "Mounting with “{backend}” is not supported.",
    "{backend} ist mit Fehlercode {code} beendet.": "{backend} exited with error code {code}.",
    "Ausgehängt: {target}": "Unmounted: {target}",
    "Auswerfen fehlgeschlagen.": "Ejecting failed.",
    "Für dieses Betriebssystem ist scrcpy nicht verfügbar.": "scrcpy is not available for this operating system.",
    "Unsicheres Archivmitglied in scrcpy-Archiv.": "Unsafe archive member in scrcpy archive.",
    "Kein scrcpy-Download gefunden.": "No scrcpy download found.",
    "scrcpy-Download fehlgeschlagen: {exc}. Bitte Internetverbindung prüfen.": (
        "scrcpy download failed: {exc}. Please check the internet connection."
    ),
    "scrcpy wurde im Archiv nicht gefunden.": "scrcpy was not found in the archive.",
    "Provider nicht lesbar": "Provider not readable",
    # >>> BACKEND-EN-EINTRÄGE HIER ANHÄNGEN (nicht verschieben) <<<
}

# ---------------------------------------------------------------------------
# Lange Texte (Hilfe, Info) – Schlüssel → {Sprachcode: Text}
# ---------------------------------------------------------------------------
TEXTS: dict[str, dict[str, str]] = {
    "overview.initial": {
        "de": (
            "Noch kein Gerät geladen.\n\n"
            "Schließe ein Android-Gerät per USB an, aktiviere USB-Debugging und bestätige "
            "die Autorisierung. Danach erscheinen hier Modell, Akku, Speicher und Systemstatus."
        ),
        "en": (
            "No device loaded yet.\n\n"
            "Connect an Android device via USB, enable USB debugging and confirm the "
            "authorization. Afterwards model, battery, storage and system status appear here."
        ),
    },
    "help.no_device": {
        "de": (
            "Kein Gerät verbunden.\n\n"
            "1. Entwickleroptionen aktivieren: Einstellungen → Über das Telefon → "
            "7× auf „Build-Nummer“ tippen.\n"
            "2. In den Entwickleroptionen „USB-Debugging“ einschalten.\n"
            "3. Telefon per USB verbinden und den Dialog „USB-Debugging zulassen“ bestätigen.\n\n"
            "Bei defektem Display: OTG-Adapter mit Maus verwenden, um den Dialog zu bestätigen. "
            "Alternativ ins Recovery wechseln – dort ist ADB oft ohne Bestätigung nutzbar.\n\n"
            "Linux: udev-Regeln installieren, falls „keine Berechtigung“ erscheint (siehe Hilfe)."
        ),
        "en": (
            "No device connected.\n\n"
            "1. Enable developer options: Settings → About phone → tap “Build number” 7 times.\n"
            "2. In developer options, switch on “USB debugging”.\n"
            "3. Connect the phone via USB and confirm the “Allow USB debugging” dialog.\n\n"
            "Broken display: use an OTG adapter with a mouse to confirm the dialog. "
            "Alternatively switch to recovery – there ADB often works without confirmation.\n\n"
            "Linux: install udev rules if “no permissions” appears (see Help)."
        ),
    },
    "help.device_ready": {
        "de": (
            "{model} ist bereit.\n\n"
            "Empfohlener Ablauf:\n"
            "1. Hardware-Check starten – zeigt Akku, Speicher, Sensoren und Systemzustand.\n"
            "2. Datenrettung öffnen – Zielordner wählen und die gewünschten Bereiche sichern.\n"
            "3. SMS, Kontakte und Anrufliste werden automatisch mit exportiert.\n\n"
            "Bei defektem Display oder Touch: Werkzeuge → Fernbedienung oder "
            "OTG-Blindmodus. scrcpy lässt sich dort direkt nachladen.\n\n"
            "Alle Zugriffe erfolgen lesend; es werden keine Daten gelöscht."
        ),
        "en": (
            "{model} is ready.\n\n"
            "Recommended workflow:\n"
            "1. Start the hardware check – shows battery, storage, sensors and system state.\n"
            "2. Open data rescue – choose a destination folder and back up the desired areas.\n"
            "3. SMS, contacts and call log are exported automatically.\n\n"
            "Broken display or touch: Tools → Remote control or OTG blind mode. "
            "scrcpy can be downloaded directly there.\n\n"
            "All access is read-only; no data is deleted."
        ),
    },
    "help.no_adb": {
        "de": (
            "ADB ist noch nicht eingerichtet.\n\n"
            "Klicke oben rechts auf „ADB einrichten“, um die offiziellen Platform-Tools "
            "herunterzuladen. Danach USB-Debugging am Telefon aktivieren und das Gerät "
            "neu anschließen.\n\n"
            "Ohne ADB ist keine Datenrettung möglich – das ist eine Sicherheitsbeschränkung "
            "von Android und lässt sich nicht umgehen."
        ),
        "en": (
            "ADB is not set up yet.\n\n"
            "Click “Set up ADB” in the top right to download the official Platform-Tools. "
            "Then enable USB debugging on the phone and reconnect the device.\n\n"
            "Without ADB, data rescue is not possible – this is a security restriction "
            "of Android and cannot be bypassed."
        ),
    },
    "help.main": {
        "de": (
            "USB-DEBUGGING AKTIVIEREN\n"
            "1. Einstellungen → Über das Telefon → 7× auf „Build-Nummer“ tippen.\n"
            "2. Einstellungen → System → Entwickleroptionen → „USB-Debugging“ einschalten.\n"
            "3. Gerät per USB verbinden, USB-Modus „Dateiübertragung“ wählen.\n"
            "4. Den Dialog „USB-Debugging zulassen“ mit „Immer zulassen“ bestätigen.\n"
            "\n"
            "DEFEKTES DISPLAY / DEFEKTER TOUCH\n"
            "• OTG-Adapter + USB-Maus: damit lässt sich der Autorisierungsdialog bedienen.\n"
            "• Bei aktiviertem ADB: Tab „Werkzeuge“ → Fernbedienung. HOME, BACK, ENTER, POWER und\n"
            "  Wischgesten funktionieren ohne Touchscreen.\n"
            "• Ohne ADB-Freigabe: Tab „Werkzeuge“ → OTG-Blindmodus. scrcpy wirkt dann als\n"
            "  USB-Tastatur/Maus (kein Videobild). PIN tippen, dann Tab/Leertaste/Enter für den\n"
            "  ADB-Dialog. „scrcpy einrichten“ lädt die offizielle Version von GitHub nach.\n"
            "• Bildschirmspiegelung mit ADB: „Bildschirm spiegeln“. Alternativ scrcpy manuell\n"
            "  installieren (Linux: pacman/apt, Windows: github.com/Genymobile/scrcpy).\n"
            "• Recovery-Modus: Oft ist adb dort ohne Autorisierung nutzbar. Daten liegen meist unter\n"
            "  /sdcard und können mit der Datenrettung gesichert werden.\n"
            "• Startet Android nicht mehr: „Fastboot-Info lesen“ zeigt Bootloader-Variablen\n"
            "  (nur lesend). „USB-Diagnose“ prüft Kabel, Port und Treiber.\n"
            "\n"
            "NICHT AUTORISIERT / OFFLINE\n"
            "• Dialog am Telefon bestätigen; ggf. „USB-Debugging widerrufen“ und neu verbinden.\n"
            "• Kabel und USB-Port wechseln (keine reinen Ladekabel).\n"
            "• Linux: udev-Regeln installieren:\n"
            "    sudo cp packaging/99-androrescue.rules /etc/udev/rules.d/\n"
            "    sudo udevadm control --reload-rules && sudo udevadm trigger\n"
            "  Danach neu anmelden bzw. Gerät neu einstecken.\n"
            "• Windows: Herstellertreiber (z. B. Google USB Driver, Samsung USB Driver) installieren.\n"
            "• Ohne USB-Debugging: MTP-Modus am Telefon wählen und in der App „MTP öffnen“ bzw.\n"
            "  „MTP einbinden“. Unter Linux wird simple-mtpfs, jmtpfs oder GVFS benötigt.\n"
            "\n"
            "WAS KANN GERETTET WERDEN?\n"
            "• Fotos/Videos, Downloads, Dokumente, Musik, WhatsApp-Medien und -Datenbanken,\n"
            "  Telegram-/Signal-Anhänge, Sprachaufnahmen, Android/media und externe SD-Karten.\n"
            "• SMS, Kontakte und Anrufliste werden über Android-Content-Provider exportiert.\n"
            "• App-APKs können je nach Android-Version eingeschränkt gesichert werden.\n"
            "\n"
            "GRENZEN\n"
            "• Ab Android 11 sind Android/data und viele App-Ordner für ADB gesperrt.\n"
            "• WhatsApp-Datenbanken (msgstore.db.crypt*) sind ohne Schlüssel aus den App-Daten nicht\n"
            "  entschlüsselbar; die Medien bleiben aber lesbar.\n"
            "• Verschlüsselte Geräte müssen entsperrt sein, damit /data lesbar ist.\n"
            "• Ein wirklich toter Akku, Wasserschaden oder defekter Flash-Speicher lässt sich per\n"
            "  Software nicht retten – dann ist professionelle Datenrettung (z. B. JTAG/EDL) nötig.\n"
            "\n"
            "SICHERHEIT\n"
            "• Alle Funktionen arbeiten lesend. Es werden keine Gerätedaten verändert.\n"
            "• Sicherungen enthalten persönliche Daten. Zielordner verschlüsseln und nicht teilen.\n"
            "• Nur Geräte auswerten, für die du eine ausdrückliche Berechtigung hast.\n"
            "\n"
            "RECHTLICHES\n"
            "AndroRescue ist ein Hilfswerkzeug, kein forensisches Beweismittel. Die Nutzung erfolgt\n"
            "auf eigene Verantwortung. Bei fremden Geräten ist die Zustimmung der Eigentümerin oder\n"
            "des Eigentümers erforderlich."
        ),
        "en": (
            "ENABLE USB DEBUGGING\n"
            "1. Settings → About phone → tap “Build number” 7 times.\n"
            "2. Settings → System → Developer options → switch on “USB debugging”.\n"
            "3. Connect the device via USB, choose USB mode “File transfer”.\n"
            "4. Confirm the “Allow USB debugging” dialog with “Always allow”.\n"
            "\n"
            "BROKEN DISPLAY / BROKEN TOUCH\n"
            "• OTG adapter + USB mouse: lets you operate the authorization dialog.\n"
            "• With ADB enabled: “Tools” tab → Remote control. HOME, BACK, ENTER, POWER and\n"
            "  swipe gestures work without a touchscreen.\n"
            "• Without ADB authorization: “Tools” tab → OTG blind mode. scrcpy then acts as a\n"
            "  USB keyboard/mouse (no video). Type the PIN, then Tab/Space/Enter for the\n"
            "  ADB dialog. “Set up scrcpy” downloads the official version from GitHub.\n"
            "• Screen mirroring with ADB: “Mirror screen”. Alternatively install scrcpy manually\n"
            "  (Linux: pacman/apt, Windows: github.com/Genymobile/scrcpy).\n"
            "• Recovery mode: adb is often usable there without authorization. Data is usually\n"
            "  under /sdcard and can be backed up with data rescue.\n"
            "• Android no longer boots: “Read fastboot info” shows bootloader variables\n"
            "  (read-only). “USB diagnostics” checks cable, port and drivers.\n"
            "\n"
            "NOT AUTHORIZED / OFFLINE\n"
            "• Confirm the dialog on the phone; if needed revoke USB debugging and reconnect.\n"
            "• Try a different cable and USB port (no charge-only cables).\n"
            "• Linux: install udev rules:\n"
            "    sudo cp packaging/99-androrescue.rules /etc/udev/rules.d/\n"
            "    sudo udevadm control --reload-rules && sudo udevadm trigger\n"
            "  Then log out and back in or re-plug the device.\n"
            "• Windows: install the vendor driver (e.g. Google USB Driver, Samsung USB Driver).\n"
            "• Without USB debugging: choose MTP mode on the phone and use “Open MTP” or\n"
            "  “Mount MTP” in the app. On Linux simple-mtpfs, jmtpfs or GVFS is required.\n"
            "\n"
            "WHAT CAN BE RESCUED?\n"
            "• Photos/videos, downloads, documents, music, WhatsApp media and databases,\n"
            "  Telegram/Signal attachments, voice recordings, Android/media and external SD cards.\n"
            "• SMS, contacts and call log are exported via Android content providers.\n"
            "• App APKs can be backed up with restrictions depending on the Android version.\n"
            "\n"
            "LIMITS\n"
            "• From Android 11, Android/data and many app folders are locked for ADB.\n"
            "• WhatsApp databases (msgstore.db.crypt*) cannot be decrypted without the key from\n"
            "  the app data; the media remains readable.\n"
            "• Encrypted devices must be unlocked for /data to be readable.\n"
            "• A truly dead battery, water damage or defective flash memory cannot be rescued by\n"
            "  software – professional data recovery (e.g. JTAG/EDL) is required.\n"
            "\n"
            "SAFETY\n"
            "• All functions are read-only. No device data is modified.\n"
            "• Backups contain personal data. Encrypt the destination folder and do not share it.\n"
            "• Only analyze devices you have explicit permission to access.\n"
            "\n"
            "LEGAL\n"
            "AndroRescue is a helper tool, not a forensic instrument. Use is at your own risk.\n"
            "For third-party devices, the owner's consent is required."
        ),
    },
    "about": {
        "de": (
            "Lesende ADB-Diagnose und Datenrettung.\n"
            "Nur für Geräte verwenden, für die eine Berechtigung vorliegt.\n\n"
            "Lizenz: MIT · Keine Gewähr für Datenverlust oder Geräteschäden."
        ),
        "en": (
            "Read-only ADB diagnostics and data rescue.\n"
            "Only use with devices you are authorized to access.\n\n"
            "License: MIT · No liability for data loss or device damage."
        ),
    },
}
