# kivy_garden.gauges

[![CI](https://github.com/DmitriKhanoukaev/gauges/actions/workflows/ci.yml/badge.svg)](https://github.com/DmitriKhanoukaev/gauges/actions/workflows/ci.yml) [![PyPI](https://img.shields.io/pypi/v/kivy_garden.gauges.svg)](https://pypi.org/project/kivy_garden.gauges/)

Needle, moving-tape, mechanical counter and LED gauge widgets for [Kivy](https://kivy.org) dashboards and instrument panels.

![The gauge demo](https://raw.githubusercontent.com/DmitriKhanoukaev/gauges/main/screenshot.png)

| Widget | What it is |
|---|---|
| `NeedleGauge` | A needle turning over a dial image: a round dial or half of one. |
| `ImageTapeGauge` | A moving tape: a strip image slides under a fixed pointer, like an aircraft speed tape or a compass heading tape. |
| `DrawnTapeGauge` | A moving tape whose ticks, numbers and colour bands are drawn from properties. No artwork needed. |
| `CounterGauge` | Mechanical rolling drums with artwork or font digits and an optional decimal point. |
| `LedGauge` | Fixed LEDs that light up by the value, as on an electronic dashboard: drawn segments (an arc), pictures per LED, or the whole gauge drawn as pictures; several chains (a bar and status lamps); the value in drawn seven-segment digits if wanted. |

All of them share the base `Gauge`: `value`, `min_value`, `max_value`, `roll_over`, a readout label, a background,
an optional glide to a new value, a "look by value" (for example a red needle in an alarm range) and the
`on_double_tap` event. One can replace another without changing the code that feeds the values.

Options are Kivy properties unless noted otherwise, so gauges can be made, bound and changed live from Python or from kv.

## Install

```
pip install kivy_garden.gauges
```

Kivy 2.1 or newer. Tested with Kivy 2.3 on Windows; CI runs the tests on Linux and Windows, and the tests
that need no window on macOS.

## Quick start

```python
from kivy.app import App
from kivy.clock import Clock
from kivy_garden.gauges import NeedleGauge


class Demo(App):
    def build(self):
        self.gauge = NeedleGauge(stretch=True, animation_duration=0.3)
        Clock.schedule_interval(self.tick, 1)
        return self.gauge

    def tick(self, dt):
        self.gauge.value = (self.gauge.value + 17) % 100


Demo().run()
```

Without images, `NeedleGauge` shows the 0..100 dial and the needle that ship with the package. Your own:

```python
NeedleGauge(dial_source="speed_dial.png", needle_source="needle.png",
            min_value=0, max_value=220, zero_angle=135, degrees_per_unit=270 / 220,
            needle_ranges=[(180, None, "needle_red.png")])
```

In kv (importing `kivy_garden.gauges` registers the classes):

```
BoxLayout:
    NeedleGauge:
        value: slider.value
        stretch: True
        label_format: "[b]{0:.0f} %[/b]"
    DrawnTapeGauge:
        orientation: "vertical"
        min_value: 8
        max_value: 16
        value: slider.value / 100 * 8 + 8
        visible_span: 3
        major_tick: 1
        minor_tick: 0.2
        bands: [(8, 10, (0.9, 0.2, 0.18, 1)), (10, 14.8, (0.18, 0.75, 0.29, 1))]
        label_format: "[b]{0:.1f} V[/b]"
    Slider:
        id: slider
```

React to a double-tap:

```python
gauge.bind(on_double_tap=lambda gauge: print("double-tap on", gauge.name))
```

### Mechanical counter

```python
CounterGauge(digits=6, decimals=2, roll_over=True, value=2025.015)
```

`digits` (1–12, default 6) counts both integer and fractional drums, not the
point. `decimals` (default 0) leaves at least one integer drum. Both are Python
constructor arguments. The counter shows leading zeros and derives its range:
it clamps to `0000.00`…`9999.99` in this example with `roll_over=False`, or
wraps at `10000.00` with `roll_over=True`. The lowest drum follows fractions
of a displayed tick; higher drums move only during carry. Set
`animation_duration` to glide even between discrete input values.

Without artwork, cached glyphs from `digit_font_name` (Kivy's default if empty)
roll through shaded drum windows. `digit_color`, `digit_background` and
`fraction_background` set the look. For artwork, `digit_source` is a vertical
strip of ten equal-height rows, centered digits 0 through 9 from top to bottom;
`fraction_source` optionally replaces the strip for the fractional drums.
The image fills each drum and the gauge samples across the 9→0 seam. The
decimal point is fixed and drawn by default; `decimal_source` replaces it
with an image filling the narrow separator. Set `show_decimal=False` to
remove that separator (for example if your housing artwork has the point).

Run `python examples/counter_demo.py` from this checkout and drag the slider
or press **Sweep** to compare wrapping and stopping at the end of the range.

## Properties

### All gauges (`Gauge`)

| Property | Default | Meaning |
|---|---|---|
| `value` | 0 | The value shown. Outside `min_value`..`max_value` the gauge stops at the end; the readout shows the true value. |
| `min_value`, `max_value` | 0, 100 | The range of the scale. `max_value` must be above `min_value`. |
| `roll_over` | False | The ends are the same point (a heading 0..360): values wrap instead of stopping. |
| `animation_duration` | 0 | Seconds the gauge glides to a new value (`out_quad`). A roll-over gauge turns the short way. |
| `display_value` | | Read only: the value shown right now (clamped or wrapped, animated). |
| `face_box` | | Read only: `[x, y, width, height]` of the drawn dial or tape face, in the parent's coordinates. Bind to it to place something over the gauge. |
| `show_label` | True | Show the value readout. |
| `label_format` | `"[b]{0:.0f}[/b]"` | `str.format` of the readout, with markup. |
| `label_font_size`, `label_color` | 18, white | Readout text. |
| `label_font_name` | `""` | Font of the readout: a font Kivy knows or the path of a font file; empty is Kivy's default. |
| `label_background` | transparent (tapes: black 85 %) | Box behind the readout. |
| `label_pos_shift` | (0, 0) | Shift of the readout, in units of the gauge's drawn width and height. |
| `background_color` | transparent (drawn tape: dark grey) | Fills the whole widget, behind the gauge. |
| `background_image` | `""` | Image stretched over the whole widget, over `background_color`. |
| `double_tap_time` | 0.25 | Longest seconds between the taps of a double-tap. |
| `name` | `""` | A free name, e.g. to tell gauges apart in one callback. |
| `anchor` | `"center"` | Where the gauge sits when it is smaller than the widget: `left`/`center`/`right`, `top`/`center`/`bottom`, or `"x-y"` like `"right-bottom"`. A tape only moves across itself. |
| `anchor_offset` | (0, 0) | Extra shift, in fractions of the gauge's drawn size. The gauge stays inside the widget. |

Event: `on_double_tap(gauge)`.

### `NeedleGauge`

| Property | Default | Meaning |
|---|---|---|
| `dial_source` | shipped dial | The dial (scale) image. |
| `needle_source` | shipped needle | The needle image: pointing up, pivot in its middle (see [doc/artwork.md](https://github.com/DmitriKhanoukaev/gauges/blob/main/doc/artwork.md)). |
| `needle_ranges` | `[]` | `[(low, high, source), ...]`: another needle while `low <= value < high`. `None` is an open end. |
| `orientation` | `"round"` | `round` (pivot in the centre) or the `left`/`right`/`top`/`bottom` half of a dial (pivot on the straight edge). |
| `pivot_offset` | None | `(x, y)` pivot from the centre of the dial, in units of its drawn size. None: from `orientation`. |
| `zero_angle` | 135 | Needle rotation at the value 0, degrees counter-clockwise from up. |
| `degrees_per_unit` | 2.7 | Degrees per unit of the value. |
| `direction` | `"cw"` | `cw` or `ccw`: the way the needle turns as the value grows. |
| `stretch` | False | Scale the dial (and needle) to the largest size that fits; else native size, only shrunk to fit. |

The needle angle is `zero_angle - value * degrees_per_unit` (`cw`) or `zero_angle + value * degrees_per_unit` (`ccw`).

### Tapes (`TapeGauge`, base of both tapes)

| Property | Default | Meaning |
|---|---|---|
| `orientation` | `"horizontal"` | The scale moves left-right (`horizontal`) or up-down (`vertical`). |
| `pointer_pos` | 0.5 | Place of the pointer along the tape: 0 = left/bottom, 1 = right/top. |
| `pointer_color` | amber | Colour of the drawn pointer. |
| `pointer_source` | `""` | An image used as the pointer instead; it is stretched over the face. |
| `pointer_ranges` | `[]` | `[(low, high, look), ...]`; a look is a colour or an image path. |
| `pointer_width` | 3 | Width of the drawn pointer line. |
| `face_color` | transparent | Fills the face (the tape's window) behind the scale. |
| `thickness` | None | Room the tape takes across itself, in pixels (its width when vertical). None fills the widget. A thinner tape leaves room beside it, where `anchor` places it, e.g. close to a neighbouring gauge. |

### `ImageTapeGauge`

| Property | Default | Meaning |
|---|---|---|
| `source` | `""` | The strip image: wide for a horizontal tape, tall for a vertical one. |
| `scale_value_range` | | `(value_a, value_b)` of two marks on the strip. |
| `scale_pixel_range` | the strip ends | `(pixel_a, pixel_b)` of those marks, from the left (horizontal) or top (vertical) edge, as read in an image editor. |
| `visible_span` | None | The value range shown. None keeps the strip's aspect ratio. With `stretch`: the least range shown. |
| `stretch` | False | The strip fills the widget's thickness and the window its length. |

With `roll_over`, the part from `min_value` to `max_value` repeats, so the strip must end as it starts.
To show a strip at the thickness it was drawn, set `thickness` to its width (vertical) or height (horizontal)
in pixels; `anchor` and `anchor_offset` then place it in the widget.

### `DrawnTapeGauge`

| Property | Default | Meaning |
|---|---|---|
| `visible_span` | a third of the range | The value range shown along the widget. |
| `major_tick`, `minor_tick` | 10, 2 | Numbered ticks on multiples of `major_tick`; plain ticks between (0: none). |
| `major_tick_length`, `minor_tick_length` | 0.3, 0.15 | In units of the tape thickness. |
| `tick_side` | bottom / left | Edge of the ticks: `bottom`/`top` (horizontal), `left`/`right` (vertical). |
| `tick_color`, `tick_label_color` | white | Ticks and numbers. |
| `tick_label_format` | `"{0:.0f}"` | Format of the numbers. |
| `tick_labels` | `{}` | `{value: text}` replaces numbers, e.g. `{0: "N", 90: "E"}`. |
| `tick_label_font_size` | None | None fits the numbers to the tape. |
| `bands` | `[]` | `[(from, to, color), ...]` coloured ranges along the tick edge. |
| `band_width` | 0.08 | In units of the tape thickness. |
| `reverse` | False | Values grow to the left / downwards. |

### `LedGauge`

Everything is drawn in a **design box** of `design_size` units (x right, y up), which is scaled into the widget
keeping its aspect ratio (or `stretch`ed) and placed by `anchor` and `anchor_offset`, like a dial picture.

| Property | Default | Meaning |
|---|---|---|
| `design_size` | (100, 100) | Width and height of the design box. |
| `segments` | an arc of 24 | The description of the segments, see below. |
| `color` | green | Colour of a segment that no band holds. |
| `bands` | `[]` | `[(from, to, color), ...]` in value units: a segment takes the colour of the band that holds its threshold. Colours never change with the value. |
| `mode` | `"fill"` | `fill`: every segment up to the value is lit. `dot`: only the segment that holds the value. |
| `show_off_segments` | True | Draw the off segments dimly, so the scale can be read. |
| `off_opacity` | 0.15 | Opacity of an off segment in its own colour. |
| `off_color` | `[]` | One colour for every off segment instead (e.g. grey). |
| `digits` | `{}` | The value in seven-segment digits, see below. With digits, the readout text is not shown. |
| `face_image` | `""` | Background picture of the design box (it may have transparent parts). |
| `face_color` | transparent | Background colour of the design box when there is no picture. Neither: the gauge is transparent. |
| `texts` | `[]` | Fixed texts in the design box, see below. |
| `stretch` | False | Stretch the design box over the widget. |
| `chains` | `[]` | Several groups of LEDs, each with its own shapes, colours and rule, see below. Empty: one chain, `main`, from `segments`. |
| `states` | `{}` | Named true/false states set by your program, for chains with `when`. |
| `pictures` | `{}` | The gauge drawn as pictures: `map`, `lit`, `off`, `bleed`, see below. |
| `touch_image` | `""` | Touch map: the gauge takes touches only on its opaque pixels; elsewhere they reach what is behind. Empty: the whole design box. |
| `lit` | | Read only: which LEDs are lit, `{chain name: [True/False, ...]}`. |

**Segments.** Today one layout, an arc:

```json
{"layout": "arc", "count": 32, "center": [50, 50], "start_angle": -135, "end_angle": 100,
 "inner": 33, "outer": 40, "outer_end": 48, "gap": 0.25, "shape": "wedge"}
```

`count` segments around `center` from `start_angle` to `end_angle` (degrees clockwise from the top; the low
values at the start). `inner`/`outer` are the radii at the start, `inner_end`/`outer_end` (optional) at the end,
so the ring can widen along the arc. `gap` is the empty part of each step. `shape` is `wedge` (sides along the
radius) or `block` (parallel sides). The steps split `min_value`..`max_value` evenly, and a segment lights when the
value reaches the middle of its step.

**Chains.** `chains` is a list of objects with a `name`, their shapes (one of: the keys of an arc layout as in
`segments`; `"images": [{"lit": file, "off": file or null, "box": [x, y, w, h]}, ...]`, a picture per LED; or
`"key": [r, g, b]`, the LEDs of that colour in the map picture, with `"order"` and an optional `"count"`), and one
rule: `"mode": "fill"` or `"dot"` over their `"range"` (default the gauge's), `"on": [from, to]` (lit when
`from <= value < to`, null an open end; or a list of ranges, one per LED), or `"when": "<state>"`. `color`,
`bands` and the off look default to the gauge's. A shift lamp is `{"name": "shift", ..., "on": [7000, null]}`.

**Pictures.** Draw the gauge in any editor and give `pictures`: a `map` (every LED in flat colour on transparency,
one key colour per chain), and optionally `lit` (every LED on) and `off` (every LED off), all of one size, laid over
the design box. The library finds the LEDs as the blobs of each key colour, numbers them by the chain's `order`
(`angle`, `path`, `x`, `y`...) and cuts a piece per LED; `bleed` gives a glow around an LED to its piece. How to
draw them: [doc/led-pictures.md](https://github.com/DmitriKhanoukaev/gauges/blob/main/doc/led-pictures.md); a
complete example: [examples/led_l_gauge](https://github.com/DmitriKhanoukaev/gauges/tree/main/examples/led_l_gauge).

**Digits.** `{"count": 4, "box": [x, y, width, height], "decimals": 0, "thickness": 0.16, "slant": 0, "spacing": 0.25,
"color": [r, g, b, a]}`: `count` cells in `box`, the value aligned to the right with `decimals` decimals. The
digits are drawn segments, not a font, and their unlit segments have the off look of the gauge. A value that does
not fit shows `-` in every cell. `color` defaults to `label_color`.

**Texts.** `[{"text": "RPM", "pos": [50, 33], "font_size": 7, "color": [r, g, b, a], "font_name": "", "bold": false}, ...]`:
`pos` is the centre of the text; instead, `anchor` (`left-top` ... `right-bottom`) puts it inside that corner or
edge, moved by `offset` `[dx, dy]`. Positions and `font_size` are in design units, so texts scale with the gauge.

The geometry is in `kivy_garden.gauges.led_geometry` and the reading of pictures in `kivy_garden.gauges.led_map`,
plain Python that can be used without a window.

## Artwork

How to draw dials, needles and strips that fit the properties: [doc/artwork.md](https://github.com/DmitriKhanoukaev/gauges/blob/main/doc/artwork.md).
`tools/make_art.py` generates the shipped dial and needle and the demo's speedometer and tachometer.
An LED gauge drawn as pictures: the step-by-step guide [doc/led-pictures-guide.md](https://github.com/DmitriKhanoukaev/gauges/blob/main/doc/led-pictures-guide.md)
and the rules [doc/led-pictures.md](https://github.com/DmitriKhanoukaev/gauges/blob/main/doc/led-pictures.md);
`tools/led_pictures.py my_gauge.json` previews one (the LEDs found and numbered, a few values, the touch area).

## Demo

```
python examples/gauge_demo/main.py
```

Every kind of gauge on one screen: tap one to select it, change its properties with the controls or edit its
JSON, sweep all values, save your layout. A gauge entry in `examples/gauge_demo/gauges.json` is the widget's
`type` and its keyword arguments.

The demo's artwork shows both ways of drawing a gauge: flat vector dials and tapes, and photo-like ones. The
coolant dial is a photo of a real gauge whose pivot is hidden under its cover (`pivot_offset`), and the coolant
tape and ribbon are worn printed scales under an index overlay (`pointer_source`), with another overlay in the
alarm range (`pointer_ranges`). The fuel tape and the drawn coolant tape are thinner than their cells (`thickness`)
and sit against a neighbour (`anchor`). The counter row compares a font counter, an image-strip counter with
separate fractional artwork, and a Matrix-inspired terminal whose full-widget picture shows through translucent
image tapes. **Sweep all** shows mechanical carry on the font counter and rollover on the two image counters.
The bottom row holds the two picture-based LED gauges plus the drawn
LED speed arc: a rev gauge of blades with an alert and an OK lamp, the `examples/led_l_gauge` kit with a SHIFT
and an OIL lamp (set `"states": {"oil_warning": true}` in its JSON), and a thin speed arc with a red zone.

## Performance

The needle is turned with one canvas `Rotate`; tapes move texture coordinates or a mesh. Nothing is rebuilt
when the value changes.

`python tools/benchmark.py` runs the demo with all 17 gauges sweeping at 20 updates per second, the frame rate
uncapped and Kivy's Monitor module on. On a Windows 11 desktop (Kivy 2.3.2, Python 3.14) it reported 101 to 268
FPS (mean about 200 over three runs), so well above 60 FPS.

## Tests

```
pip install -e .[dev]
python -m pytest
python -m flake8
```

The tests open a hidden window (textures need a GL context). On a headless Linux machine run them under
`xvfb-run`. Where no OpenGL window can be created at all (the macOS machines of GitHub Actions have no GPU),
the widget tests are skipped and only the pure helper tests run.

## Credits and history

`NeedleGauge` started from the `Gauge` widget of
[kivy-garden/garden.gauge](https://github.com/kivy-garden/garden.gauge) by Julien Hautefeuille (MIT). Its
idea of a needle image turned over a dial image is still the heart of it.

A few years ago that widget was copied into a car head unit project and developed there: half dials, anchors,
needle images by value range, and later a rewrite with canvas instructions and Kivy properties. The tape
gauges were added in the same project. garden.gauge is a legacy flower (installed with the old `garden` tool)
that has not changed since 2017, so the result is published as a new pip package rather than as a fork. It is
not maintained by the original author: please report problems in this repository.

## License

MIT, see [LICENSE.txt](https://github.com/DmitriKhanoukaev/gauges/blob/main/LICENSE.txt).
