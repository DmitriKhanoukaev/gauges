# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and versions follow
[Semantic Versioning](https://semver.org/).

## [Unreleased]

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
