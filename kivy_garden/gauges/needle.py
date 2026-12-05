"""
Needle gauge
============

:class:`NeedleGauge` turns a needle image over a dial image: a round dial, or
half of one (``orientation``). The needle turns by :attr:`degrees_per_unit`
per unit of the value, from :attr:`zero_angle` at the value 0.

The images are drawn with canvas instructions (no child widgets), so changing
the value only changes one rotation.

Based on the ``Gauge`` widget of kivy-garden/garden.gauge by Julien
Hautefeuille (MIT license).
"""
import os

from kivy.graphics import Color, PopMatrix, PushMatrix, Rectangle, Rotate
from kivy.logger import Logger
from kivy.properties import (BooleanProperty, ListProperty, NumericProperty,
                             ObjectProperty, OptionProperty, StringProperty)

from .base import Gauge, load_texture, select_look

__all__ = ('NeedleGauge', 'anchor_fractions', 'image_shift', 'fit_size',
           'needle_angle', 'PIVOTS')

DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data')
DEFAULT_DIAL = os.path.join(DATA_DIR, 'dial.png')
DEFAULT_NEEDLE = os.path.join(DATA_DIR, 'needle.png')

# Pivot of the needle per orientation, from the centre of the dial in units of
# its drawn width and height. A "left" half dial is the left half of a round
# one, so its pivot is on its right edge.
PIVOTS = {
    'round': (0, 0),
    'left': (0.5, 0),
    'right': (-0.5, 0),
    'top': (0, -0.5),
    'bottom': (0, 0.5),
}

_ANCHOR_X = {'left': 0.0, 'center': 0.5, 'right': 1.0}
_ANCHOR_Y = {'bottom': 0.0, 'center': 0.5, 'top': 1.0}


def anchor_fractions(anchor):
    """(fx, fy): place of the drawn image in its box, 0 = left/bottom,
    1 = right/top. `anchor` is left/center/right, top/center/bottom or
    ``"x-y"`` (e.g. ``"right-bottom"``)."""
    fx = fy = 0.5
    parts = anchor.split('-') if isinstance(anchor, str) else []
    if not 1 <= len(parts) <= 2:
        raise ValueError(f'wrong anchor {anchor!r}')
    for part in parts:
        if part in _ANCHOR_X and part != 'center':
            fx = _ANCHOR_X[part]
        elif part in _ANCHOR_Y and part != 'center':
            fy = _ANCHOR_Y[part]
        elif part != 'center':
            raise ValueError(f'wrong anchor {anchor!r}')
    return fx, fy


def image_shift(box_size, drawn_size, anchor='center', offset=(0, 0)):
    """Shift (dx, dy) of the drawn image from the centred position, for the
    anchor and the offset. The offset is in fractions of the drawn size (y
    up). The image always stays inside the box."""
    shift = []
    for axis, fraction in enumerate(anchor_fractions(anchor)):
        room = max(box_size[axis] - drawn_size[axis], 0)
        wanted = room * fraction + offset[axis] * drawn_size[axis]
        shift.append(min(max(wanted, 0), room) - room / 2)
    return tuple(shift)


def fit_size(image_size, box_size, stretch):
    """Size of an image drawn in a box, keeping its aspect ratio. With
    `stretch` it is scaled (up or down) to fit the box, else it keeps its
    native size and is only scaled down when it does not fit."""
    iw, ih = image_size
    bw, bh = box_size
    if iw <= 0 or ih <= 0:
        return 0.0, 0.0
    ratio = max(min(bw / iw, bh / ih), 0)
    if not stretch:
        ratio = min(ratio, 1.0)
    return iw * ratio, ih * ratio


def needle_angle(value, zero_angle, degrees_per_unit, direction):
    """Rotation of the needle image in degrees, counter-clockwise as Kivy
    turns: `zero_angle` at the value 0, then `degrees_per_unit` per unit,
    clockwise for ``"cw"``."""
    turn = value * degrees_per_unit
    return zero_angle - turn if direction == 'cw' else zero_angle + turn


class NeedleGauge(Gauge):
    """A needle turning over a dial.

    The needle image is drawn pointing up, with the pivot in its middle; it
    is scaled with the dial. The value readout is at the centre of the dial,
    moved by :attr:`~kivy_garden.gauges.Gauge.label_pos_shift`.
    """

    dial_source = StringProperty(DEFAULT_DIAL)
    '''Image of the dial (the scale). Default: a 0..100 dial shipped with
    the package.'''

    needle_source = StringProperty(DEFAULT_NEEDLE)
    '''Image of the needle, pointing up, pivot in the middle.'''

    needle_ranges = ListProperty([])
    '''``[(low, high, source), ...]``: another needle image while
    ``low <= value < high`` (e.g. a red needle in the alarm range). ``None``
    is an open end. The first matching range wins; outside them
    :attr:`needle_source` is used.'''

    orientation = OptionProperty('round', options=tuple(PIVOTS))
    '''Which part of a round dial the image is: ``round`` (the whole dial,
    pivot in the centre) or the ``left``/``right``/``top``/``bottom`` half
    (pivot on the straight edge).'''

    pivot_offset = ObjectProperty(None, allownone=True)
    '''``(x, y)``: pivot of the needle from the centre of the dial, in units
    of its drawn width and height. None takes it from :attr:`orientation`.'''

    zero_angle = NumericProperty(135)
    '''Rotation of the needle (degrees, counter-clockwise from up) at the
    value 0.'''

    degrees_per_unit = NumericProperty(2.7)
    '''Degrees the needle turns per unit of the value.'''

    direction = OptionProperty('cw', options=('cw', 'ccw'))
    '''Way the needle turns when the value grows.'''

    stretch = BooleanProperty(False)
    '''True: the dial is scaled (up or down) to the largest size that fits the
    widget. False: drawn at its native size, only shrunk when it does not
    fit. The needle is scaled with it.'''

    anchor = StringProperty('center')
    '''Where the dial sits in the widget: left/center/right,
    top/center/bottom or ``"x-y"`` (e.g. ``"right-bottom"``).'''

    anchor_offset = ListProperty([0, 0])
    '''Extra ``(dx, dy)`` shift of the dial, in fractions of its drawn size
    (y up). The dial is kept inside the widget.'''

    def _build(self):
        anchor_fractions(self.anchor)  # a wrong value fails at once
        self._dial_texture = None
        self._needle_texture = None
        self._needle_file = None
        self._bad_anchor = None
        with self.canvas:
            Color(1, 1, 1, 1)
            self._dial_rect = Rectangle(size=(0, 0))
            PushMatrix()
            self._rotate = Rotate(angle=0, origin=(0, 0))
            self._needle_rect = Rectangle(size=(0, 0))
            PopMatrix()
        self._load_dial()
        self.bind(dial_source=self._load_dial,
                  needle_source=self._refresh_look,
                  needle_ranges=self._refresh_look,
                  orientation=self._trigger_layout,
                  pivot_offset=self._trigger_layout,
                  stretch=self._trigger_layout,
                  anchor=self._trigger_layout,
                  anchor_offset=self._trigger_layout,
                  zero_angle=self._turn,
                  degrees_per_unit=self._turn,
                  direction=self._turn)

    def _load_dial(self, *args):
        self._dial_texture = load_texture(self.dial_source, self.name)
        self._dial_rect.texture = self._dial_texture
        self._trigger_layout()

    def _select_look(self):
        source = select_look(self.needle_ranges, self.value,
                             self.needle_source)
        if source == self._needle_file:
            return
        self._needle_file = source
        self._needle_texture = load_texture(source, self.name)
        self._needle_rect.texture = self._needle_texture
        self._trigger_layout()

    def _turn(self, *args):
        self._rotate.angle = needle_angle(
            self.display_value, self.zero_angle, self.degrees_per_unit,
            self.direction)

    def _on_display_value(self, *args):
        self._turn()

    def _shift(self, dial):
        try:
            return image_shift(self.size, dial, self.anchor,
                               self.anchor_offset)
        except ValueError:
            if self._bad_anchor != self.anchor:
                self._bad_anchor = self.anchor
                Logger.warning(f'Gauges: {self.name or "NeedleGauge"} has a '
                               f'wrong anchor {self.anchor!r}, centred')
            return 0.0, 0.0

    def _layout(self, *args):
        dial = (0.0, 0.0)
        if self._dial_texture is not None:
            dial = fit_size(self._dial_texture.size, self.size, self.stretch)
        shift_x, shift_y = self._shift(dial)
        cx, cy = self.center_x + shift_x, self.center_y + shift_y
        self._dial_rect.pos = (cx - dial[0] / 2, cy - dial[1] / 2)
        self._dial_rect.size = dial

        offset = self.pivot_offset
        if offset is None:
            offset = PIVOTS[self.orientation]
        px, py = cx + dial[0] * offset[0], cy + dial[1] * offset[1]
        # The needle is fitted in a square as large as the longer side of the
        # dial, centred on the pivot
        side = max(dial)
        needle = (0.0, 0.0)
        if self._needle_texture is not None:
            needle = fit_size(self._needle_texture.size, (side, side),
                              self.stretch)
        self._needle_rect.pos = (px - needle[0] / 2, py - needle[1] / 2)
        self._needle_rect.size = needle
        self._rotate.origin = (px, py)
        self._turn()

        self._label.center = (cx + self.label_pos_shift[0] * dial[0],
                              cy + self.label_pos_shift[1] * dial[1])
