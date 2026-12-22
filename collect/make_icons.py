"""Draw the 한눈증시 app icons into app/ (run once; the PNGs are committed).

Mark "Rising look": a rising price line (up red) is the eyelid, a black dot is the pupil, on a white tile.
The same shapes, as SVG, are the page header mark and the launch screen (svg() below is copied there).
A new picture needs a new file name (V): Chrome only offers installed phones a new icon when its address changes.
"""
import pathlib
from PIL import Image, ImageDraw

APP = pathlib.Path(__file__).resolve().parents[1] / "app"
V = "v2"
UP, INK, TOP, LOW = "#e2352b", "#14161b", (255, 255, 255), (243, 243, 244)
# 512-unit design grid
LINE, LINE_W = [(86, 262), (186, 154), (268, 202), (418, 108)], 50
DOT, DOT_R = (256, 330), 92


def mark(size, scale_in=1.0, round_bg=True, bg=True, mono=None, ss=4):
    S = size * ss
    k = S / 512
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    if bg:
        shade = Image.new("RGBA", (1, S))
        for y in range(S):
            shade.putpixel((0, y), tuple(round(a + (b - a) * y / (S - 1)) for a, b in zip(TOP, LOW)) + (255,))
        shape = Image.new("L", (S, S), 0)
        ImageDraw.Draw(shape).rounded_rectangle([0, 0, S - 1, S - 1], radius=int(S * .22) if round_bg else 0, fill=255)
        im.paste(shade.resize((S, S)), (0, 0), shape)
    d = ImageDraw.Draw(im)
    f = lambda v: (256 + (v - 256) * scale_in) * k             # scale around the centre
    pts, r = [(f(x), f(y)) for x, y in LINE], LINE_W / 2 * scale_in * k
    d.line(pts, fill=mono or UP, width=round(2 * r))
    for x, y in pts:                                           # round ends and corners
        d.ellipse([x - r, y - r, x + r, y + r], fill=mono or UP)
    x, y, r = f(DOT[0]), f(DOT[1]), DOT_R * scale_in * k
    d.ellipse([x - r, y - r, x + r, y + r], fill=mono or INK)
    return im.resize((size, size), Image.LANCZOS)


def svg(tile=True):
    p = " ".join(f"{x} {y}" for x, y in LINE)
    return (f'<svg viewBox="{"0 0 512 512" if tile else "36 32 440 440"}" aria-hidden="true">'
            + ('<rect width="512" height="512" rx="112" fill="#fff"/>' if tile else "")
            + f'<path d="M{p}" fill="none" stroke="{UP}" stroke-width="{LINE_W}" stroke-linecap="round" stroke-linejoin="round"/>'
            + f'<circle cx="{DOT[0]}" cy="{DOT[1]}" r="{DOT_R}" fill="{INK}"/></svg>')


if __name__ == "__main__":
    APP.mkdir(exist_ok=True)
    mark(192).save(APP / f"icon-{V}-192.png")
    mark(512).save(APP / f"icon-{V}-512.png")
    mark(512, .8, round_bg=False).save(APP / f"icon-{V}-maskable-512.png")   # full bleed; art inside the safe circle
    mark(180, .92, round_bg=False).save(APP / f"apple-touch-icon-{V}.png")
    mark(96, 1.12, bg=False, mono="#fff").save(APP / f"badge-{V}-96.png")     # Android status-bar badge: white only
    print("icons ->", APP)
    print(svg())
    print(svg(tile=False))
