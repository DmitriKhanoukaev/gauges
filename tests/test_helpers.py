"""Pure helpers of the gauges: no window needed."""
import pytest

from kivy_garden.gauges.base import readout_value, select_look, shortest_target, wrap
from kivy_garden.gauges.needle import (PIVOTS, anchor_fractions, fit_size, image_shift,
                                       needle_angle)
from kivy_garden.gauges.tape import scale_ticks, stretch_zoom, strip_segments


def test_wrap_folds_a_value_onto_the_circle():
    assert wrap(370, 0, 360) == 10
    assert wrap(-10, 0, 360) == 350
    assert wrap(360, 0, 360) == 0


def test_the_readout_of_a_roll_over_scale_is_the_point_on_the_circle():
    assert readout_value(-34, 0, 360, True) == 326
    assert readout_value(400, 0, 360, True) == 40
    assert readout_value(360, 0, 360, True) == 0
    # Without roll over the true value is shown, also beyond the ends of the scale
    assert readout_value(-34, 0, 360, False) == -34


def test_animation_target_turns_the_short_way():
    assert shortest_target(350, 10, 0, 360) == 370
    assert shortest_target(10, 350, 0, 360) == -10
    assert shortest_target(-10, 20, 0, 360) == 20
    assert shortest_target(725, 0, 0, 360) == 720


def test_the_first_matching_range_gives_the_look_and_none_is_an_open_end():
    ranges = [(None, 10, "low"), (90, None, "high"), (0, 100, "never first")]
    assert select_look(ranges, -1e9, "normal") == "low"
    assert select_look(ranges, 10, "normal") == "never first"  # high end is excluded
    assert select_look(ranges, 90, "normal") == "high"
    assert select_look(ranges, 1e9, "normal") == "high"
    assert select_look([], 50, "normal") == "normal"


def test_anchor_fractions():
    assert anchor_fractions("center") == (0.5, 0.5)
    assert anchor_fractions("right") == (1.0, 0.5)
    assert anchor_fractions("top") == (0.5, 1.0)
    assert anchor_fractions("left-bottom") == (0.0, 0.0)
    for wrong in ("middle", "left-right-top", "", None):
        with pytest.raises(ValueError):
            anchor_fractions(wrong)


def test_image_shift_moves_the_image_to_the_anchor_and_keeps_it_inside_the_box():
    box, drawn = (200, 100), (120, 100)
    assert image_shift(box, drawn) == (0, 0)
    assert image_shift(box, drawn, "right") == (40, 0)
    assert image_shift(box, drawn, "left") == (-40, 0)
    # The offset is a fraction of the drawn size, and the image never leaves the box
    assert image_shift((200, 100), (100, 100), "left", (0.25, 0)) == (-25, 0)
    assert image_shift((200, 100), (100, 100), "right", (0.5, 0)) == (50, 0)
    assert image_shift((200, 100), (100, 100), "left", (-0.5, 0)) == (-50, 0)


def test_fit_size_keeps_the_aspect_ratio_and_stretch_also_scales_up():
    assert fit_size((320, 160), (640, 640), stretch=False) == (320, 160)
    assert fit_size((320, 160), (640, 640), stretch=True) == (640, 320)
    assert fit_size((320, 160), (160, 640), stretch=False) == (160, 80)
    assert fit_size((320, 160), (640, 40), stretch=True) == (80, 40)
    assert fit_size((0, 0), (100, 100), stretch=True) == (0, 0)


def test_needle_angle_turns_from_the_zero_angle_by_the_value():
    assert needle_angle(0, 135, 2.7, "cw") == 135
    assert needle_angle(100, 135, 2.7, "cw") == pytest.approx(-135)
    assert needle_angle(100, 135, 2.7, "ccw") == pytest.approx(405)


def test_the_pivot_of_a_half_dial_is_on_its_straight_edge():
    assert PIVOTS["round"] == (0, 0)
    assert PIVOTS["left"] == (0.5, 0) and PIVOTS["right"] == (-0.5, 0)
    assert PIVOTS["top"] == (0, -0.5) and PIVOTS["bottom"] == (0, 0.5)


def _approx(pieces):
    return [pytest.approx(p) for p in pieces]


def test_strip_without_roll_over_shows_nothing_past_its_ends():
    # Window -0.2..0.3: only 0..0.3 exists and fills the upper 60 % of the window
    assert strip_segments(-0.2, 0.3) == _approx([(0.4, 1.0, 0.0, 0.3)])
    assert strip_segments(1.2, 1.5) == []


def test_strip_with_roll_over_continues_across_the_seam():
    assert strip_segments(0.9, 1.2, period=(0.0, 1.0)) == _approx(
        [(0.0, 1 / 3, 0.9, 1.0), (1 / 3, 1.0, 0.0, 0.2)])


def test_roll_over_repeats_only_the_period_and_skips_the_margins():
    assert strip_segments(0.0, 0.4, period=(0.1, 0.9)) == _approx(
        [(0.0, 0.25, 0.8, 0.9), (0.25, 1.0, 0.1, 0.4)])
    # A window longer than one period shows the strip several times
    assert len(strip_segments(0.0, 2.5, period=(0.0, 1.0))) == 3


def test_ticks_find_major_marks_despite_float_steps():
    ticks = scale_ticks(8.9, 10.1, 0.2, 1)
    assert [v for v, _ in ticks] == pytest.approx([9.0, 9.2, 9.4, 9.6, 9.8, 10.0])
    assert [v for v, major in ticks if major] == [9.0, 10.0]
    # No "-0" label
    assert str(scale_ticks(-0.5, 0.5, 0.5, 1)[1][0]) == "0.0"


def test_stretched_strip_fills_the_thickness_but_shows_the_minimum_range():
    # A 120 px strip in a 238 x 274 room: thickness fit, scaled up
    assert stretch_zoom(238, 274, 120) == pytest.approx(238 / 120)
    # ... unless fewer than 200 strip pixels would fit along the 274 px window
    assert stretch_zoom(238, 274, 120, min_length=200) == pytest.approx(274 / 200)
    # A long window does not limit it, and a thin room scales it down
    assert stretch_zoom(238, 594, 120, min_length=200) == pytest.approx(238 / 120)
    assert stretch_zoom(60, 274, 120, min_length=200) == pytest.approx(0.5)
