# Drawing artwork for the gauges

The widgets only move and scale your images, so the images and the numbers must agree. These rules make that
easy.

## Needle gauge

**Dial (`dial_source`).** Any size and shape. With `stretch: False` it is drawn at its native size (only shrunk to
fit), so draw it at the size you want on screen.

**Needle (`needle_source`).** Draw the needle **pointing straight up** with its **pivot in the exact centre of the
image**. The image is fitted in a square as large as the longer side of the drawn dial, centred on the pivot, so
the simplest needle image is a transparent square canvas as large as the dial, with the needle drawn from the
centre upwards. Do not trim the transparent margin: it keeps the pivot in the centre.

**Pivot.** For a round dial the pivot is the dial's centre (`orientation: "round"`). For half a dial, draw only
that half and say which half it is: `left` (pivot on the right edge, the middle of its height), `right`, `top`
(pivot on the bottom edge) or `bottom`. Anything else: `pivot_offset: (x, y)` from the centre of the dial in
units of its width and height (`(0, -0.5)` is the middle of the bottom edge).

**Angles.** Measure where the value 0 of your scale is, in degrees counter-clockwise from straight up: that is
`zero_angle`. Then `degrees_per_unit` = the sweep of the scale in degrees / the range of values. For a dial that
sweeps 270° clockwise from the lower left over 0..100: `zero_angle: 135`, `degrees_per_unit: 2.7`,
`direction: "cw"`. A scale that does not start at 0 still counts from 0: for 8..16 V with 8 V at the lower
left, `zero_angle` is the angle of 0 V, i.e. `135 + 8 * degrees_per_unit`.

**Alarm needle.** A second needle image of the same size for `needle_ranges`, e.g. a red one.

## Image tape

**Strip (`source`).** A long image of the scale: wide for a horizontal tape (values grow to the right), tall for a
vertical one (values grow upwards, so high values at the top). Draw it at the thickness you want on screen, or use
`stretch: True`.

**Marks.** Pick two values whose ticks you can find in an image editor and note their pixel positions from the
left edge (horizontal) or the top edge (vertical): `scale_value_range: (130, 0)`,
`scale_pixel_range: (24, 804)`. The strip may have margins beyond its ends; past them the face colour shows.

**Roll over (a heading).** The part from `min_value` to `max_value` repeats, so draw the strip so that it ends as
it starts (0° and 360° look the same), and add a little of the wrapped scale past both ends.

**Size limit.** Some GPUs (older Raspberry Pi) cannot load textures longer than 2048 px. Keep strips below that,
or use `DrawnTapeGauge`, which has no limit.

**Pointer image (`pointer_source`).** It is stretched over the whole face, so draw it at the face's size with
the mark at `pointer_pos` (the middle by default). Transparent where the scale must show.

## Tools

`tools/make_art.py` draws dials and a needle as SVG (text turned into paths with Kivy's Roboto font) and renders
them with `resvg-py`. Use it as a starting point for your own.
