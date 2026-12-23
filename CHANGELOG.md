# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and versions follow
[Semantic Versioning](https://semver.org/).

## [Unreleased]

## [0.3.0] - 2026-12-23

### Added
- `CounterGauge`: a mechanical counter of rolling digit drums (`digits`, `decimals`, set at construction),
  zero padded, stopping at or wrapping past its largest value (`roll_over`); the lowest drum follows
  fractions of a step and higher drums turn during carry. Digits drawn from a font (`digit_font_name`,
  `digit_color`, `digit_background`, `fraction_background`) or from a picture strip of ten rows
  (`digit_source`, `fraction_source`); a decimal point drawn or from a picture (`decimal_source`,
  `show_decimal`). `examples/counter_demo.py` and a counter row in the demo; `tools/make_art.py` draws the
  counter pictures.
- `face_box`: read only, `[x, y, width, height]` of the drawn gauge (the dial image or the tape's face) in the
  parent's coordinates, as placed by `stretch`, `anchor` and `anchor_offset`. Bind to it to put a label or a lamp
  over the gauge instead of over its whole widget.
- `LedGauge`: fixed LED segments that light up by the value. The segments are described as data (`segments`: an
  arc of `count` wedges or blocks between two angles and radii, which may widen along the arc), coloured by value
  `bands`, lit in `fill` or `dot` mode; off segments are drawn dimly (`show_off_segments`, `off_opacity`,
  `off_color`). The value may be shown in drawn seven-segment `digits`. A background picture or colour of the
  design box (`face_image`, `face_color`) and fixed `texts` placed by position or anchor. The geometry is plain
  Python in `led_geometry`.
- `label_font_name`: the font of the readout of every gauge.
- The demo has a row of LED gauges.
- `LedGauge` chains: several groups of LEDs, each with its own shapes, colours, off look and rule (`fill` or
  `dot` over a range, `on` value ranges, or `when` a named state of `states`); `segments` is one chain.
- `LedGauge` pictures: a picture per LED (`images`), or the whole gauge drawn as pictures (`pictures`: a `map` of
  the LEDs in key colours, optional `lit` and `off` pictures, `bleed`), read once and cut into a piece per LED; the
  LEDs are numbered by `order` (`angle`, `path`, `x`, `y`). The reading is plain Python in `led_map`.
- `touch_image`: an LED gauge takes touches only on the opaque pixels of its touch map, so a widget in a free
  part of it gets them. `lit` is now `{chain: [...]}`.
- `doc/led-pictures.md`: the rules of an LED gauge drawn as pictures; `doc/led-pictures-guide.md`: a step-by-step
  guide to drawing one (planning, layers, map rules, export settings of common editors, the description, checking,
  problems and fixes). `examples/led_l_gauge/`: a kit with every picture
  such a gauge needs (face, map, lit, off, touch map) and its description; the demo shows it.
  `tools/led_pictures.py` previews a gauge drawn as pictures; `tools/make_led_example.py` draws the examples.

## [0.2.0] - 2026-12-06

### Added
- `thickness` for the tapes: the room a tape takes across itself. A tape thinner than its widget leaves room
  beside it, for example to keep it close to a neighbouring gauge or to show the background.
- `anchor` and `anchor_offset` now work for the tapes too: they place a thinner tape across itself (left or
  right for a vertical tape, top or bottom for a horizontal one).

### Changed
- `anchor`, `anchor_offset`, `anchor_fractions` and `image_shift` moved from `NeedleGauge` and `needle.py` to
  the base `Gauge` and `base.py`. They are still importable from `needle.py`, and the defaults draw exactly
  as in 0.1.0.

## [0.1.0] - 2026-12-06

First release.

### Added
- `NeedleGauge`: a needle image turned over a dial image (round or half dials), with anchor and stretch
  placement, a pivot per orientation or set freely, and needle images by value range. Ships with a default
  0..100 dial and needle.
- `ImageTapeGauge`: a strip image moving under a fixed pointer, horizontal or vertical, with roll over (a
  heading), stretch and a minimum visible range.
- `DrawnTapeGauge`: a moving tape with drawn ticks, numbers, replaced labels and colour bands.
- Base `Gauge`: value range, roll over, animated glide, readout label, background colour and image, look by
  value range and the `on_double_tap` event.
- All options are Kivy properties: usable from kv and changeable at run time.
- Gauge demo (`examples/gauge_demo`), benchmark and artwork tools.
