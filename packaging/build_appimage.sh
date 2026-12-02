#!/usr/bin/env bash
# Baut eine Linux-AppImage aus dem PyInstaller-onedir-Build.
#
# Voraussetzungen:
#   - Python 3.10+ mit Tkinter
#   - PyInstaller:  python3 -m pip install --user pyinstaller
#   - Netzwerkzugriff für appimagetool (falls nicht installiert)
#
# Aufruf:  ./packaging/build_appimage.sh
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

PYTHON="${PYTHON:-python3}"
DIST="$ROOT/dist"
BUILD="$ROOT/build"
APPDIR="$BUILD/AndroRescue.AppDir"
VERSION="$("$PYTHON" -c 'import androrescue; print(androrescue.__version__)')"
ARCH="${ARCH:-$(uname -m)}"

if ! "$PYTHON" -c "import tkinter" >/dev/null 2>&1; then
  echo "Fehler: Tkinter fehlt. Unter Arch: sudo pacman -S tk, unter Debian: sudo apt install python3-tk" >&2
  exit 1
fi

if ! "$PYTHON" -m PyInstaller --version >/dev/null 2>&1; then
  echo "Fehler: PyInstaller fehlt. Installieren mit: $PYTHON -m pip install --user pyinstaller" >&2
  exit 1
fi

echo "==> Tests"
"$PYTHON" -m pytest -q

echo "==> PyInstaller-Build"
rm -rf "$BUILD/AndroRescue" "$APPDIR" "$DIST/AndroRescue"
"$PYTHON" -m PyInstaller --noconfirm --clean \
  --distpath "$DIST" --workpath "$BUILD/pyinstaller" \
  "$ROOT/packaging/androrescue.spec"

if [ ! -x "$DIST/AndroRescue/AndroRescue" ]; then
  echo "Fehler: PyInstaller-Binary nicht gefunden." >&2
  exit 1
fi

echo "==> AppDir vorbereiten"
mkdir -p "$APPDIR/usr/bin" "$APPDIR/usr/share/applications" "$APPDIR/usr/share/icons/hicolor/512x512/apps"
cp -a "$DIST/AndroRescue" "$APPDIR/usr/bin/AndroRescue"
cp "$ROOT/packaging/androrescue.desktop" "$APPDIR/androrescue.desktop"
cp "$ROOT/packaging/androrescue.desktop" "$APPDIR/usr/share/applications/"
cp "$ROOT/assets/androrescue.png" "$APPDIR/androrescue.png"
cp "$ROOT/assets/androrescue.png" "$APPDIR/.DirIcon"
cp "$ROOT/assets/androrescue.png" "$APPDIR/usr/share/icons/hicolor/512x512/apps/androrescue.png"
cp "$ROOT/LICENSE" "$APPDIR/LICENSE"

cat > "$APPDIR/AppRun" <<'APPRUN'
#!/bin/sh
HERE="$(dirname "$(readlink -f "$0")")"
export PATH="$HERE/usr/bin:$PATH"
export APPDIR="$HERE"
exec "$HERE/usr/bin/AndroRescue/AndroRescue" "$@"
APPRUN
chmod +x "$APPDIR/AppRun"

# appimagetool suchen oder herunterladen (läuft notfalls ohne FUSE)
TOOL="$(command -v appimagetool || true)"
if [ -z "$TOOL" ]; then
  TOOL="$BUILD/appimagetool-$ARCH.AppImage"
  if [ ! -x "$TOOL" ]; then
    echo "==> appimagetool herunterladen"
    URL="https://github.com/AppImage/appimagetool/releases/download/continuous/appimagetool-$ARCH.AppImage"
    if command -v curl >/dev/null 2>&1; then
      curl -fL "$URL" -o "$TOOL"
    else
      wget -O "$TOOL" "$URL"
    fi
    chmod +x "$TOOL"
  fi
fi

echo "==> AppImage erzeugen"
OUT="$DIST/AndroRescue-$VERSION-$ARCH.AppImage"
export ARCH
if [ -x "$TOOL" ] && file "$TOOL" 2>/dev/null | grep -qi "AppImage"; then
  # --appimage-extract-and-run umgeht fehlendes FUSE in Containern/CI.
  if ! "$TOOL" --appimage-extract-and-run --no-appstream "$APPDIR" "$OUT" 2>/dev/null; then
    "$TOOL" --no-appstream "$APPDIR" "$OUT"
  fi
else
  "$TOOL" --no-appstream "$APPDIR" "$OUT"
fi
chmod +x "$OUT"

echo
echo "Fertig: $OUT"
echo "Test:   \"$OUT\" --version"
