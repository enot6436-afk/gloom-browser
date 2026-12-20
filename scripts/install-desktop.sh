#!/usr/bin/env bash
# Install (or remove) Gloom's freedesktop launcher for the current user.
#
#   scripts/install-desktop.sh            install launcher + icons
#   scripts/install-desktop.sh --uninstall remove them
#
# The launcher points at this checkout's .venv/bin/gloom when present,
# otherwise at `gloom` found on PATH. Nothing is copied into system dirs.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DATA_HOME="${XDG_DATA_HOME:-$HOME/.local/share}"
APPS_DIR="$DATA_HOME/applications"
ICONS_DIR="$DATA_HOME/icons/hicolor"
DESKTOP_FILE="$APPS_DIR/gloom.desktop"

refresh_caches() {
  if command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database "$APPS_DIR" >/dev/null 2>&1 || true
  fi
  if command -v gtk-update-icon-cache >/dev/null 2>&1; then
    gtk-update-icon-cache -q -t "$ICONS_DIR" >/dev/null 2>&1 || true
  fi
}

if [[ "${1:-}" == "--uninstall" ]]; then
  rm -f "$DESKTOP_FILE"
  for size in 32 48 64 128 256; do
    rm -f "$ICONS_DIR/${size}x${size}/apps/gloom.png"
  done
  refresh_caches
  echo "Removed Gloom desktop launcher and icons."
  exit 0
fi

if [[ -x "$ROOT/.venv/bin/gloom" ]]; then
  EXEC_CMD="$ROOT/.venv/bin/gloom"
elif command -v gloom >/dev/null 2>&1; then
  EXEC_CMD="$(command -v gloom)"
else
  echo "Gloom entry point not found." >&2
  echo "Install it first:  pip install -e '$ROOT'   (or pipx install '$ROOT')" >&2
  exit 1
fi
# Quote the executable for the desktop Exec key (paths may contain spaces).
EXEC_QUOTED="\"${EXEC_CMD//\"/\\\"}\""

mkdir -p "$APPS_DIR"
for size in 32 48 64 128 256; do
  src="$ROOT/packaging/icons/hicolor/${size}x${size}/apps/gloom.png"
  dst_dir="$ICONS_DIR/${size}x${size}/apps"
  mkdir -p "$dst_dir"
  cp -f "$src" "$dst_dir/gloom.png"
done

python3 - "$ROOT/packaging/gloom.desktop" "$DESKTOP_FILE" "$EXEC_QUOTED" <<'PY'
import sys
from pathlib import Path
src, dst, exe = sys.argv[1:4]
text = Path(src).read_text(encoding="utf-8").replace("@EXEC@", exe)
Path(dst).write_text(text, encoding="utf-8")
PY

refresh_caches
echo "Installed $DESKTOP_FILE"
echo "Launch 'Gloom' from your desktop's application menu, or run: $EXEC_CMD"
