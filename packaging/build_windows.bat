@echo off
rem Baut AndroRescue auf Windows als eigenständige .exe (PyInstaller onedir).
rem Voraussetzungen: Python 3.10+ (python.org, inkl. Tcl/Tk), Internet für pip.
setlocal enabledelayedexpansion
cd /d "%~dp0\.."

where py >nul 2>nul
if errorlevel 1 (
  echo Fehler: Python-Launcher "py" nicht gefunden. Bitte Python 3 installieren.
  exit /b 1
)

if not exist ".venv\Scripts\python.exe" (
  echo ==^> Virtuelle Umgebung anlegen
  py -3 -m venv .venv || exit /b 1
)

call ".venv\Scripts\activate.bat" || exit /b 1
python -m pip install --upgrade pip
python -m pip install --upgrade pyinstaller pytest || exit /b 1

echo ==^> Tests
python -m pytest -q || exit /b 1

echo ==^> PyInstaller-Build
if exist build\AndroRescue rmdir /s /q build\AndroRescue
if exist dist\AndroRescue rmdir /s /q dist\AndroRescue
python -m PyInstaller --noconfirm --clean --distpath dist --workpath build\pyinstaller packaging\androrescue.spec || exit /b 1

if not exist "dist\AndroRescue.exe" (
  echo Fehler: AndroRescue.exe wurde nicht erzeugt.
  exit /b 1
)

echo.
echo Fertig: dist\AndroRescue.exe  (GUI)
echo         dist\AndroRescue-CLI.exe  (Kommandozeile)
echo Optional als ZIP:  powershell -NoProfile -Command "Compress-Archive -Path 'dist\AndroRescue.exe','dist\AndroRescue-CLI.exe' -DestinationPath 'dist\AndroRescue-1.1.1-windows-x64.zip' -Force"
endlocal
