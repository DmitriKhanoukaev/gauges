"""Generates the artwork of the package and of the demo (dev tool).

    pip install resvg-py fonttools
    python tools/make_art.py

Writes:
    kivy_garden/gauges/data/dial.png, needle.png    the default NeedleGauge
    examples/gauge_demo/images/speed_dial.png       0..220 km/h, 270 degrees
    examples/gauge_demo/images/rpm_dial.png         0..8 x1000 rpm, 270 degrees
    examples/gauge_demo/images/photo_needle.png     needle of coolant_photo_dial.png (below)
    examples/gauge_demo/images/counter_*.png        mechanical counter tapes and decimal point
    examples/gauge_demo/images/matrix_counter_*.png original green terminal counter artwork

Every round dial here sweeps 270 degrees clockwise from the lower left, so the
needle needs ``zero_angle=135`` and ``degrees_per_unit=270 / (max - min)``.
The needle image is as large as the dial with the pivot in its centre.
Text is converted to paths with Kivy's bundled Roboto Bold, so the result does
not depend on installed fonts.

coolant_photo_dial.png is a 270 x 270 photo of a real coolant gauge (not made
here). Its pivot is hidden under the dark cover, 63.4 px below the centre of
the image: ``pivot_offset=(0.002, -0.235)``. The ticks (40..120) are 104 px from
the pivot, at 0.853 degrees per unit, so ``zero_angle=69.8``. photo_needle.png
is drawn at twice that size (540 x 540): it starts under the edge of the cover
and its tip reaches into the ticks.
"""
import importlib.util
import math
import os

import resvg_py
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
DATA = os.path.join(ROOT, 'kivy_garden', 'gauges', 'data')
DEMO = os.path.join(ROOT, 'examples', 'gauge_demo', 'images')

FACE = '#15171a'
BEZEL = '#5b6068'
WHITE = '#f2f2f2'
GREY = '#9aa0a6'
AMBER = '#ffb000'
GREEN = '#2fbf4a'
RED = '#e5322d'

SIZE = 320
SWEEP = 270
START = -135  # degrees clockwise from the top, where the scale begins


def _font():
    kivy_dir = os.path.dirname(importlib.util.find_spec('kivy').origin)
    return TTFont(os.path.join(kivy_dir, 'data', 'fonts', 'Roboto-Bold.ttf'))


FONT = _font()
GLYPHS = FONT.getGlyphSet()
CMAP = FONT.getBestCmap()
UNITS = FONT['head'].unitsPerEm
CAP_HEIGHT = FONT['OS/2'].sCapHeight


def f(v):
    return f'{v:.2f}'.rstrip('0').rstrip('.')


def text(value, cx, cy, size, fill):
    """Text as a path, centred on (cx, cy)."""
    scale = size / UNITS
    names = [CMAP[ord(ch)] for ch in value]
    width = sum(FONT['hmtx'][n][0] for n in names) * scale
    x = cx - width / 2
    baseline = cy + CAP_HEIGHT * scale / 2
    pen = SVGPathPen(GLYPHS, ntos=f)
    for n in names:
        GLYPHS[n].draw(TransformPen(pen, (scale, 0, 0, -scale, x, baseline)))
        x += FONT['hmtx'][n][0] * scale
    return f'<path d="{pen.getCommands()}" fill="{fill}"/>'


def svg(body, size=SIZE):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{size}" '
            f'height="{size}" viewBox="0 0 {size} {size}">{body}</svg>')


def polar(angle, r, c=SIZE / 2):
    a = math.radians(angle)
    return c + r * math.sin(a), c - r * math.cos(a)


def tick(angle, r1, r2, width, color):
    (x1, y1), (x2, y2) = polar(angle, r1), polar(angle, r2)
    return (f'<line x1="{f(x1)}" y1="{f(y1)}" x2="{f(x2)}" y2="{f(y2)}" '
            f'stroke="{color}" stroke-width="{f(width)}"/>')


def arc(a1, a2, r, width, color):
    (x1, y1), (x2, y2) = polar(a1, r), polar(a2, r)
    large = 1 if a2 - a1 > 180 else 0
    return (f'<path d="M {f(x1)} {f(y1)} A {f(r)} {f(r)} 0 {large} 1 '
            f'{f(x2)} {f(y2)}" fill="none" stroke="{color}" '
            f'stroke-width="{f(width)}"/>')


def round_dial(lo, hi, major, minor, title, bands=(), labels=None, font=24):
    """A round dial: bezel, face, colour bands, ticks, numbers and a title."""
    c = SIZE / 2

    def angle(v):
        return START + SWEEP * (v - lo) / (hi - lo)

    parts = [f'<circle cx="{c}" cy="{c}" r="{c - 2}" fill="{BEZEL}"/>',
             f'<circle cx="{c}" cy="{c}" r="{c - 10}" fill="{FACE}"/>']
    for b0, b1, color in bands:
        parts.append(arc(angle(b0), angle(b1), c - 26, 10, color))
    count = round((hi - lo) / minor)
    for k in range(count + 1):
        v = lo + k * minor
        is_major = abs((v - lo) / major - round((v - lo) / major)) < 1e-6
        length, width = (22, 4) if is_major else (11, 2)
        parts.append(tick(angle(v), c - 16, c - 16 - length, width, WHITE))
        if is_major:
            x, y = polar(angle(v), c - 46 - font)
            label = (labels or {}).get(v, f'{v:g}')
            parts.append(text(label, x, y, font, WHITE))
    parts.append(text(title, c, c + 70, 18, GREY))
    return svg(''.join(parts))


def needle():
    """A needle pointing up from the centre, with a hub."""
    c = SIZE / 2
    tip, tail, half = c - 22, 26, 5
    points = [(c, c - tip), (c + half, c), (c + 3, c + tail),
              (c - 3, c + tail), (c - half, c)]
    pts = ' '.join(f'{f(x)},{f(y)}' for x, y in points)
    return svg(f'<polygon points="{pts}" fill="{AMBER}"/>'
               f'<circle cx="{c}" cy="{c}" r="13" fill="{BEZEL}"/>'
               f'<circle cx="{c}" cy="{c}" r="6" fill="{FACE}"/>')


def photo_needle(side=540, start=86, tip=208, base=6, end=3):
    """A slim white needle for the photo dial: from `start` to `tip` above the
    centre (in pixels of a `side` x `side` image), with a soft shadow."""
    c = side / 2
    points = [(c - base, c - start), (c + base, c - start), (c + end, c - tip + end),
              (c, c - tip), (c - end, c - tip + end)]
    pts = ' '.join(f'{f(x)},{f(y)}' for x, y in points)
    return svg('<defs><filter id="s" x="-50%" y="-10%" width="200%" height="120%">'
               '<feGaussianBlur stdDeviation="3"/></filter></defs>'
               f'<polygon points="{pts}" fill="#000" opacity="0.55" filter="url(#s)" '
               f'transform="translate(2 3)"/>'
               f'<polygon points="{pts}" fill="#f4f1ea" stroke="#9c9a94" stroke-width="1"/>',
               size=side)


def write(folder, name, content):
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, name)
    png = resvg_py.svg_to_bytes(svg_string=content)
    with open(path, 'wb') as out:
        out.write(bytes(png))
    print('wrote', os.path.relpath(path, ROOT))


def write_counter_art():
    for name, colour in (('counter_digits.png', '#343947'),
                         ('counter_fraction.png', '#bd4828')):
        rows = ''.join(
            f'<g transform="translate(0 {digit * 100})">'
            f'<rect width="64" height="100" fill="{colour}"/>'
            f'{text(str(digit), 32, 50, 62, "#fff3d4")}'
            '<rect width="64" height="100" fill="url(#shadow)"/></g>'
            for digit in range(10)
        )
        write(DEMO, name, (
            '<svg xmlns="http://www.w3.org/2000/svg" width="64" height="1000">'
            '<defs><linearGradient id="shadow" x2="0" y2="1">'
            '<stop stop-opacity=".85"/><stop offset=".35" stop-opacity="0"/>'
            '<stop offset=".65" stop-opacity="0"/>'
            '<stop offset="1" stop-opacity=".85"/></linearGradient></defs>'
            f'{rows}</svg>'
        ))
    write(DEMO, 'counter_point.png', (
        '<svg xmlns="http://www.w3.org/2000/svg" width="20" height="100">'
        '<circle cx="10" cy="82" r="5" fill="#fff3d4"/></svg>'
    ))


def write_matrix_counter_art():
    green = '#8dffae'
    rain = ''.join(
        f'<g opacity="{0.14 + ((column + 2 * row) % 5) * 0.075}">'
        + text("01:/<>+"[(column * 11 + row * 5) % 7], 31 + column * 15,
               69 + row * 14 + (column * 7) % 11, 12, "#4fdc74")
        + '</g>'
        for column in range(31) for row in range(13)
    )
    write(DEMO, 'matrix_counter_panel.png', (
        '<svg xmlns="http://www.w3.org/2000/svg" width="512" height="320">'
        '<path d="M22 4H490L508 22V298L490 316H22L4 298V22Z" '
        'fill="#07140e" stroke="#28603e" stroke-width="4"/>'
        '<rect x="17" y="51" width="478" height="218" rx="6" '
        'fill="#03120a" stroke="#1b4c32" stroke-width="2"/>'
        f'{rain}'
        '<path d="M23 104V75L39 59H85 M489 104V75L473 59H427 '
        'M23 215V245L39 261H85 M489 215V245L473 261H427" '
        'fill="none" stroke="#4fe783" stroke-width="3"/>'
        '<circle cx="37" cy="29" r="6" fill="#58ff83"/>'
        f'{text("MATRIX // COUNTER", 256, 30, 21, green)}'
        f'{text("SYSTEM ONLINE", 256, 292, 15, "#57c77f")}'
        '</svg>'
    ))
    rows = ''.join(
        f'<g transform="translate(0 {digit * 100})">'
        '<rect x="1" y="1" width="62" height="98" rx="5" fill="#04120a" '
        'fill-opacity=".54" stroke="#42de77" stroke-opacity=".62"/>'
        f'<g filter="url(#glow)">{text(str(digit), 32, 50, 64, "#43ff76")}</g>'
        f'{text(str(digit), 32, 50, 64, green)}'
        '<path d="M4 8H60M4 92H60" stroke="#4eff8c" stroke-opacity=".32"/>'
        '</g>'
        for digit in range(10)
    )
    write(DEMO, 'matrix_counter_tape.png', (
        '<svg xmlns="http://www.w3.org/2000/svg" width="64" height="1000">'
        '<defs><filter id="glow" x="-60%" y="-40%" width="220%" height="180%">'
        '<feGaussianBlur stdDeviation="3"/></filter></defs>'
        f'{rows}</svg>'
    ))
    write(DEMO, 'matrix_counter_point.png', (
        '<svg xmlns="http://www.w3.org/2000/svg" width="20" height="100">'
        '<circle cx="10" cy="82" r="8" fill="#43ff76" opacity=".32"/>'
        '<circle cx="10" cy="82" r="4" fill="#8dffae"/></svg>'
    ))


if __name__ == '__main__':
    write(DATA, 'dial.png', round_dial(0, 100, 10, 2, '%',
                                       bands=((80, 100, RED),)))
    write(DATA, 'needle.png', needle())
    write(DEMO, 'speed_dial.png', round_dial(
        0, 220, 20, 5, 'km/h', bands=((0, 50, GREEN), (180, 220, RED)),
        font=18))
    write(DEMO, 'photo_needle.png', photo_needle())
    write(DEMO, 'rpm_dial.png', round_dial(
        0, 8, 1, 0.25, 'x1000 rpm', bands=((6.5, 8, RED),)))
    write_counter_art()
    write_matrix_counter_art()
