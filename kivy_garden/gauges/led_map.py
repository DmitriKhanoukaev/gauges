"""Reading an LED gauge drawn as pictures: the segments of its map, their order, the pieces of
its lit and off pictures, and its touch map (doc/led-pictures.md).

Plain Python, no Kivy, so it can be used and tested without a window.
:class:`~kivy_garden.gauges.LedGauge` loads the pictures and draws the pieces.

A picture is a :class:`Raster`: its size and its pixels as RGBA bytes, the top row first, as an
image editor shows it. A segment is a list of pixel indices (``y * width + x``).
"""
import math
from collections import deque

__all__ = (
    'Raster',
    'read_map',
    'order_segments',
    'along_path',
    'centroid',
    'bleed_owner',
    'cut_pieces',
    'touch_mask',
    'ORDERS',
)

ORDERS = ('angle', 'path', 'x', '-x', 'y', '-y')


class Raster:
    """`width` x `height` pixels, `data` RGBA bytes with the top row first."""

    def __init__(self, width, height, data):
        if len(data) != width * height * 4:
            raise ValueError(f'a {width} x {height} picture needs {width * height * 4} bytes, '
                             f'not {len(data)}')
        self.width, self.height, self.data = width, height, bytes(data)

    @classmethod
    def from_pixels(cls, width, height, data, fmt='rgba', top_first=True, row_length=None):
        """A raster from the pixels of a loader: `fmt` rgba, bgra, rgb or bgr, rows top first or
        bottom first, `row_length` bytes per row (with padding)."""
        if fmt not in ('rgba', 'bgra', 'rgb', 'bgr'):
            raise ValueError(f'pixels in {fmt!r} cannot be read')
        channels = len(fmt)
        row_length = row_length or width * channels
        rows = [data[r * row_length:r * row_length + width * channels] for r in range(height)]
        if not top_first:
            rows.reverse()
        source = b''.join(bytes(row) for row in rows)
        if fmt == 'rgba':
            return cls(width, height, source)
        out = bytearray(width * height * 4)
        for k, channel in enumerate('rgb'):
            out[k::4] = source[fmt.index(channel)::channels]
        out[3::4] = source[3::4] if channels == 4 else b'\xff' * (width * height)
        return cls(width, height, out)


def read_map(raster, keys, min_area=4):
    """{chain name: [segment, ...]} of a map. `keys` is {chain name: (r, g, b)}. A pixel belongs to
    a segment when its alpha is at least half; its chain is the one of the nearest key colour. A
    segment is an 8-connected blob of one chain's pixels; blobs smaller than `min_area` are
    dust and left out. The segments come in the order they are met, top row first."""
    width, height, data = raster.width, raster.height, raster.data
    names = list(keys)
    colours = [keys[name] for name in names]
    owner = bytearray(width * height)  # 0: none, else 1 + the chain's index
    nearest = {}
    for i in range(width * height):
        p = i * 4
        if data[p + 3] < 128:
            continue
        rgb = (data[p], data[p + 1], data[p + 2])
        chain = nearest.get(rgb)
        if chain is None:
            chain = 1 + min(range(len(colours)), key=lambda k: sum(
                (a - b) ** 2 for a, b in zip(colours[k], rgb)))
            nearest[rgb] = chain
        owner[i] = chain
    seen = bytearray(width * height)
    blobs = {name: [] for name in names}
    for start in range(width * height):
        chain = owner[start]
        if not chain or seen[start]:
            continue
        blob, queue = [], deque([start])
        seen[start] = 1
        while queue:
            i = queue.popleft()
            blob.append(i)
            x, y = i % width, i // width
            for ny in (y - 1, y, y + 1):
                if 0 <= ny < height:
                    for nx in (x - 1, x, x + 1):
                        if 0 <= nx < width:
                            j = ny * width + nx
                            if not seen[j] and owner[j] == chain:
                                seen[j] = 1
                                queue.append(j)
        if len(blob) >= min_area:
            blobs[names[chain - 1]].append(blob)
    return blobs


def centroid(segment, width):
    """(x, y) of the middle of a segment, in pixels from the top left."""
    return (sum(i % width for i in segment) / len(segment),
            sum(i // width for i in segment) / len(segment))


def along_path(point, points):
    """How far along the polyline `points` the point nearest to `point` is."""
    best, travelled, best_at = None, 0.0, 0.0
    for (ax, ay), (bx, by) in zip(points, points[1:]):
        dx, dy = bx - ax, by - ay
        length = math.hypot(dx, dy)
        t = 0.0 if length == 0 else ((point[0] - ax) * dx + (point[1] - ay) * dy) / length ** 2
        t = min(max(t, 0.0), 1.0)
        distance = math.hypot(ax + t * dx - point[0], ay + t * dy - point[1])
        if best is None or distance < best:
            best, best_at = distance, travelled + t * length
        travelled += length
    return best_at


def order_segments(segments, order, size, design_size):
    """The segments in the order of a chain's rule, by their middles in design units (x right, y
    up): ``{"by": "angle", "center": [x, y], "start_angle": a, "direction": "cw"}`` (clockwise
    from the top, the default direction), ``{"by": "path", "points": [[x, y], ...]}`` (along a
    polyline), or ``{"by": "x"}`` (the default), ``-x``, ``y``, ``-y``."""
    order = order or {'by': 'x'}
    width, height = size
    sx, sy = width / design_size[0], height / design_size[1]

    def key(segment):
        px, py = centroid(segment, width)
        x, y = px / sx, design_size[1] - py / sy
        by = order['by']
        if by == 'angle':
            cx, cy = order.get('center', (design_size[0] / 2, design_size[1] / 2))
            angle = math.degrees(math.atan2(x - cx, y - cy))
            turned = (angle - order.get('start_angle', 0)) % 360
            return turned if order.get('direction', 'cw') == 'cw' else (360 - turned) % 360
        if by == 'path':
            return along_path((x, y), order['points'])
        sign = -1 if by.startswith('-') else 1
        return sign * (x if by.endswith('x') else y)

    return sorted(segments, key=key)


def bleed_owner(segments, width, height, distance):
    """{pixel: segment number} of the pixels of the segments and of every pixel within `distance`
    steps of one (left, right, up, down), given to the nearest segment, so a glow around a segment
    belongs to its piece."""
    owner = {}
    queue = deque()
    for number, segment in enumerate(segments):
        for i in segment:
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


def cut_pieces(raster, owner, count, width):
    """The piece of every segment cut out of a picture `width` pixels wide: [(x, y, width, height,
    rgba bytes top row first), ...] in pixels from the top left. A pixel outside the piece is
    transparent. `owner` is {pixel: segment number}, as :func:`bleed_owner` gives it. With
    `raster` None the pieces are white: the shapes themselves."""
    pixels = [[] for _ in range(count)]
    for i, number in owner.items():
        pixels[number].append(i)
    pieces = []
    for indices in pixels:
        if not indices:
            pieces.append((0, 0, 0, 0, b''))
            continue
        xs = [i % width for i in indices]
        ys = [i // width for i in indices]
        x0, y0 = min(xs), min(ys)
        pw, ph = max(xs) - x0 + 1, max(ys) - y0 + 1
        out = bytearray(pw * ph * 4)
        for i, x, y in zip(indices, xs, ys):
            q = ((y - y0) * pw + (x - x0)) * 4
            if raster is None:
                out[q:q + 4] = b'\xff\xff\xff\xff'
            else:
                out[q:q + 4] = raster.data[i * 4:i * 4 + 4]
        pieces.append((x0, y0, pw, ph, bytes(out)))
    return pieces


def touch_mask(raster):
    """A bytearray of 1 where the touch map is opaque (alpha at least half), 0 elsewhere."""
    data = raster.data
    return bytearray(1 if data[i * 4 + 3] >= 128 else 0
                     for i in range(raster.width * raster.height))
