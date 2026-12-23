"""A mechanical counter made of clipped, repeating vertical digit tapes."""
from decimal import Decimal
from math import floor, isfinite

from kivy.core.text import Label as CoreLabel
from kivy.graphics import Color, Rectangle
from kivy.graphics.texture import Texture
from kivy.logger import Logger
from kivy.properties import (AliasProperty, BooleanProperty, ColorProperty,
                             StringProperty)

from .base import Gauge, font_path, load_texture


def _upload_shading(texture):
    alpha = (185, 140, 96, 54, 28, 12, 4, 0)
    pixels = bytes(channel for level in (*alpha, *reversed(alpha))
                   for channel in (0, 0, 0, level))
    texture.blit_buffer(pixels, colorfmt='rgba', bufferfmt='ubyte')


def _drum_positions(value, digits, decimals):
    """Positions from left to right, each in [0, 10)."""
    ticks = Decimal(str(value)).scaleb(decimals)
    whole = floor(ticks)
    fraction = float(ticks - whole)
    positions = []
    for place in range(digits):
        scale = 10 ** place
        digit, remainder = divmod(whole, scale)
        # A higher drum stays put until the last lower tick before its carry.
        positions.append(digit % 10 + (fraction if remainder == scale - 1
                                       else 0))
    return positions[::-1]


def counter_max(digits, decimals, roll_over):
    return (10 ** digits - (not roll_over)) / 10 ** decimals


def check_counter_format(digits, decimals):
    if type(digits) is not int or not 1 <= digits <= 12:
        raise ValueError('CounterGauge needs digits as an integer from 1 to 12')
    if type(decimals) is not int or not 0 <= decimals < digits:
        raise ValueError('CounterGauge needs decimals from 0 to digits - 1')


def _crop(rect, texture, x, y, w, h, slot, fraction, incoming, is_strip):
    visible = fraction if incoming else 1 - fraction
    if texture is None or visible <= 0 or w <= 0 or h <= 0:
        rect.size = (0, 0)
        return
    bottom = 1 - fraction if incoming else 0
    top = 1 if incoming else 1 - fraction
    if is_strip:
        bottom, top = (9 - slot + bottom) / 10, (9 - slot + top) / 10
    tc = texture.tex_coords
    rect.texture = texture
    rect.pos = (x, y if incoming else y + fraction * h)
    rect.size = (w, visible * h)
    rect.tex_coords = [
        tc[lo + axis] + level * (tc[hi + axis] - tc[lo + axis])
        for lo, hi, level in ((0, 6, bottom), (2, 4, bottom),
                              (2, 4, top), (0, 6, top))
        for axis in (0, 1)
    ]


class CounterGauge(Gauge):
    """An unsigned, zero-padded mechanical counter.

    Set ``digits`` (1..12) and ``decimals`` (0..digits-1) at construction.
    The range starts at zero; it ends at the largest displayable value or,
    with ``roll_over=True``, at the next value, which is equivalent to zero.
    Artwork tapes have ten equal rows, 0 through 9 from the top.
    """

    show_label = BooleanProperty(False)
    stretch = BooleanProperty(False)
    digit_source = StringProperty('')
    fraction_source = StringProperty('')
    decimal_source = StringProperty('')
    show_decimal = BooleanProperty(True)
    digit_font_name = StringProperty('')
    digit_color = ColorProperty([0.96, 0.96, 0.96, 1])
    digit_background = ColorProperty([0.17, 0.17, 0.17, 1])
    fraction_background = ColorProperty([0.64, 0.13, 0.08, 1])

    min_value = AliasProperty(lambda self: 0)
    max_value = AliasProperty(
        lambda self: counter_max(self.digits, self.decimals, self.roll_over),
        bind=('roll_over',))

    def __init__(self, *, digits=6, decimals=0, **kwargs):
        check_counter_format(digits, decimals)
        self._digits = digits
        self._decimals = decimals
        super().__init__(**kwargs)

    @property
    def digits(self):
        return self._digits

    @property
    def decimals(self):
        return self._decimals

    def _on_value(self, *args):
        if not isfinite(self.value):
            Logger.warning(f'Gauges: {self.name or "CounterGauge"} needs a finite value')
            return
        super()._on_value(*args)

    def _build(self):
        shadow = Texture.create(size=(1, 16))
        shadow.add_reload_observer(_upload_shading)
        _upload_shading(shadow)
        with self.canvas:
            self._wheels = []
            for _ in range(self.digits):
                bg_color = Color()
                bg = Rectangle()
                ink = Color()
                rows = (Rectangle(), Rectangle())
                shade = Color(1, 1, 1, 1)
                shading = Rectangle(texture=shadow)
                self._wheels.append((bg_color, bg, ink, rows, shade, shading))
            self._point_color = Color()
            self._point = Rectangle()
        self._glyphs = {}
        self._load_art()
        self.bind(digit_source=self._load_art, fraction_source=self._load_art,
                  decimal_source=self._load_art,
                  digit_font_name=self._clear_font, stretch=self._trigger_layout,
                  digit_color=self._trigger_layout, show_decimal=self._trigger_layout,
                  digit_background=self._trigger_layout,
                  fraction_background=self._trigger_layout)

    def _load_art(self, *args):
        self._integer_strip = load_texture(self.digit_source, self.name)
        self._fraction_strip = (load_texture(self.fraction_source, self.name)
                                if self.fraction_source else self._integer_strip)
        self._point.texture = load_texture(self.decimal_source, self.name)
        self._trigger_layout()

    def _clear_font(self, *args):
        self._glyphs.clear()
        self._trigger_layout()

    def _glyph(self, digit):
        if digit not in self._glyphs:
            label = CoreLabel(text=str(digit), font_size=100, bold=True,
                              font_name=font_path(self.digit_font_name),
                              text_size=(72, 112), halign='center', valign='middle')
            label.refresh()
            self._glyphs[digit] = label
        return self._glyphs[digit].texture

    def _layout(self, *args):
        point = bool(self.decimals and self.show_decimal)
        count_width = self.digits + (self.digits - 1) * 0.08 + point * 0.32
        h = (self.height if self.stretch
             else min(self.height, self.width / (count_width * 0.64)))
        w = self.width / count_width if self.stretch else h * 0.64
        width = count_width * w
        dx, dy = self._anchor_shift((width, h))
        left, y = self.center_x - width / 2 + dx, self.center_y - h / 2 + dy
        self.face_box = [left, y, width, h]
        self._point.size = (0, 0)
        integer_digits = self.digits - self.decimals
        for i, position in enumerate(_drum_positions(self.display_value, self.digits,
                                                     self.decimals)):
            x = left + i * w * 1.08
            if point and i >= integer_digits:
                if i == integer_digits:
                    self._draw_point(x - 0.04 * w, y, w, h)
                x += 0.32 * w
            bg_color, bg, ink, rows, shade, shading = self._wheels[i]
            fractional = i >= integer_digits
            art = bool(self.digit_source or (fractional and self.fraction_source))
            texture = self._fraction_strip if fractional else self._integer_strip
            bg_color.rgba = self.fraction_background if fractional else self.digit_background
            bg.pos, bg.size = (x, y), (w, h)
            ink.rgba = (1, 1, 1, 1) if art else self.digit_color
            current = floor(position)
            fraction = position - current
            for incoming, rect in enumerate(rows):
                slot = (current + incoming) % 10
                _crop(rect, texture if art else self._glyph(slot), x, y, w, h,
                      slot, fraction, incoming, art)
            shade.a = 0 if art else 1
            shading.pos, shading.size = bg.pos, bg.size
        self._label.center = (left + (0.5 + self.label_pos_shift[0]) * width,
                              y + (0.5 + self.label_pos_shift[1]) * h)

    def _draw_point(self, x, y, w, h):
        if self.decimal_source:
            if self._point.texture is None:
                return
            self._point_color.rgba = (1, 1, 1, 1)
            self._point.pos, self._point.size = (x, y), (0.32 * w, h)
        else:
            self._point_color.rgba = self.digit_color
            side = min(0.17 * w, 0.12 * h)
            self._point.pos = (x + (0.32 * w - side) / 2, y + 0.15 * h)
            self._point.size = (side, side)
