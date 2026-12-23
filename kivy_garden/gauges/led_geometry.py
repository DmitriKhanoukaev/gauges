"""Geometry of the LED gauge: the shapes of its segments and of its seven-segment digits, their
thresholds and colours, and which are lit.

Plain Python, no Kivy, so it can be used and tested without a window.
:class:`~kivy_garden.gauges.LedGauge` draws what this module computes.

Coordinates are in the gauge's **design box** (:attr:`~kivy_garden.gauges.LedGauge.design_size`):
x to the right and y **up**, (0, 0) at the bottom left. Angles are in degrees, **clockwise from
the top**, as on a dial.

A shape is a triangle strip: a list of (x, y) points, every three neighbours being a triangle.
"""
import math

__all__ = (
    'LAYOUTS',
    'MODES',
    'SHAPES',
    'build_segments',
    'check_segments',
    'thresholds',
    'lit_flags',
    'band_color',
    'arc_segments',
    'DIGIT_SEGMENTS',
    'check_digits',
    'digit_shapes',
    'digit_cells',
    'seven_segment_digit',
)

LAYOUTS = ('arc',)
MODES = ('fill', 'dot')
SHAPES = ('wedge', 'block')
ARC_STEP = 4.0  # a curved edge gets a point at least every this many degrees
ARC_KEYS = {
    'layout',
    'count',
    'center',
    'start_angle',
    'end_angle',
    'inner',
    'outer',
    'inner_end',
    'outer_end',
    'gap',
    'shape',
}


def _number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _whole(value):
    return isinstance(value, int) and not isinstance(value, bool)


def _numbers(value, count):
    return isinstance(value, (list, tuple)) and len(value) == count and all(map(_number, value))


# --- the segments of the scale ---------------------------------------------------------------


def check_segments(description):
    """The problems of a `segments` description, as a list of texts (empty when it can be
    drawn)."""
    if not isinstance(description, dict):
        return ['segments must be an object with a "layout"']
    layout = description.get('layout')
    if layout not in LAYOUTS:
        return [f'segments.layout must be one of {", ".join(LAYOUTS)}, not {layout!r}']
    problems = [f'segments.{key} is not a key of an arc' for key in description
                if key not in ARC_KEYS]
    count = description.get('count')
    if not (_whole(count) and count > 0):
        problems.append('segments.count must be a whole number above 0')
    if not _numbers(description.get('center', [50, 50]), 2):
        problems.append('segments.center must be [x, y]')
    for key in ('start_angle', 'end_angle', 'inner', 'outer'):
        if not _number(description.get(key)):
            problems.append(f'segments.{key} must be a number')
    for key in ('inner_end', 'outer_end'):
        if key in description and not _number(description[key]):
            problems.append(f'segments.{key} must be a number')
    if problems:
        return problems
    if description['start_angle'] == description['end_angle']:
        problems.append('segments.start_angle and end_angle must differ')
    inner_end = description.get('inner_end', description['inner'])
    outer_end = description.get('outer_end', description['outer'])
    if not (0 <= description['inner'] < description['outer'] and 0 <= inner_end < outer_end):
        problems.append('segments: the inner radius must be at least 0 and below the outer '
                        'one, at both ends')
    gap = description.get('gap', 0.25)
    if not (_number(gap) and 0 <= gap < 1):
        problems.append('segments.gap must be a number from 0 to below 1')
    if description.get('shape', 'wedge') not in SHAPES:
        problems.append(f'segments.shape must be one of {", ".join(SHAPES)}')
    return problems


def _point(center, radius, angle):
    a = math.radians(angle)
    return (center[0] + radius * math.sin(a), center[1] + radius * math.cos(a))


def arc_segments(count, start_angle, end_angle, inner, outer, center=(50, 50), inner_end=None,
                 outer_end=None, gap=0.25, shape='wedge'):
    """`count` segments on a ring from `start_angle` to `end_angle`. The radii change evenly
    along the arc from `inner`/`outer` to `inner_end`/`outer_end`. `gap` is the empty part of
    each step. A `wedge` has sides along the radius; a `block` has parallel sides, as wide as
    the wedge is at its inner edge."""
    inner_end = inner if inner_end is None else inner_end
    outer_end = outer if outer_end is None else outer_end
    span = end_angle - start_angle
    step = span / count

    def radii(angle):
        t = (angle - start_angle) / span
        return inner + (inner_end - inner) * t, outer + (outer_end - outer) * t

    segments = []
    for i in range(count):
        a0 = start_angle + (i + gap / 2) * step
        a1 = start_angle + (i + 1 - gap / 2) * step
        if shape == 'block':
            middle = (a0 + a1) / 2
            r_in, r_out = radii(middle)
            half = r_in * math.sin(math.radians(abs(a1 - a0)) / 2)
            m = math.radians(middle)
            ux, uy = math.sin(m), math.cos(m)  # along the radius
            tx, ty = uy, -ux  # across it, clockwise
            cx, cy = center
            strip = [(cx + ux * r - tx * s * half, cy + uy * r - ty * s * half)
                     for s in (1, -1) for r in (r_in, r_out)]
        else:
            parts = max(1, math.ceil(abs(a1 - a0) / ARC_STEP))
            strip = []
            for k in range(parts + 1):
                angle = a0 + (a1 - a0) * k / parts
                r_in, r_out = radii(angle)
                strip += [_point(center, r_in, angle), _point(center, r_out, angle)]
        segments.append(strip)
    return segments


def build_segments(description):
    """The triangle strips of the segments of a description. Raises ValueError with all the
    problems."""
    problems = check_segments(description)
    if problems:
        raise ValueError('; '.join(problems))
    d = description
    return arc_segments(d['count'], d['start_angle'], d['end_angle'], d['inner'], d['outer'],
                        center=tuple(d.get('center', (50, 50))), inner_end=d.get('inner_end'),
                        outer_end=d.get('outer_end'), gap=d.get('gap', 0.25),
                        shape=d.get('shape', 'wedge'))


def thresholds(count, lo, hi):
    """The value at which each segment lights: the middle of its step of `lo .. hi`."""
    step = (hi - lo) / count
    return [lo + (i + 0.5) * step for i in range(count)]


def lit_flags(count, lo, hi, value, mode='fill'):
    """Which segments are lit for `value`. `fill`: every segment whose threshold the value
    reaches. `dot`: only the segment whose step holds the value (the first one at `lo` and below,
    the last one at `hi` and above)."""
    if mode == 'dot':
        index = int((value - lo) / (hi - lo) * count) if hi > lo else 0
        index = min(max(index, 0), count - 1)
        return [i == index for i in range(count)]
    return [value >= t for t in thresholds(count, lo, hi)]


def band_color(value, bands, default):
    """The colour of the first band `[from, to, rgba]` that holds `value` (`from <= value <=
    to`), else `default`."""
    for band in bands or ():
        low, high, color = band
        if min(low, high) <= value <= max(low, high):
            return tuple(color)
    return tuple(default)


# --- the seven-segment digits of the value ----------------------------------------------------

# The segments of a digit, named as usual: a top, b top right, c bottom right, d bottom,
# e bottom left, f top left, g middle
DIGIT_SEGMENTS = {
    '0': 'abcdef',
    '1': 'bc',
    '2': 'abdeg',
    '3': 'abcdg',
    '4': 'bcfg',
    '5': 'acdfg',
    '6': 'acdefg',
    '7': 'abc',
    '8': 'abcdefg',
    '9': 'abcdfg',
    '-': 'g',
    ' ': '',
}
DIGIT_KEYS = {'count', 'box', 'decimals', 'thickness', 'slant', 'spacing', 'color'}


def check_digits(description):
    """The problems of a `digits` description (empty when it can be drawn). An empty object is
    no digits and is fine."""
    if not isinstance(description, dict):
        return ['digits must be an object']
    if not description:
        return []
    problems = [f'digits.{key} is not a key of the digits' for key in description
                if key not in DIGIT_KEYS]
    count = description.get('count')
    if not (_whole(count) and count > 0):
        problems.append('digits.count must be a whole number above 0')
    box = description.get('box')
    if not (_numbers(box, 4) and box[2] > 0 and box[3] > 0):
        problems.append('digits.box must be [x, y, width, height] with a size above 0')
    decimals = description.get('decimals', 0)
    if not (_whole(decimals) and decimals >= 0 and (not _whole(count) or decimals < count)):
        problems.append('digits.decimals must be a whole number from 0 to below count')
    thickness = description.get('thickness', 0.16)
    if not (_number(thickness) and 0 < thickness < 0.5):
        problems.append('digits.thickness must be a number above 0 and below 0.5')
    spacing = description.get('spacing', 0.25)
    if not (_number(spacing) and 0 <= spacing < 1):
        problems.append('digits.spacing must be a number from 0 to below 1')
    if not _number(description.get('slant', 0)):
        problems.append('digits.slant must be a number')
    if 'color' in description and not _numbers(description['color'], 4):
        problems.append('digits.color must be [r, g, b, a]')
    return problems


def _bar(x0, y0, x1, y1, t):
    """A segment from (x0, y0) to (x1, y1), `t` thick, with pointed ends: a hexagon as a strip."""
    length = math.hypot(x1 - x0, y1 - y0)
    ux, uy = (x1 - x0) / length, (y1 - y0) / length
    nx, ny = -uy * t / 2, ux * t / 2
    h = t / 2
    return [(x0, y0),
            (x0 + ux * h + nx, y0 + uy * h + ny), (x0 + ux * h - nx, y0 + uy * h - ny),
            (x1 - ux * h + nx, y1 - uy * h + ny), (x1 - ux * h - nx, y1 - uy * h - ny),
            (x1, y1)]


def seven_segment_digit(x, y, width, height, thickness, slant=0.0):
    """{name: strip} of one digit in the box (x, y, width, height): the segments a..g and the
    decimal point `dp` to the right of it. `slant` leans the digit to the right: a point moves
    right by `slant` times its height above the bottom."""
    t = thickness
    gap = t * 0.15
    xl, xr = x + t / 2, x + width - t / 2
    yb, ym, yt = y + t / 2, y + height / 2, y + height - t / 2

    def horizontal(yc):
        return _bar(xl + gap, yc, xr - gap, yc, t)

    def vertical(xc, ya, yb_):
        return _bar(xc, ya + gap, xc, yb_ - gap, t)

    shapes = {'a': horizontal(yt), 'b': vertical(xr, ym, yt), 'c': vertical(xr, yb, ym),
              'd': horizontal(yb), 'e': vertical(xl, yb, ym), 'f': vertical(xl, ym, yt),
              'g': horizontal(ym)}
    px = x + width + t * 0.3
    shapes['dp'] = [(px, y), (px, y + t), (px + t, y), (px + t, y + t)]
    return {name: [(sx + (sy - y) * slant, sy) for sx, sy in strip]
            for name, strip in shapes.items()}


def digit_shapes(description):
    """[{name: strip}, ...]: the shapes of every digit cell of a `digits` description, from the
    left. Raises ValueError with all the problems."""
    problems = check_digits(description)
    if problems:
        raise ValueError('; '.join(problems))
    count = description['count']
    x, y, width, height = description['box']
    cell = width / count
    digit = cell * (1 - description.get('spacing', 0.25))
    thickness = description.get('thickness', 0.16) * digit
    slant = description.get('slant', 0)
    return [seven_segment_digit(x + i * cell, y, digit, height, thickness, slant)
            for i in range(count)]


def digit_cells(value, count, decimals=0):
    """(characters, decimal points) of `count` cells showing `value` with `decimals` decimals,
    aligned to the right, as a display shows it: blanks before the number, a minus in the cell
    before it. A value that does not fit shows a minus in every cell."""
    text = f'{abs(value):.{decimals}f}'
    whole, _, fraction = text.partition('.')
    digits = whole + fraction
    negative = value < 0 and float(text) != 0
    needed = len(digits) + (1 if negative else 0)
    if needed > count:
        return ['-'] * count, [False] * count
    chars = [' '] * (count - needed) + (['-'] if negative else []) + list(digits)
    dots = [False] * count
    if decimals:
        dots[count - decimals - 1] = True
    return chars, dots
