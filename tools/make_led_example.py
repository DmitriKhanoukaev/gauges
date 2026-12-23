"""Draw the example LED gauges made of pictures, and their previews. Dev tool, Pillow only.

    python tools/make_led_example.py [preview folder]

1. A rev gauge (examples/gauge_demo/images/led_rpm_*.png and led_rpm.json): 30 blades on an arc, a
   red alert triangle and a green OK ring.
2. A kit (examples/led_l_gauge/): a rev gauge in three quarters of a rectangle, the bottom right
   quarter left free for another gauge. Every picture such a gauge needs (face, map, lit, off,
   touch) and its description (gauge.json); its README.md explains them.

The previews of both go into the preview folder (default: led_preview/), made by
tools/led_pictures.py, which also checks your own pictures. The contract: doc/led-pictures.md.
"""

import json
import math
import os
import shutil
import sys

from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import led_pictures  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
IMAGES = os.path.join(ROOT, 'examples', 'gauge_demo', 'images')
KIT = os.path.join(ROOT, 'examples', 'led_l_gauge')


def _lerp(a, b, t):
    t = min(max(t, 0.0), 1.0)
    return tuple(round(x + (y - x) * t) for x, y in zip(a, b))


def _with_glow(layer, radius=5, strength=1.6):
    """The layer with a soft glow of its own colours around it."""
    glow = layer.filter(ImageFilter.GaussianBlur(radius))
    r, g, b, a = glow.split()
    glow = Image.merge('RGBA', (r, g, b, a.point(lambda v: min(255, int(v * strength)))))
    return Image.alpha_composite(glow, layer)


def _save(image, folder, name):
    path = os.path.join(folder, name)
    image.save(path)
    print('wrote', os.path.relpath(path, ROOT))


def _save_json(data, folder, name):
    path = os.path.join(folder, name)
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=2)
        f.write('\n')
    print('wrote', os.path.relpath(path, ROOT))


# --- 1. the rev gauge on an arc ------------------------------------------------------------------

SIZE = 400  # pixels for a design box of 100 x 100
CENTER = (200, 200)  # pixels, y down as in an image editor
START, END, COUNT = -135, 105, 30
RPM_GAUGE = {
    'design_size': [100, 100],
    'min_value': 0,
    'max_value': 8000,
    'pictures': {
        'map': 'led_rpm_map.png',
        'lit': 'led_rpm_lit.png',
        'off': 'led_rpm_off.png',
        'bleed': 6,
    },
    'chains': [
        {
            'name': 'rpm',
            'key': [255, 255, 255],
            'count': COUNT,
            'mode': 'fill',
            'order': {'by': 'angle', 'center': [50, 50], 'start_angle': -135},
        },
        {'name': 'alert', 'key': [255, 0, 0], 'on': [6500, None]},
        {'name': 'ok', 'key': [0, 255, 0], 'on': [None, 6500]},
    ],
}
RPM_KEYS = {chain['name']: tuple(chain['key']) for chain in RPM_GAUGE['chains']}


def _polar(angle, radius):
    a = math.radians(angle)
    return (CENTER[0] + radius * math.sin(a), CENTER[1] - radius * math.cos(a))


def rpm_segments():
    """Slanted blades that get longer along the arc, every fifth one longer still."""
    shapes = []
    step = (END - START) / COUNT
    for i in range(COUNT):
        a0, a1 = START + (i + 0.18) * step, START + (i + 0.82) * step
        inner = 118
        outer = 150 + 40 * i / (COUNT - 1) + (12 if i % 5 == 4 else 0)
        skew = 3.5  # the outer edge is turned forward: a blade, not a wedge
        shapes.append(
            [
                _polar(a0, inner),
                _polar(a0 + skew, outer),
                _polar(a1 + skew, outer),
                _polar(a1, inner),
            ]
        )
    return shapes


def alert_shape():
    cx, cy, r = 244, 330, 26
    return [(cx, cy - r), (cx + r * 1.05, cy + r * 0.75), (cx - r * 1.05, cy + r * 0.75)]


def _draw_ring(draw, fill, hole=(0, 0, 0, 0)):
    cx, cy, r, ri = 156, 333, 22, 11
    draw.ellipse((cx - r, cy - r, cx + r, cy + r), fill=fill)
    draw.ellipse((cx - ri, cy - ri, cx + ri, cy + ri), fill=hole)


def rpm_colour(i):
    green, yellow, red = (40, 255, 90), (255, 220, 40), (255, 50, 40)
    t = i / (COUNT - 1)
    return _lerp(green, yellow, t / 0.7) if t < 0.7 else _lerp(yellow, red, (t - 0.7) / 0.3)


def rpm_pictures():
    size = (SIZE, SIZE)
    mapping = Image.new('RGBA', size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(mapping)
    for shape in rpm_segments():
        draw.polygon(shape, fill=RPM_KEYS['rpm'] + (255,))
    draw.polygon(alert_shape(), fill=RPM_KEYS['alert'] + (255,))
    _draw_ring(draw, RPM_KEYS['ok'] + (255,))

    layer = Image.new('RGBA', size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    for i, shape in enumerate(rpm_segments()):
        draw.polygon(shape, fill=rpm_colour(i) + (255,))
        cx, cy = sum(p[0] for p in shape) / 4, sum(p[1] for p in shape) / 4
        core = [(x * 0.85 + cx * 0.15, y * 0.85 + cy * 0.15) for x, y in shape]
        draw.polygon(core, fill=_lerp(rpm_colour(i), (255, 255, 255), 0.35) + (255,))
    draw.polygon(alert_shape(), fill=(255, 45, 35, 255))
    _draw_ring(draw, (50, 255, 100, 255))
    lit = _with_glow(layer)

    off = Image.new('RGBA', size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(off)
    for i, shape in enumerate(rpm_segments()):
        draw.polygon(
            shape,
            fill=_lerp(rpm_colour(i), (0, 0, 0), 0.8) + (255,),
            outline=_lerp(rpm_colour(i), (0, 0, 0), 0.55) + (255,),
        )
    draw.polygon(alert_shape(), fill=(60, 14, 12, 255), outline=(110, 30, 25, 255))
    _draw_ring(draw, (14, 55, 24, 255))
    return {'map': mapping, 'lit': lit, 'off': off}


# --- 2. the kit: a rev gauge in three quarters of a rectangle ------------------------------------

L_SIZE = (800, 400)  # pixels for a design box of 200 x 100: 4 px per unit, quarters of 400 x 200
FREE = (400, 200)  # the free quarter starts here (pixels) and runs to the bottom right corner
GAP = 6  # pixels between the gauge and the free quarter
LEVELS = 32  # 250 rpm each: 8 up the left side, 24 along the top
GREEN, AMBER, RED = (60, 255, 160), (255, 190, 40), (255, 60, 40)
FACE, BEZEL, INK = (12, 16, 14, 255), (52, 64, 58, 255), (128, 146, 138, 255)
L_GAUGE = {
    'design_size': [200, 100],
    'min_value': 0,
    'max_value': 8000,
    'face_image': 'face.png',
    'touch_image': 'touch.png',
    'pictures': {'map': 'map.png', 'lit': 'lit.png', 'off': 'off.png', 'bleed': 5},
    'chains': [
        {
            'name': 'rpm',
            'key': [255, 255, 255],
            'count': LEVELS,
            'mode': 'fill',
            'order': {'by': 'path', 'points': [[14, 0], [14, 80], [200, 80]]},
        },
        {'name': 'shift', 'key': [255, 0, 0], 'on': [7000, None]},
        {'name': 'oil', 'key': [255, 0, 255], 'when': 'oil_warning'},
    ],
    'label_color': [0.24, 1, 0.63, 1],
    'off_opacity': 0.12,
    'digits': {'count': 4, 'box': [32, 16, 58, 24], 'slant': 0.08},
    'texts': [{'text': 'RPM', 'pos': [61, 8], 'font_size': 6, 'color': [0.5, 0.57, 0.54, 1]}],
}
L_KEYS = {chain['name']: tuple(chain['key']) for chain in L_GAUGE['chains']}


def level_boxes():
    """Pixel rectangles (y down) of the 32 levels: 8 bars up the left side, from the bottom, then
    24 along the top, left to right, getting taller."""
    boxes = []
    for i in range(8):
        bottom = 378 - i * 30
        boxes.append((26, bottom - 21, 86, bottom))
    for i in range(24):
        left = 104 + i * 27.7
        height = 34 + i * 1.6
        boxes.append((left, 104 - height, left + 20, 104))
    return boxes


def level_colour(i):
    threshold = (i + 0.5) * 8000 / LEVELS
    return GREEN if threshold < 5000 else AMBER if threshold < 6500 else RED


SHIFT_BOX = (596, 132, 772, 178)
OIL = (532, 155, 22)


def gauge_area():
    """The shape of the gauge: the whole rectangle with rounded corners, without the free quarter
    (and a gap to it, with a rounded inner corner)."""
    area = Image.new('L', L_SIZE, 0)
    draw = ImageDraw.Draw(area)
    draw.rounded_rectangle((0, 0, L_SIZE[0] - 1, L_SIZE[1] - 1), radius=28, fill=255)
    draw.rounded_rectangle(
        (FREE[0] - GAP, FREE[1] - GAP, L_SIZE[0] + 40, L_SIZE[1] + 40), radius=22, fill=0
    )
    return area


def l_face():
    """The panel under the LEDs: the gauge's shape, a bezel, the scale numbers and a legend."""
    area = gauge_area()
    face = Image.new('RGBA', L_SIZE, (0, 0, 0, 0))
    face.paste(Image.new('RGBA', L_SIZE, BEZEL), (0, 0), area)
    # The bezel: the area shrunk by 5 px. Padded first, so the edges of the picture shrink too.
    padded = Image.new('L', (L_SIZE[0] + 20, L_SIZE[1] + 20), 0)
    padded.paste(area, (10, 10))
    inner = padded.filter(ImageFilter.MinFilter(11)).crop((10, 10, L_SIZE[0] + 10, L_SIZE[1] + 10))
    face.paste(Image.new('RGBA', L_SIZE, FACE), (0, 0), inner)
    draw = ImageDraw.Draw(face)
    font = led_pictures._font(22)
    boxes = level_boxes()
    for k in range(9):
        i = min(4 * k, LEVELS - 1)
        x0, y0, x1, y1 = boxes[i]
        if i < 8:  # beside the column
            xy, anchor = ((x1 + 16, (y0 + y1) / 2), 'lm')
        else:  # under the top row
            xy, anchor = (((x0 if k < 8 else x1) + (0 if k < 8 else -4), y1 + 16), 'mm')
        draw.text(xy, str(k), fill=INK, font=font, anchor=anchor)
    draw.text((112, 150), 'x1000 r/min', fill=INK, font=led_pictures._font(16), anchor='lm')
    return face


def _lamps(draw, shift_fill, oil_fill, text_fill):
    draw.rounded_rectangle(SHIFT_BOX, radius=10, fill=shift_fill)
    cx, cy, r = OIL
    draw.ellipse((cx - r, cy - r, cx + r, cy + r), fill=oil_fill)
    if text_fill is not None:
        x0, y0, x1, y1 = SHIFT_BOX
        draw.text(
            ((x0 + x1) / 2, (y0 + y1) / 2),
            'SHIFT',
            fill=text_fill,
            font=led_pictures._font(24),
            anchor='mm',
        )
        draw.text((cx, cy), 'OIL', fill=text_fill, font=led_pictures._font(13), anchor='mm')


def l_pictures():
    mapping = Image.new('RGBA', L_SIZE, (0, 0, 0, 0))
    draw = ImageDraw.Draw(mapping)
    for box in level_boxes():
        draw.rectangle(box, fill=L_KEYS['rpm'] + (255,))
    draw.rounded_rectangle(SHIFT_BOX, radius=10, fill=L_KEYS['shift'] + (255,))
    cx, cy, r = OIL
    draw.ellipse((cx - r, cy - r, cx + r, cy + r), fill=L_KEYS['oil'] + (255,))

    layer = Image.new('RGBA', L_SIZE, (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    for i, box in enumerate(level_boxes()):
        colour = level_colour(i)
        draw.rounded_rectangle(box, radius=3, fill=colour + (255,))
        x0, y0, x1, y1 = box
        draw.rounded_rectangle(
            (x0 + 4, y0 + 3, x1 - 4, y1 - 3),
            radius=2,
            fill=_lerp(colour, (255, 255, 255), 0.4) + (255,),
        )
    _lamps(draw, (255, 70, 30, 255), (255, 185, 30, 255), (40, 12, 6, 255))
    lit = _with_glow(layer, radius=4)

    off = Image.new('RGBA', L_SIZE, (0, 0, 0, 0))
    draw = ImageDraw.Draw(off)
    for i, box in enumerate(level_boxes()):
        colour = level_colour(i)
        draw.rounded_rectangle(
            box,
            radius=3,
            fill=_lerp(colour, (0, 0, 0), 0.84) + (255,),
            outline=_lerp(colour, (0, 0, 0), 0.62) + (255,),
        )
    _lamps(draw, (58, 20, 12, 255), (58, 44, 12, 255), (110, 60, 40, 255))

    touch = Image.new('RGBA', L_SIZE, (0, 0, 0, 0))
    touch.paste(Image.new('RGBA', L_SIZE, (255, 255, 255, 255)), (0, 0), gauge_area())
    return {'face': l_face(), 'map': mapping, 'lit': lit, 'off': off, 'touch': touch}


def neighbour():
    """What could sit in the free quarter: another gauge (only for the touch preview)."""
    image = Image.new('RGBA', L_SIZE, (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    cx, cy, r = 600, 300, 88
    draw.ellipse(
        (cx - r, cy - r, cx + r, cy + r),
        fill=(40, 44, 50, 255),
        outline=(120, 126, 134, 255),
        width=5,
    )
    for k in range(9):
        a = math.radians(-135 + k * 33.75)
        draw.line(
            (
                cx + 70 * math.sin(a),
                cy - 70 * math.cos(a),
                cx + 82 * math.sin(a),
                cy - 82 * math.cos(a),
            ),
            fill=(200, 204, 210, 255),
            width=3,
        )
    draw.line(
        (cx, cy, cx + 60 * math.sin(math.radians(40)), cy - 60 * math.cos(math.radians(40))),
        fill=(255, 120, 40, 255),
        width=5,
    )
    draw.text(
        (cx, cy + 40),
        'another gauge',
        fill=(200, 204, 210, 255),
        font=led_pictures._font(14),
        anchor='mm',
    )
    return image


def main():
    out_dir = sys.argv[1] if len(sys.argv) > 1 else 'led_preview'
    pictures = rpm_pictures()
    for kind, image in pictures.items():
        _save(image, IMAGES, RPM_GAUGE['pictures'][kind])
    _save_json(RPM_GAUGE, IMAGES, 'led_rpm.json')
    led_pictures.preview(
        RPM_GAUGE, pictures, out_dir, 'led_rpm', [(0, {}), (2500, {}), (5600, {}), (7400, {})]
    )

    os.makedirs(KIT, exist_ok=True)
    pictures = l_pictures()
    names = dict(L_GAUGE['pictures'], face=L_GAUGE['face_image'], touch=L_GAUGE['touch_image'])
    for kind, image in pictures.items():
        _save(image, KIT, names[kind])
    _save_json(L_GAUGE, KIT, 'gauge.json')
    led_pictures.preview(
        L_GAUGE,
        pictures,
        out_dir,
        'led_l_gauge',
        [(0, {}), (1800, {}), (5600, {'oil_warning': True}), (7400, {})],
        neighbour=neighbour(),
    )
    # The kit's README shows the states
    shutil.copyfile(
        os.path.join(out_dir, 'led_l_gauge_states.png'), os.path.join(KIT, 'preview_states.png')
    )
    print('wrote previews to', out_dir)


if __name__ == '__main__':
    main()
