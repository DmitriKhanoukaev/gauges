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
from kivy.graphics import (Color, InstructionGroup, Mesh, PopMatrix, PushMatrix, Rectangle, Scale,
                           Translate)
from kivy.logger import Logger
from kivy.properties import (BooleanProperty, ColorProperty, DictProperty, ListProperty,
                             NumericProperty, OptionProperty, StringProperty)
from kivy.uix.label import Label

from .base import Gauge, anchor_fractions, font_path, load_texture, readout_value
from .led_geometry import (DIGIT_SEGMENTS, MODES, band_color, build_segments, digit_cells,
                           digit_shapes, lit_flags, thresholds)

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

    def _build(self):
        self._thresholds = []
        self._segment_colors = []
        self._own_colors = []
        self._lit = None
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
        self._rebuild_texts(strict=True)
        self.bind(segments=self._rebuild_segments, design_size=self._rebuild_segments,
                  bands=self._rebuild_segments, color=self._rebuild_segments,
                  min_value=self._rebuild_segments, max_value=self._rebuild_segments,
                  mode=self._refresh_segments, digits=self._rebuild_digits,
                  stretch=self._trigger_layout, face_image=self._load_face_image,
                  face_color=self._load_face_image, texts=self._rebuild_texts,
                  label_color=self._update_digits)
        for name in ('show_off_segments', 'off_opacity', 'off_color'):
            self.bind(**{name: self._refresh_segments})
            self.bind(**{name: self._update_digits})

    # --- segments ----------------------------------------------------------------------------

    def _rebuild_segments(self, *args, strict=False):
        try:
            strips = build_segments(dict(self.segments))
        except ValueError as e:
            if strict:
                raise ValueError(f'{type(self).__name__}: {e}') from None
            Logger.warning(f'Gauges: {self.name or type(self).__name__}: {e}; no segments')
            strips = []
        lo, hi = self.min_value, self.max_value
        self._thresholds = thresholds(len(strips), lo, hi) if strips and hi > lo else []
        self._segment_group.clear()
        self._own_colors = [band_color(t, self.bands, self.color) for t in self._thresholds]
        self._segment_colors = []
        for strip, own in zip(strips, self._own_colors):
            color = Color(rgba=own)
            self._segment_group.add(color)
            self._segment_group.add(_mesh(strip))
            self._segment_colors.append(color)
        self._refresh_segments()

    def _off_look(self, own):
        if not self.show_off_segments:
            return (own[0], own[1], own[2], 0)
        if len(self.off_color) == 4:
            return tuple(self.off_color)
        return (own[0], own[1], own[2], own[3] * self.off_opacity)

    def _refresh_segments(self, *args):
        self._lit = None
        self._update_lit()

    def _update_lit(self):
        colors = self._segment_colors
        if not colors:
            self._lit = []
            return
        lit = lit_flags(len(colors), self.min_value, self.max_value, self.display_value,
                        self.mode)
        old = self._lit
        for i, (color, own, on) in enumerate(zip(colors, self._own_colors, lit)):
            if old is None or old[i] != on:
                color.rgba = own if on else self._off_look(own)
        self._lit = lit

    def _on_display_value(self, *args):
        self._update_lit()

    @property
    def lit(self):
        """Which segments are lit now, a list of booleans (read only)."""
        return list(self._lit or [])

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
        off = self._off_look(own)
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
