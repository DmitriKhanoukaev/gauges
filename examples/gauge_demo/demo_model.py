"""The model of the gauge demo: the gauge definitions, what the controls can change in them, and
checking an edit. Pure Python, no Kivy, so it can be tested. The window is in main.py.

A gauge definition is an object with a `type` (`needle`, `image_tape`, `drawn_tape` or `led`)
and the properties of that widget, by their names in kivy_garden.gauges. Image properties
(`*_source`, `background_image`, `face_image` and image looks in `*_ranges`) name files in the
demo's `images/` folder. In JSON, `null` is an open end of a range. A cell of the layout (`item`)
says how much room the gauge gets in its row.
"""

import copy
import json
import math
import os
import re

from kivy_garden.gauges.counter import check_counter_format, counter_max
from kivy_garden.gauges.led import check_texts
from kivy_garden.gauges.led_geometry import SHAPES, check_chains, check_digits, check_segments

MISSING = object()
NEEDLE, IMAGE_TAPE, DRAWN_TAPE, LED = "needle", "image_tape", "drawn_tape", "led"
COUNTER = "counter"
KINDS = (NEEDLE, IMAGE_TAPE, DRAWN_TAPE, LED, COUNTER)
TAPES = (IMAGE_TAPE, DRAWN_TAPE)
ROW_ITEM_KEYS = ("width_weight", "height")
RANGE_KEYS = {
    NEEDLE: "needle_ranges",
    IMAGE_TAPE: "pointer_ranges",
    DRAWN_TAPE: "pointer_ranges",
    LED: None,
    COUNTER: None,
}
REQUIRED = {IMAGE_TAPE: ("source", "scale_value_range")}
TICK_SIDES = {"horizontal": ("bottom", "top"), "vertical": ("left", "right")}


def kind_of(entry):
    kind = entry.get("type", NEEDLE)
    return kind if kind in KINDS else NEEDLE


# --- the file -----------------------------------------------------------


def load(path):
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    problems = check_file(data)
    if problems:
        raise ValueError(f"{path}: " + "; ".join(problems))
    return data


def save(path, data):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as out:
        json.dump(data, out, indent=2, ensure_ascii=False)
        out.write("\n")
    os.replace(tmp, path)


def check_file(data):
    """Problems of the structure of the whole file (rows, items, a definition for every item)."""
    if (
        not isinstance(data, dict)
        or not isinstance(data.get("rows"), list)
        or not isinstance(data.get("gauges"), dict)
    ):
        return ["the file needs 'rows' (a list) and 'gauges' (an object)"]
    problems, used = [], set()
    for number, row in enumerate(data["rows"]):
        if (
            not isinstance(row, dict)
            or not isinstance(row.get("items"), list)
            or not _positive(row.get("height"))
        ):
            problems.append(f"rows[{number}] needs a height above 0 and a list of items")
            continue
        for item in row["items"]:
            problems.extend(f"rows[{number}]: {p}" for p in check_item(item))
            if item.get("id") not in data["gauges"]:
                problems.append(f"rows[{number}]: no gauge '{item.get('id')}'")
            used.add(item.get("id"))
    problems.extend(f"gauge '{g}' is not in any row" for g in data["gauges"] if g not in used)
    return problems


def _number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _positive(value):
    return _number(value) and value > 0


def check_item(item):
    if not isinstance(item, dict) or not isinstance(item.get("id"), str):
        return ["an item needs an id"]
    return [
        f"item '{item['id']}': {key} must be a number above 0"
        for key in ROW_ITEM_KEYS
        if not _positive(item.get(key))
    ]


# --- paths into an entry ------------------------------------------------


def get_path(data, path, default=MISSING):
    for key in path:
        if not isinstance(data, dict) or key not in data:
            return default
        data = data[key]
    return data


def set_path(data, path, value):
    for key in path[:-1]:
        data = data.setdefault(key, {})
    data[path[-1]] = value


def unset_path(data, path):
    """Removes the key, and the objects above it that are left empty."""
    parents = []
    for key in path[:-1]:
        if not isinstance(data, dict) or key not in data:
            return
        parents.append((data, key))
        data = data[key]
    if isinstance(data, dict):
        data.pop(path[-1], None)
    for parent, key in reversed(parents):
        if parent[key] == {}:
            del parent[key]


# --- what the controls can change ---------------------------------------

ANCHORS = [
    "center",
    "left",
    "right",
    "top",
    "bottom",
    "left-top",
    "left-bottom",
    "right-top",
    "right-bottom",
]


def F(key, title, widget, kinds, optional=False, default=None, **options):
    """A control. A dotted `key` ("segments.count") is a key inside an object of the entry."""
    return dict(
        key=tuple(key.split(".")),
        title=title,
        widget=widget,
        kinds=tuple(kinds),
        optional=optional,
        default=default,
        **options,
    )


ALL = KINDS
# widget: number | pair | choice | bool | rgba. `optional`: the key may be absent (then the
# widget's own default applies); `default` is what a control shows and sets when it is switched on.
FIELDS = [
    F(
        "orientation",
        "orientation",
        "choice",
        (NEEDLE,),
        choices=["round", "top", "bottom", "left", "right"],
    ),
    F("orientation", "orientation", "choice", TAPES, choices=["vertical", "horizontal"]),
    F(
        "direction",
        "direction",
        "choice",
        (NEEDLE,),
        optional=True,
        default="cw",
        choices=["cw", "ccw"],
    ),
    F(
        "zero_angle",
        "zero angle (deg)",
        "number",
        (NEEDLE,),
        optional=True,
        default=135,
        lo=-360,
        hi=360,
        step=1,
    ),
    F(
        "degrees_per_unit",
        "degrees per unit",
        "number",
        (NEEDLE,),
        optional=True,
        default=2.7,
        lo=-60,
        hi=60,
        step=0.05,
    ),
    F("min_value", "min value", "number", (NEEDLE,) + TAPES + (LED,), lo=-1000, hi=1000, step=1),
    F("max_value", "max value", "number", (NEEDLE,) + TAPES + (LED,), lo=-1000, hi=1000, step=1),
    F(
        "roll_over",
        "roll over (circular)",
        "bool",
        (NEEDLE,) + TAPES + (COUNTER,),
        optional=True,
        default=False,
    ),
    F(
        "pivot_offset",
        "pivot offset",
        "pair",
        (NEEDLE,),
        optional=True,
        default=[0, 0],
        lo=-1,
        hi=1,
        step=0.01,
    ),
    F("stretch", "stretch", "bool", (NEEDLE, IMAGE_TAPE, LED, COUNTER),
      optional=True, default=False),
    F("show_decimal", "show decimal point", "bool", (COUNTER,), optional=True, default=True),
    F("anchor", "anchor", "choice", ALL, optional=True, default="center", choices=ANCHORS),
    F(
        "anchor_offset",
        "anchor offset",
        "pair",
        ALL,
        optional=True,
        default=[0, 0],
        lo=-1,
        hi=1,
        step=0.01,
    ),
    F(
        "thickness",
        "thickness (px across)",
        "number",
        TAPES,
        optional=True,
        default=80,
        lo=1,
        hi=1000,
        step=1,
    ),
    # image tape
    F(
        "scale_value_range",
        "value of the 2 marks",
        "pair",
        (IMAGE_TAPE,),
        lo=-1000,
        hi=1000,
        step=1,
    ),
    F(
        "scale_pixel_range",
        "pixel of the 2 marks",
        "pair",
        (IMAGE_TAPE,),
        optional=True,
        default=[0, 1000],
        lo=0,
        hi=4096,
        step=1,
    ),
    F(
        "visible_span",
        "visible span",
        "number",
        TAPES,
        optional=True,
        default=50,
        lo=1,
        hi=1000,
        step=1,
    ),
    # drawn tape
    F(
        "major_tick",
        "major tick",
        "number",
        (DRAWN_TAPE,),
        optional=True,
        default=10,
        lo=0.1,
        hi=500,
        step=0.1,
    ),
    F(
        "minor_tick",
        "minor tick",
        "number",
        (DRAWN_TAPE,),
        optional=True,
        default=2,
        lo=0,
        hi=500,
        step=0.1,
    ),
    F(
        "major_tick_length",
        "major tick length",
        "number",
        (DRAWN_TAPE,),
        optional=True,
        default=0.3,
        lo=0,
        hi=1,
        step=0.01,
    ),
    F(
        "minor_tick_length",
        "minor tick length",
        "number",
        (DRAWN_TAPE,),
        optional=True,
        default=0.15,
        lo=0,
        hi=1,
        step=0.01,
    ),
    F(
        "band_width",
        "band width",
        "number",
        (DRAWN_TAPE,),
        optional=True,
        default=0.08,
        lo=0,
        hi=0.5,
        step=0.01,
    ),
    F(
        "tick_side",
        "tick side",
        "choice",
        (DRAWN_TAPE,),
        optional=True,
        default="bottom",
        choices=["bottom", "top", "left", "right"],
    ),
    F("reverse", "reverse", "bool", (DRAWN_TAPE,), optional=True, default=False),
    F(
        "tick_label_font_size",
        "tick label size",
        "number",
        (DRAWN_TAPE,),
        optional=True,
        default=14,
        lo=6,
        hi=60,
        step=1,
    ),
    F("tick_color", "tick colour", "rgba", (DRAWN_TAPE,), optional=True, default=[1, 1, 1, 1]),
    # pointer and motion
    F(
        "pointer_pos",
        "pointer position",
        "number",
        TAPES,
        optional=True,
        default=0.5,
        lo=0,
        hi=1,
        step=0.01,
    ),
    F(
        "pointer_width",
        "pointer width",
        "number",
        TAPES,
        optional=True,
        default=3,
        lo=1,
        hi=20,
        step=1,
    ),
    F("pointer_color", "pointer colour", "rgba", TAPES, optional=True, default=[1, 1, 1, 1]),
    F(
        "animation_duration",
        "animation (s)",
        "number",
        ALL,
        optional=True,
        default=0.3,
        lo=0,
        hi=2,
        step=0.05,
    ),
    # readout
    F("show_label", "show readout", "bool", ALL, optional=True, default=True),
    F(
        "label_pos_shift",
        "readout shift",
        "pair",
        ALL,
        optional=True,
        default=[0, 0],
        lo=-1,
        hi=1,
        step=0.01,
    ),
    F(
        "label_font_size",
        "readout size",
        "number",
        ALL,
        optional=True,
        default=18,
        lo=6,
        hi=80,
        step=1,
    ),
    F("label_color", "readout colour", "rgba", ALL, optional=True, default=[1, 1, 1, 1]),
    F("label_background", "readout box", "rgba", ALL, optional=True, default=[0, 0, 0, 0.85]),
    # LED gauge: the arc of segments and how they light (the digits and texts are in the JSON)
    F("mode", "lit", "choice", (LED,), optional=True, default="fill", choices=["fill", "dot"]),
    F("segments.count", "segments", "number", (LED,), lo=1, hi=120, step=1),
    F("segments.start_angle", "start angle", "number", (LED,), lo=-360, hi=360, step=1),
    F("segments.end_angle", "end angle", "number", (LED,), lo=-360, hi=360, step=1),
    F("segments.inner", "inner radius", "number", (LED,), lo=0, hi=100, step=0.5),
    F("segments.outer", "outer radius", "number", (LED,), lo=0, hi=100, step=0.5),
    F(
        "segments.inner_end",
        "inner radius at the end",
        "number",
        (LED,),
        optional=True,
        default=36,
        lo=0,
        hi=100,
        step=0.5,
    ),
    F(
        "segments.outer_end",
        "outer radius at the end",
        "number",
        (LED,),
        optional=True,
        default=48,
        lo=0,
        hi=100,
        step=0.5,
    ),
    F(
        "segments.gap",
        "gap",
        "number",
        (LED,),
        optional=True,
        default=0.25,
        lo=0,
        hi=0.9,
        step=0.01,
    ),
    F(
        "segments.shape",
        "shape",
        "choice",
        (LED,),
        optional=True,
        default="wedge",
        choices=list(SHAPES),
    ),
    F("color", "segment colour", "rgba", (LED,), optional=True, default=[0.2, 1, 0.3, 1]),
    F("show_off_segments", "show off segments", "bool", (LED,), optional=True, default=True),
    F(
        "off_opacity",
        "off opacity",
        "number",
        (LED,),
        optional=True,
        default=0.15,
        lo=0,
        hi=1,
        step=0.01,
    ),
    F("off_color", "off colour", "rgba", (LED,), optional=True, default=[0.25, 0.25, 0.25, 1]),
    # backgrounds
    F(
        "face_color",
        "face colour",
        "rgba",
        TAPES + (LED,),
        optional=True,
        default=[0.06, 0.07, 0.08, 1],
    ),
    F(
        "background_color",
        "background colour",
        "rgba",
        ALL,
        optional=True,
        default=[0.1, 0.1, 0.1, 1],
    ),
]


def fields_for(kind):
    return [f for f in FIELDS if kind in f["kinds"]]


def fields_for_entry(entry):
    """The controls of an entry: those of its kind, without the arc of `segments` for an LED
    gauge made of `chains` (its chains are edited in the JSON)."""
    fields = fields_for(kind_of(entry))
    if "chains" in entry:
        fields = [f for f in fields if f["key"][0] != "segments"]
    return fields


def default_for(field, entry):
    """The value a control shows and sets when an optional key is switched on. Most are fixed; the
    side of the ticks of a drawn tape depends on the way the tape runs."""
    if field["key"] == ("tick_side",):
        return (
            TICK_SIDES[entry.get("orientation", "horizontal")][0]
            if entry.get("orientation") in TICK_SIDES
            else "bottom"
        )
    return field["default"]


# --- colours ------------------------------------------------------------

_HEX = re.compile(r"^#?([0-9a-fA-F]{6})([0-9a-fA-F]{2})?$")


def rgba_to_text(rgba):
    return "#" + "".join(f"{round(max(0, min(1, c)) * 255):02x}" for c in rgba)


def text_to_rgba(text):
    """`#rrggbb`, `#rrggbbaa` or `r, g, b, a` (0..1) -> [r, g, b, a], or None if it is neither."""
    text = text.strip()
    match = _HEX.match(text)
    if match:
        digits = match.group(1) + (match.group(2) or "ff")
        return [round(int(digits[i : i + 2], 16) / 255, 3) for i in range(0, 8, 2)]
    try:
        numbers = [float(p) for p in text.replace(";", ",").split(",")]
    except ValueError:
        return None
    return numbers if len(numbers) == 4 and all(0 <= n <= 1 for n in numbers) else None


# --- checking an edit ----------------------------------------------------------------------------


def _rgba(value):
    return (
        isinstance(value, list)
        and len(value) == 4
        and all(_number(c) and 0 <= c <= 1 for c in value)
    )


def _pair(value):
    return isinstance(value, list) and len(value) == 2 and all(_number(v) for v in value)


def _range_list(value, look_ok):
    return isinstance(value, list) and all(
        isinstance(r, list)
        and len(r) == 3
        and all(e is None or _number(e) for e in r[:2])
        and look_ok(r[2])
        for r in value
    )


def _is_image(value):
    return isinstance(value, str) and bool(value)


CHECKS = {
    "number": (_number, "a number"),
    "pair": (_pair, "[a, b]"),
    "bool": (lambda v: isinstance(v, bool), "true or false"),
    "rgba": (_rgba, "[r, g, b, a] with numbers 0..1"),
    "text": (lambda v: isinstance(v, str), "a text"),
    "image": (_is_image, "a file name"),
    "needle_ranges": (lambda v: _range_list(v, _is_image), "[[low, high, file], ...]"),
    "pointer_ranges": (
        lambda v: _range_list(v, lambda look: _is_image(look) or _rgba(look)),
        "[[low, high, file or colour], ...]",
    ),
    "bands": (
        lambda v: isinstance(v, list)
        and all(
            isinstance(b, list) and len(b) == 3 and _number(b[0]) and _number(b[1]) and _rgba(b[2])
            for b in v
        ),
        "[[from, to, [r, g, b, a]], ...]",
    ),
    "tick_labels": (
        lambda v: isinstance(v, dict)
        and all(_number_text(k) and isinstance(t, str) for k, t in v.items()),
        '{"value": "text"}',
    ),
}


def _number_text(key):
    try:
        float(key)
    except (TypeError, ValueError):
        return False
    return True


# Properties without a control (edit them in the JSON), by kind
EXTRA = {
    NEEDLE: {"dial_source": "image", "needle_source": "image", "needle_ranges": "needle_ranges"},
    IMAGE_TAPE: {"source": "image", "pointer_source": "image", "pointer_ranges": "pointer_ranges"},
    DRAWN_TAPE: {
        "pointer_source": "image",
        "pointer_ranges": "pointer_ranges",
        "bands": "bands",
        "tick_labels": "tick_labels",
        "tick_label_format": "text",
        "tick_label_color": "rgba",
    },
    COUNTER: {
        "digits": "number",
        "decimals": "number",
        "digit_source": "image",
        "fraction_source": "image",
        "decimal_source": "image",
        "digit_font_name": "text",
        "digit_color": "rgba",
        "digit_background": "rgba",
        "fraction_background": "rgba",
    },
}
EXTRA[LED] = {
    "segments": "segments",
    "digits": "digits",
    "texts": "texts",
    "bands": "bands",
    "design_size": "pair",
    "face_image": "image",
    "touch_image": "image",
    "chains": "chains",
    "pictures": "pictures",
    "states": "states",
}
PICTURE_FILES = ("map", "lit", "off")
COMMON_EXTRA = {"label_format": "text", "background_image": "image"}
# Checks that give their own list of problems
LISTED_CHECKS = {
    "segments": check_segments,
    "digits": check_digits,
    "texts": check_texts,
    "chains": lambda value, entry: check_chains(
        value, has_map=bool((entry.get("pictures") or {}).get("map"))
    ),
    "pictures": lambda value, entry: (
        []
        if isinstance(value, dict) and isinstance(value.get("map"), str)
        else ['pictures needs "map" (a file), and may have "lit", "off", "bleed", "min_area"']
    ),
    "states": lambda value, entry: (
        [] if isinstance(value, dict) else ["states must be an object of true/false"]
    ),
}


def schema(kind):
    """{property: check name} of a kind."""
    result = {"type": "text"}
    for field in fields_for(kind):
        if len(field["key"]) == 1:
            result[field["key"][0]] = field["widget"]
    result.update(COMMON_EXTRA)
    result.update(EXTRA[kind])
    return result


def image_names(entry):
    """The file names of the images an entry uses."""
    kind = kind_of(entry)
    names = [v for k, v in entry.items() if schema(kind).get(k) == "image" and isinstance(v, str)]
    for rng in entry.get(RANGE_KEYS[kind]) or []:
        if isinstance(rng, list) and len(rng) == 3 and isinstance(rng[2], str):
            names.append(rng[2])
    pictures = entry.get("pictures")
    if isinstance(pictures, dict):
        names += [pictures[k] for k in PICTURE_FILES if isinstance(pictures.get(k), str)]
    chains = entry.get("chains") if isinstance(entry.get("chains"), list) else []
    for chain in chains:
        for image in (chain.get("images") or []) if isinstance(chain, dict) else []:
            if isinstance(image, dict):
                names += [image[k] for k in ("lit", "off") if isinstance(image.get(k), str)]
    return names


def validate(item, entry, images_dir):
    """The problems of an item and its entry (empty if the gauge can be built)."""
    problems = check_item(item)
    if not isinstance(entry, dict):
        return problems + ["the gauge must be an object"]
    kind = entry.get("type", NEEDLE)
    if kind not in KINDS:
        return problems + [f"type must be one of {KINDS}"]
    allowed = schema(kind)
    for key, value in entry.items():
        if key not in allowed:
            problems.append(f"'{key}' is not a property of a {kind}")
            continue
        check = allowed[key]
        if check == "choice":
            field = next(f for f in fields_for(kind) if f["key"] == (key,))
            if value not in field["choices"]:
                problems.append(f"{key} must be one of {field['choices']}")
        elif check in LISTED_CHECKS:
            checker = LISTED_CHECKS[check]
            with_entry = check in ("chains", "pictures", "states")
            problems.extend(checker(value, entry) if with_entry else checker(value))
        elif key != "type":
            ok, text = CHECKS[check]
            if not ok(value):
                problems.append(f"{key} must be {text}")
    for key in REQUIRED.get(kind, ()):
        if key not in entry:
            problems.append(f"a {kind} needs {key}")
    if kind == COUNTER:
        try:
            check_counter_format(entry.get("digits", 6), entry.get("decimals", 0))
        except ValueError as exc:
            problems.append(str(exc))
    else:
        for key in ("min_value", "max_value"):
            if key not in entry:
                problems.append(f"{key} is needed")
    if problems:
        return problems
    if kind != COUNTER and entry["min_value"] >= entry["max_value"]:
        problems.append("min_value must be below max_value")
    if kind == IMAGE_TAPE:
        if entry["scale_value_range"][0] == entry["scale_value_range"][1]:
            problems.append("scale_value_range needs two different values")
        pixels = entry.get("scale_pixel_range")
        if pixels and pixels[0] == pixels[1]:
            problems.append("scale_pixel_range needs two different pixels")
    if kind in TAPES and entry.get("visible_span") is not None and entry["visible_span"] <= 0:
        problems.append("visible_span must be above 0")
    if kind in TAPES and entry.get("thickness") is not None and entry["thickness"] <= 0:
        problems.append("thickness must be above 0")
    if kind == DRAWN_TAPE:
        if entry.get("major_tick", 10) <= 0:
            problems.append("major_tick must be above 0")
        orientation = entry.get("orientation", "horizontal")
        side = entry.get("tick_side")
        if side is not None and side not in TICK_SIDES[orientation]:
            problems.append(f"tick_side {side!r} does not fit a {orientation} tape")
    for name in image_names(entry):
        if not os.path.isfile(os.path.join(images_dir, name)):
            problems.append(f"the picture '{name}' is not in the images folder")
    return problems


def widget_kwargs(entry, images_dir):
    """The keyword arguments of the widget of an entry: file names become paths, ranges and bands
    become tuples, the keys of tick labels become numbers."""
    kind = kind_of(entry)
    kinds = schema(kind)
    kwargs = {}
    for key, value in entry.items():
        if key == "type":
            continue
        if kinds.get(key) == "image":
            value = os.path.join(images_dir, value)
        elif key == RANGE_KEYS[kind]:
            value = [
                (
                    low,
                    high,
                    os.path.join(images_dir, look) if isinstance(look, str) else tuple(look),
                )
                for low, high, look in value
            ]
        elif key == "bands":
            value = [(low, high, tuple(color)) for low, high, color in value]
        elif key == "tick_labels":
            value = {float(k): text for k, text in value.items()}
        elif key == "pictures":
            value = {
                k: os.path.join(images_dir, v) if k in PICTURE_FILES and v else v
                for k, v in value.items()
            }
        elif key == "chains":
            value = [_chain_paths(chain, images_dir) for chain in value]
        kwargs[key] = value
    return kwargs


def _chain_paths(chain, images_dir):
    """A chain whose pictures (`images`) are named by their paths."""
    chain = copy.deepcopy(chain)
    for image in chain.get("images") or []:
        for k in ("lit", "off"):
            if image.get(k):
                image[k] = os.path.join(images_dir, image[k])
    return chain


# --- the editor text -----------------------------------------------------------------------------


def editor_text(item, entry):
    """What the JSON editor shows for the selected gauge: its cell in the layout and its
    definition."""
    return json.dumps(
        {"item": {k: item[k] for k in ROW_ITEM_KEYS}, "gauge": entry}, indent=2, ensure_ascii=False
    )


def parse_editor_text(text):
    """(item values, entry) from the text of the editor. Raises ValueError with a message for the
    user."""
    try:
        data = json.loads(text)
    except ValueError as e:
        raise ValueError(f"not valid JSON: {e}")
    if not isinstance(data, dict) or not isinstance(data.get("gauge"), dict):
        raise ValueError("the text needs a 'gauge' object (and may have an 'item' object)")
    unknown = set(data) - {"item", "gauge"}
    if unknown:
        raise ValueError(f"unknown key(s): {', '.join(sorted(unknown))}")
    item = data.get("item", {})
    if not isinstance(item, dict) or set(item) - set(ROW_ITEM_KEYS):
        raise ValueError(f"'item' may have {', '.join(ROW_ITEM_KEYS)} only")
    return item, data["gauge"]


def value_range(entry):
    if kind_of(entry) == COUNTER:
        return 0, counter_max(entry.get("digits", 6), entry.get("decimals", 0),
                              entry.get("roll_over", False))
    return entry.get("min_value", 0), entry.get("max_value", 100)


def sweep_value(entry, t, phase=0.0):
    """A value that goes up and down the range of the gauge as `t` (seconds) goes on; a roll-over
    scale turns round."""
    low, high = value_range(entry)
    if kind_of(entry) == COUNTER:
        # Sweep a few digit pitches slowly enough to see the drums carry.
        pitch = 10 ** -entry.get("decimals", 0)
        if entry.get("roll_over"):
            return (high + pitch * ((t * 2 + phase) % 8 - 4)) % high
        centre = min(high, 10 * pitch)
        return min(high, centre + 2 * pitch * math.sin(t + phase * math.tau))
    if entry.get("roll_over"):
        return low + (t * 20 + phase * (high - low)) % (high - low)
    return low + (high - low) * (0.5 + 0.5 * math.sin(t * 0.6 + phase * 6.28))


def apply_value(entry, field, value):
    """Sets a field of an entry from its control; `value` None takes the key out (the widget's own
    default applies)."""
    if value is None:
        unset_path(entry, field["key"])
    else:
        set_path(entry, field["key"], value)


def copy_entry(entry):
    return copy.deepcopy(entry)
