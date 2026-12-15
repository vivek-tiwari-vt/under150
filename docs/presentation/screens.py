"""Cuts the deck's screen images from docs/media (real synthetic simulator captures). Run: uv run --with pillow python screens.py
scoring-flow.png is a 2x capture of the landing page's "How a call is scored" figure, made the same way (local server, no codes)."""

from pathlib import Path
from PIL import Image

MEDIA = Path(__file__).resolve().parents[1] / "media"
OUT = Path(__file__).resolve().parent / "screens"


def cut(src, box, name, frame=None, scale=1):
    im = Image.open(MEDIA / src)
    if frame is not None:
        im.seek(frame)  # practice-call.webp: frame 45 has the address pin gray, frame 50 green, same call
    im = im.convert("RGB").crop(box)
    if scale != 1:
        im = im.resize((im.width * scale, im.height * scale), Image.LANCZOS)
    im.save(OUT / name, optimize=True)


cut("console.webp", (433, 291, 1500, 738), "console-gray-pin.png")
cut("practice-call.webp", (683, 178, 900, 300), "clock-green-pin.png", frame=50, scale=2)
cut("report.webp", (75, 140, 1515, 745), "report-result.png")
cut("report-citations.webp", (95, 225, 772, 465), "report-cited-line.png")
