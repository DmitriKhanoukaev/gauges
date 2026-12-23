"""
LED gauge
=========

:class:`LedGauge` is a gauge of fixed LED segments that light up by the value, like the bar graphs
of an electronic dashboard. The segments, their shapes and their colours come from a description
(:attr:`LedGauge.segments`, :attr:`LedGauge.bands`); the value only turns them on or off. The
value itself can be shown in seven-segment digits drawn the same way (:attr:`LedGauge.digits`),
or by the readout text of every gauge.

Everything is drawn in a design box (:attr:`LedGauge.design_size`), which is scaled into the
widget keeping its aspect ratio (or stretched, :attr:`LedGauge.stretch`) and placed by ``anchor``
and ``anchor_offset``. The background of the box is a picture (:attr:`LedGauge.face_image`), or a
colour (:attr:`LedGauge.face_color`), or nothing. Fixed texts (:attr:`LedGauge.texts`) are placed
in the same box, so a printed scale stays aligned with the segments at any size.
"""
import json
import os

from kivy.core.image import ImageLoader
from kivy.graphics import (Color, InstructionGroup, Mesh, PopMatrix, PushMatrix, Rectangle, Scale,
                           Translate)
from kivy.graphics.texture import Texture
from kivy.logger import Logger
from kivy.properties import (BooleanProperty, ColorProperty, DictProperty, ListProperty,
                             NumericProperty, OptionProperty, StringProperty)
from kivy.resources import resource_find
from kivy.uix.label import Label

from .base import Gauge, anchor_fractions, font_path, load_texture, readout_value
from .led_geometry import (ARC_KEYS, DIGIT_SEGMENTS, MODES, band_color, build_segments,
                           chain_lit, check_chains, digit_cells, digit_shapes, thresholds)
from .led_map import Raster, bleed_owner, cut_pieces, order_segments, read_map, touch_mask

__all__ = ('LedGauge', 'check_texts')

DEFAULT_SEGMENTS = {'layout': 'arc', 'count': 24, 'center': [50, 50], 'start_angle': -135,
                    'end_angle': 135, 'inner': 36, 'outer': 47, 'gap': 0.25}
TEXT_KEYS = {'text', 'pos', 'anchor', 'offset', 'font_size', 'font_name', 'color', 'bold'}
DIGIT_NAMES = 'abcdefg'


def _number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _numbers(value, count):
    return isinstance(value, (list, tuple)) and len(value) == count and all(map(_number, value))


def check_texts(texts):
    """The problems of a :attr:`LedGauge.texts` list (empty when every text can be drawn)."""
    if not isinstance(texts, (list, tuple)):
        return ['texts must be a list']
    problems = []
    for i, spec in enumerate(texts):
        where = f'texts[{i}]'
        if not isinstance(spec, dict) or not isinstance(spec.get('text'), str):
            problems.append(f'{where} needs a "text"')
            continue
        problems += [f'{where}.{key} is not a key of a text' for key in spec
                     if key not in TEXT_KEYS]
        if 'pos' in spec and 'anchor' in spec:
            problems.append(f'{where} has "pos" or "anchor", not both')
        if 'pos' in spec and not _numbers(spec['pos'], 2):
            problems.append(f'{where}.pos must be [x, y]')
        if 'anchor' in spec:
            try:
                anchor_fractions(spec['anchor'])
            except ValueError:
                problems.append(f'{where}.anchor {spec["anchor"]!r} is not an anchor')
        if 'offset' in spec and not _numbers(spec['offset'], 2):
            problems.append(f'{where}.offset must be [dx, dy]')
        if 'font_size' in spec and not (_number(spec['font_size']) and spec['font_size'] > 0):
            problems.append(f'{where}.font_size must be a number above 0')
        if 'color' in spec and not _numbers(spec['color'], 4):
            problems.append(f'{where}.color must be [r, g, b, a]')
    return problems


def _mesh(strip):
    vertices = []
    for x, y in strip:
        vertices += [x, y, 0, 0]
    return Mesh(vertices=vertices, indices=list(range(len(strip))), mode='triangle_strip')


def _picture_path(name):
    return resource_find(name) or name


def _raster(name):
    """A picture file as a :class:`~kivy_garden.gauges.led_map.Raster`."""
    path = _picture_path(name)
    try:
        image = ImageLoader.load(path, keep_data=True)
        data = image._data[0]
        return Raster.from_pixels(data.width, data.height, data.data, data.fmt,
                                  top_first=data.flip_vertical, row_length=data.rowlength or None)
    except Exception as e:
        raise ValueError(f'cannot read the picture {name!r}: {e}') from None


class _Found:
    """The LEDs of one chain read from the pictures: per LED its lit piece and box, its off piece
    and box (None without an off picture), and whether the lit pieces are bare shapes."""

    def __init__(self, lit, lit_boxes, off, off_boxes, shapes_only):
        self.lit, self.lit_boxes = lit, lit_boxes
        self.off, self.off_boxes = off, off_boxes
        self.shapes_only = shapes_only


_PICTURES = {}  # what was read, by the files (and their times) and the chains' keys
_TOUCH = {}


def _stamp(name):
    path = _picture_path(name)
    return (path, os.path.getmtime(path) if os.path.isfile(path) else None)


def _read_pictures(pictures, specs, design_size):
    """{chain name: _Found} of the chains that have a key colour: the map, lit and off pictures
    read, cut into pieces and placed in design units. Read once per files and chains."""
    names = {kind: pictures[kind] for kind in ('map', 'lit', 'off') if pictures.get(kind)}
    bleed, min_area = pictures.get('bleed', 0), pictures.get('min_area', 4)
    chains_key = json.dumps([{k: spec.get(k) for k in ('name', 'key', 'order', 'count')}
                             for spec in specs], sort_keys=True)
    cache_key = (tuple((kind, _stamp(name)) for kind, name in sorted(names.items())), bleed,
                 min_area, chains_key, tuple(design_size))
    if cache_key in _PICTURES:
        return _PICTURES[cache_key]
    rasters = {kind: _raster(name) for kind, name in names.items()}
    sizes = sorted({(r.width, r.height) for r in rasters.values()})
    if len(sizes) != 1:
        raise ValueError(f'the map, lit and off pictures must have one size, they have {sizes}')
    width, height = sizes[0]
    sx, sy = width / design_size[0], height / design_size[1]

    def box(piece):
        x0, y0, pw, ph, _data = piece
        return (x0 / sx, design_size[1] - (y0 + ph) / sy, pw / sx, ph / sy)

    keys = {spec['name']: tuple(spec['key'][:3]) for spec in specs}
    blobs = read_map(rasters['map'], keys, min_area)
    claimed, result = set(), {}
    for spec in specs:
        segments = order_segments(blobs[spec['name']], spec.get('order'), (width, height),
                                  design_size)
        if 'count' in spec and spec['count'] != len(segments):
            raise ValueError(f"chain {spec['name']!r}: the map has {len(segments)} segments, "
                             f"count says {spec['count']}")
        owner = {i: n for i, n in bleed_owner(segments, width, height, bleed).items()
                 if i not in claimed}
        claimed.update(owner)
        shapes = {i: n for n, segment in enumerate(segments) for i in segment}
        lit_raster = rasters.get('lit')
        lit = cut_pieces(lit_raster, owner if lit_raster else shapes, len(segments), width)
        if 'off' in rasters:
            off = cut_pieces(rasters['off'], owner, len(segments), width)
            off_boxes = [box(piece) for piece in off]
        else:
            off, off_boxes = [None] * len(segments), [None] * len(segments)
        result[spec['name']] = _Found(lit, [box(piece) for piece in lit], off, off_boxes,
                                      lit_raster is None)
    _PICTURES[cache_key] = result
    return result


def _read_touch(name):
    """(width, height, mask) of a touch map, read once per file."""
    key = _stamp(name)
    if key not in _TOUCH:
        raster = _raster(name)
        _TOUCH[key] = (raster.width, raster.height, touch_mask(raster))
    return _TOUCH[key]


def _texture(piece):
    """A texture of a piece (rgba bytes, top row first), or None for an empty piece."""
    if piece is None or not piece[2]:
        return None
    _x, _y, width, height, data = piece
    texture = Texture.create(size=(width, height), colorfmt='rgba')
    texture.blit_buffer(data, colorfmt='rgba', bufferfmt='ubyte')
    texture.flip_vertical()
    return texture


HIDDEN = (0, 0, 0, 0)


class _Led:
    """One LED: its instructions, and the function that shows it lit or off."""

    def __init__(self, group, apply):
        self.group, self.show = group, apply

    @classmethod
    def drawn(cls, mesh, own, look, off_rgba):
        """A drawn shape in its own colour, lit, or in the off look."""
        color = Color(rgba=own)
        group = InstructionGroup()
        group.add(color)
        group.add(mesh)
        off = off_rgba(own, look)

        def apply(on):
            color.rgba = own if on else off

        return cls(group, apply)

    @classmethod
    def pictures(cls, lit_texture, lit_box, off_texture, off_box, own, look, off_rgba,
                 tinted=False):
        """A lit picture and an off picture, one shown at a time. Without an off picture the
        lit one is shown in the off look. `tinted`: the lit picture is a white shape, coloured
        `own`."""
        lit_rgba = tuple(own) if tinted else (1, 1, 1, 1)
        if off_texture is not None:
            off_color = (1, 1, 1, 1) if look[0] else HIDDEN
        else:
            off_texture, off_box = lit_texture, lit_box
            off_color = off_rgba(lit_rgba, look)
        group = InstructionGroup()
        off_instruction, lit_instruction = Color(rgba=off_color), Color(rgba=HIDDEN)
        for color, texture, box in ((off_instruction, off_texture, off_box),
                                    (lit_instruction, lit_texture, lit_box)):
            group.add(color)
            if texture is not None:
                group.add(Rectangle(texture=texture, pos=box[:2], size=box[2:]))

        def apply(on):
            lit_instruction.rgba = lit_rgba if on else HIDDEN
            off_instruction.rgba = HIDDEN if on else off_color

        return cls(group, apply)


class _Chain:
    def __init__(self, spec, leds):
        self.spec, self.leds, self.lit = spec, leds, None


class LedGauge(Gauge):
    """Segments that light up by the value. See the module documentation."""

    design_size = ListProperty([100, 100])
    '''``[width, height]`` of the design box, in the units of :attr:`segments`, :attr:`digits`
    and :attr:`texts`. x runs to the right and y up from the bottom left corner.'''

    segments = DictProperty(DEFAULT_SEGMENTS)
    '''Description of the segments. Today one layout, ``arc``::

        {"layout": "arc", "count": 40, "center": [50, 50],
         "start_angle": -135, "end_angle": 90, "inner": 36, "outer": 44,
         "outer_end": 49, "gap": 0.3, "shape": "wedge"}

    ``count`` segments on a ring around ``center``, from ``start_angle`` to ``end_angle``
    (degrees, clockwise from the top; the low values at the start). ``inner`` and ``outer`` are
    the radii at the start; ``inner_end`` and ``outer_end`` (optional) the radii at the end, so
    the ring can get wider along the arc. ``gap`` (default 0.25) is the empty part of each step.
    ``shape`` is ``wedge`` (default, sides along the radius) or ``block`` (parallel sides).

    A wrong description raises ``ValueError`` when the gauge is made; set later, it is logged
    and nothing is drawn.'''

    bands = ListProperty([])
    '''``[(from, to, color), ...]`` in value units. A segment takes the colour of the first band
    that holds its threshold, else :attr:`color`. The colours never change with the value.'''

    color = ColorProperty([0.2, 1, 0.3, 1])
    '''Colour of a segment that no band holds.'''

    mode = OptionProperty('fill', options=MODES)
    '''``fill``: every segment up to the value is lit, a bar that grows. ``dot``: only the
    segment that holds the value is lit.'''

    show_off_segments = BooleanProperty(True)
    '''Draw the segments that are off, dimly (:attr:`off_opacity`, :attr:`off_color`), so the
    scale and the digits can be read. False draws only the lit ones.'''

    off_opacity = NumericProperty(0.15)
    '''Opacity of an off segment drawn in its own colour.'''

    off_color = ListProperty([])
    '''``[r, g, b, a]``: draw every off segment in this colour instead of its own. Empty
    (default): its own colour at :attr:`off_opacity`.'''

    digits = DictProperty({})
    '''The value in seven-segment digits, drawn as LED segments in the design box::

        {"count": 4, "box": [30, 40, 40, 18], "decimals": 0,
         "thickness": 0.16, "slant": 0.1, "spacing": 0.25, "color": [r, g, b, a]}

    ``count`` digit cells share ``box`` (``[x, y, width, height]``); the value is aligned to the
    right, with ``decimals`` decimals and a decimal point. ``thickness`` is the width of a
    segment as a part of a digit's width (default 0.16), ``spacing`` the room between digits as
    a part of a cell (default 0.25), ``slant`` leans the digits to the right (default 0).
    ``color`` defaults to :attr:`~kivy_garden.gauges.Gauge.label_color`. Unlit digit segments
    have the off look of the gauge. A value that does not fit shows ``-`` in every cell.

    Empty (default): no digits. With digits the readout text is not shown; ``show_label``
    False hides the digits too.'''

    stretch = BooleanProperty(False)
    '''Stretch the design box over the whole widget instead of keeping its aspect ratio.'''

    face_image = StringProperty('')
    '''Background picture of the design box, under the segments: a printed scale, marks, a
    symbol. Its transparent parts show what is behind the gauge. It wins over
    :attr:`face_color`.'''

    face_color = ColorProperty([0, 0, 0, 0])
    '''Background colour of the design box when there is no :attr:`face_image`. Transparent
    (default): no background, what is behind the gauge shows.'''

    texts = ListProperty([])
    '''Fixed texts drawn in the design box, under the readout. Each is an object::

        {"text": "RPM", "pos": [50, 30], "font_size": 7, "color": [1, 1, 1, 1],
         "font_name": "", "bold": false}

    ``pos`` is the centre of the text, in design units. Instead of ``pos``, ``anchor``
    (``left-top`` ... ``right-bottom``, as :attr:`~kivy_garden.gauges.Gauge.anchor`) puts the
    text inside that corner or edge of the box, moved by ``offset`` ``[dx, dy]``. ``font_size``
    (default 8) is in design units, so the text scales with the gauge. ``font_name`` is any font
    Kivy knows, or the path of a font file. There may be any number of texts.'''

    chains = ListProperty([])
    '''Groups of LEDs, each with its own shapes, colours and rule. Empty (default): one chain,
    `main`, from :attr:`segments`. A chain is an object::

        {"name": "rpm", "layout": "arc", ...}               # shapes as in segments
        {"name": "shift", "images": [{"lit": "shift.png", "off": null,
                                      "box": [150, 40, 40, 12]}]}   # a picture per LED
        {"name": "rpm", "key": [255, 255, 255], "count": 32,  # LEDs of the map picture
         "order": {"by": "path", "points": [[14, 0], [14, 80], [200, 80]]}}

    and one rule: ``"mode": "fill"`` or ``"dot"`` over its ``"range"`` (default the gauge's
    range and :attr:`mode`), ``"on": [from, to]`` (lit when ``from <= value < to``; null is an
    open end; or a list of ranges, one per LED), or ``"when": "<state>"`` (lit while that
    entry of :attr:`states` is true). ``color``, ``bands``, ``show_off_segments``,
    ``off_opacity`` and ``off_color`` default to the gauge's. A map chain's LEDs are the blobs of
    its key colour in :attr:`pictures` ``map``, numbered by ``order`` (``angle`` with
    ``center``, ``start_angle`` and ``direction``; ``path`` with ``points``; ``x``, ``-x``,
    ``y`` or ``-y``); ``count``, if given, is checked. See doc/led-pictures.md.'''

    states = DictProperty({})
    '''Named true/false states set by the program, e.g. ``{"oil_warning": True}``, for the
    chains with ``when``.'''

    pictures = DictProperty({})
    '''The gauge drawn as pictures of one size, laid over the design box::

        {"map": "map.png", "lit": "lit.png", "off": "off.png", "bleed": 5, "min_area": 4}

    ``map``: every LED in flat colour on transparency, one key colour per chain. ``lit``
    (optional): every LED lit; without it an LED is its shape in its chain's colour. ``off``
    (optional): every LED off; without it the lit look in the off look. ``bleed``: pixels around
    an LED that belong to it (a glow). The pictures are read once and cut into a piece per LED.'''

    touch_image = StringProperty('')
    '''Touch map: a picture laid over the design box whose opaque pixels are where the gauge
    takes touches. Elsewhere a touch is not handled, so it reaches what is behind. Empty
    (default): the whole design box.'''

    def _build(self):
        self._chains = []
        self._touch = None
        self._digit_colors = []
        self._scale_xy = (1.0, 1.0)
        self._origin = (0.0, 0.0)
        self._text_labels = []
        with self.canvas:
            PushMatrix()
            self._translate = Translate(0, 0)
            self._scale = Scale(1, 1, 1)
            self._face_fill_color = Color(rgba=self.face_color)
            self._face_fill = Rectangle()
            self._face_image_color = Color(1, 1, 1, 0)
            self._face_image_rect = Rectangle()
            self._segment_group = InstructionGroup()
            self.canvas.add(self._segment_group)
            self._digit_group = InstructionGroup()
            self.canvas.add(self._digit_group)
            PopMatrix()
        self._rebuild_segments(strict=True)
        self._rebuild_digits(strict=True)
        self._load_face_image()
        self._load_touch_image()
        self._rebuild_texts(strict=True)
        self.bind(segments=self._rebuild_segments, design_size=self._rebuild_segments,
                  bands=self._rebuild_segments, color=self._rebuild_segments,
                  min_value=self._rebuild_segments, max_value=self._rebuild_segments,
                  chains=self._rebuild_segments, pictures=self._rebuild_segments,
                  touch_image=self._load_touch_image, states=self._refresh_segments,
                  mode=self._refresh_segments, digits=self._rebuild_digits,
                  stretch=self._trigger_layout, face_image=self._load_face_image,
                  face_color=self._load_face_image, texts=self._rebuild_texts,
                  label_color=self._update_digits)
        for name in ('show_off_segments', 'off_opacity', 'off_color'):
            # The off look is part of every LED's instructions
            self.bind(**{name: self._rebuild_segments})
            self.bind(**{name: self._update_digits})

    # --- chains ------------------------------------------------------------------------------

    def _chain_specs(self):
        """The chains of the gauge; without `chains`, `segments` is one chain named `main`."""
        if self.chains:
            return [dict(chain) for chain in self.chains]
        return [dict(self.segments, name='main')]

    def _look(self, chain):
        """(show, opacity, colour) of a chain's off segments: its own keys, else the gauge's."""
        return (chain.get('show_off_segments', self.show_off_segments),
                chain.get('off_opacity', self.off_opacity),
                chain.get('off_color', self.off_color))

    @staticmethod
    def _off_rgba(own, look):
        show, opacity, colour = look
        if not show:
            return (own[0], own[1], own[2], 0)
        if colour and len(colour) == 4:
            return tuple(colour)
        return (own[0], own[1], own[2], own[3] * opacity)

    def _rebuild_segments(self, *args, strict=False):
        try:
            chains = self._build_chains()
        except ValueError as e:
            if strict:
                raise ValueError(f'{type(self).__name__}: {e}') from None
            Logger.warning(f'Gauges: {self.name or type(self).__name__}: {e}; no segments')
            chains = []
        self._segment_group.clear()
        for chain in chains:
            for led in chain.leds:
                self._segment_group.add(led.group)
        self._chains = chains
        self._refresh_segments()

    def _build_chains(self):
        specs = self._chain_specs()
        problems = check_chains(specs, has_map=bool(self.pictures.get('map')))
        if problems:
            raise ValueError('; '.join(problems))
        lo, hi = self.min_value, self.max_value
        keyed = [spec for spec in specs if 'key' in spec]
        pieces = {}
        if keyed:
            pieces = _read_pictures(dict(self.pictures), keyed, list(self.design_size))
        chains = []
        for spec in specs:
            look = self._look(spec)
            color, bands = spec.get('color', self.color), spec.get('bands', self.bands)
            if 'layout' in spec:
                strips = build_segments({k: v for k, v in spec.items() if k in ARC_KEYS})
                leds = self._own_colours(spec, len(strips), color, bands, lo, hi)
                leds = [_Led.drawn(_mesh(strip), own, look, self._off_rgba)
                        for strip, own in zip(strips, leds)]
            elif 'images' in spec:
                owns = self._own_colours(spec, len(spec['images']), color, bands, lo, hi)
                leds = [_Led.pictures(load_texture(image['lit'], self.name), image['box'],
                                      load_texture(image.get('off'), self.name), image['box'],
                                      own, look, self._off_rgba)
                        for image, own in zip(spec['images'], owns)]
            else:
                found = pieces[spec['name']]
                owns = self._own_colours(spec, len(found.lit), color, bands, lo, hi)
                leds = [_Led.pictures(_texture(lit), lit_box, _texture(off), off_box, own, look,
                                      self._off_rgba, tinted=found.shapes_only)
                        for lit, lit_box, off, off_box, own in zip(
                            found.lit, found.lit_boxes, found.off, found.off_boxes, owns)]
            chains.append(_Chain(spec, leds))
        return chains

    def _own_colours(self, spec, count, color, bands, lo, hi):
        """The lit colour of each LED of a chain: by the band that holds its threshold for a
        fill or dot chain, else the chain's colour."""
        if 'on' in spec or 'when' in spec or not count:
            return [tuple(color)] * count
        low, high = spec.get('range', (lo, hi))
        if high <= low:
            return [tuple(color)] * count
        return [band_color(t, bands, color) for t in thresholds(count, low, high)]

    def _refresh_segments(self, *args):
        for chain in getattr(self, '_chains', []):
            chain.lit = None
        self._update_lit()

    def _update_lit(self):
        states = dict(self.states)
        for chain in getattr(self, '_chains', []):
            spec = dict(chain.spec)
            spec.setdefault('mode', self.mode)
            lit = chain_lit(spec, len(chain.leds), self.display_value, self.min_value,
                            self.max_value, states)
            for i, (led, on) in enumerate(zip(chain.leds, lit)):
                if chain.lit is None or chain.lit[i] != on:
                    led.show(on)
            chain.lit = lit

    def _on_display_value(self, *args):
        self._update_lit()

    @property
    def lit(self):
        """Which LEDs are lit now: {chain name: [True/False, ...]} (read only)."""
        return {chain.spec['name']: list(chain.lit or [])
                for chain in getattr(self, '_chains', [])}

    # --- touches -----------------------------------------------------------------------------

    def _load_touch_image(self, *args):
        self._touch = _read_touch(self.touch_image) if self.touch_image else None

    def takes_touch(self, x, y):
        """Whether a point (window coordinates of the parent) is in the gauge's touch area: the
        opaque pixels of :attr:`touch_image`, else the whole design box."""
        ox, oy = self._origin
        sx, sy = self._scale_xy
        dw, dh = self.design_size
        u, v = (x - ox) / sx, (y - oy) / sy  # design units
        if not (0 <= u < dw and 0 <= v < dh):
            return False
        if self._touch is None:
            return True
        width, height, mask = self._touch
        px = min(int(u / dw * width), width - 1)
        py = min(int((dh - v) / dh * height), height - 1)
        return bool(mask[py * width + px])

    def on_touch_down(self, touch):
        # Outside the touch area a touch is neither handled nor consumed: it reaches what is behind
        if not self.takes_touch(*touch.pos):
            return False
        return super().on_touch_down(touch)

    # --- digits ------------------------------------------------------------------------------

    def _rebuild_digits(self, *args, strict=False):
        try:
            cells = digit_shapes(dict(self.digits)) if self.digits else []
        except ValueError as e:
            if strict:
                raise ValueError(f'{type(self).__name__}: {e}') from None
            Logger.warning(f'Gauges: {self.name or type(self).__name__}: {e}; no digits')
            cells = []
        self._digit_group.clear()
        self._digit_colors = []
        decimals = self.digits.get('decimals', 0) if cells else 0
        for shapes in cells:
            colors = {}
            for name in list(DIGIT_NAMES) + (['dp'] if decimals else []):
                colors[name] = Color(0, 0, 0, 0)
                self._digit_group.add(colors[name])
                self._digit_group.add(_mesh(shapes[name]))
            self._digit_colors.append(colors)
        self._update_show_label()
        self._update_digits()

    def _update_digits(self, *args):
        if not self._digit_colors:
            return
        own = tuple(self.digits.get('color', self.label_color))
        off = self._off_rgba(own, (self.show_off_segments, self.off_opacity, self.off_color))
        hidden = (own[0], own[1], own[2], 0)
        value = readout_value(self.value, self.min_value, self.max_value, self.roll_over)
        chars, dots = digit_cells(value, len(self._digit_colors),
                                  self.digits.get('decimals', 0))
        for colors, char, dot in zip(self._digit_colors, chars, dots):
            for name, color in colors.items():
                on = dot if name == 'dp' else name in DIGIT_SEGMENTS[char]
                color.rgba = (own if on else off) if self.show_label else hidden

    def _update_label_text(self, *args):
        super()._update_label_text(*args)
        if getattr(self, '_digit_colors', None):
            self._update_digits()

    def _update_show_label(self, *args):
        """The readout text is shown when :attr:`show_label` is on and there are no digits."""
        if not hasattr(self, '_label'):
            return  # the base class makes the readout after _build
        shown = self._label.parent is self
        wanted = self.show_label and not self.digits
        if wanted and not shown:
            self.add_widget(self._label)
        elif not wanted and shown:
            self.remove_widget(self._label)
        if getattr(self, '_digit_colors', None):
            self._update_digits()

    # --- background and texts ----------------------------------------------------------------

    def _load_face_image(self, *args):
        texture = load_texture(self.face_image, self.name) if self.face_image else None
        self._face_image_rect.texture = texture
        self._face_image_color.a = 1 if texture is not None else 0
        # The colour is the background only when there is no picture
        self._face_fill_color.rgba = (0, 0, 0, 0) if texture is not None else self.face_color
        self._trigger_layout()

    def _rebuild_texts(self, *args, strict=False):
        problems = check_texts(self.texts)
        if problems:
            if strict:
                raise ValueError(f'{type(self).__name__}: ' + '; '.join(problems))
            Logger.warning(f'Gauges: {self.name or type(self).__name__}: '
                           f'{"; ".join(problems)}; no texts')
        for label in self._text_labels:
            self.remove_widget(label)
        self._text_labels = []
        for spec in ([] if problems else self.texts):
            label = Label(text=spec['text'], size_hint=(None, None),
                          font_name=font_path(spec.get('font_name', '')),
                          bold=bool(spec.get('bold', False)),
                          color=list(spec.get('color', (1, 1, 1, 1))))
            label.spec = spec
            label.bind(texture_size=self._on_text_texture)
            # Under the readout
            self.add_widget(label, index=len(self.children))
            self._text_labels.append(label)
        self._trigger_layout()

    def _on_text_texture(self, label, texture_size):
        label.size = texture_size
        self._trigger_layout()

    # --- layout ------------------------------------------------------------------------------

    def _layout(self, *args):
        dw, dh = (max(v, 1e-6) for v in self.design_size)
        sx, sy = self.width / dw, self.height / dh
        if not self.stretch:
            sx = sy = min(sx, sy)
        drawn = (dw * sx, dh * sy)
        shift_x, shift_y = self._anchor_shift(drawn)
        ox = self.x + (self.width - drawn[0]) / 2 + shift_x
        oy = self.y + (self.height - drawn[1]) / 2 + shift_y
        self._origin, self._scale_xy = (ox, oy), (sx, sy)
        self._translate.xy = (ox, oy)
        self._scale.xyz = (sx, sy, 1)
        for rect in (self._face_fill, self._face_image_rect):
            rect.pos, rect.size = (0, 0), (dw, dh)
        self.face_box = [ox, oy, drawn[0], drawn[1]]
        self._place_texts()
        self._label.center = (ox + drawn[0] * (0.5 + self.label_pos_shift[0]),
                              oy + drawn[1] * (0.5 + self.label_pos_shift[1]))

    def _to_widget(self, x, y):
        return (self._origin[0] + x * self._scale_xy[0], self._origin[1] + y * self._scale_xy[1])

    def _place_texts(self):
        dw, dh = self.design_size
        unit = min(self._scale_xy)
        for label in self._text_labels:
            spec = label.spec
            label.font_size = spec.get('font_size', 8) * unit
            if 'anchor' in spec:
                fx, fy = anchor_fractions(spec['anchor'])
                dx, dy = spec.get('offset', (0, 0))
                px, py = self._to_widget(fx * dw + dx, fy * dh + dy)
                label.pos = (px - fx * label.width, py - fy * label.height)
            else:
                label.center = self._to_widget(*spec.get('pos', (dw / 2, dh / 2)))
