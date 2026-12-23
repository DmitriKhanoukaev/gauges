# Kit: an LED gauge in three quarters of a rectangle

A rev gauge drawn as pictures, that leaves the **bottom right quarter free** for another gauge. It shows
everything such a gauge needs, so you can make your own. The contract behind it is
[doc/led-pictures.md](../../doc/led-pictures.md).

![The gauge at four values](https://raw.githubusercontent.com/DmitriKhanoukaev/gauges/main/examples/led_l_gauge/preview_states.png)

The pictures here are drawn by `tools/make_led_example.py`; yours you draw in any editor. The gauge demo
(`examples/gauge_demo/main.py`) shows this kit live, in its last row.

## The files

All pictures are **800 x 400 pixels**: the gauge's design box is 200 x 100 units (`design_size`), 4 pixels per
unit, so each quarter is 400 x 200 pixels. In all of them the bottom right quarter is **transparent**.

| File | Needed | What is in it |
|---|---|---|
| `face.png` | no | The panel under the LEDs: the shape of the gauge (three quarters, rounded corners, a gap to the free quarter), a bezel, the scale numbers 0..8 and the legend "x1000 r/min". Everything that never changes. |
| `map.png` | **yes** | Only the LEDs, in flat **key colours** on transparency: the 32 bars of the rev chain in white, the SHIFT lamp in pure red, the OIL lamp in magenta. Nothing else. The key colours are never shown. |
| `lit.png` | no | Every LED **on**, as it should look: green, amber from 5000, red from 6500, a lighter core, a glow, the words SHIFT and OIL. |
| `off.png` | no | Every LED **off**: dark versions, a faint edge, the words dimmed. This is how an inactive LED looks. |
| `touch.png` | no | Where the gauge takes touches: the three quarters in one colour, the free quarter transparent, so a double-tap there reaches the other gauge. |
| `gauge.json` | **yes** | The description that ties them together (below). |

Line them up exactly: a bar in `lit.png` must lie over its bar in `map.png`. The easiest way is one drawing with
layers (face, map, lit, off, touch), each exported alone at the same size.

## The description

```json
{
  "design_size": [200, 100],
  "min_value": 0, "max_value": 8000,
  "face_image": "face.png",
  "touch_image": "touch.png",
  "pictures": {"map": "map.png", "lit": "lit.png", "off": "off.png", "bleed": 5},
  "chains": [
    {"name": "rpm", "key": [255, 255, 255], "count": 32, "mode": "fill",
     "order": {"by": "path", "points": [[14, 0], [14, 80], [200, 80]]}},
    {"name": "shift", "key": [255, 0, 0], "on": [7000, null]},
    {"name": "oil", "key": [255, 0, 255], "when": "oil_warning"}
  ],
  "label_color": [0.24, 1, 0.63, 1],
  "off_opacity": 0.12,
  "digits": {"count": 4, "box": [32, 16, 58, 24], "slant": 0.08},
  "texts": [{"text": "RPM", "pos": [61, 8], "font_size": 6, "color": [0.5, 0.57, 0.54, 1]}]
}
```

- **Chains.** One per key colour of the map.
  - `rpm`: the 32 bars. They split 0..8000 into steps of 250 rpm and light up to the value (`fill`).
  - `shift`: one lamp, lit from 7000 rpm (`"on": [7000, null]`).
  - `oil`: one lamp, lit while the program sets the state `oil_warning`.
- **Order.** The bars run up the left side and then along the top, so they are numbered along a **path**: a line
  from the bottom of the column (14, 0) up to (14, 80) and right to (200, 80). Coordinates are design units, x to
  the right, y **up** from the bottom left (pixel x / 4, and 100 minus pixel y / 4).
- **count** 32: the gauge checks that the map has 32 bars.
- **bleed** 5: the glow drawn around a bar in `lit.png` (up to 5 pixels) lights and goes out with it.
- **digits**: the value in seven-segment digits drawn by the gauge, in the bottom left quarter (`box` is
  x, y, width, height in design units). The unlit segments show dimly, like the off LEDs (`off_opacity`).
- **texts**: "RPM" under the digits, drawn by the gauge. Texts could as well be drawn in `face.png`, as the scale
  numbers are.

## Check it

```
python tools/led_pictures.py examples/led_l_gauge/gauge.json my_preview
```

`tools/led_pictures.py` reads the pictures as the gauge will and writes four previews:

- `gauge_layers.png`: the pictures side by side;
- `gauge_numbers.png`: every LED found, with its chain and number. Check the order here;
- `gauge_states.png`: the gauge at a few values;
- `gauge_touch.png`: where it takes touches (hatched).

## Making your own

The full walk-through, with the export settings of common editors and a table of problems and their fixes, is the
guide [doc/led-pictures-guide.md](../../doc/led-pictures-guide.md). In short:

1. Choose the size: the aspect of your design box, at about 4 pixels per unit (more for fine shapes).
2. Draw the face, the LEDs on, the LEDs off, and the touch area, each on its own layer, transparent elsewhere.
3. Copy the LED layer, fill every LED with its chain's key colour (no glow, no text), and leave at least one
   transparent pixel between LEDs. Export it as the map.
4. Copy this `gauge.json`, change the file names, sizes, range, chains and the order, and check it with
   `tools/led_pictures.py`.
