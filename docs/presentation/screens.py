"""Cuts the deck's screen images from docs/media (real synthetic simulator captures). Run: uv run --with pillow python screens.py
Each is saved as a JPEG no wider than it renders on a 1920-px-wide slide (144 px per inch), quality 88 with no chroma
subsampling so small text stays sharp. scoring-flow.jpg is a 2x capture of the landing page's "How a call is scored"
figure (local server, no codes), saved the same way at 1600 px."""

from pathlib import Path

from PIL import Image

MEDIA = Path(__file__).resolve().parents[1] / "media"
OUT = Path(__file__).resolve().parent / "screens"


def cut(src, box, name, inches, frame=None, scale=1):
    im = Image.open(MEDIA / src)
    if frame is not None:
        im.seek(frame)  # practice-call.webp: frame 45 has the address pin gray, frame 50 green, same call
    im = im.convert("RGB").crop(box)
    if scale != 1:
        im = im.resize((im.width * scale, im.height * scale), Image.LANCZOS)
    px = min(round(inches * 144), 1600)  # inches: the width deck.json gives the image
    if im.width > px:
        im = im.resize((px, round(im.height * px / im.width)), Image.LANCZOS)
    im.save(OUT / name, "JPEG", quality=88, subsampling=0, optimize=True, progressive=True)


cut("console.webp", (433, 291, 1500, 738), "console-gray-pin.jpg", 6.6)
cut("practice-call.webp", (683, 178, 900, 300), "clock-green-pin.jpg", 4.6, frame=50, scale=2)
cut("report.webp", (75, 140, 1515, 745), "report-result.jpg", 6.9)
cut("report-citations.webp", (95, 225, 772, 465), "report-cited-line.jpg", 4.55)
