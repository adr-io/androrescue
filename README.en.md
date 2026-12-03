# AndroRescue

**Android data recovery & hardware check via ADB – for damaged devices.**

[Deutsch](README.md) · **English**

AndroRescue helps you back up photos, videos, documents, WhatsApp media, SMS, contacts and
more from an Android device when the display, touchscreen or USB port no longer works
reliably. At the same time, the app checks battery, storage, sensors and system health and
creates readable HTML/JSON reports.

The user interface is bilingual (German/English) – switchable at the bottom right of the
status bar using the two flag buttons. All device access is **read-only** via the Android
Debug Bridge (adb). No data on the phone is modified or deleted.

![AndroRescue Logo](assets/androrescue.png)

## Screenshots

| Overview | Data rescue |
|---|---|
| ![Overview](assets/screenshots/overview_en.png) | ![Hardware check](assets/screenshots/check_en.png) |

| Hardware check (German) | Tools (German) |
|---|---|
| ![Hardware check German](assets/screenshots/check_de.png) | ![Tools German](assets/screenshots/tools_de.png) |

| Overview (German) | Data rescue (German) |
|---|---|
| ![Overview German](assets/screenshots/overview_de.png) | ![Data rescue German](assets/screenshots/rescue_de.png) |

---

## Features

- **Data recovery** in selectable areas:
  Camera (DCIM), Pictures, Screenshots, Downloads, Documents, Music, Videos,
  WhatsApp, Telegram, Signal, voice recordings, Android/media, Android/data,
  Android/obb and external SD cards.
- **Exports** of SMS/MMS, contacts, call log and installed apps as CSV.
- **Resumable:** already transferred files are skipped on the next run. If interrupted,
  partial backups remain fully usable.
- **Integrity:** `manifest.jsonl` with size and optional SHA-256 checksum for every file.
- **Hardware check:** battery (level, health, temperature, cycles), storage, RAM,
  CPU/SoC, display, sensors, touchscreen, cameras, audio, Wi-Fi, cellular, Bluetooth,
  USB, security patch, SELinux, bootloader, root, encryption, lock screen and thermal
  status.
- **Diagnostics:** logcat recording, bugreport, system dump, crash logs (dropbox),
  screenshot.
- **Blind control:** remote control via ADB – HOME, BACK, ENTER, POWER, volume, text,
  tap and swipe gestures. This lets you unlock and operate a device with a broken
  touchscreen.
- **scrcpy:** screen mirroring and remote control; the **OTG blind mode**
  (`scrcpy --otg`) acts as a USB keyboard/mouse and even works without ADB authorization
  or USB debugging. If scrcpy is missing, AndroRescue downloads the official version
  directly from GitHub.
- **MTP:** file access without USB debugging via GVFS, `simple-mtpfs`, `jmtpfs` or `aft`
  – including mounting and unmounting.
- **Fastboot:** read-only query of `fastboot devices` and `getvar all` when Android no
  longer boots. No partitions are written.
- **Screen recording:** `screenrecord` up to 3 minutes, transferred directly to the
  computer – for documenting error patterns.
- **USB diagnostics:** sysfs/lsusb evaluation, Android vendor IDs, ADB status, udev rules
  and group permissions.
- **Tool catalog:** detects Heimdall, MTKClient, EDL, signalbackup-tools, wa-crypt-tools,
  ALEAPP, MVT, TestDisk, PhotoRec, abe and payload-dumper-go, among others. Risky tools
  are only listed, not started automatically.
- **Wireless ADB:** connect and pair (Android 11+), if the USB port is broken.
- **Reports:** standalone HTML files (readable without an internet connection) and JSON
  for further processing.
- **Bilingual (DE/EN):** switch the language between German and English at any time
  using the flag buttons (Deutsch/English) at the bottom right of the status bar. The
  active language is highlighted in green; the choice is saved and the window rebuilds
  immediately in the selected language.

## Requirements

| Component | Linux | Windows |
|---|---|---|
| Python (source only) | 3.10+ with Tkinter | 3.10+ from python.org (Tk included) |
| AppImage | x86_64, FUSE (or `--appimage-extract-and-run`) | – |
| Prebuilt EXE | – | Windows 10/11 x64 |
| Android device | USB debugging enabled | USB debugging enabled |
| adb | Android Platform-Tools from Google | Android Platform-Tools from Google |

**adb is not bundled for licensing reasons.** AndroRescue finds an existing adb
installation automatically or downloads the official Platform-Tools into the app on
request (Settings → “Set up ADB”). The tools are provided by Google:
<https://developer.android.com/tools/releases/platform-tools>

## Quick start

### 1. Enable USB debugging

1. Open **Settings → About phone** and tap **“Build number” 7×**.
2. Go to **Settings → System → Developer options → USB debugging** and enable it.
3. Connect the device via USB (preferably the original cable, USB data mode).
4. On the phone, confirm **“Allow USB debugging”** – ideally with “Always allow”.

### 2. Start the app

**Linux AppImage**

```bash
chmod +x AndroRescue-1.1.1-x86_64.AppImage
./AndroRescue-1.1.1-x86_64.AppImage
```

If FUSE is missing (e.g. in containers):

```bash
./AndroRescue-1.1.1-x86_64.AppImage --appimage-extract-and-run
```

**Windows**

Extract `AndroRescue-1.1.1-windows-x64.zip` and start `AndroRescue.exe`.
The app is a single file; `AndroRescue-CLI.exe` is the console variant for scripts.
If SmartScreen appears, confirm via “More info → Run anyway” (the EXE is not signed).

**From source**

```bash
python3 -m androrescue gui
# or after installation:
python3 -m pip install -e .
androrescue gui
```

### 3. Select the device and start

1. Select the detected device at the top (status **“connected”**).
2. Start the **hardware check** and save the report.
3. Open **data recovery**, choose the destination folder and areas, and start the backup.
4. When finished, open `Bericht.html`. All files are in the destination folder.

## Typical use cases

### Broken display, touch not working

- Connect the device via USB and, if necessary, confirm USB debugging using an
  **OTG adapter + USB mouse**.
- In the **Tools → Remote control** tab, send HOME/BACK/ENTER/POWER, enter text and
  perform swipe gestures (e.g. to unlock).
- For screen mirroring, download **scrcpy** via “Set up scrcpy” or install it manually.
  Without ADB authorization, the **OTG blind mode** works as a USB keyboard/mouse.

### Broken USB port

- If the device is still detected via cable once: set up **wireless ADB**
  (Developer options → Wireless debugging) and then work without a cable.
- Requirement: device and computer on the same Wi-Fi network.

### Device no longer boots / bootloop

- **Tools → Logcat** and **Bugreport** provide clues about the cause.
- In **recovery mode**, ADB is often usable without authorization. Data under `/sdcard`
  can then often still be backed up.

## What can be recovered – and what cannot

**Easily readable (without root):**

- `/sdcard/DCIM`, `Pictures`, `Download`, `Documents`, `Music`, `Movies`
- WhatsApp media and backups under `Android/media/com.whatsapp/WhatsApp`
- Telegram/Signal attachments in the respective media folders
- Voice recordings, screenshots, ringtones
- SMS, contacts, call log via Android content providers
- App list including APK paths

**Limited:**

- `Android/data` and `Android/obb` are largely blocked for ADB from Android 11 onwards.
- APK files can only be backed up partially, depending on Android version and vendor.
- WhatsApp databases (`msgstore.db.crypt*`) cannot be decrypted without the key from the
  app data. The media remains readable, however.
- Encrypted devices must be unlocked for `/data` to be readable.

**Not recoverable via software:**

- Defective flash storage, water damage, a burnt circuit board, a dead battery.
- These cases require professional data recovery (e.g. JTAG/EDL/chip-off).

## Command line

The app includes a full CLI – useful for scripts and rescue USB sticks.

```bash
androrescue devices                 # show devices and status
androrescue doctor                  # check environment, adb and drivers
androrescue info                    # device overview
androrescue check --html            # hardware check as HTML
androrescue check --json --open     # hardware check as JSON and open it
androrescue rescue --dest ~/Rescue --all
androrescue rescue --dest ~/Rescue --category dcim,whatsapp --with-check --open
androrescue export --dest ~/Rescue --what sms,contacts,calllog
androrescue screenshot --open
androrescue logcat --duration 60 --open
androrescue record --seconds 60 --open # screen recording
androrescue bugreport --open
androrescue reboot --mode recovery --yes
androrescue tools                   # external tools and USB devices
androrescue usb                     # USB and ADB diagnostics
androrescue fastboot --info         # read bootloader variables (read-only)
androrescue scrcpy                  # screen mirroring
androrescue scrcpy --otg            # OTG blind mode without ADB
androrescue scrcpy --download       # download scrcpy from GitHub
androrescue mtp --mount ~/MTP       # mount MTP without USB debugging
androrescue mtp --unmount ~/MTP
androrescue selftest                # built-in function check
androrescue version
```

Global options: `--adb PATH` and `--device SERIAL` or `-s`.
`rescue --category` accepts the keys from the GUI:
`dcim, pictures, screenshots, downloads, documents, music, movies, whatsapp,
telegram, signal, recordings, android_media, appdata, obb, extsd`.

## Backup layout

```
Destination/
└── AndroRescue_2026-01-01_12-00-00_Vendor Model_SERIAL/
    ├── files/                  # backed-up original files
    ├── exports/                # sms.csv, contacts.csv, calllog.csv, apps.csv
    ├── apks/                   # optionally backed-up APK files
    ├── meta/
    │   ├── device.json         # model, Android, build, serial number
    │   └── options.json        # selected options
    ├── reports/                # optional hardware report
    ├── manifest.jsonl          # every file: size, SHA-256, timestamp
    ├── errors.log              # files that could not be read
    ├── androrescue.log         # run log
    ├── rescue.json             # machine-readable summary
    └── Bericht.html            # readable final report
```

## Linux: permissions (udev)

If `adb devices` shows the status `no permissions`:

```bash
sudo cp packaging/99-androrescue.rules /etc/udev/rules.d/
sudo udevadm control --reload-rules
sudo udevadm trigger
```

Then reconnect the device or log in again. Check whether the user is in the `plugdev`
group:

```bash
groups
sudo usermod -aG plugdev "$USER"   # then log in again
```

## Windows: drivers

- Install the Google USB Driver (for Pixel/Nexus) or the vendor driver
  (Samsung, Xiaomi, Huawei, etc.).
- There must be no yellow warning sign in Device Manager.
- If “device unauthorized” appears, confirm the dialog on the phone.
- For Windows 7/8, the bundled adb version may be too new.

## Development

```bash
git clone <repo> androrescue
cd androrescue
python3 -m venv .venv && source .venv/bin/activate
python3 -m pip install -e ".[test]"
python3 -m pytest -q
python3 -m androrescue selftest
python3 -m androrescue gui
```

### Project structure

```
androrescue/
├── androrescue/
│   ├── adb.py          # adb wrapper, error translation
│   ├── cli.py          # command line
│   ├── extras.py       # scrcpy, fastboot, MTP, USB diagnostics, tool catalog
│   ├── info.py         # hardware check
│   ├── parsers.py      # pure parsers (easy to test)
│   ├── rescue.py       # backup engine (tar stream + fallback)
│   ├── report.py       # HTML/JSON reports
│   ├── setup_adb.py    # Platform-Tools download
│   ├── selfcheck.py    # built-in checks
│   ├── util.py         # paths, sizes, safety
│   └── gui/            # Tkinter interface
├── assets/             # icon (PNG/ICO)
├── packaging/          # PyInstaller, AppImage, Windows, udev
├── tests/              # pytest incl. fake-ADB integration test
└── .github/workflows/  # CI for AppImage and Windows EXE
```

### Building the AppImage

```bash
python3 -m pip install --user pyinstaller pytest
./packaging/build_appimage.sh
```

The script runs the tests, builds with PyInstaller, creates the AppDir and downloads
`appimagetool` if needed. Result: `dist/AndroRescue-1.1.1-x86_64.AppImage`.

### Building the Windows EXE

On Windows:

```bat
packaging\build_windows.bat
```

Result: `dist\AndroRescue.exe` (GUI) and `dist\AndroRescue-CLI.exe` (command line).
Both are standalone single files. Alternatively, the GitHub action
`.github/workflows/build.yml` builds the EXE and the AppImage automatically and uploads
them as artifacts; on tags (`v*`) both files are attached to a release.

### Release packages

After the build, all distribution files including checksums are in the `release/` folder:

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

## Origin

AndroRescue was built together with an AI assistant: **OpenCode** (model DeepSeek V4.1
Flash Free). Requirements, ideas, testing and approvals came from the human author; the
assistant wrote and reviewed code, documentation and builds.

## Limits and safety

- AndroRescue is **not a forensic tool** and does not replace certified media forensics.
  Timestamps and the manifest are helpful but not tamper-proof.
- All queries are read-only. The only exceptions are deliberately triggered actions:
  screenshot, logcat, bugreport, keyboard input and – after explicit confirmation –
  reboots.
- Backups contain personal data. Encrypt the destination folder, do not share it and
  delete it securely after recovery.
- Only examine devices for which you have explicit permission.
- No warranty for data loss or device damage. Use at your own risk.

## Legal

- **Open source:** AndroRescue is released under the MIT License. Use, redistribution and
  commercial use are permitted as long as the license and copyright notice are retained.
  There is no warranty.
- **Use:** Only on your own devices or with the explicit permission of the owner.
  Unauthorized access to other people's data may be a criminal offence (in Germany,
  among others, § 202a StGB).
- **No bypass:** The tool does not bypass a PIN, encryption or screen lock. ADB must be
  authorized on the device; OTG mode only acts as a USB keyboard/mouse. Nothing is
  flashed or rooted.
- **Personal data:** Backups may contain sensitive data. If you handle other people's
  data, data protection obligations apply (e.g. GDPR): legal basis, confidentiality,
  secure storage and deletion.
- **Third-party components:** adb/Platform-Tools (Google) and scrcpy (Genymobile) are not
  bundled; they are only detected or downloaded from the official source on request.
  Their licenses apply. Android, Samsung, WhatsApp etc. are trademarks of their
  respective owners; AndroRescue is not affiliated with them.
- **Not a forensic tool:** Judicial or official use requires certified tools and a
  documented chain of custody.
- **Not legal advice:** For commercial use or distribution in the EU, product liability,
  data protection and possibly CRA obligations should be reviewed by a lawyer.

## Troubleshooting

| Problem | Solution |
|---|---|
| `adb: command not found` | Use “Set up ADB” in the app or install Platform-Tools. |
| Device `unauthorized` | Confirm the dialog on the phone; if necessary, “Revoke USB debugging authorizations” and reconnect. |
| Device `offline` | Try another cable/port, `adb kill-server && adb start-server`, switch USB mode. |
| `no permissions` (Linux) | Install the udev rules (see above). |
| Windows does not detect the device | Install the vendor driver, try another cable/port. |
| Empty backup | Is the device unlocked? Is Android/data blocked from Android 11? Check `errors.log`. |
| AppImage does not start | `chmod +x`, install FUSE or use `--appimage-extract-and-run`. |
| No screen mirroring | Download scrcpy via “Set up scrcpy” or install it manually. |
| scrcpy OTG shows no picture | In OTG mode, video is intentionally not transmitted – the window is keyboard/mouse only. |
| MTP cannot be mounted | On Linux install `simple-mtpfs`/`jmtpfs`, unlock the phone and select USB mode “File transfer”. |

## License

MIT – see [LICENSE](LICENSE). adb/Platform-Tools are the property of Google and subject to
their license terms; they are not distributed with AndroRescue.
