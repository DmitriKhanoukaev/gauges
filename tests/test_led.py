"""LedGauge: the geometry of its segments (no window), and the widget (lit segments, off look,
readout, texts)."""

import json
import math
import os

import pytest

from kivy_garden.gauges import LedGauge
from kivy_garden.gauges.led import check_texts
from kivy_garden.gauges.led_geometry import (
    arc_segments,
    band_color,
    build_segments,
    check_digits,
    check_segments,
    digit_cells,
    lit_flags,
    seven_segment_digit,
    thresholds,
)

ARC = {
    "layout": "arc",
    "count": 10,
    "center": [50, 50],
    "start_angle": -90,
    "end_angle": 90,
    "inner": 30,
    "outer": 40,
    "gap": 0.2,
}


def _polar(x, y, center=(50, 50)):
    """(radius, angle clockwise from the top) of a point."""
    dx, dy = x - center[0], y - center[1]
    return math.hypot(dx, dy), math.degrees(math.atan2(dx, dy))


# --- geometry ------------------------------------------------------------------------------------


def test_an_arc_has_count_segments_between_its_angles_and_radii_with_its_gap():
    strips = build_segments(ARC)
    assert len(strips) == 10
    first = [_polar(*p) for p in strips[0]]
    # 180 degrees in 10 steps of 18, the gap 0.2 of a step split on both sides
    assert first[0][1] == pytest.approx(-90 + 1.8) and first[-1][1] == pytest.approx(
        -90 + 18 - 1.8
    )
    assert first[0][0] == pytest.approx(30) and first[1][0] == pytest.approx(40)
    last = [_polar(*p) for p in strips[-1]]
    assert last[-1][1] == pytest.approx(90 - 1.8)
    # A wedge's curved edges get a point at least every 4 degrees: 14.4 degrees need 4 parts
    assert len(strips[0]) == 2 * 5


def test_an_arc_runs_the_other_way_when_its_end_angle_is_lower():
    strips = build_segments(dict(ARC, start_angle=90, end_angle=-90))
    assert _polar(*strips[0][0])[1] > _polar(*strips[-1][0])[1]


def test_the_ring_can_get_wider_along_the_arc():
    strips = arc_segments(4, 0, 90, 30, 40, outer_end=48, gap=0)
    radii = [_polar(*p)[0] for p in strips[0][1::2]] + [_polar(*p)[0] for p in strips[-1][1::2]]
    assert radii[0] == pytest.approx(40) and radii[-1] == pytest.approx(48)
    assert radii == sorted(radii)


def test_a_block_has_parallel_sides_as_wide_as_the_wedge_at_its_inner_edge():
    (strip,) = arc_segments(1, -10, 10, 30, 40, gap=0, shape="block")
    assert len(strip) == 4
    (ax, ay), (bx, by), (cx, cy), (dx, dy) = strip
    assert (bx - ax, by - ay) == pytest.approx((dx - cx, dy - cy))  # parallel, same length
    assert math.hypot(ax - cx, ay - cy) == pytest.approx(2 * 30 * math.sin(math.radians(10)))


def test_a_wrong_description_lists_its_problems():
    assert check_segments(ARC) == []
    problems = check_segments(
        {
            "layout": "arc",
            "count": 0,
            "start_angle": 0,
            "end_angle": "x",
            "inner": 1,
            "outer": 2,
            "nothing": 1,
        }
    )
    assert any("count" in p for p in problems) and any("end_angle" in p for p in problems)
    assert any("nothing" in p for p in problems)
    assert any("inner radius" in p for p in check_segments(dict(ARC, inner=45)))
    assert any("layout" in p for p in check_segments({"layout": "bar"}))
    with pytest.raises(ValueError, match="gap"):
        build_segments(dict(ARC, gap=1))


def test_a_segment_lights_at_the_middle_of_its_step():
    assert thresholds(4, 0, 100) == [12.5, 37.5, 62.5, 87.5]
    assert lit_flags(4, 0, 100, 0) == [False] * 4
    assert lit_flags(4, 0, 100, 37.4) == [True, False, False, False]
    assert lit_flags(4, 0, 100, 37.5) == [True, True, False, False]
    assert lit_flags(4, 0, 100, 100) == [True] * 4


def test_in_dot_mode_only_the_segment_of_the_value_is_lit():
    assert lit_flags(4, 0, 100, 30, "dot") == [False, True, False, False]
    assert lit_flags(4, 0, 100, 0, "dot") == [True, False, False, False]
    assert lit_flags(4, 0, 100, 100, "dot") == [False, False, False, True]
    assert lit_flags(4, 0, 100, -5, "dot") == [True, False, False, False]


def test_a_segment_takes_the_colour_of_the_band_of_its_threshold():
    red, green = (1, 0, 0, 1), (0, 1, 0, 1)
    bands = [(0, 80, green), (80, 100, red)]
    assert band_color(50, bands, (1, 1, 1, 1)) == green
    assert band_color(90, bands, (1, 1, 1, 1)) == red
    assert band_color(120, bands, (1, 1, 1, 1)) == (1, 1, 1, 1)


def test_a_wrong_text_is_named():
    assert (
        check_texts([{"text": "RPM", "pos": [50, 30]}, {"text": "x", "anchor": "right-top"}]) == []
    )
    problems = check_texts([{"pos": [1, 2]}, {"text": "a", "pos": [1], "anchor": "up", "size": 3}])
    assert len(problems) == 5


def test_the_value_fills_the_digit_cells_from_the_right():
    assert digit_cells(126, 4) == ([" ", "1", "2", "6"], [False] * 4)
    assert digit_cells(9.94, 3, 1) == ([" ", "9", "9"], [False, True, False])
    assert digit_cells(-5, 3) == ([" ", "-", "5"], [False] * 3)
    assert digit_cells(-0.04, 3, 1) == ([" ", "0", "0"], [False, True, False])  # no "-0.0"
    assert digit_cells(12345, 4) == (["-"] * 4, [False] * 4)  # does not fit


def test_a_digit_has_seven_segments_and_a_point_and_can_lean():
    shapes = seven_segment_digit(0, 0, 10, 20, 2)
    assert sorted(shapes) == ["a", "b", "c", "d", "dp", "e", "f", "g"]
    ys = [y for x, y in shapes["a"]]
    assert min(ys) == pytest.approx(18) and max(ys) == pytest.approx(20)
    xs = [x for x, y in shapes["c"]]
    assert min(xs) == pytest.approx(8) and max(xs) == pytest.approx(10)
    leaning = seven_segment_digit(0, 0, 10, 20, 2, slant=0.1)
    assert [x for x, y in leaning["a"]] == pytest.approx([x + y * 0.1 for x, y in shapes["a"]])


def test_wrong_digits_are_named():
    assert check_digits({}) == []
    assert check_digits({"count": 3, "box": [0, 0, 30, 10]}) == []
    problems = check_digits({"count": 2, "box": [0, 0, 0, 10], "decimals": 2, "thickness": 0.6,
                             "size": 1})
    assert len(problems) == 4


# --- the widget ----------------------------------------------------------------------------------

GREEN, RED = [0, 1, 0, 1], [1, 0, 0, 1]


def _gauge(**kwargs):
    kwargs.setdefault("segments", ARC)
    gauge = LedGauge(size_hint=(None, None), size=(400, 200), pos=(10, 20), **kwargs)
    gauge._layout()
    return gauge


def _colors(gauge, chain=0):
    """The colour instruction of every drawn LED of a chain."""
    return [led.group.children[0] for led in gauge._chains[chain].leds]


def _alphas(gauge):
    return [round(c.a, 3) for c in _colors(gauge)]


def test_the_value_lights_the_segments_and_the_off_ones_are_dim(window):
    gauge = _gauge(color=GREEN, value=34)
    assert gauge.lit["main"] == [True] * 3 + [False] * 7
    assert _alphas(gauge) == [1] * 3 + [0.15] * 7
    assert tuple(_colors(gauge)[5].rgb) == (0, 1, 0)  # dim in its own colour
    gauge.value = 100
    assert gauge.lit["main"] == [True] * 10
    gauge.value = 0
    assert gauge.lit["main"] == [False] * 10


def test_off_segments_can_be_hidden_or_drawn_in_one_colour(window):
    gauge = _gauge(value=34, show_off_segments=False)
    assert _alphas(gauge) == [1] * 3 + [0] * 7
    gauge.show_off_segments = True
    gauge.off_color = [0.3, 0.3, 0.3, 1]
    assert tuple(_colors(gauge)[9].rgba) == (0.3, 0.3, 0.3, 1)
    assert tuple(_colors(gauge)[0].rgba) == tuple(gauge.color)


def test_dot_mode_lights_one_segment(window):
    gauge = _gauge(mode="dot", value=55)
    assert gauge.lit["main"] == [i == 5 for i in range(10)]


def test_the_colours_come_from_the_bands_and_do_not_change_with_the_value(window):
    gauge = _gauge(bands=[(0, 80, GREEN), (80, 100, RED)], value=100)
    assert [tuple(c.rgba) for c in _colors(gauge)] == [tuple(GREEN)] * 8 + [tuple(RED)] * 2
    gauge.value = 85
    assert tuple(_colors(gauge)[8].rgba) == tuple(RED)


def test_the_design_box_keeps_its_ratio_and_is_placed_by_the_anchor(window):
    gauge = _gauge(design_size=[100, 50])
    assert gauge.face_box == [10, 20, 400, 200]
    gauge.design_size = [100, 100]
    gauge.anchor = "right"
    gauge._layout()
    assert gauge.face_box == [10 + 200, 20, 200, 200]
    assert tuple(gauge._translate.xy) == (210, 20) and tuple(gauge._scale.xyz) == (2, 2, 1)
    gauge.stretch = True
    gauge._layout()
    assert gauge.face_box == [10, 20, 400, 200] and tuple(gauge._scale.xyz) == (4, 2, 1)


def test_texts_are_placed_in_the_design_box_and_scale_with_it(window):
    gauge = _gauge(
        design_size=[100, 50],
        texts=[
            {"text": "RPM", "pos": [50, 10], "font_size": 5},
            {"text": "x1000", "anchor": "right-top", "offset": [-2, -2]},
        ],
    )
    rpm, unit = gauge._text_labels
    rpm.texture_update()
    unit.texture_update()
    gauge._layout()
    assert rpm.font_size == 20 and tuple(rpm.center) == (10 + 200, 20 + 40)
    assert unit.right == pytest.approx(10 + 400 - 8) and unit.top == pytest.approx(20 + 200 - 8)


DIGITS = {"count": 4, "box": [30, 40, 40, 20], "decimals": 1}


def _digit_state(gauge):
    """Per cell the lit segments, and the decimal points."""
    return ["".join(n for n, c in cell.items() if n != "dp" and c.a == 1)
            for cell in gauge._digit_colors], [cell.get("dp") is not None and cell["dp"].a == 1
                                               for cell in gauge._digit_colors]


def test_the_value_is_shown_in_seven_segment_digits_instead_of_the_text(window):
    gauge = _gauge(min_value=0, max_value=100, value=42.37, digits=DIGITS)
    assert gauge._label.parent is None
    segments, dots = _digit_state(gauge)
    assert segments == ["", "bcfg", "abdeg", "bcfg"]  # " 42.4"
    assert dots == [False, False, True, False]
    # The unlit segments have the off look of the gauge
    assert gauge._digit_colors[0]["a"].a == pytest.approx(0.15)
    gauge.value = 150  # the digits show the true value, as the readout does
    assert _digit_state(gauge)[0] == ["bc", "acdfg", "abcdef", "abcdef"]
    gauge.show_label = False
    assert all(c.a == 0 for cell in gauge._digit_colors for c in cell.values())
    gauge.show_label = True
    gauge.digits = {}
    assert gauge._digit_colors == [] and gauge._label.parent is gauge


def test_the_digits_take_their_colour_and_the_off_look(window):
    gauge = _gauge(value=8, digits=dict(DIGITS, color=RED), show_off_segments=False)
    assert tuple(gauge._digit_colors[3]["b"].rgba) == tuple(RED)
    assert gauge._digit_colors[0]["a"].a == 0
    gauge.show_off_segments = True
    gauge.off_color = [0.2, 0.2, 0.2, 1]
    assert tuple(gauge._digit_colors[0]["a"].rgba) == (0.2, 0.2, 0.2, 1)


def test_the_background_is_a_picture_or_a_colour_or_nothing(window):
    gauge = _gauge()
    assert gauge._face_fill_color.a == 0 and gauge._face_image_color.a == 0
    gauge.face_color = [0.1, 0.1, 0.1, 1]
    assert tuple(gauge._face_fill_color.rgba) == (0.1, 0.1, 0.1, 1)
    from kivy_garden.gauges.needle import DEFAULT_DIAL
    gauge.face_image = DEFAULT_DIAL
    assert gauge._face_image_color.a == 1 and gauge._face_fill_color.a == 0
    gauge._layout()
    assert tuple(gauge._face_image_rect.size) == (100, 100)  # the design box


def test_a_wrong_description_fails_at_once_and_later_draws_nothing(window):
    with pytest.raises(ValueError, match="count"):
        LedGauge(segments=dict(ARC, count=0))
    with pytest.raises(ValueError, match="texts"):
        LedGauge(texts=[{"pos": [1, 1]}])
    gauge = _gauge()
    gauge.segments = {"layout": "arc"}
    assert gauge._chains == [] and gauge.lit == {}


def test_the_range_sets_the_thresholds(window):
    gauge = _gauge(min_value=1000, max_value=6000, value=3500)
    assert gauge.lit["main"] == [True] * 5 + [False] * 5


# --- chains, states, pictures and the touch map --------------------------------------------------

KIT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "examples", "led_l_gauge")


def _kit(**changes):
    """The kit's gauge (examples/led_l_gauge), its files as paths, at 4 pixels per design unit."""
    with open(os.path.join(KIT, "gauge.json"), encoding="utf-8") as f:
        description = json.load(f)
    description.update(changes)
    for key in ("face_image", "touch_image"):
        if description.get(key):
            description[key] = os.path.join(KIT, description[key])
    description["pictures"] = {
        k: os.path.join(KIT, v) if k in ("map", "lit", "off") else v
        for k, v in description["pictures"].items()
    }
    gauge = LedGauge(size_hint=(None, None), size=(800, 400), pos=(0, 0), **description)
    gauge._layout()
    return gauge


def _led_colours(led):
    """(off colour, lit colour) of an LED drawn as two pictures."""
    colours = [c for c in led.group.children if type(c).__name__ == "Color"]
    return tuple(colours[0].rgba), tuple(colours[1].rgba)


def test_a_gauge_has_chains_with_their_own_rules(window):
    chains = [
        dict(ARC, name="main", count=4),
        dict(ARC, name="alert", count=1, on=[75, None], color=RED),
        dict(ARC, name="ok", count=1, on=[None, 75], color=GREEN),
        dict(ARC, name="oil", count=1, when="oil_warning"),
        dict(ARC, name="ticks", count=2, on=[[0, 50], [50, None]]),
    ]
    gauge = _gauge(chains=chains, value=60)
    assert gauge.lit == {"main": [True, True, False, False], "alert": [False], "ok": [True],
                         "oil": [False], "ticks": [False, True]}
    gauge.value = 90
    assert gauge.lit["alert"] == [True] and gauge.lit["ok"] == [False]
    gauge.states = {"oil_warning": True}
    assert gauge.lit["oil"] == [True]
    assert tuple(_colors(gauge, 1)[0].rgba) == tuple(RED)


def test_a_chain_has_its_own_range_mode_and_off_look(window):
    chains = [dict(ARC, name="a", count=4, range=[50, 100], mode="dot", show_off_segments=False)]
    gauge = _gauge(chains=chains, value=60)
    assert gauge.lit["a"] == [True, False, False, False]
    assert _alphas(gauge) == [1, 0, 0, 0]


def test_a_gauge_drawn_as_pictures_has_a_piece_per_led(window):
    gauge = _kit(value=7400)
    leds = {chain.spec["name"]: chain.leds for chain in gauge._chains}
    assert {name: len(found) for name, found in leds.items()} == {"rpm": 32, "shift": 1, "oil": 1}
    assert sum(gauge.lit["rpm"]) == 30 and gauge.lit["shift"] == [True]
    lit_led, off_led = leds["rpm"][0], leds["rpm"][31]
    assert _led_colours(lit_led) == ((0, 0, 0, 0), (1, 1, 1, 1))  # the off piece is hidden
    assert _led_colours(off_led) == ((1, 1, 1, 1), (0, 0, 0, 0))
    rect = [r for r in lit_led.group.children if type(r).__name__ == "Rectangle"][1]
    x, y = rect.pos
    w, h = rect.size
    # Bar 0 is the lowest one of the column: x 26..86 px and 357..378 px from the top, 5 px bleed
    assert (x, y, w, h) == pytest.approx(((26 - 5) / 4, (400 - 378 - 5 - 1) / 4, 71 / 4, 32 / 4),
                                         abs=0.3)
    gauge.value = 0
    assert _led_colours(lit_led) == ((1, 1, 1, 1), (0, 0, 0, 0)) and gauge.lit["shift"] == [False]
    gauge.states = {"oil_warning": True}
    assert gauge.lit["oil"] == [True]


def test_without_lit_and_off_pictures_an_led_is_its_shape_in_its_colour(window):
    gauge = _kit(value=8000, pictures={"map": "map.png"},
                 chains=[dict(c, color=RED) for c in _kit()._chain_specs()])
    off_colour, lit_colour = _led_colours(gauge._chains[0].leds[0])
    assert lit_colour == tuple(RED) and off_colour == (0, 0, 0, 0)
    gauge.value = 0
    off_colour, lit_colour = _led_colours(gauge._chains[0].leds[0])
    assert off_colour == pytest.approx((1, 0, 0, 0.12))  # the off look: dimmed (off_opacity)


def test_a_chain_of_pictures_placed_by_boxes(window):
    image = os.path.join(KIT, "lit.png")
    chains = [{"name": "lamps", "images": [{"lit": image, "box": [0, 0, 20, 10]},
                                           {"lit": image, "off": image, "box": [20, 0, 20, 10]}],
               "on": [[50, None], [80, None]]}]
    gauge = _gauge(chains=chains, value=60, off_opacity=0.2)
    first, second = gauge._chains[0].leds
    assert _led_colours(first) == ((0, 0, 0, 0), (1, 1, 1, 1))
    assert _led_colours(second) == ((1, 1, 1, 1), (0, 0, 0, 0))  # its own off picture
    gauge.value = 10
    assert _led_colours(first) == ((1, 1, 1, 0.2), (0, 0, 0, 0))  # the lit picture, dimmed


def test_the_touch_map_decides_where_the_gauge_takes_touches(window, touch):
    gauge = _kit()
    assert gauge.takes_touch(100, 300)  # top left quarter
    assert not gauge.takes_touch(600, 100)  # the free quarter (bottom right; y up)
    assert gauge.on_touch_down(touch((600, 100))) is False
    taps = []
    gauge.bind(on_double_tap=lambda g: taps.append(1))
    for _ in range(2):
        gauge.on_touch_down(touch((600, 100)))
    assert taps == []
    plain = _gauge(design_size=[100, 100])  # no touch map: the whole design box, centred
    assert plain.takes_touch(210, 120) and not plain.takes_touch(40, 120)


def test_wrong_chains_or_pictures_fail_at_once(window):
    with pytest.raises(ValueError, match="no map picture"):
        LedGauge(chains=[{"name": "a", "key": [255, 255, 255]}])
    with pytest.raises(ValueError, match="count says 30"):
        _kit(chains=[dict(_kit()._chain_specs()[0], count=30)] + _kit()._chain_specs()[1:])
    with pytest.raises(ValueError, match="one rule"):
        LedGauge(chains=[dict(ARC, name="a", on=[0, 1], when="x")])
    with pytest.raises(ValueError, match="cannot read the picture"):
        LedGauge(chains=[{"name": "a", "key": [255, 255, 255]}], pictures={"map": "nothing.png"})
