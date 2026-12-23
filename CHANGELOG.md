# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and versions follow
[Semantic Versioning](https://semver.org/).

## [Unreleased]

### Added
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
- `doc/led-pictures.md`: how to draw an LED gauge as pictures (a map of the segments, a lit and an off picture),
  for LED chains that are planned, not built yet. `examples/led_l_gauge/`: a kit with every picture such a gauge
  needs (face, map, lit, off, touch map) and its description. `tools/led_pictures.py` checks pictures with a
  prototype of the reading; `tools/make_led_example.py` draws the examples.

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
