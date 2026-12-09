#!/usr/bin/env bash
# Build the portable MagusTD bundle (onedir) + a tarball ready to share.
set -euo pipefail

cd "$(dirname "$(readlink -f "$0")")"

PY=".venv/bin/python"
if [ ! -x "$PY" ]; then
    echo "erro: crie o ambiente primeiro: python3 -m venv .venv && .venv/bin/pip install -r requirements-dev.txt" >&2
    exit 1
fi

VERSION="$("$PY" -c 'import magustd; print(magustd.__version__)')"
NAME="MagusTD-$VERSION-linux-x64"

echo "==> selftest headless"
"$PY" -m compileall -q magustd main.py
"$PY" main.py --selftest

echo "==> gerando icone"
"$PY" tools/make_icon.py

echo "==> pyinstaller"
rm -rf build "dist/MagusTD"
"$PY" -m PyInstaller \
    --noconfirm --clean --windowed \
    --name MagusTD \
    --icon assets/icon.png \
    --distpath dist \
    --workpath build \
    --add-data "assets/icon.png:assets" \
    main.py

echo "==> validando binario"
SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy "dist/MagusTD/MagusTD" --selftest

echo "==> empacotando"
tar -C dist -czf "dist/$NAME.tar.gz" MagusTD
(cd dist && sha256sum "$NAME.tar.gz" > "$NAME.tar.gz.sha256")
ls -lh "dist/$NAME.tar.gz"
echo "ok: dist/MagusTD/MagusTD e dist/$NAME.tar.gz (sha256 em dist/$NAME.tar.gz.sha256)"
