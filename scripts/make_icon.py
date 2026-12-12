"""Draw the app icon (the mark from assets/logo/wordmark.svg) as PNG and ICO.

Run: python scripts/make_icon.py  -> assets/icon/trussiology.png and .ico
"""
from pathlib import Path

from PIL import Image, ImageDraw

S = 4  # draw 4x larger, then shrink, for smooth edges
OUT = Path(__file__).resolve().parents[1] / "assets" / "icon"


def mark(size: int = 1024) -> Image.Image:
    k = size * S / 512  # the SVG uses a 512 grid
    img = Image.new("RGBA", (size * S, size * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((0, 0, 512 * k - 1, 512 * k - 1), radius=112 * k, fill="#13855F")
    w = round(26 * k)
    for line in ([(88, 376), (256, 120), (424, 376), (88, 376)],
                 [(256, 120), (256, 376)], [(172, 248), (256, 376), (340, 248)]):
        pts = [(x * k, y * k) for x, y in line]
        d.line(pts, fill="white", width=w, joint="curve")
        for x, y in pts:  # round caps
            d.ellipse((x - w / 2, y - w / 2, x + w / 2, y + w / 2), fill="white")
    return img.resize((size, size), Image.LANCZOS)


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    big = mark(256)
    big.save(OUT / "trussiology.png")
    mark(28).save(OUT / "trussiology-28.png")  # title bar
    big.save(OUT / "trussiology.ico", sizes=[(16, 16), (24, 24), (32, 32), (48, 48),
                                             (64, 64), (128, 128), (256, 256)])
    print("wrote", OUT)
