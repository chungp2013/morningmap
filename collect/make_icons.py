"""Draw the 모닝맵 app icons into app/ (run once; the PNGs are committed).

Mark: a sun rising (morning) over a small heatmap (map) - up red, down blue - on a dark tile.
The same shapes, as SVG, are the page header mark and the launch screen (ICON_SVG below is copied there).
"""
import pathlib
from PIL import Image, ImageDraw

APP = pathlib.Path(__file__).resolve().parents[1] / "app"
INK, SUN = "#101318", "#fcc419"
# 512-unit design grid: sun half-disc, then four heatmap tiles (x, y, w, h, colour)
SUN_C, SUN_R = (256, 190), 70
TILES = [(96, 202, 150, 190, "#e03131"), (258, 202, 158, 100, "#1971c2"),
         (258, 314, 70, 78, "#ff8787"), (340, 314, 76, 78, "#74c0fc")]
TILE_R = 18


def mark(size, scale_in=1.12, round_bg=True, bg=INK, mono=None, ss=4):
    S = size * ss
    k = S / 512
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    if bg:
        d.rounded_rectangle([0, 0, S - 1, S - 1], radius=int(S * .22) if round_bg else 0, fill=bg)
    f = lambda v, c=256: (c + (v - c) * scale_in) * k          # scale around the centre
    cx, cy = SUN_C
    r = SUN_R * scale_in * k
    d.pieslice([f(cx) - r, f(cy) - r, f(cx) + r, f(cy) + r], 180, 360, fill=mono or SUN)
    for x, y, w, h, c in TILES:
        d.rounded_rectangle([f(x), f(y), f(x + w), f(y + h)], radius=TILE_R * scale_in * k, fill=mono or c)
    return im.resize((size, size), Image.LANCZOS)


def svg(bg=True):
    p = [f'<rect width="512" height="512" rx="112" fill="{INK}"/>'] if bg else []
    p.append('<g transform="translate(256 256) scale(1.12) translate(-256 -256)">')
    cx, cy = SUN_C
    p.append(f'<path d="M{cx - SUN_R} {cy}a{SUN_R} {SUN_R} 0 0 1 {2 * SUN_R} 0z" fill="{SUN}"/>')
    p += [f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{TILE_R}" fill="{c}"/>' for x, y, w, h, c in TILES]
    p.append("</g>")
    return '<svg viewBox="0 0 512 512" aria-hidden="true">' + "".join(p) + "</svg>"


if __name__ == "__main__":
    APP.mkdir(exist_ok=True)
    mark(192).save(APP / "icon-192.png")
    mark(512).save(APP / "icon-512.png")
    mark(512, .9, round_bg=False).save(APP / "icon-maskable-512.png")   # full bleed; art inside the safe circle
    mark(180, round_bg=False).save(APP / "apple-touch-icon.png")
    mark(96, 1.3, bg=None, mono="#fff").save(APP / "badge-96.png")      # Android status-bar badge: white only
    print("icons ->", APP)
    print(svg())
