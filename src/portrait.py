"""An illustrated sagittal view. All inner contours come from VTL."""

from functools import lru_cache
from io import BytesIO
from PIL import Image, ImageDraw, ImageFont
from fontTools.ttLib import TTFont

from mouth import ROOT

INK = "#17162B"
PAPER = "#FFF9EC"
SKIN = "#FFD295"
SHADE = "#FFAA6D"
RED = "#FF5048"
DARKRED = "#CC293E"
ROSE = "#FF978A"
GOLD = "#FFCE4F"
BLUE = "#3645BD"
PANEL = "#D5E0FF"
MINT = "#9EFFD6"
W, H = 1080, 1350
S = 2


@lru_cache(maxsize=None)
def font_bytes(mono, bold):
    family = "ibm-plex-mono" if mono else "space-grotesk"
    weight = 600 if mono else 700 if bold else 500
    path = (
        ROOT
        / "node_modules/@fontsource"
        / family
        / "files"
        / f"{family}-latin-{weight}-normal.woff"
    )
    font = TTFont(path)
    font.flavor = None
    buf = BytesIO()
    font.save(buf)
    return buf.getvalue()


@lru_cache(maxsize=200)
def font(size, mono=False, bold=True):
    return ImageFont.truetype(BytesIO(font_bytes(mono, bold)), size)


def label(
    draw, x, y, s, size, color=INK, *, mono=False, bold=True, anchor="lm", maxwidth=960
):
    face = font(size, mono, bold)
    while face.getlength(s) > maxwidth and size > 10:
        size -= 1
        face = font(size, mono, bold)
    draw.text((x, y), s, font=face, fill=color, anchor=anchor)


def bez(a, b, c, d):
    return [
        tuple(
            (1 - t) ** 3 * x
            + 3 * t * (1 - t) ** 2 * y
            + 3 * t * t * (1 - t) * z
            + t**3 * w
            for x, y, z, w in zip(a, b, c, d)
        )
        for t in (i / 20 for i in range(21))
    ]


def paths(start, *segments):
    points = [start]
    for s in segments:
        if len(s) == 2:
            points.append(s)
        else:
            points.extend(bez(points[-1], s[:2], s[2:4], s[4:]))
    return points


def portrait(contours, ctrl, area, blink=0):
    canvas = Image.new("RGB", (W * S, 714 * S), BLUE)
    draw = ImageDraw.Draw(canvas)

    def pts(points):
        return [(round(x * S), round(y * S)) for x, y in points]

    def line(points, color=INK, width=6):
        draw.line(pts(points), color, round(width * S), joint="curve")

    def shape(points, fill, border=INK, width=6):
        draw.polygon(pts(points), fill)
        if border:
            line(points + points[:1], border, width)

    def oval(x, y, w, h, fill, border=None, sw=6):
        draw.ellipse(
            ((x - w) * S, (y - h) * S, (x + w) * S, (y + h) * S), fill, border, sw * S
        )

    # VTL centimetres to screen coordinates, without fitting to individual poses.
    u, d, t, e = [[(353 + 51 * x, 286 - 51 * y) for x, y in part] for part in contours]
    ux, uy = u[-1]
    dx, dy = d[-1]
    # Back of head and neck. Half-tone shadow.
    skull = paths(
        (-15, -10),
        (599, -10),
        (601, 44, 630, 80, 634, 101),
        (648, 137, 750, 180, 711, 204),
        (689, 218, 660, 209, 658, 234),
        (658, 249, ux - 10, uy - 43, ux + 6, uy - 26),
        (ux + 23, uy - 10, ux + 16, uy + 1, ux, uy),
        u[-4],
        (590, 317),
        d[-4],
        (dx, dy),
        (dx + 30, dy - 3, dx + 32, dy + 30, dx + 11, dy + 36),
        (dx - 27, dy + 49, dx + 38, dy + 86, dx - 10, dy + 130),
        (dx - 53, dy + 174, 431, dy + 111, 415, dy + 174),
        (389, dy + 259, 460, 703, 487, 732),
        (-10, 732),
    )
    shape(skull, SKIN, INK, 8)
    shape(
        paths(
            (415, dy + 171),
            (404, dy + 190, 410, dy + 219, 410, dy + 240),
            (407, dy + 196, 390, dy + 171, 337, dy + 163),
            (357, dy + 158, 414, dy + 150, 460, dy + 150),
            (434, dy + 153, 425, dy + 154, 415, dy + 171),
        ),
        SHADE,
        None,
    )
    line(
        paths(
            (dx - 10, dy + 130),
            (dx - 53, dy + 174, 431, dy + 111, 415, dy + 174),
            (389, dy + 259, 460, 703, 487, 732),
        ),
        INK,
        8,
    )
    # The actual air column and teeth.
    shape(u + list(reversed(d)), INK, None)
    shape([u[0], d[0], (d[0][0] + 8, 725), (u[0][0] - 8, 725)], INK, None)
    line(u[1:], INK, 6)
    line(d[1:], INK, 6)
    shape(u[21:27], PAPER, INK, 4)
    shape(d[15:22], PAPER, INK, 4)
    # Mucosa, lips and tongue.
    shape(
        paths(
            u[28],
            (u[28][0] + 18, 232, ux - 13, uy - 52, ux + 9, uy - 30),
            (ux + 26, uy - 12, ux + 19, uy + 1, ux, uy),
        )
        + list(reversed(u[28:])),
        RED,
    )
    shape(
        paths(
            d[22],
            (dx - 37, dy + 62, dx - 11, dy + 48, dx + 11, dy + 36),
            (dx + 35, dy + 29, dx + 28, dy - 2, dx, dy),
        )
        + list(reversed(d[22:])),
        RED,
    )
    shape(
        t
        + paths(
            t[-1],
            (
                t[-1][0] - 24,
                t[-1][1] + 50,
                t[0][0] + 24,
                t[0][1] + 11,
                t[0][0],
                t[0][1],
            ),
        ),
        RED,
        INK,
        7,
    )
    line([(x + 5, y + 13) for x, y in t[10:23]], ROSE, 9)
    shape(e, SHADE, INK, 5)
    # Eye, brow, nostril and ear are illustration.
    oval(466, 109, 46, 52, PAPER, INK, 6)
    oval(484, 109, 25, 38, INK)
    oval(491, 94, 6, 7, PAPER)
    if blink:
        z = 54 * (1 - blink)
        draw.rectangle(pts([(414, 54), (520, 109 - z)]), SKIN)
        draw.rectangle(pts([(414, 109 + z), (520, 165)]), SKIN)
        line([(419, 109 + z), (512, 109 + z)], INK, 6)
        line([(419, 109 - z), (512, 109 - z)], INK, 6)
    line(paths((394, 65), (432, 32, 464, 24, 506, 35)), INK, 12)
    line(paths((611, 197), (614, 177, 639, 178, 651, 192)), INK, 6)
    oval(79, 192, 57, 80, SHADE, INK, 7)
    line(
        paths((51, 178), (54, 135, 116, 149, 95, 197), (67, 204, 80, 225, 90, 220)),
        INK,
        6,
    )
    # Enlarged glottal opening. Sampling vocal fold motion at video rate aliases pitch.
    cx, cy = 890, 183
    oval(cx, cy, 102, 102, INK, PAPER, 4)
    opening = max(1, min(50, area * 83))
    for hand in (-1, 1):
        a = hand * opening
        shape(
            paths(
                (cx, cy - 75),
                (
                    cx + hand * 42,
                    cy - 74,
                    cx + hand * 83,
                    cy - 13,
                    cx + hand * 65,
                    cy + 30,
                ),
                (
                    cx + hand * 52,
                    cy + 62,
                    cx + hand * 31,
                    cy + 68,
                    cx + a * 0.8,
                    cy + 66,
                ),
                (cx + a * 1.3, cy + 14, cx + a * 0.7, cy - 23, cx, cy - 75),
            ),
            RED,
            None,
        )
        line(
            paths(
                (cx, cy - 75),
                (cx + a * 0.7, cy - 23, cx + a * 1.3, cy + 14, cx + a * 0.8, cy + 66),
            ),
            PAPER,
            10,
        )
    # Two physical inputs, changing only while the corresponding sound plays.
    for base, frac in [(434, ctrl[19] / 350), (584, ctrl[20] / 15000)]:
        line([(778, base), (1006, base)], "#7984DB", 8)
        line([(778, base), (778 + 228 * frac, base)], MINT, 8)
        oval(778 + 228 * frac, base, 9, 9, MINT)
    # Larynx at base of the tract.
    for s, p in [(1, u[1]), (-1, d[1])]:
        x, y = p
        x -= s * 9
        shape(
            paths(
                (x - 8 * s, y - 20),
                (x + 19 * s, y - 15, x + 14 * s, y - 3, x + 16 * s, y + 6),
                (x + 13 * s, y + 23, x + 12 * s, y + 24, x - 9 * s, y + 27),
            ),
            ROSE,
            INK,
            5,
        )
    canvas = canvas.resize((W, 714), Image.Resampling.LANCZOS)
    draw = ImageDraw.Draw(canvas)
    label(draw, 890, 43, "VOCAL FOLDS", 25, PAPER, anchor="mm", mono=True)
    for top, title, value, unit in [
        (326, "PITCH", ctrl[19], "Hz"),
        (477, "PRESSURE", ctrl[20], "dPa"),
    ]:
        label(draw, 776, top, title, 24, PANEL, mono=True)
        label(draw, 776, top + 57, str(round(value)), 56, PAPER)
        label(draw, 1006, top + 62, unit, 28, PAPER, anchor="rm", mono=True)
    return canvas
