# Drawing an LED gauge as pictures: a step-by-step guide

This guide takes you from an idea to a working `LedGauge` drawn in your own editor. The rules behind it are in
[led-pictures.md](led-pictures.md); a finished example of every file is the kit in
[examples/led_l_gauge](../examples/led_l_gauge/README.md). Keep the kit open while you work: copying it is the
quickest start.

## 1. Plan on paper first

Decide these before you open the editor:

- **The size of the gauge.** Its proportions are the gauge's design box (`design_size`), in units you choose. The
  kit is 200 x 100 units: twice as wide as high.
- **The canvas size in pixels.** Choose a whole number of pixels per unit, **4 or more**, more for fine LEDs. The
  kit: 4 px per unit, 800 x 400 px. All your pictures will have exactly this size.
- **The chains.** A chain is a group of LEDs with one rule. Usually:
  - the main bar, lit up to the value (`"mode": "fill"`), or one LED at the value (`"dot"`);
  - lamps lit in a value range, e.g. a shift lamp from 7000 rpm (`"on": [7000, null]`);
  - lamps your program switches, e.g. an oil warning (`"when": "oil_warning"`).
- **How many LEDs per chain**, and how they are numbered: around a centre, left to right, bottom to top, or along
  a line that turns corners. LED 0 is the one at the lowest value.
- **A key colour per chain**, used only in the map: colours far apart, such as white, pure red (255, 0, 0), pure
  green (0, 255, 0), pure blue (0, 0, 255), magenta (255, 0, 255), yellow (255, 255, 0) or cyan (0, 255, 255).
- **Free parts**, if any: an area left transparent so another widget can sit there.

## 2. Set up the document

1. Make a new document of exactly the canvas size, with a **transparent background**. Delete or hide any white
   background layer.
2. Make these layers (groups), top to bottom:

   | Layer | Becomes | Contents |
   |---|---|---|
   | `touch` | `touch.png` | Where the gauge takes touches (optional) |
   | `map` | `map.png` | The LEDs in key colours (required) |
   | `lit` | `lit.png` | The LEDs switched on (optional) |
   | `off` | `off.png` | The LEDs switched off (optional) |
   | `face` | `face.png` | Everything that never changes (optional) |
   | `guides` | nothing | Helper lines, never exported |

3. Turn on a grid of your unit (4 px in the kit) or of 2 units. It makes the description easy: positions in the
   JSON are in units.

A vector editor (Inkscape, Affinity Designer, Illustrator) is the easiest, because you draw each LED shape once and
copy it to the other layers. A pixel editor (GIMP, Photoshop, Krita) works as well.

## 3. Draw the LEDs once

Draw every LED as a filled shape in one group, in the `lit` layer. Any shape works: bars, blades, wedges,
triangles, rings with a hole, icons, letters.

- **Leave a gap of at least 3 pixels between LEDs.** Two LEDs that touch, even at one corner, are read as one.
  With anti-aliasing a 1 px gap may close, so 3 px is safe.
- **An LED must be at least 4 pixels** (smaller specks are ignored as dust). In practice make them much larger,
  big enough to tap.
- **An LED that is one shape in the map is one LED**, even if it has several parts in the lit picture: a lamp with
  the word SHIFT on it is one rounded rectangle in the map.

When the shapes are right, **copy the group** into the `map` and `off` layers, so all three line up exactly. Lock
the positions; from now on change only colours and effects.

## 4. The map

The map tells the gauge which pixels belong to which LED. It is never shown.

- Fill **every LED of a chain with the chain's key colour**: the whole shape, flat, fully opaque.
- **No glow, no shadow, no gradient, no text, no outline in another colour.** Text on a lamp is in the lit and off
  pictures; in the map the lamp is one filled shape.
- Holes are allowed (a ring is one LED).
- Nothing else in this layer: no face, no labels.

Anti-aliased edges are fine: a pixel belongs to an LED when it is at least half opaque, and to the chain whose key
colour is nearest. That is why the key colours must be far apart.

## 5. The lit picture (optional)

Everything that appears when an LED turns **on**, and nothing else:

- the LED's colour (green, amber, red...), gradients, a lighter core, reflections;
- text or a symbol on a lamp;
- a **glow** around the LED. It must stay within `bleed` pixels of the LED's edge (the kit: 5 px), else it is cut
  off. The gauge gives each pixel near an LED to the nearest LED, so a glow wider than half the gap is shared out.

Without a lit picture, a lit LED is its map shape filled with its chain's `color` (or the colour of its band in
`bands`).

## 6. The off picture (optional)

How an LED looks when it is **off**: usually a dark version of its colour, maybe with a faint edge, and the text of
a lamp dimmed. No glow.

Without an off picture, the gauge shows an off LED as its lit look at `off_opacity` (0.15 by default), or in one
`off_color` if you give it, or not at all with `"show_off_segments": false`. Try that first; draw an off picture
when you want more control.

## 7. The face (optional)

Everything that **never changes**: the panel and its shape, a bezel, scale numbers, legends ("x1000 r/min"),
symbols. It is drawn under the LEDs. Leave free parts transparent.

Texts can also come from the description (`texts`) instead of the face, and the value from `digits` (seven-segment
digits drawn by the gauge). Leave room for them in the face.

## 8. The touch map (optional)

Fill the area where the gauge should take touches with one colour, usually the shape of the panel. Leave free parts
transparent. Without a touch map the gauge takes touches on its whole box. Do **not** use the LEDs themselves: the
gaps between them would not take touches.

## 9. Export

Export **each layer alone** as a PNG with transparency (RGBA), at the **full canvas size**:

- **Never trim or crop to the content.** Every picture must be exactly the canvas size, or the pieces will be in
  the wrong place. Export the whole page or document, not the selection or the drawing.
- Hide every other layer while you export one.
- Inkscape: *Export > Page*, check that the size in pixels is the canvas size (96 dpi for a document in pixels).
- GIMP: show only that layer, *File > Export As... PNG*; the image size is the canvas.
- Photoshop: *File > Export > Layers to Files* (PNG-24 with transparency, **Trim Layers** off), or Quick Export
  with only that layer visible.
- Affinity: *File > Export*, area *Whole document*, PNG.
- Krita: show only that layer, *File > Export*, PNG with alpha.

Name them `map.png`, `lit.png`, `off.png`, `face.png`, `touch.png` and put them in one folder.

## 10. Write the description

Copy the kit's `gauge.json` into your folder and change it:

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
  "off_opacity": 0.12,
  "digits": {"count": 4, "box": [32, 16, 58, 24], "slant": 0.08},
  "texts": [{"text": "RPM", "pos": [61, 8], "font_size": 6}]
}
```

- **Units, not pixels.** Positions are in design units with **y up from the bottom**, while the editor counts y
  down from the top. With `p` pixels per unit and a canvas `H` pixels high:

  `x = x_px / p`, `y = (H - y_px) / p`.

  Example (kit, p = 4, H = 400): a point at pixel (56, 380) is (14, 5).
- **`count`**: the number of LEDs of the chain. The gauge refuses a map with another number, so a changed map is
  noticed.
- **`order`**, how a chain's LEDs are numbered, by the middle of each LED:
  - `{"by": "angle", "center": [x, y], "start_angle": a}`: around a centre, clockwise (add `"direction": "ccw"` for
    the other way), starting at angle `a` (degrees from the top, clockwise; -135 is lower left). For dials and arcs.
  - `{"by": "x"}`, `"-x"`, `"y"`, `"-y"`: left to right, right to left, bottom to top, top to bottom. For straight
    bars.
  - `{"by": "path", "points": [[x, y], ...]}`: along a line, for a bar that turns corners. Draw a polyline through
    the middles of the LEDs in the `guides` layer, from LED 0 onwards, and copy its corner points. A line through
    every LED in turn numbers them exactly as you want.
- **Rules**: `"mode": "fill"` (or `"dot"`) for a bar over the gauge's range (or its own `"range": [low, high]`);
  `"on": [from, to]` for a lamp lit when `from <= value < to` (`null` is an open end), or a list of ranges, one per
  LED; `"when": "name"` for a lamp your program switches through `states`.
- **`bleed`**: the width of your glow in pixels; 0 without a glow.
- **Digits and texts**: their `box` and `pos` in units; `font_size` in units too.

## 11. Check it

```
python tools/led_pictures.py my_gauge/gauge.json my_preview
```

It reads your pictures with the library's own code and writes four pictures into `my_preview`:

| Preview | Check that |
|---|---|
| `gauge_layers.png` | every picture has the same size and the parts line up |
| `gauge_numbers.png` | every LED is found once, in the right chain, numbered 0, 1, 2... from the lowest value |
| `gauge_states.png` | the gauge looks right at a few values: lit LEDs, off LEDs, glow, lamps, digits |
| `gauge_touch.png` | the hatched area is where touches belong, and free parts are not hatched |

It also prints the number of LEDs per chain and warns when `count` does not match.

### When something is wrong

| You see | Cause | Fix |
|---|---|---|
| Two LEDs with one number | They touch | Widen the gap to 3 px or more |
| An LED is missing | Too small, mostly transparent, or its colour is nearer another key | Make it larger and fully opaque; use the exact key colour |
| An LED is in the wrong chain | Key colours too close | Use colours far apart |
| Numbers in the wrong order | `order` does not fit the layout | Another `by`, the right `center` and `start_angle`, or a `path` through the LEDs |
| "count says ..." | The map has another number of LEDs | Fix the map, or `count` if the map is right |
| "must have one size" | A picture was trimmed or exported at another size | Export the whole page at the canvas size |
| Everything shifted or cut | Exported with trimming | Export the whole page |
| Glow cut off | `bleed` too small | Raise `bleed` to the glow's width |
| An LED lights a bit of its neighbour | Glow wider than the gap | Narrow the glow or widen the gap |
| Lit and off do not line up | Shapes moved after copying | Copy the map's shapes again |

## 12. Use it

In Python, with the file names turned into paths:

```python
import json
import os

from kivy_garden.gauges import LedGauge

folder = 'my_gauge'
with open(os.path.join(folder, 'gauge.json'), encoding='utf-8') as f:
    description = json.load(f)
for key in ('face_image', 'touch_image'):
    if description.get(key):
        description[key] = os.path.join(folder, description[key])
description['pictures'] = {key: os.path.join(folder, value) if key in ('map', 'lit', 'off') else value
                           for key, value in description['pictures'].items()}
gauge = LedGauge(**description)
gauge.value = 4200
gauge.states = {'oil_warning': True}
```

Or try it in the demo: add an entry with `"type": "led"` and your description to
`examples/gauge_demo/gauges.json`, with file names relative to `examples/gauge_demo/images/` (the kit's entry,
`led_l_kit`, uses `../../led_l_gauge/...`), and a cell for it in a row.
