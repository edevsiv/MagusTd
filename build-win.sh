#!/usr/bin/env bash
# Build Windows (onedir) via Wine + PyInstaller.
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"
export WINEPREFIX="${WINEPREFIX:-$PWD/.winprefix}"
export WINEARCH=win64
PY="wine C:\\Python312\\python.exe"
VERSION="$("$PY" -c "import magustd; print(magustd.__version__)" 2>/dev/null | tr -d '\r')"
NAME="MagusTD-$VERSION-windows-x64"
echo "==> selftest (linux, sanity)"
.venv/bin/python main.py --selftest
echo "==> build windows"
rm -rf build/MagusTD-win dist/MagusTD-win
$PY -m PyInstaller --noconfirm --clean --windowed --name MagusTD --icon assets/icon.png --distpath dist/MagusTD-win --workpath build/MagusTD-win --add-data "assets/icon.png;assets" main.py
echo "==> empacotando"
(cd dist/MagusTD-win && zip -r "../$NAME.zip" MagusTD > /dev/null)
(cd dist && sha256sum "$NAME.zip" > "$NAME.zip.sha256")
ls -lh "dist/$NAME.zip"
echo "ok: dist/$NAME.zip (sha256 em dist/$NAME.zip.sha256)"
