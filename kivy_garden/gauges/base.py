"""
Gauge base
==========

:class:`Gauge` holds what every gauge of this package has in common: the value
and its range, the optional glide to a new value, the readout label, the
background, the "look by value" ranges and the ``on_double_tap`` event.
Subclasses draw the gauge itself.
"""
from kivy.animation import Animation
from kivy.clock import Clock
from kivy.core.image import Image as CoreImage
from kivy.graphics import Color, Rectangle
from kivy.logger import Logger
from kivy.properties import (BooleanProperty, ColorProperty, ListProperty,
                             NumericProperty, StringProperty)
from kivy.resources import resource_find
from kivy.uix.label import Label
from kivy.uix.widget import Widget

__all__ = ('Gauge', 'wrap', 'readout_value', 'shortest_target',
           'select_look', 'load_texture', 'anchor_fractions', 'image_shift',
           'font_path')


def font_path(name):
    """The font of `name`: a font Kivy knows or the path of a font file; empty
    gives Kivy's default font."""
    return name or 'Roboto'


_ANCHOR_X = {'left': 0.0, 'center': 0.5, 'right': 1.0}
_ANCHOR_Y = {'bottom': 0.0, 'center': 0.5, 'top': 1.0}


def anchor_fractions(anchor):
    """(fx, fy): place of the drawn gauge in its box, 0 = left/bottom,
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
    """Shift (dx, dy) of the drawn gauge from the centred position, for the
    anchor and the offset. The offset is in fractions of the drawn size (y
    up). The drawing always stays inside the box."""
    shift = []
    for axis, fraction in enumerate(anchor_fractions(anchor)):
        room = max(box_size[axis] - drawn_size[axis], 0)
        wanted = room * fraction + offset[axis] * drawn_size[axis]
        shift.append(min(max(wanted, 0), room) - room / 2)
    return tuple(shift)


def wrap(value, lo, hi):
    """`value` folded into ``lo..hi``, where `hi` is the same point as `lo`."""
    return lo + (value - lo) % (hi - lo)


def readout_value(value, lo, hi, roll_over):
    """The number to show: the true value, or on a roll-over scale (a
    heading) the point on the circle."""
    if roll_over and hi > lo:
        return round(wrap(value, lo, hi), 9) + 0.0
    return value


def shortest_target(current, target, lo, hi):
    """The value nearest to `current` that equals `target` on the roll-over
    scale ``lo..hi``. Animating to it turns the short way: from 350 to 10 it
    passes 360 (= 0), not 180."""
    span = hi - lo
    delta = (target - current) % span
    if delta > span / 2:
        delta -= span
    return current + delta


def select_look(ranges, value, default):
    """The look of the first ``(low, high, look)`` range with
    ``low <= value < high``, else `default`. ``None`` is an open end."""
    for low, high, look in ranges:
        if (low is None or low <= value) and (high is None or value < high):
            return look
    return default


def load_texture(source, owner=''):
    """The texture of an image file (found with
    :func:`kivy.resources.resource_find`), or None if it cannot be loaded."""
    if not source:
        return None
    path = resource_find(source) or source
    try:
        return CoreImage(path).texture
    except Exception as e:
        Logger.warning(f'Gauges: {owner or "gauge"} cannot load '
                       f'{source!r}: {e}')
        return None


class Gauge(Widget):
    """Base class of the gauges. It does not draw a gauge by itself.

    :Events:
        `on_double_tap`
            Fired when the gauge is tapped twice within
            :attr:`double_tap_time`.
    """

    value = NumericProperty(0)
    '''The value shown. It may be outside :attr:`min_value` ..
    :attr:`max_value`: the gauge stops at the ends, the readout shows the true
    value.'''

    min_value = NumericProperty(0)
    '''Lowest value of the scale.'''

    max_value = NumericProperty(100)
    '''Highest value of the scale. Must be above :attr:`min_value`.'''

    roll_over = BooleanProperty(False)
    '''If True, :attr:`min_value` and :attr:`max_value` are the same point
    (a heading 0..360): values are wrapped instead of clamped.'''

    display_value = NumericProperty(0)
    '''The value the gauge shows right now: :attr:`value` clamped (or wrapped)
    and animated. Read only.'''

    face_box = ListProperty([0, 0, 0, 0])
    '''``[x, y, width, height]`` of the drawn gauge (the dial image, or the
    face of a tape) in the coordinates of the widget's parent, as placed by
    :attr:`stretch`, :attr:`anchor` and :attr:`anchor_offset`. It may be
    smaller than the widget. Bind to it to place something over the gauge.
    Read only.'''

    animation_duration = NumericProperty(0)
    '''Seconds the gauge glides to a new value. 0 jumps.'''

    show_label = BooleanProperty(True)
    '''Show the value readout.'''

    label_format = StringProperty('[b]{0:.0f}[/b]')
    '''Format of the readout (``str.format`` with the value, markup on).'''

    label_font_size = NumericProperty(18)
    '''Font size of the readout.'''

    label_font_name = StringProperty('')
    '''Font of the readout: empty for Kivy's default, a font Kivy knows, or
    the path of a font file.'''

    label_color = ColorProperty([1, 1, 1, 1])
    '''Text colour of the readout.'''

    label_background = ColorProperty([0, 0, 0, 0])
    '''Colour of the box behind the readout.'''

    label_pos_shift = ListProperty([0, 0])
    '''Shift of the readout from its place, in units of the gauge's drawn
    width and height.'''

    background_color = ColorProperty([0, 0, 0, 0])
    '''Colour filling the whole widget, behind the gauge.'''

    background_image = StringProperty('')
    '''Image stretched over the whole widget, on top of
    :attr:`background_color`. Empty for none.'''

    anchor = StringProperty('center')
    '''Where the gauge sits in the widget when it is smaller than it:
    left/center/right, top/center/bottom or ``"x-y"`` (e.g.
    ``"right-bottom"``). A tape fills its length, so only the part across it
    counts (left/right for a vertical tape, top/bottom for a horizontal one).
    '''

    anchor_offset = ListProperty([0, 0])
    '''Extra ``(dx, dy)`` shift of the gauge, in fractions of its drawn size
    (y up). The gauge is kept inside the widget.'''

    double_tap_time = NumericProperty(0.25)
    '''Longest time in seconds between the taps of a double-tap.'''

    name = StringProperty('')
    '''Free name of the gauge, e.g. to tell gauges apart in a callback.'''

    __events__ = ('on_double_tap',)

    def __init__(self, **kwargs):
        value_given = 'value' in kwargs
        super().__init__(**kwargs)
        if self.max_value <= self.min_value:
            raise ValueError(
                f'{type(self).__name__} needs max_value > min_value')
        if not value_given:
            self.value = min(max(self.value, self.min_value), self.max_value)
        anchor_fractions(self.anchor)  # a wrong value fails at once
        self._bad_anchor = None
        self._last_tap = None
        self._trigger_layout = Clock.create_trigger(self._layout, -1)
        with self.canvas.before:
            self._background_color = Color(rgba=self.background_color)
            self._background_rect = Rectangle()
            self._background_image_color = Color(1, 1, 1, 0)
            self._background_image_rect = Rectangle()
        self._build()
        # Added after the gauge's own drawing, so the readout is on top
        self._label = Label(markup=True, size_hint=(None, None))
        with self._label.canvas.before:
            self._label_box_color = Color(rgba=self.label_background)
            self._label_box = Rectangle()
        self._label.bind(pos=self._layout_label_box,
                         size=self._layout_label_box,
                         texture_size=self._on_label_texture)
        self._update_label_style()
        self._update_show_label()
        self._update_background_color()
        self._load_background_image()
        self.bind(pos=self._on_geometry, size=self._on_geometry,
                  background_color=self._update_background_color,
                  background_image=self._load_background_image,
                  value=self._on_value, min_value=self._on_value,
                  max_value=self._on_value, roll_over=self._on_value,
                  display_value=self._on_display_value,
                  show_label=self._update_show_label,
                  label_format=self._update_label_text,
                  label_font_size=self._update_label_style,
                  label_font_name=self._update_label_style,
                  label_color=self._update_label_style,
                  label_background=self._update_label_style,
                  label_pos_shift=self._trigger_layout,
                  anchor=self._trigger_layout,
                  anchor_offset=self._trigger_layout)
        self._on_value()
        self._trigger_layout()

    def _anchor_shift(self, drawn_size):
        """Shift of a drawing of `drawn_size` from the centre of the widget,
        by :attr:`anchor` and :attr:`anchor_offset`. A wrong anchor set at run
        time is logged once and centres the drawing."""
        try:
            return image_shift(self.size, drawn_size, self.anchor,
                               self.anchor_offset)
        except ValueError:
            if self._bad_anchor != self.anchor:
                self._bad_anchor = self.anchor
                Logger.warning(f'Gauges: {self.name or type(self).__name__} '
                               f'has a wrong anchor {self.anchor!r}, centred')
            return 0.0, 0.0

    # --- to be made by subclasses ------------------------------------------

    def _build(self):
        """Adds the drawing of the gauge to the canvas."""

    def _layout(self, *args):
        """Places the drawing and the readout (``self._label``), and sets
        :attr:`face_box`."""
        self.face_box = [self.x, self.y, self.width, self.height]
        self._label.center = self.center

    def _select_look(self):
        """Applies the look that the ranges give for :attr:`value`."""

    def _on_display_value(self, *args):
        self._trigger_layout()

    # --- value -------------------------------------------------------------

    def _on_value(self, *args):
        self._select_look()
        self._update_label_text()
        lo, hi = self.min_value, self.max_value
        if hi <= lo:
            return
        if self.roll_over:
            target = wrap(self.value, lo, hi)
        else:
            target = min(max(self.value, lo), hi)
        Animation.cancel_all(self, 'display_value')
        if self.animation_duration > 0:
            if self.roll_over:
                target = shortest_target(self.display_value, target, lo, hi)
            Animation(display_value=target, d=self.animation_duration,
                      t='out_quad').start(self)
        else:
            self.display_value = target

    def _refresh_look(self, *args):
        self._select_look()

    # --- readout -----------------------------------------------------------

    def _update_label_text(self, *args):
        self._label.text = self.label_format.format(readout_value(
            self.value, self.min_value, self.max_value, self.roll_over))

    def _update_label_style(self, *args):
        self._label.font_size = self.label_font_size
        self._label.font_name = font_path(self.label_font_name)
        self._label.color = self.label_color
        self._label_box_color.rgba = self.label_background

    def _update_show_label(self, *args):
        shown = self._label.parent is self
        if self.show_label and not shown:
            self.add_widget(self._label)
        elif not self.show_label and shown:
            self.remove_widget(self._label)

    def _on_label_texture(self, label, texture_size):
        label.size = (texture_size[0] + 12, texture_size[1] + 4)
        self._trigger_layout()

    def _layout_label_box(self, label, *args):
        self._label_box.pos, self._label_box.size = label.pos, label.size

    # --- background --------------------------------------------------------

    def _on_geometry(self, *args):
        for rect in (self._background_rect, self._background_image_rect):
            rect.pos, rect.size = self.pos, self.size
        self._trigger_layout()

    def _update_background_color(self, *args):
        self._background_color.rgba = self.background_color

    def _load_background_image(self, *args):
        texture = load_texture(self.background_image, self.name)
        self._background_image_rect.texture = texture
        self._background_image_color.a = 1 if texture is not None else 0
        self._on_geometry()

    # --- touch -------------------------------------------------------------

    def on_touch_down(self, touch):
        # Touches outside the gauge are neither handled nor consumed
        if not self.collide_point(*touch.pos):
            return False
        now = Clock.get_boottime()
        if self._last_tap is not None \
                and now - self._last_tap <= self.double_tap_time:
            self._last_tap = None
            self.dispatch('on_double_tap')
            return True
        self._last_tap = now
        return super().on_touch_down(touch)

    def on_double_tap(self, *args):
        pass
