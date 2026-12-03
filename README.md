# AndroRescue

[![Build](https://github.com/vgw96s56qq-bit/androrescue/actions/workflows/build.yml/badge.svg)](https://github.com/vgw96s56qq-bit/androrescue/actions/workflows/build.yml)

**Android-Datenrettung & Hardware-Check über ADB – für defekte Geräte.**

[Deutsch](README.md) · [English](README.en.md)

**Download:** [Fertige Pakete (Releases)](../../releases)

AndroRescue hilft dabei, Fotos, Videos, Dokumente, WhatsApp-Medien, SMS, Kontakte und
mehr von einem Android-Gerät zu sichern, wenn Display, Touchscreen oder USB-Buchse
nicht mehr zuverlässig funktionieren. Gleichzeitig prüft die App Akku, Speicher, Sensoren
und Systemzustand und erstellt lesbare HTML-/JSON-Berichte.

Die Oberfläche ist zweisprachig (Deutsch/English) – umschaltbar unten rechts in der
Statusleiste über die beiden Flaggen-Schaltflächen. Alle Gerätezugriffe erfolgen
**lesend** über die Android Debug Bridge (adb). Es werden keine Daten auf dem Telefon
verändert oder gelöscht.

![AndroRescue Logo](assets/androrescue.png)

## Screenshots

| Übersicht | Datenrettung |
|---|---|
| ![Übersicht](assets/screenshots/overview_de.png) | ![Datenrettung](assets/screenshots/rescue_de.png) |

| Hardware-Check | Werkzeuge |
|---|---|
| ![Hardware-Check](assets/screenshots/check_de.png) | ![Werkzeuge](assets/screenshots/tools_de.png) |

| Übersicht (English) | Hardware-Check (English) |
|---|---|
| ![Übersicht Englisch](assets/screenshots/overview_en.png) | ![Hardware-Check Englisch](assets/screenshots/check_en.png) |

---

## Funktionen

- **Datenrettung** in auswählbaren Bereichen:
  Kamera (DCIM), Bilder, Screenshots, Downloads, Dokumente, Musik, Videos,
  WhatsApp, Telegram, Signal, Sprachaufnahmen, Android/media, Android/data,
  Android/obb und externe SD-Karten.
- **Exporte** von SMS/MMS, Kontakten, Anrufliste und installierten Apps als CSV.
- **Wiederaufsetzbar:** bereits übertragene Dateien werden beim nächsten Lauf
  übersprungen. Bei Abbruch bleiben Teilsicherungen vollständig nutzbar.
- **Integrität:** `manifest.jsonl` mit Größe und optionaler SHA-256-Prüfsumme für jede Datei.
- **Hardware-Check:** Akku (Ladestand, Gesundheit, Temperatur, Zyklen), Speicher,
  RAM, CPU/SoC, Display, Sensoren, Touchscreen, Kameras, Audio, WLAN, Mobilfunk,
  Bluetooth, USB, Sicherheitspatch, SELinux, Bootloader, Root, Verschlüsselung,
  Displaysperre und Thermalstatus.
- **Diagnose:** Logcat-Aufzeichnung, Bugreport, Systemdump, Absturzprotokolle
  (Dropbox), Screenshot.
- **Blindbedienung:** Fernbedienung per ADB – HOME, ZURÜCK, ENTER, POWER, Lautstärke,
  Text, Tippen und Wischgesten. Damit lässt sich ein Gerät mit defektem Touch
  entsperren und bedienen.
- **scrcpy:** Bildschirmspiegelung und Fernsteuerung; der **OTG-Blindmodus**
  (`scrcpy --otg`) wirkt als USB-Tastatur/Maus und funktioniert sogar ohne
  ADB-Freigabe oder USB-Debugging. Fehlt scrcpy, lädt AndroRescue die offizielle
  Version direkt von GitHub nach.
- **MTP:** Dateizugriff ohne USB-Debugging über GVFS, `simple-mtpfs`, `jmtpfs`
  oder `aft` – inklusive Einbinden und Auswerfen.
- **Fastboot:** lesende Abfrage von `fastboot devices` und `getvar all`, wenn
  Android nicht mehr startet. Es werden keine Partitionen geschrieben.
- **Bildschirmaufnahme:** `screenrecord` bis 3 Minuten, direkt auf den Rechner
  übertragen – zur Dokumentation von Fehlerbildern.
- **USB-Diagnose:** Sysfs-/lsusb-Auswertung, Android-Vendor-IDs, ADB-Status,
  udev-Regeln und Gruppenrechte.
- **Werkzeugkatalog:** erkennt unter anderem Heimdall, MTKClient, EDL,
  signalbackup-tools, wa-crypt-tools, ALEAPP, MVT, TestDisk, PhotoRec, abe und
  payload-dumper-go. Riskante Werkzeuge werden nur angezeigt, nicht automatisch
  gestartet.
- **WLAN-ADB:** Verbinden und Pairing (Android 11+), falls die USB-Buchse defekt ist.
- **Berichte:** eigenständige HTML-Dateien (ohne Internetverbindung lesbar) und JSON
  für die Weiterverarbeitung.
- **Zweisprachig (DE/EN):** unten rechts in der Statusleiste lässt sich die Sprache
  jederzeit über die Flaggen-Schaltflächen (Deutsch/English) umstellen. Die aktive
  Sprache ist grün hervorgehoben; die Wahl wird gespeichert und das Fenster baut sich
  sofort in der gewählten Sprache neu auf.

## Voraussetzungen

| Komponente | Linux | Windows |
|---|---|---|
| Python (nur Quellcode-Betrieb) | 3.10+ mit Tkinter | 3.10+ von python.org (Tk enthalten) |
| AppImage | x86_64, FUSE (oder `--appimage-extract-and-run`) | – |
| Fertige EXE | – | Windows 10/11 x64 |
| Android-Gerät | USB-Debugging aktiviert | USB-Debugging aktiviert |
| adb | Android Platform-Tools von Google | Android Platform-Tools von Google |

**adb wird aus Lizenzgründen nicht mitgeliefert.** AndroRescue findet eine vorhandene
adb-Installation automatisch oder lädt die offiziellen Platform-Tools auf Wunsch direkt
in der App herunter (Einstellungen → „ADB einrichten“). Die Tools stammen von Google:
<https://developer.android.com/tools/releases/platform-tools>

## Schnellstart

### 1. USB-Debugging aktivieren

1. **Einstellungen → Über das Telefon** öffnen und **7× auf „Build-Nummer“** tippen.
2. **Einstellungen → System → Entwickleroptionen → USB-Debugging** einschalten.
3. Gerät per USB verbinden (möglichst Originalkabel, USB-Datenmodus).
4. Am Telefon **„USB-Debugging zulassen“** bestätigen – am besten mit „Immer zulassen“.

### 2. App starten

**Linux-AppImage**

```bash
chmod +x AndroRescue-1.1.1-x86_64.AppImage
./AndroRescue-1.1.1-x86_64.AppImage
```

Falls FUSE fehlt (z. B. in Containern):

```bash
./AndroRescue-1.1.1-x86_64.AppImage --appimage-extract-and-run
```

**Windows**

`AndroRescue-1.1.1-windows-x64.zip` entpacken und `AndroRescue.exe` starten.
Die App ist eine einzelne Datei; `AndroRescue-CLI.exe` ist die Konsolenvariante für
Skripte. SmartScreen ggf. über „Weitere Informationen → Trotzdem ausführen“ bestätigen
(die EXE ist nicht signiert).

**Aus dem Quellcode**

```bash
python3 -m androrescue gui
# oder nach Installation:
python3 -m pip install -e .
androrescue gui
```

### 3. Gerät auswählen und loslegen

1. Oben das erkannte Gerät auswählen (Status **„verbunden“**).
2. **Hardware-Check** starten und den Bericht speichern.
3. **Datenrettung** öffnen, Zielordner und Bereiche wählen, Sicherung starten.
4. Nach Abschluss `Bericht.html` öffnen. Alle Dateien liegen im Zielordner.

## Typische Einsatzfälle

### Display defekt, Touch funktioniert nicht

- Gerät per USB verbinden und USB-Debugging ggf. per **OTG-Adapter + USB-Maus** bestätigen.
- Im Tab **Werkzeuge → Fernbedienung** HOME/ZURÜCK/ENTER/POWER senden, Text eingeben
  und Wischgesten ausführen (z. B. zum Entsperren).
- Für Bildschirmspiegelung **scrcpy** über „scrcpy einrichten“ nachladen oder manuell
  installieren. Ohne ADB-Freigabe hilft der **OTG-Blindmodus** als USB-Tastatur/Maus.

### USB-Buchse defekt

- Falls das Gerät noch einmal per Kabel erkannt wird: **WLAN-ADB** einrichten
  (Entwickleroptionen → Drahtloses Debugging) und danach ohne Kabel arbeiten.
- Voraussetzung: Gerät und Rechner im selben WLAN.

### Gerät startet nicht mehr / Bootloop

- **Werkzeuge → Logcat** und **Bugreport** liefern Hinweise auf die Ursache.
- Im **Recovery-Modus** ist ADB häufig ohne Autorisierung nutzbar. Daten unter
  `/sdcard` lassen sich dann oft noch sichern.

## Was gerettet werden kann – und was nicht

**Gut lesbar (ohne Root):**

- `/sdcard/DCIM`, `Pictures`, `Download`, `Documents`, `Music`, `Movies`
- WhatsApp-Medien und Backups unter `Android/media/com.whatsapp/WhatsApp`
- Telegram-/Signal-Anhänge in den jeweiligen Medienordnern
- Sprachaufnahmen, Screenshots, Klingeltöne
- SMS, Kontakte, Anrufliste über Android-Content-Provider
- App-Liste inklusive APK-Pfaden

**Eingeschränkt:**

- `Android/data` und `Android/obb` sind ab Android 11 für ADB weitgehend gesperrt.
- APK-Dateien lassen sich je nach Android-Version und Hersteller nur teilweise sichern.
- WhatsApp-Datenbanken (`msgstore.db.crypt*`) sind ohne Schlüssel aus den App-Daten
  nicht entschlüsselbar. Die Medien bleiben aber lesbar.
- Verschlüsselte Geräte müssen entsperrt sein, damit `/data` lesbar ist.

**Nicht per Software rettbar:**

- Defekter Flash-Speicher, Wasserschaden, durchgebrannte Platine, toter Akku.
- Hier ist professionelle Datenrettung (z. B. JTAG/EDL/Chip-Off) nötig.

## Kommandozeile

Die App bringt eine vollständige CLI mit – nützlich für Skripte und Rettungs-USB-Sticks.

```bash
androrescue devices                 # Geräte und Status anzeigen
androrescue doctor                  # Umgebung, adb und Treiber prüfen
androrescue info                    # Geräteübersicht
androrescue check --html            # Hardware-Check als HTML
androrescue check --json --open     # Hardware-Check als JSON und öffnen
androrescue rescue --dest ~/Rettung --all
androrescue rescue --dest ~/Rettung --category dcim,whatsapp --with-check --open
androrescue export --dest ~/Rettung --what sms,contacts,calllog
androrescue screenshot --open
androrescue logcat --duration 60 --open
androrescue record --seconds 60 --open # Bildschirmaufnahme
androrescue bugreport --open
androrescue reboot --mode recovery --yes
androrescue tools                   # externe Werkzeuge und USB-Geräte
androrescue usb                     # USB- und ADB-Diagnose
androrescue fastboot --info         # Bootloader-Variablen lesen (lesend)
androrescue scrcpy                  # Bildschirmspiegelung
androrescue scrcpy --otg            # OTG-Blindmodus ohne ADB
androrescue scrcpy --download       # scrcpy von GitHub nachladen
androrescue mtp --mount ~/MTP       # MTP ohne USB-Debugging einbinden
androrescue mtp --unmount ~/MTP
androrescue selftest                # eingebaute Funktionsprüfung
androrescue version
```

Globale Optionen: `--adb PFAD` und `--device SERIENNUMMER` bzw. `-s`.
`rescue --category` akzeptiert die Schlüssel aus der GUI:
`dcim, pictures, screenshots, downloads, documents, music, movies, whatsapp,
telegram, signal, recordings, android_media, appdata, obb, extsd`.

## Aufbau der Sicherung

```
Zielordner/
└── AndroRescue_2026-01-01_12-00-00_Hersteller Modell_SERIAL/
    ├── files/                  # gesicherte Originaldateien
    ├── exports/                # sms.csv, kontakte.csv, anrufliste.csv, apps.csv
    ├── apks/                   # optional gesicherte APK-Dateien
    ├── meta/
    │   ├── device.json         # Modell, Android, Build, Seriennummer
    │   └── options.json        # gewählte Optionen
    ├── reports/                # optionaler Hardware-Bericht
    ├── manifest.jsonl          # jede Datei: Größe, SHA-256, Zeitpunkt
    ├── errors.log              # nicht lesbare Dateien
    ├── androrescue.log         # Ablaufprotokoll
    ├── rescue.json             # maschinenlesbare Zusammenfassung
    └── Bericht.html            # lesbarer Abschlussbericht
```

## Linux: Berechtigungen (udev)

Wenn `adb devices` den Status `no permissions` zeigt:

```bash
sudo cp packaging/99-androrescue.rules /etc/udev/rules.d/
sudo udevadm control --reload-rules
sudo udevadm trigger
```

Danach Gerät neu einstecken bzw. neu anmelden. Prüfen, ob der Benutzer in der Gruppe
`plugdev` ist:

```bash
groups
sudo usermod -aG plugdev "$USER"   # danach neu anmelden
```

## Windows: Treiber

- Google USB Driver (für Pixel/Nexus) oder den Herstellertreiber installieren
  (Samsung, Xiaomi, Huawei usw.).
- Im Geräte-Manager darf kein gelbes Warnzeichen stehen.
- Bei „Gerät nicht autorisiert“ den Dialog am Telefon bestätigen.
- Für Windows 7/8 ist die mitgelieferte adb-Version ggf. zu neu.

## Entwicklung

```bash
git clone <repo> androrescue
cd androrescue
python3 -m venv .venv && source .venv/bin/activate
python3 -m pip install -e ".[test]"
python3 -m pytest -q
python3 -m androrescue selftest
python3 -m androrescue gui
```

### Projektstruktur

```
androrescue/
├── androrescue/
│   ├── adb.py          # adb-Hülle, Fehlerübersetzung
│   ├── cli.py          # Kommandozeile
│   ├── extras.py       # scrcpy, Fastboot, MTP, USB-Diagnose, Werkzeugkatalog
│   ├── info.py         # Hardware-Check
│   ├── parsers.py      # reine Parser (gut testbar)
│   ├── rescue.py       # Sicherungsengine (tar-Stream + Fallback)
│   ├── report.py       # HTML-/JSON-Berichte
│   ├── setup_adb.py    # Platform-Tools-Download
│   ├── selfcheck.py    # eingebaute Prüfungen
│   ├── util.py         # Pfade, Größen, Sicherheit
│   └── gui/            # Tkinter-Oberfläche
├── assets/             # Icon (PNG/ICO)
├── packaging/          # PyInstaller, AppImage, Windows, udev
├── tests/              # Pytest inkl. Fake-ADB-Integrationstest
└── .github/workflows/  # CI für AppImage und Windows-EXE
```

### AppImage bauen

```bash
python3 -m pip install --user pyinstaller pytest
./packaging/build_appimage.sh
```

Das Skript führt die Tests aus, baut mit PyInstaller, erstellt das AppDir und lädt bei
Bedarf `appimagetool` herunter. Ergebnis: `dist/AndroRescue-1.1.1-x86_64.AppImage`.

### Windows-EXE bauen

Unter Windows:

```bat
packaging\build_windows.bat
```

Ergebnis: `dist\AndroRescue.exe` (GUI) und `dist\AndroRescue-CLI.exe` (Kommandozeile).
Beide sind eigenständige Einzeldateien. Alternativ baut die GitHub-Action
`.github/workflows/build.yml` die EXE und das AppImage automatisch und lädt sie als
Artefakt hoch; bei Tags (`v*`) werden beide Dateien einem Release angehängt.

### Fertige Pakete

Nach dem Build liegen alle Weitergabe-Dateien samt Prüfsummen im Ordner `release/`:

```
release/
├── AndroRescue-1.1.1-x86_64.AppImage
├── AndroRescue.exe
├── AndroRescue-CLI.exe
├── AndroRescue-1.1.1-windows-x64.zip
├── SHA256SUMS.txt
├── LIESMICH.txt
├── README.md
└── LICENSE
```

## Grenzen und Sicherheit

- AndroRescue ist **kein forensisches Werkzeug** und ersetzt keine zertifizierte
  Datenträger-Forensik. Zeitstempel und Manifest sind hilfreich, aber nicht
  manipulationssicher.
- Alle Abfragen sind lesend. Einzige Ausnahmen sind bewusst ausgelöste Aktionen:
  Screenshot, Logcat, Bugreport, Tastatureingaben und – nach ausdrücklicher
  Bestätigung – Neustarts.
- Sicherungen enthalten persönliche Daten. Zielordner verschlüsseln, nicht teilen und
  nach der Rettung sicher löschen.
- Nur Geräte auswerten, für die eine ausdrückliche Berechtigung vorliegt.
- Keine Gewähr für Datenverlust oder Geräteschäden. Nutzung auf eigene Verantwortung.

## Rechtliches

- **Open Source:** AndroRescue steht unter der MIT-Lizenz. Nutzung, Weitergabe und
  kommerzielle Verwendung sind erlaubt, solange Lizenz- und Copyright-Hinweis erhalten
  bleiben. Es gibt keine Gewährleistung.
- **Nutzung:** Nur an eigenen Geräten oder mit ausdrücklicher Erlaubnis der Eigentümerin
  bzw. des Eigentümers. Unbefugter Zugriff auf fremde Daten kann strafbar sein
  (in Deutschland u. a. § 202a StGB).
- **Keine Umgehung:** Das Tool umgeht keine PIN, keine Verschlüsselung und keine
  Bildschirmsperre. ADB muss am Gerät autorisiert sein; der OTG-Modus wirkt nur als
  USB-Tastatur/Maus. Es wird nichts geflasht oder gerootet.
- **Personenbezogene Daten:** Sicherungen können sensible Daten enthalten. Bei fremden
  Daten gelten Datenschutzpflichten (z. B. DSGVO): Rechtsgrundlage, Vertraulichkeit,
  sichere Aufbewahrung und Löschung.
- **Fremdkomponenten:** adb/Platform-Tools (Google) und scrcpy (Genymobile) werden nicht
  mitgeliefert, sondern nur erkannt oder auf Wunsch von der offiziellen Quelle geladen.
  Es gelten deren Lizenzen. Android, Samsung, WhatsApp usw. sind Marken der jeweiligen
  Inhaber; AndroRescue steht in keiner Verbindung zu ihnen.
- **Kein forensisches Werkzeug:** Für gerichtliche oder behördliche Nutzung sind
  zertifizierte Werkzeuge und eine dokumentierte Beweiskette nötig.
- **Keine Rechtsberatung:** Für kommerzielle Nutzung oder Weitergabe im EU-Raum sollten
  Produkthaftungs-, Datenschutz- und ggf. CRA-Pflichten rechtlich geprüft werden.

## Fehlerbehebung

| Problem | Lösung |
|---|---|
| `adb: command not found` | „ADB einrichten“ in der App oder Platform-Tools installieren. |
| Gerät `unauthorized` | Dialog am Telefon bestätigen; ggf. „USB-Debugging widerrufen“ und neu verbinden. |
| Gerät `offline` | Anderes Kabel/Port, `adb kill-server && adb start-server`, USB-Modus wechseln. |
| `no permissions` (Linux) | udev-Regeln installieren (siehe oben). |
| Windows erkennt Gerät nicht | Herstellertreiber installieren, anderes Kabel/Port testen. |
| Leere Sicherung | Gerät entsperrt? Android/data ab Android 11 gesperrt? Log unter `errors.log` prüfen. |
| AppImage startet nicht | `chmod +x`, FUSE installieren oder `--appimage-extract-and-run` verwenden. |
| Keine Bildschirmspiegelung | scrcpy über „scrcpy einrichten“ nachladen oder manuell installieren. |
| scrcpy OTG zeigt kein Bild | Im OTG-Modus wird absichtlich kein Video übertragen – das Fenster ist nur Tastatur/Maus. |
| MTP wird nicht eingebunden | Unter Linux `simple-mtpfs`/`jmtpfs` installieren, Telefon entsperren und USB-Modus „Dateiübertragung“ wählen. |

## Entstehung

AndroRescue wurde gemeinsam mit einem KI-Assistenten entwickelt: **OpenCode** (Modell
DeepSeek V4.1 Flash Free). Anforderungen, Ideen, Tests und Freigaben kamen vom
menschlichen Autor; der Assistent hat Code, Dokumentation und Builds erstellt und
geprüft.

## Lizenz

MIT – siehe [LICENSE](LICENSE). adb/Platform-Tools sind Eigentum von Google und unterliegen
deren Lizenzbedingungen; sie werden nicht mit AndroRescue ausgeliefert.
