#!/usr/bin/env bash
set -euo pipefail

# ── install-patches.sh ──────────────────────────────────────────────────────
# Copies all .lua files from the repo root into the local KOReader patches
# directory. Prompts before deleting files already present in the destination
# that are NOT in this repo (orphan cleanup). Optionally launches KOReader.
# ─────────────────────────────────────────────────────────────────────────────

DEST="$HOME/.config/koreader/patches"
SRC_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

# ── Kill KOReader if running ────────────────────────────────────────────────
if pgrep koreader >/dev/null 2>&1; then
  echo "KOReader is running — closing it..."
  pkill koreader 2>/dev/null || true
  sleep 1
fi

# ── Find .lua files in repo root (non-recursive) ───────────────────────────
shopt -s nullglob
lua_files=("$SRC_DIR"/*.lua)
shopt -u nullglob

if [ ${#lua_files[@]} -eq 0 ]; then
  echo "No .lua files found in $SRC_DIR"
  exit 1
fi

# ── Create destination if missing ──────────────────────────────────────────
mkdir -p "$DEST"

# ── Copy each file, tracking new vs replaced ───────────────────────────────
copied=()
replaced=()
for src in "${lua_files[@]}"; do
  name="$(basename "$src")"
  if [ -f "$DEST/$name" ]; then
    replaced+=("$name")
  else
    copied+=("$name")
  fi
  cp "$src" "$DEST/$name"
done

# ── Summary ────────────────────────────────────────────────────────────────
echo ""
echo "Installed ${#lua_files[@]} patch(es) to $DEST:"
for name in "${copied[@]+"${copied[@]}"}"; do
  echo "  + $name (new)"
done
for name in "${replaced[@]+"${replaced[@]}"}"; do
  echo "  ~ $name (replaced)"
done

# ── Orphan cleanup ─────────────────────────────────────────────────────────
shopt -s nullglob
dest_files=("$DEST"/*.lua)
shopt -u nullglob

orphan_names=()
for dest_file in "${dest_files[@]}"; do
  name="$(basename "$dest_file")"
  found=false
  for src in "${lua_files[@]}"; do
    if [ "$(basename "$src")" = "$name" ]; then
      found=true
      break
    fi
  done
  if ! $found; then
    orphan_names+=("$name")
  fi
done

if [ ${#orphan_names[@]} -gt 0 ]; then
  echo ""
  echo "Files in destination not present in repo:"
  for name in "${orphan_names[@]}"; do
    echo "  - $name"
  done
  read -rp "Delete these files? [y/N] " answer
  if [[ "$answer" =~ ^[Yy]$ ]]; then
    for name in "${orphan_names[@]}"; do
      rm "$DEST/$name"
      echo "  Deleted $name"
    done
  else
    echo "  Kept."
  fi
fi

echo ""
echo "Done. Restart KOReader to load the patches."

# ── Optionally launch KOReader ─────────────────────────────────────────────
read -rp "Open KOReader now? [Y/n] " answer
if [[ "$answer" =~ ^[Nn]$ ]]; then
  echo "KOReader not launched."
else
  echo "Launching KOReader..."
  koreader
fi
