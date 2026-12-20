"""Draw the 모닝맵 app icons into app/ (run once; the PNGs are committed).

Same mark as the page header: a dark tile holding a 2x2 mini heatmap (up red, flat grey, down blue).
"""
import pathlib
from PIL import Image, ImageDraw

APP = pathlib.Path(__file__).resolve().parents[1] / "app"
INK, UP, FLAT, DN = "#101318", "#e03131", "#868e96", "#1971c2"


def mark(size, inner, round_bg=True, bg=INK, cols=(UP, FLAT, FLAT, DN), scale=4):
    S = size * scale
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    if bg:
        d.rounded_rectangle([0, 0, S - 1, S - 1], radius=int(S * .22) if round_bg else 0, fill=bg)
    box, gap = S * inner, S * inner * .07
    x0 = y0 = (S - box) / 2
    cell = (box - gap) / 2
    for i, c in enumerate(cols):
        x, y = x0 + (i % 2) * (cell + gap), y0 + (i // 2) * (cell + gap)
        d.rounded_rectangle([x, y, x + cell, y + cell], radius=cell * .16, fill=c)
    return im.resize((size, size), Image.LANCZOS)


APP.mkdir(exist_ok=True)
mark(192, .58).save(APP / "icon-192.png")
mark(512, .58).save(APP / "icon-512.png")
mark(512, .46, round_bg=False).save(APP / "icon-maskable-512.png")   # full bleed; mark inside the safe circle
mark(180, .58, round_bg=False).save(APP / "apple-touch-icon.png")
mark(96, .78, bg=None, cols=("#fff",) * 4).save(APP / "badge-96.png")  # Android status-bar badge: white only
print("icons ->", APP)
