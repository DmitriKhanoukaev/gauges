"""Check an LED gauge drawn as pictures: read it as LedGauge will, and show what was found.

    python tools/led_pictures.py my_gauge.json [preview folder]

`my_gauge.json` is the gauge's description (doc/led-pictures.md); the pictures it names are
relative to it. Writes into the preview folder (default: led_preview/):

- <name>_layers.png: the pictures side by side (face, map, lit, off, touch);
- <name>_numbers.png: every segment found in the map, with its chain and its number;
- <name>_states.png: the gauge at a few values (and states), as pieces of the lit picture over the
  off picture, on the face, with the digits and texts;
- <name>_touch.png: where the gauge takes touches, and where they pass to what is behind.

Transparent parts are shown as a checkerboard. Pillow only. The reading here is a **prototype** of
what LedGauge will do (blobs per key colour, their order, the bleed for a glow, the touch map); it
moves into the library once the contract is settled.
"""

import importlib.util
import json
import math
import os
import sys
import time
from collections import deque

from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)


def _geometry():
    """kivy_garden/gauges/led_geometry.py by its path: importing the package would import Kivy."""
    path = os.path.join(ROOT, 'kivy_garden', 'gauges', 'led_geometry.py')
    spec = importlib.util.spec_from_file_location('led_geometry', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


geometry = _geometry()
TINTS = [(90, 160, 255), (255, 120, 110), (110, 230, 140), (240, 200, 90), (200, 140, 255)]
BACKDROP = (14, 16, 18, 255)


# --- reading the map -----------------------------------------------------------------------------


def read_map(image, chains, min_area=4):
    """{chain name: [segment, ...]}; a segment is a set of pixel indices (y * width + x). A pixel
    belongs to a segment when its alpha is at least half; its chain is the chain of the nearest key
    colour. Segments are the 8-connected blobs of one chain."""
    width, height = image.size
    pixels = image.load()
    keys = [(chain['name'], tuple(chain['key'])) for chain in chains]
    owner = [None] * (width * height)
    for y in range(height):
        for x in range(width):
            r, g, b, a = pixels[x, y]
            if a >= 128:
                owner[y * width + x] = min(
                    keys,
                    key=lambda k: (k[1][0] - r) ** 2 + (k[1][1] - g) ** 2 + (k[1][2] - b) ** 2,
                )[0]
    seen = bytearray(width * height)
    blobs = {name: [] for name, _ in keys}
    for start, name in enumerate(owner):
        if name is None or seen[start]:
            continue
        blob, queue = set(), deque([start])
        seen[start] = 1
        while queue:
            i = queue.popleft()
            blob.add(i)
            x, y = i % width, i // width
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    nx, ny = x + dx, y + dy
                    if 0 <= nx < width and 0 <= ny < height:
                        j = ny * width + nx
                        if not seen[j] and owner[j] == name:
                            seen[j] = 1
                            queue.append(j)
        if len(blob) >= min_area:
            blobs[name].append(blob)
    return blobs


def centroid(blob, width):
    return (sum(i % width for i in blob) / len(blob), sum(i // width for i in blob) / len(blob))


def along_path(point, points):
    """How far along the polyline `points` the point nearest to `point` is."""
    best, travelled, best_at = None, 0.0, 0.0
    for (ax, ay), (bx, by) in zip(points, points[1:]):
        dx, dy = bx - ax, by - ay
        length = math.hypot(dx, dy)
        t = 0.0 if length == 0 else ((point[0] - ax) * dx + (point[1] - ay) * dy) / length**2
        t = min(max(t, 0.0), 1.0)
        distance = math.hypot(ax + t * dx - point[0], ay + t * dy - point[1])
        if best is None or distance < best:
            best, best_at = distance, travelled + t * length
        travelled += length
    return best_at


class Box:
    """Pixels of the pictures <-> design units of the gauge (x right, y up)."""

    def __init__(self, picture_size, design_size):
        self.width, self.height = picture_size
        self.design = design_size
        self.sx = self.width / design_size[0]
        self.sy = self.height / design_size[1]

    def to_design(self, px, py):
        return px / self.sx, self.design[1] - py / self.sy

    def to_pixels(self, x, y):
        return x * self.sx, (self.design[1] - y) * self.sy


def ordered(blobs, order, box):
    """The blobs of a chain in the order of its rule: by angle from `start_angle` around `center`
    (`direction` cw or ccw), along x or y (`-x`, `-y` the other way), or along a path (`points`, a
    polyline) for a chain that turns a corner. Design units, y up."""
    order = order or {'by': 'x'}

    def key(blob):
        x, y = box.to_design(*centroid(blob, box.width))
        by = order['by']
        if by == 'angle':
            cx, cy = order['center']
            angle = math.degrees(math.atan2(x - cx, y - cy))
            turned = (angle - order.get('start_angle', 0)) % 360
            return turned if order.get('direction', 'cw') == 'cw' else (360 - turned) % 360
        if by == 'path':
            return along_path((x, y), order['points'])
        sign = -1 if by.startswith('-') else 1
        return sign * (x if by.endswith('x') else y)

    return sorted(blobs, key=key)


def bleed_owner(blobs, width, height, distance):
    """{pixel: segment number} of every pixel of a segment and of every pixel within `distance`
    steps of one, given to the nearest segment, so a glow around a segment is part of its piece."""
    owner = {}
    queue = deque()
    for number, blob in enumerate(blobs):
        for i in blob:
            owner[i] = number
            queue.append((i, 0))
    while queue:
        i, d = queue.popleft()
        if d == distance:
            continue
        x, y = i % width, i // width
        for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if 0 <= nx < width and 0 <= ny < height:
                j = ny * width + nx
                if j not in owner:
                    owner[j] = owner[i]
                    queue.append((j, d + 1))
    return owner


def touch_mask(touch, size):
    """Where the gauge takes touches: the opaque pixels of the touch map, else the whole box."""
    if touch is None:
        return Image.new('L', size, 255)
    return touch.split()[3].point(lambda a: 255 if a >= 128 else 0)


# --- the rules -----------------------------------------------------------------------------------


def lit_flags(value, gauge, segments, states=None):
    """{chain: [lit, ...]} by the rules of the chains: fill or dot over the chain's range (default
    the gauge's), `on` (a value range, open ends None, or one per LED), or `when` (a state)."""
    states = states or {}
    result = {}
    for chain in gauge['chains']:
        lo, hi = chain.get('range', (gauge['min_value'], gauge['max_value']))
        count = len(segments[chain['name']])
        if 'on' in chain:
            ranges = chain['on']
            if not (ranges and isinstance(ranges[0], list)):
                ranges = [ranges] * count
            result[chain['name']] = [
                (low is None or value >= low) and (high is None or value < high)
                for low, high in ranges
            ]
        elif 'when' in chain:
            result[chain['name']] = [bool(states.get(chain['when']))] * count
        elif chain.get('mode', 'fill') == 'dot':
            index = min(max(int((value - lo) / (hi - lo) * count), 0), count - 1)
            result[chain['name']] = [i == index for i in range(count)]
        else:
            step = (hi - lo) / count
            result[chain['name']] = [value >= lo + (i + 0.5) * step for i in range(count)]
    return result


# --- drawing -------------------------------------------------------------------------------------


def _font(size):
    try:
        # Kivy's Roboto, found without importing Kivy (which would read the command line)
        kivy_dir = os.path.dirname(importlib.util.find_spec('kivy').origin)
        return ImageFont.truetype(os.path.join(kivy_dir, 'data', 'fonts', 'Roboto-Bold.ttf'), size)
    except Exception:
        return ImageFont.load_default()


def _checker(size, cell=16):
    """Transparency shown as a dark checkerboard."""
    image = Image.new('RGBA', size, (20, 22, 26, 255))
    draw = ImageDraw.Draw(image)
    for y in range(0, size[1], cell):
        for x in range((y // cell) % 2 * cell, size[0], 2 * cell):
            draw.rectangle((x, y, x + cell - 1, y + cell - 1), fill=(32, 35, 40, 255))
    return image


def _rgba(colour, alpha=None):
    c = [round(v * 255) for v in colour]
    return tuple(c[:3]) + ((round(alpha * 255),) if alpha is not None else (c[3],))


def fill_shapes(size, chains, segments):
    """Without a lit picture: every segment's shape in its chain's colour (default green)."""
    image = Image.new('RGBA', size, (0, 0, 0, 0))
    pixels = image.load()
    for chain in chains:
        colour = _rgba(chain.get('color', (0.2, 1, 0.3, 1)))
        for blob in segments[chain['name']]:
            for i in blob:
                pixels[i % size[0], i // size[0]] = colour
    return image


def dimmed(image, opacity):
    r, g, b, a = image.split()
    return Image.merge('RGBA', (r, g, b, a.point(lambda v: int(v * opacity))))


def _strip_polygon(strip):
    """A triangle strip of a convex shape as its outline: the even points, then the odd back."""
    return strip[0::2] + strip[1::2][::-1]


def draw_digits(image, gauge, box, value):
    """The seven-segment digits of the value, as LedGauge draws them."""
    digits = gauge.get('digits')
    if not digits:
        return
    own = digits.get('color', gauge.get('label_color', (1, 1, 1, 1)))
    if not gauge.get('show_off_segments', True):
        off = None
    elif len(gauge.get('off_color', [])) == 4:
        off = gauge['off_color']
    else:
        off = list(own[:3]) + [own[3] * gauge.get('off_opacity', 0.15)]
    chars, dots = geometry.digit_cells(value, digits['count'], digits.get('decimals', 0))
    layer = Image.new('RGBA', image.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    for shapes, char, dot in zip(geometry.digit_shapes(digits), chars, dots):
        for name in 'abcdefg' + ('p' if digits.get('decimals', 0) else ''):
            key = 'dp' if name == 'p' else name
            on = dot if key == 'dp' else key in geometry.DIGIT_SEGMENTS[char]
            colour = own if on else off
            if colour is None:
                continue
            points = [box.to_pixels(x, y) for x, y in _strip_polygon(shapes[key])]
            draw.polygon(points, fill=_rgba(colour))
    image.alpha_composite(layer)


def draw_texts(image, gauge, box):
    """The fixed texts of the gauge (`texts`), placed as LedGauge places them."""
    draw = ImageDraw.Draw(image)
    for spec in gauge.get('texts', []):
        font = _font(max(6, round(spec.get('font_size', 8) * min(box.sx, box.sy))))
        colour = _rgba(spec.get('color', (1, 1, 1, 1)))
        if 'anchor' in spec:
            fx, fy = _anchor(spec['anchor'])
            dx, dy = spec.get('offset', (0, 0))
            px, py = box.to_pixels(fx * box.design[0] + dx, fy * box.design[1] + dy)
            anchor = 'lmr'[round(fx * 2)] + 'dmt'[round(fy * 2)]
            draw.text((px, py), spec['text'], fill=colour, font=font, anchor=anchor)
        else:
            px, py = box.to_pixels(*spec.get('pos', (box.design[0] / 2, box.design[1] / 2)))
            draw.text((px, py), spec['text'], fill=colour, font=font, anchor='mm')


def _anchor(anchor):
    fx = fy = 0.5
    for part in anchor.split('-'):
        fx = {'left': 0.0, 'right': 1.0}.get(part, fx)
        fy = {'bottom': 0.0, 'top': 1.0}.get(part, fy)
    return fx, fy


# --- previews ------------------------------------------------------------------------------------


def numbers_preview(pictures, chains, segments):
    """The map with every segment found, its chain and its number."""
    size = pictures['map'].size
    image = _checker(size)
    pixels = image.load()
    for k, chain in enumerate(chains):
        for number, blob in enumerate(segments[chain['name']]):
            shade = 0.55 + 0.45 * (number % 2)
            colour = tuple(int(c * shade) for c in TINTS[k % len(TINTS)]) + (255,)
            for i in blob:
                pixels[i % size[0], i // size[0]] = colour
    draw = ImageDraw.Draw(image)
    font = _font(11)
    for k, chain in enumerate(chains):
        for number, blob in enumerate(segments[chain['name']]):
            x, y = centroid(blob, size[0])
            label = str(number) if k == 0 else f"{chain['name']} {number}"
            draw.text(
                (x, y),
                label,
                fill=(255, 255, 255, 255),
                font=font,
                anchor='mm',
                stroke_width=2,
                stroke_fill=(0, 0, 0, 255),
            )
    return image


def compose(value, states, gauge, pictures, looks, segments, pieces_owner, box):
    """What the gauge shows at `value`: the face, the off picture, the pieces of the lit picture
    of the lit segments, the digits and the texts; transparency as a checkerboard."""
    lit, off = looks
    size = lit.size
    flags = lit_flags(value, gauge, segments, states)
    lit_numbers = {
        (name, n) for name, chain_flags in flags.items() for n, on in enumerate(chain_flags) if on
    }
    gauge_layer = Image.new('RGBA', size, (0, 0, 0, 0))
    if pictures.get('face') is not None:
        gauge_layer.alpha_composite(pictures['face'])
    gauge_layer.alpha_composite(off)
    mask = Image.new('L', size, 0)
    mpix = mask.load()
    for (name, i), number in pieces_owner.items():
        if (name, number) in lit_numbers:
            mpix[i % size[0], i // size[0]] = 255
    under = Image.new('RGBA', size, (0, 0, 0, 0))
    if pictures.get('face') is not None:
        under.alpha_composite(pictures['face'])
    under.alpha_composite(lit)
    gauge_layer.paste(under, (0, 0), mask)
    draw_digits(gauge_layer, gauge, box, value)
    draw_texts(gauge_layer, gauge, box)
    image = _checker(size)
    image.alpha_composite(gauge_layer)
    return image


def touch_preview(gauge, pictures, looks, box, neighbour=None):
    """The gauge, the area where it takes touches (hatched) and the rest, where they pass on."""
    size = looks[0].size
    image = _checker(size)
    if neighbour is not None:
        image.alpha_composite(neighbour)
    if pictures.get('face') is not None:
        image.alpha_composite(pictures['face'])
    image.alpha_composite(looks[1])
    mask = touch_mask(pictures.get('touch'), size)
    hatch = Image.new('RGBA', size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(hatch)
    for k in range(-size[1], size[0], 14):
        draw.line((k, size[1], k + size[1], 0), fill=(80, 200, 255, 110), width=3)
    clear = Image.new('RGBA', size, (0, 0, 0, 0))
    image.alpha_composite(Image.composite(hatch, clear, mask))
    return image


def _labelled(image, title, width):
    scale = width / image.size[0]
    small = image.resize((width, round(image.size[1] * scale)))
    sheet = Image.new('RGBA', (width, small.size[1] + 26), (40, 40, 44, 255))
    sheet.paste(small, (0, 26))
    ImageDraw.Draw(sheet).text(
        (width / 2, 13), title, fill=(230, 230, 230, 255), font=_font(14), anchor='mm'
    )
    return sheet


def _row(images, gap=10):
    width = sum(i.size[0] for i in images) + gap * (len(images) + 1)
    height = max(i.size[1] for i in images) + 2 * gap
    sheet = Image.new('RGBA', (width, height), (40, 40, 44, 255))
    x = gap
    for image in images:
        sheet.paste(image, (x, gap))
        x += image.size[0] + gap
    return sheet


def preview(gauge, pictures, out_dir, name, frames=None, neighbour=None):
    """Read the pictures as LedGauge will, print what was found, write the previews. `frames`:
    [(value, states), ...]; `neighbour`: a picture of what is behind the gauge (for the touch
    preview)."""
    chains = gauge['chains']
    size = pictures['map'].size
    box = Box(size, gauge['design_size'])
    started = time.perf_counter()
    found = read_map(pictures['map'], chains, gauge['pictures'].get('min_area', 4))
    segments = {c['name']: ordered(found[c['name']], c.get('order'), box) for c in chains}
    found_at = time.perf_counter()
    pieces_owner = {}
    bleed = gauge['pictures'].get('bleed', 0)
    for chain_name, blobs in segments.items():
        for i, number in bleed_owner(blobs, size[0], size[1], bleed).items():
            pieces_owner.setdefault((chain_name, i), number)
    done = time.perf_counter()
    print(
        f'{name}: segments',
        {n: len(b) for n, b in segments.items()},
        f'- map read in {(found_at - started) * 1000:.0f} ms,',
        f'bleed in {(done - found_at) * 1000:.0f} ms',
    )
    for chain in chains:
        found_count = len(segments[chain['name']])
        if 'count' in chain and chain['count'] != found_count:
            print(
                f"  chain {chain['name']}: the map has {found_count} segments, "
                f"count says {chain['count']}"
            )
    lit = pictures.get('lit') or fill_shapes(size, chains, segments)
    off = pictures.get('off') or dimmed(lit, gauge.get('off_opacity', 0.15))
    if not gauge.get('show_off_segments', True) and pictures.get('off') is None:
        off = Image.new('RGBA', size, (0, 0, 0, 0))
    os.makedirs(out_dir, exist_ok=True)

    layers = [(kind, pictures.get(kind)) for kind in ('face', 'map', 'lit', 'off', 'touch')]
    shown = []
    for kind, image in layers:
        if image is None:
            continue
        base = _checker(size)
        base.alpha_composite(image)
        shown.append(_labelled(base, kind, 400))
    _row(shown).save(os.path.join(out_dir, f'{name}_layers.png'))
    numbers_preview(pictures, chains, segments).save(os.path.join(out_dir, f'{name}_numbers.png'))

    lo, hi = gauge['min_value'], gauge['max_value']
    frames = frames or [(lo + (hi - lo) * f, {}) for f in (0, 0.25, 0.6, 0.92)]
    shots = []
    for value, states in frames:
        title = f'value {value:g}' + ''.join(f', {k} on' for k, v in states.items() if v)
        shots.append(
            _labelled(
                compose(value, states, gauge, pictures, (lit, off), segments, pieces_owner, box),
                title,
                min(size[0], 600),
            )
        )
    _row(shots).save(os.path.join(out_dir, f'{name}_states.png'))
    touch_preview(gauge, pictures, (lit, off), box, neighbour).save(
        os.path.join(out_dir, f'{name}_touch.png')
    )


def load(path):
    """A gauge description (JSON) and its pictures, named relative to the JSON file."""
    with open(path, encoding='utf-8') as f:
        gauge = json.load(f)
    folder = os.path.dirname(os.path.abspath(path))
    names = dict(gauge['pictures'])
    names['face'] = gauge.get('face_image')
    names['touch'] = gauge.get('touch_image')
    pictures = {}
    for kind in ('map', 'lit', 'off', 'face', 'touch'):
        if names.get(kind):
            pictures[kind] = Image.open(os.path.join(folder, names[kind])).convert('RGBA')
    sizes = {image.size for image in pictures.values()}
    if len(sizes) != 1:
        raise SystemExit(f'the pictures must have the same size, they have {sorted(sizes)}')
    gauge.setdefault('min_value', 0)
    gauge.setdefault('max_value', 100)
    gauge.setdefault('design_size', list(pictures['map'].size))
    return gauge, pictures


def main():
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    gauge, pictures = load(sys.argv[1])
    out_dir = sys.argv[2] if len(sys.argv) > 2 else 'led_preview'
    preview(gauge, pictures, out_dir, os.path.splitext(os.path.basename(sys.argv[1]))[0])
    print('wrote previews to', out_dir)


if __name__ == '__main__':
    main()
