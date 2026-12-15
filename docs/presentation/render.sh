#!/bin/sh
# Renders each slide of deck.json to a PNG with macOS Quick Look (no LibreOffice needed).
# Usage: sh render.sh OUT_DIR    -> OUT_DIR/slide-01.png ...
set -e
cd "$(dirname "$0")"
out=${1:?usage: sh render.sh OUT_DIR}
mkdir -p "$out"
n=$(node -e 'console.log(require("./deck.json").slides.length)')
i=1
while [ "$i" -le "$n" ]; do
  f=$(printf 'slide-%02d' "$i")
  node build_deck.js deck.json "$out/$f.pptx" --only "$i" >/dev/null
  qlmanage -t -s 1600 -o "$out" "$out/$f.pptx" >/dev/null 2>&1
  mv "$out/$f.pptx.png" "$out/$f.png" && rm "$out/$f.pptx"
  i=$((i + 1))
done
echo "rendered $n slides to $out"
