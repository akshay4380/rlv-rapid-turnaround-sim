#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

python -m src.cli export-demo --runs 200 --flights 30 --out demo/data --assets-out assets

mkdir -p assets/demo_frames
python - <<'PY'
from pathlib import Path
from PIL import Image

root = Path("assets")
files = [
    root / "flight-envelope.png",
    root / "landing-dispersion.png",
    root / "turnaround-gantt.png",
    root / "cost-sensitivity.png",
]
frames = root / "demo_frames"
for index, source in enumerate(files, start=1):
    if source.exists():
        image = Image.open(source).convert("RGB")
        image.save(frames / f"frame-{index:02d}.png")
PY

if command -v ffmpeg >/dev/null 2>&1; then
  ffmpeg -hide_banner -loglevel error -y -framerate 1 \
    -i assets/demo_frames/frame-%02d.png \
    -vf "scale=1280:-2:flags=lanczos" \
    -t 12 -loop 0 assets/demo.mp4
  echo "Rendered assets/demo.mp4"
elif command -v playwright >/dev/null 2>&1; then
  echo "ffmpeg is unavailable; Playwright is available. Open demo/index.html and capture manually:"
  echo "  npx playwright screenshot --browser chromium file://$ROOT/demo/index.html assets/demo.png"
else
  echo "Fallback: ffmpeg and Playwright were unavailable."
  echo "PNG frames remain in assets/demo_frames/. Combine them with an installed recorder:"
  echo "  ffmpeg -framerate 1 -i assets/demo_frames/frame-%02d.png assets/demo.mp4"
fi
