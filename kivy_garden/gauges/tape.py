"""
Tape gauges
===========

The pointer stands still and the scale moves under it: a moving-tape (or
moving-scale) indicator, like the speed and altitude tapes of an aircraft
display or the heading tape of a compass. ``orientation="horizontal"`` moves
the scale left-right, ``"vertical"`` moves it up-down.

:class:`ImageTapeGauge`
    The scale is a long strip image. Only the part around the value is shown,
    by moving the texture coordinates: scrolling is cheap and needs no
    clipping. With ``stretch=True`` the strip fills the widget's thickness and
    the window its length.
:class:`DrawnTapeGauge`
    Ticks, numbers and colour bands are drawn on the canvas from properties.
    No artwork, sharp at any size, and no texture size limit on the range.

The tape (scale, pointer and readout) is laid out in a window rectangle, the
"face". It is the whole widget, unless a stretching :class:`ImageTapeGauge`
makes it thinner. The background always covers the whole widget;
:attr:`TapeGauge.face_color` fills only the face.
"""
import math

from kivy.core.text import Label as CoreLabel
from kivy.graphics import (Color, InstructionGroup, Mesh, Rectangle,
                           StencilPop, StencilPush, StencilUnUse, StencilUse,
                           Triangle)
from kivy.logger import Logger
from kivy.properties import (BooleanProperty, ColorProperty, DictProperty,
                             ListProperty, NumericProperty, OptionProperty,
                             StringProperty)

from .base import Gauge, load_texture, select_look, wrap

__all__ = ('TapeGauge', 'ImageTapeGauge', 'DrawnTapeGauge', 'AMBER',
           'stretch_zoom', 'strip_segments', 'scale_ticks')

AMBER = (1.0, 0.69, 0.0, 1.0)
EPS = 1e-6
_TICK_SIDES = {'horizontal': ('bottom', 'top'), 'vertical': ('left', 'right')}


def stretch_zoom(thickness, length, strip_thickness, min_length=None):
    """Zoom of a stretched strip: its thickness fills `thickness` (scaled up
    or down), unless fewer than `min_length` strip pixels would then fit along
    `length`; then it is scaled to show exactly that."""
    zoom = thickness / strip_thickness
    if min_length:
        zoom = min(zoom, length / min_length)
    return zoom


def strip_segments(start, end, period=None):
    """Splits the window ``start..end`` of a strip into the pieces that the
    strip image has.

    Positions are fractions of the strip length; 0..1 is the image. Returns
    ``(t0, t1, f0, f1)`` per piece: t is the place in the window (0..1), f the
    place in the image. Without `period` only 0..1 exists, so nothing is shown
    beyond the ends. With ``period=(p0, p1)`` the part p0..p1 repeats
    endlessly (roll over).
    """
    length = end - start
    if length <= 0:
        return []
    if period is None:
        f0, f1 = max(start, 0.0), min(end, 1.0)
        if f1 <= f0:
            return []
        return [((f0 - start) / length, (f1 - start) / length, f0, f1)]
    p0, p1 = period
    span = p1 - p0
    pieces = []
    k = math.floor((start - p0) / span)
    while p0 + k * span < end:
        lo = p0 + k * span
        a, b = max(start, lo), min(end, lo + span)
        if b > a:
            pieces.append(((a - start) / length, (b - start) / length,
                           a - k * span, b - k * span))
        k += 1
    return pieces


def scale_ticks(lo, hi, minor, major):
    """``(value, is_major)`` of every multiple of `minor` (or of `major`
    without minor ticks) in ``lo..hi``."""
    step = minor or major
    first, last = math.ceil(lo / step - EPS), math.floor(hi / step + EPS)
    ticks = []
    for k in range(first, last + 1):
        value = round(k * step, 9) + 0.0  # + 0.0 turns -0.0 into 0.0
        q = value / major
        ticks.append((value, abs(q - round(q)) < EPS))
    return ticks


class TapeGauge(Gauge):
    """Base of the tape gauges: fixed pointer, face and readout placement.

    Subclasses draw the scale into ``self._scale_group`` in ``_draw_scale``.
    """

    orientation = OptionProperty('horizontal',
                                 options=('horizontal', 'vertical'))
    '''``horizontal``: the scale moves left-right, ``vertical``: up-down.'''

    pointer_pos = NumericProperty(0.5)
    '''Place of the pointer along the tape: 0 = left/bottom, 1 =
    right/top.'''

    pointer_color = ColorProperty(AMBER)
    '''Colour of the drawn pointer (a line with two marks).'''

    pointer_source = StringProperty('')
    '''Image used as the pointer instead of the drawn one. It is stretched
    over the face, so draw it with its mark at :attr:`pointer_pos`.'''

    pointer_ranges = ListProperty([])
    '''``[(low, high, look), ...]``: another pointer while
    ``low <= value < high``; a look is a colour or an image path. ``None`` is
    an open end. The first matching range wins; outside them
    :attr:`pointer_source` (or :attr:`pointer_color`) is used.'''

    pointer_width = NumericProperty(3)
    '''Width of the drawn pointer line in pixels.'''

    face_color = ColorProperty([0, 0, 0, 0])
    '''Colour filling only the face, behind the scale (seen past its
    ends).'''

    thickness = NumericProperty(None, allownone=True)
    '''Room the tape takes across itself, in pixels: its width when vertical,
    its height when horizontal. None (default): the whole widget. A thinner
    tape leaves room beside it, where
    :attr:`~kivy_garden.gauges.Gauge.anchor` and
    :attr:`~kivy_garden.gauges.Gauge.anchor_offset` place it. For an
    :class:`ImageTapeGauge` at the size it was drawn, give the strip's
    thickness in pixels.'''

    label_background = ColorProperty([0, 0, 0, 0.85])

    def _build(self):
        self._face_rect = (0, 0, 0, 0)  # (x, y, width, height), set by _layout
        self._pointer_look = None
        with self.canvas:
            self._face_color = Color(rgba=self.face_color)
            self._face_fill = Rectangle(size=(0, 0))
        self._scale_group = InstructionGroup()
        self.canvas.add(self._scale_group)
        self._build_pointer()
        self._build_scale()
        self.bind(orientation=self._trigger_layout,
                  thickness=self._trigger_layout,
                  pointer_pos=self._trigger_layout,
                  pointer_width=self._trigger_layout,
                  face_color=self._update_face_color,
                  pointer_color=self._refresh_look,
                  pointer_source=self._refresh_look,
                  pointer_ranges=self._refresh_look)

    def _build_scale(self):
        """Adds the scale's instructions to ``self._scale_group``."""

    def _update_face_color(self, *args):
        self._face_color.rgba = self.face_color

    # --- geometry: t runs along the tape from its left/bottom end, c across
    # it, both in the face ---------------------------------------------------

    def _room(self):
        """(length, thickness) the face may take: the widget's length, and its
        thickness or :attr:`thickness` if that is less."""
        if self.orientation == 'horizontal':
            length, across = self.width, self.height
        else:
            length, across = self.height, self.width
        if self.thickness is not None:
            across = min(across, max(self.thickness, 0))
        return length, across

    def _place_face(self, length, across):
        """(x, y, width, height) of a face `length` long and `across` thick,
        placed in the widget by the anchor. It always takes the whole length,
        so the anchor only moves it across the tape."""
        if self.orientation == 'horizontal':
            w, h = length, across
        else:
            w, h = across, length
        dx, dy = self._anchor_shift((w, h))
        return (self.x + (self.width - w) / 2 + dx,
                self.y + (self.height - h) / 2 + dy, w, h)

    def _face(self):
        """(x, y, width, height) of the face: the room of :meth:`_room`."""
        return self._place_face(*self._room())

    def _stroke_scale(self):
        """Factor for line widths given in pixels (the pointer width)."""
        return 1.0

    def _axis(self):
        """(length along the tape, thickness across it)."""
        _, _, w, h = self._face_rect
        if self.orientation == 'horizontal':
            return w, h
        return h, w

    def _point(self, t, c):
        x, y = self._face_rect[:2]
        if self.orientation == 'horizontal':
            return x + t, y + c
        return x + c, y + t

    def _rect(self, t0, t1, c0, c1):
        """(pos, size) of the area t0..t1 along and c0..c1 across the tape."""
        x, y = self._face_rect[:2]
        if self.orientation == 'horizontal':
            return (x + t0, y + c0), (t1 - t0, c1 - c0)
        return (x + c0, y + t0), (c1 - c0, t1 - t0)

    # --- drawing -----------------------------------------------------------

    def _layout(self, *args):
        self._face_rect = self._face()
        self.face_box = list(self._face_rect)
        self._face_fill.pos = self._face_rect[:2]
        self._face_fill.size = self._face_rect[2:]
        length, thick = self._axis()
        at = self.pointer_pos * length
        self._draw_scale(length, thick, at)
        self._layout_pointer(thick, at)
        self._layout_label(thick, at)

    def _draw_scale(self, length, thick, at):
        raise NotImplementedError

    def _build_pointer(self):
        group = InstructionGroup()
        self._pointer_color = Color(rgba=(0, 0, 0, 0))
        self._pointer_line = Rectangle(size=(0, 0))
        self._pointer_marks = (Triangle(), Triangle())
        self._pointer_image_color = Color(rgba=(1, 1, 1, 0))
        self._pointer_image = Rectangle(size=(0, 0))
        for instruction in (self._pointer_color, self._pointer_line,
                            *self._pointer_marks, self._pointer_image_color,
                            self._pointer_image):
            group.add(instruction)
        self.canvas.add(group)

    def _refresh_look(self, *args):
        self._pointer_look = None
        self._select_look()

    def _select_look(self):
        default = self.pointer_source or self.pointer_color
        look = select_look(self.pointer_ranges, self.value, default)
        key = look if isinstance(look, str) else tuple(look or ())
        if key == self._pointer_look:
            return
        self._pointer_look = key
        if isinstance(look, str):
            texture = load_texture(look, self.name)
            self._pointer_image.texture = texture
            self._pointer_image_color.a = 1 if texture is not None else 0
            self._pointer_color.a = 0
        else:
            self._pointer_color.rgba = look or (0, 0, 0, 0)
            self._pointer_image_color.a = 0

    def _layout_pointer(self, thick, at):
        half = self.pointer_width * self._stroke_scale() / 2
        self._pointer_line.pos, self._pointer_line.size = self._rect(
            at - half, at + half, 0, thick)
        a, h = thick * 0.12, thick * 0.15
        for mark, edge, tip in zip(self._pointer_marks, (0, thick),
                                   (h, thick - h)):
            mark.points = [*self._point(at - a, edge),
                           *self._point(at + a, edge), *self._point(at, tip)]
        # An image pointer covers the whole face
        fx, fy, fw, fh = self._face_rect
        self._pointer_image.pos, self._pointer_image.size = (fx, fy), (fw, fh)

    def _layout_label(self, thick, at):
        cx, cy = self._point(at, thick / 2)
        _, _, w, h = self._face_rect
        self._label.center = (cx + self.label_pos_shift[0] * w,
                              cy + self.label_pos_shift[1] * h)


class ImageTapeGauge(TapeGauge):
    """Tape gauge whose scale is a strip image.

    The strip runs along the tape: a wide image for ``horizontal``, a tall one
    for ``vertical``. It is stretched to the thickness of the face and keeps
    its aspect ratio along the tape, unless :attr:`visible_span` is given. Two
    marks tie values to pixels (:attr:`scale_value_range`,
    :attr:`scale_pixel_range`), so the strip may have margins. With
    :attr:`~kivy_garden.gauges.Gauge.roll_over` the part from ``min_value`` to
    ``max_value`` repeats, so it must end as it starts.

    By default the face is the whole widget and :attr:`visible_span`, if
    given, is the exact range shown (the strip is then distorted when the
    widget has another shape). With :attr:`stretch` the strip keeps its
    aspect ratio and fills the thickness of the widget (scaled up or down),
    and the face takes the whole length: the window shows as much scale as
    fits. :attr:`visible_span` is then the minimum range shown: if filling the
    thickness would show less, the strip is scaled down and the face is
    thinner than the widget. :attr:`~TapeGauge.thickness` limits the room the
    strip may fill. A face thinner than the widget is placed across it by the
    anchor (centred by default). Pointer and readout move and scale with the
    face.
    """

    source = StringProperty('')
    '''The strip image.'''

    scale_value_range = ListProperty([])
    '''``(value_a, value_b)``: the values of two marks on the strip.'''

    scale_pixel_range = ListProperty([])
    '''``(pixel_a, pixel_b)``: where these marks are, in pixels from the left
    (horizontal) or top (vertical) edge, as read in an image editor. Empty:
    the two ends of the strip.'''

    visible_span = NumericProperty(None, allownone=True)
    '''Range of values shown along the face (the minimum range with
    :attr:`stretch`). None keeps the aspect ratio of the strip.'''

    stretch = BooleanProperty(False)
    '''True: the strip fills the widget's thickness (or
    :attr:`~TapeGauge.thickness`) and the window its length.'''

    def _build_scale(self):
        self._pieces = []
        self._texture = None
        self._scale_group.add(Color(1, 1, 1, 1))
        self._setup_strip(strict=True)
        for name in ('source', 'orientation', 'scale_value_range',
                     'scale_pixel_range'):
            self.fbind(name, self._setup_strip)
        self.bind(visible_span=self._trigger_layout,
                  stretch=self._trigger_layout)

    def _setup_strip(self, *args, strict=False):
        self._texture = None
        self._trigger_layout()
        if not self.source:
            return
        if len(self.scale_value_range) != 2:
            Logger.warning(f'Gauges: {self.name or "ImageTapeGauge"} needs '
                           'scale_value_range (two values)')
            return
        texture = load_texture(self.source, self.name)
        if texture is None:
            return
        w, h = texture.size
        if self.orientation == 'horizontal':
            self._strip_length, self._strip_thickness = w, h
        else:
            self._strip_length, self._strip_thickness = h, w
        v_a, v_b = self.scale_value_range
        p_a, p_b = (self.scale_pixel_range
                    if len(self.scale_pixel_range) == 2
                    else (0, self._strip_length))
        if v_a == v_b or p_a == p_b:
            message = ('ImageTapeGauge needs two different marks in '
                       'scale_value_range and scale_pixel_range')
            if strict:
                raise ValueError(message)
            Logger.warning(f'Gauges: {self.name}: {message}')
            return
        self._v_a, self._p_a = v_a, p_a
        self._px_per_unit = (p_b - p_a) / (v_b - v_a)
        self._texture = texture
        for rect in self._pieces:
            rect.texture = texture

    def _face(self):
        if not self.stretch or self._texture is None:
            return super()._face()
        length, room = self._room()
        min_length = None
        if self.visible_span:
            min_length = self.visible_span * abs(self._px_per_unit)
        across = self._strip_thickness * stretch_zoom(
            room, length, self._strip_thickness, min_length)
        return self._place_face(length, across)

    def _stroke_scale(self):
        if not self.stretch or self._texture is None:
            return 1.0
        return self._axis()[1] / self._strip_thickness

    def _fraction(self, value):
        """Place of `value` on the strip, as a fraction of its length from the
        left or bottom end."""
        f = ((self._p_a + (value - self._v_a) * self._px_per_unit)
             / self._strip_length)
        return f if self.orientation == 'horizontal' else 1.0 - f

    def _draw_scale(self, length, thick, at):
        if self._texture is None or length <= 0 or thick <= 0:
            for rect in self._pieces:
                rect.size = (0, 0)
            return
        if self.visible_span and not self.stretch:
            zoom = length / (self.visible_span * abs(self._px_per_unit))
        else:
            # Stretched: the face is already as thick as the zoom allows, so
            # the strip is never distorted
            zoom = thick / self._strip_thickness
        per_px = 1.0 / (zoom * self._strip_length)  # strip fraction per pixel
        centre = self._fraction(self.display_value)
        period = None
        if self.roll_over:
            a = self._fraction(self.min_value)
            b = self._fraction(self.max_value)
            period = (min(a, b), max(a, b))
        pieces = strip_segments(centre - at * per_px,
                                centre + (length - at) * per_px, period)
        while len(self._pieces) < len(pieces):
            rect = Rectangle(texture=self._texture)
            self._scale_group.add(rect)
            self._pieces.append(rect)
        for rect, (t0, t1, f0, f1) in zip(self._pieces, pieces):
            rect.pos, rect.size = self._rect(t0 * length, t1 * length,
                                             0, thick)
            rect.tex_coords = self._tex_coords(f0, f1)
        for rect in self._pieces[len(pieces):]:
            rect.size = (0, 0)

    def _tex_coords(self, f0, f1):
        # Interpolated from the texture's own corners, so flipped and atlas
        # textures work too
        tc = self._texture.tex_coords
        bl, br, tl = (tc[0], tc[1]), (tc[2], tc[3]), (tc[6], tc[7])
        if self.orientation == 'horizontal':
            corners = ((f0, 0), (f1, 0), (f1, 1), (f0, 1))
        else:
            corners = ((0, f0), (1, f0), (1, f1), (0, f1))
        coords = []
        for fx, fy in corners:
            coords += [bl[0] + fx * (br[0] - bl[0]) + fy * (tl[0] - bl[0]),
                       bl[1] + fx * (br[1] - bl[1]) + fy * (tl[1] - bl[1])]
        return coords


class DrawnTapeGauge(TapeGauge):
    """Tape gauge whose scale (ticks, numbers, colour bands) is drawn on the
    canvas."""

    MAJOR_TICK_WIDTH = 3
    MINOR_TICK_WIDTH = 2
    SPINE_WIDTH = 2

    visible_span = NumericProperty(None, allownone=True)
    '''Range of values shown along the widget. None: a third of
    ``min_value..max_value``.'''

    major_tick = NumericProperty(10)
    '''Numbered ticks on the multiples of this. Must be above 0.'''

    minor_tick = NumericProperty(2)
    '''Plain ticks in between. 0 for none.'''

    major_tick_length = NumericProperty(0.3)
    '''Length of a major tick, in units of the tape thickness.'''

    minor_tick_length = NumericProperty(0.15)
    '''Length of a minor tick, in units of the tape thickness.'''

    tick_side = StringProperty('')
    '''Edge of the ticks: ``bottom``/``top`` (horizontal), ``left``/``right``
    (vertical). Empty: bottom or left.'''

    tick_color = ColorProperty([1, 1, 1, 1])
    '''Colour of the ticks and the spine.'''

    tick_label_format = StringProperty('{0:.0f}')
    '''Format of the numbers.'''

    tick_labels = DictProperty({})
    '''``{value: text}`` replaces some numbers, e.g.
    ``{0: "N", 90: "E"}``.'''

    tick_label_color = ColorProperty([1, 1, 1, 1])
    '''Colour of the numbers.'''

    tick_label_font_size = NumericProperty(None, allownone=True)
    '''Font size of the numbers. None: fitted to the tape thickness and the
    tick spacing.'''

    bands = ListProperty([])
    '''``[(from, to, color), ...]``: coloured ranges along the tick edge.'''

    band_width = NumericProperty(0.08)
    '''Width of the bands, in units of the tape thickness.'''

    reverse = BooleanProperty(False)
    '''Values grow to the left / downwards.'''

    background_color = ColorProperty([0.06, 0.07, 0.08, 1])

    def _build_scale(self):
        if self.major_tick <= 0:
            raise ValueError('DrawnTapeGauge needs major_tick > 0')
        if self.tick_side and \
                self.tick_side not in _TICK_SIDES[self.orientation]:
            raise ValueError(f'tick_side {self.tick_side!r} does not fit a '
                             f'{self.orientation} tape')
        self._textures = {}
        self._textures_font_size = None
        self._label_rects = []
        # Everything is clipped to the face, so ticks and numbers slide in and
        # out at the ends
        group = self._scale_group
        self._stencil = (Rectangle(), Rectangle())
        self._bands = InstructionGroup()
        self._ticks_color = Color(rgba=self.tick_color)
        self._ticks = Mesh(mode='triangles')
        self._tick_labels = InstructionGroup()
        for instruction in (StencilPush(), self._stencil[0], StencilUse(),
                            self._bands, self._ticks_color, self._ticks,
                            Color(1, 1, 1, 1), self._tick_labels,
                            StencilUnUse(), self._stencil[1], StencilPop()):
            group.add(instruction)
        self.bind(tick_color=self._update_tick_color,
                  tick_label_color=self._reset_textures,
                  tick_label_format=self._reset_textures,
                  tick_labels=self._reset_textures)
        for name in ('visible_span', 'major_tick', 'minor_tick',
                     'major_tick_length', 'minor_tick_length', 'tick_side',
                     'tick_label_font_size', 'bands', 'band_width',
                     'reverse'):
            self.fbind(name, self._trigger_layout)

    def _update_tick_color(self, *args):
        self._ticks_color.rgba = self.tick_color

    def _reset_textures(self, *args):
        self._textures.clear()
        self._trigger_layout()

    def _far_edge(self):
        sides = _TICK_SIDES[self.orientation]
        side = self.tick_side if self.tick_side in sides else sides[0]
        return side == sides[1]

    def _across(self, thick, d0, d1):
        """c0..c1 of the band d0..d1 measured from the tick edge inwards."""
        return (thick - d1, thick - d0) if self._far_edge() else (d0, d1)

    def _font_size(self, thick, spacing):
        if self.tick_label_font_size:
            return self.tick_label_font_size
        room = thick * (1 - self.major_tick_length - 0.05)
        if self.orientation == 'horizontal':
            size = min(0.5 * room, 0.45 * spacing)
        else:
            size = min(0.4 * room, 0.6 * spacing)
        return max(8, int(size))

    def _tick_text(self, value):
        if self.roll_over:
            value = round(wrap(value, self.min_value, self.max_value), 9) + 0.0
        for key, text in self.tick_labels.items():
            if abs(float(key) - value) < EPS:
                return text
        return self.tick_label_format.format(value)

    def _texture_for(self, text, font_size):
        if font_size != self._textures_font_size:
            self._textures.clear()
            self._textures_font_size = font_size
        texture = self._textures.get(text)
        if texture is None:
            core = CoreLabel(text=text, font_size=font_size, bold=True,
                             color=self.tick_label_color)
            core.refresh()
            texture = self._textures[text] = core.texture
        return texture

    def _draw_scale(self, length, thick, at):
        fx, fy, fw, fh = self._face_rect
        for rect in self._stencil:
            rect.pos, rect.size = (fx, fy), (fw, fh)
        span = self.visible_span or (self.max_value - self.min_value) / 3.0
        if length <= 0 or thick <= 0 or span <= 0 or self.major_tick <= 0:
            self._ticks.vertices, self._ticks.indices = [], []
            self._bands.clear()
            for rect in self._label_rects:
                rect.size = (0, 0)
            return
        # Screen pixels per unit, signed
        ppu = length / span * (-1 if self.reverse else 1)
        dv = self.display_value

        def place(v):
            return at + (v - dv) * ppu

        lo, hi = sorted((dv - at / ppu, dv + (length - at) / ppu))
        font_size = self._font_size(thick, self.major_tick * abs(ppu))
        # Numbers whose tick is just outside the window still show partly
        margin = ((2 if self.orientation == 'horizontal' else 1)
                  * font_size / abs(ppu))
        lo, hi = lo - margin, hi + margin
        if not self.roll_over:
            lo, hi = max(lo, self.min_value), min(hi, self.max_value)

        vertices, indices = [], []

        def quad(t0, t1, c0, c1):
            n = len(vertices) // 4
            (x, y), (w, h) = self._rect(t0, t1, c0, c1)
            vertices.extend((x, y, 0, 0, x + w, y, 0, 0,
                             x + w, y + h, 0, 0, x, y + h, 0, 0))
            indices.extend((n, n + 1, n + 2, n + 2, n + 3, n))

        if hi > lo:
            t0, t1 = sorted((place(lo), place(hi)))
            quad(t0, t1, *self._across(thick, 0, self.SPINE_WIDTH))
        self._draw_bands(thick, place, lo, hi)

        label_c = sum(self._across(
            thick, (self.major_tick_length + 0.05) * thick, thick)) / 2
        used = 0
        ticks = (scale_ticks(lo, hi, self.minor_tick, self.major_tick)
                 if hi >= lo else [])
        for v, major in ticks:
            t = place(v)
            half = (self.MAJOR_TICK_WIDTH if major
                    else self.MINOR_TICK_WIDTH) / 2
            depth = (self.major_tick_length if major
                     else self.minor_tick_length) * thick
            quad(t - half, t + half, *self._across(thick, 0, depth))
            if major:
                texture = self._texture_for(self._tick_text(v), font_size)
                if used == len(self._label_rects):
                    self._label_rects.append(Rectangle())
                    self._tick_labels.add(self._label_rects[-1])
                rect = self._label_rects[used]
                used += 1
                x, y = self._point(t, label_c)
                rect.texture = texture
                rect.size = texture.size
                rect.pos = (x - texture.width / 2, y - texture.height / 2)
        for rect in self._label_rects[used:]:
            rect.size = (0, 0)
        self._ticks.vertices = vertices
        self._ticks.indices = indices

    def _draw_bands(self, thick, place, lo, hi):
        self._bands.clear()
        c0, c1 = self._across(thick, 0, self.band_width * thick)
        period = self.max_value - self.min_value
        for b0, b1, rgba in self.bands:
            # With roll over a band repeats every period
            if self.roll_over:
                ks = range(math.floor((lo - b1) / period),
                           math.ceil((hi - b0) / period) + 1)
            else:
                ks = (0,)
            for k in ks:
                a, b = max(b0 + k * period, lo), min(b1 + k * period, hi)
                if b <= a:
                    continue
                t0, t1 = sorted((place(a), place(b)))
                pos, size = self._rect(t0, t1, c0, c1)
                self._bands.add(Color(rgba=rgba))
                self._bands.add(Rectangle(pos=pos, size=size))
