# LED gauge pictures: how to draw a gauge for `LedGauge`

> `LedGauge` reads these pictures (`pictures`, `chains`, `touch_image`); the reading is in
> `kivy_garden/gauges/led_map.py`. `tools/led_pictures.py` previews your pictures with the same code.

**To draw one step by step, follow the guide: [led-pictures-guide.md](led-pictures-guide.md).** This page is the
reference: the rules the library reads the pictures by.

An LED gauge can be drawn in any editor (Inkscape, GIMP, Photoshop, Affinity...) instead of being described by
numbers. Its segments may then have any shape: blades, icons, letters, rings. You export up to three pictures of
the **same size** in pixels. The gauge lays them over its whole design box (`design_size`), like `face_image`, so
give them the aspect ratio of the box (for a box of 100 x 100, for example 400 x 400 px).

| Picture | Needed | What it shows |
|---|---|---|
| `map` | yes | Every segment filled with **flat colour** on a **transparent** background, one **key colour** per chain. |
| `lit` | no | The whole gauge with **every** segment lit, in its real look: colours, gradients, highlights, glow. |
| `off` | no | The whole gauge with every segment **unlit**. |

Two more pictures of the same size are properties of the gauge itself: `face_image`, the panel under the LEDs
(shape, bezel, scale numbers, legends), and `touch_image`, the touch map (below). A complete example with every
picture and a walk-through is the kit in [examples/led_l_gauge/](../examples/led_l_gauge/README.md).

```json
"pictures": {"map": "rpm_map.png", "lit": "rpm_lit.png", "off": "rpm_off.png", "bleed": 6},
"chains": [
  {"name": "rpm", "key": [255, 255, 255], "count": 30, "mode": "fill",
   "order": {"by": "angle", "center": [50, 50], "start_angle": -135}},
  {"name": "alert", "key": [255, 0, 0], "on": [6500, null]},
  {"name": "ok", "key": [0, 255, 0], "on": [null, 6500]}
]
```

## The map

- **One key colour per chain.** A chain is a group of LEDs with one rule: the main bar of the gauge, a red alert
  LED, a green OK LED. The key colours only tell the chains apart and are never shown, so pick colours far apart
  (white, pure red, pure green, pure blue...).
- **A segment is one connected blob** of its chain's colour (pixels touching at an edge or a corner). It may have
  holes, like a ring. **Two segments must not touch**: leave at least one transparent pixel between them, or they
  are read as one.
- A pixel counts when its **alpha is at least half**. Its chain is the one whose key is the **nearest colour**, so
  anti-aliased edges are fine. Specks smaller than `min_area` (default 4 pixels) are ignored.
- **Order.** The segments of a chain are numbered by the centre of each blob, by the chain's `order`:
  - `{"by": "angle", "center": [x, y], "start_angle": a, "direction": "cw"}`: around a centre (design units, y up),
    clockwise (or `ccw`) from a start angle in degrees clockwise from the top. The first segment is the one at the
    lowest value.
  - `{"by": "x"}` (left to right, the default), `"-x"`, `"y"` (bottom to top) or `"-y"`.
  - `{"by": "path", "points": [[x, y], ...]}`: along a line through the gauge (design units, y up), for a chain
    that turns a corner. Each segment is numbered by how far along the line its nearest point is. A line through
    every segment in turn numbers them by hand.
- Give `count` in a chain to have the gauge check the number of segments, so a map that changed is noticed.

## Lit and off

- **Lit**: the piece of the `lit` picture of that segment. Without a `lit` picture, the segment's shape is filled
  with the chain's colour (`color`, or the colour of its band in `bands`).
- **Off**: the piece of the `off` picture. Without one: the lit look at `off_opacity` (default 0.15), or the shape
  in `off_color`, or nothing when `show_off_segments` is false. This is where you decide **what an inactive
  segment looks like**: draw it in the `off` picture, or let the gauge dim the lit one.
- **Glow.** A glow or halo drawn *around* a segment is outside its blob. `bleed` (pixels, default 0) gives every
  pixel of the `lit` and `off` pictures within that distance of a segment to the nearest segment, so its glow
  lights and goes out with it. Keep the glow narrower than the space between segments plus the bleed.
- Everything that is not a segment's piece (labels, scale numbers, a bezel) belongs in `face_image`, under the
  segments, or in `texts`.
- **Transparent parts are free.** Leave part of the pictures transparent (for example a quarter) and put another
  widget there.

## Touch map

`touch_image` says where the gauge takes touches: its opaque pixels (one colour is enough), usually the shape of
the gauge's panel. A touch anywhere else is passed on, so it reaches a widget in a free part. Without a touch map
the gauge takes touches on its whole design box. The touch area is not taken from the LEDs themselves: they have
transparent gaps between them, and a finger there would miss the gauge.

## Rules of a chain

- `mode` `fill` or `dot` over the chain's `range` (default the gauge's range): the main bar.
- `on`: `[from, to]` in value units, lit when `from <= value < to` (`null` is an open end), for every LED of the
  chain, or a list of ranges, one per LED in order.
- `when`: the name of a state in the gauge's `states` (`{"alarm": true}`), set by your program.

The pictures are cut into pieces once, when the gauge is made or its pictures change. After that, a new value only
switches pieces on and off.

## Check your pictures

`tools/led_pictures.py` reads them with the library's own code and shows what it found:

```
python tools/led_pictures.py my_gauge.json [folder]
```

Copy the kit's `gauge.json` next to your pictures and change the file names, key colours and rules. It writes
four previews into the folder (default `led_preview/`): `<name>_layers.png` (the pictures side by side),
`<name>_numbers.png` (every segment found, with its chain and number), `<name>_states.png` (the gauge at a few
values) and `<name>_touch.png` (its touch area). Transparent parts are shown as a checkerboard.

`python tools/make_led_example.py [folder]` draws the examples again: the rev gauge on an arc
(`examples/gauge_demo/images/led_rpm_*`) and the kit.
