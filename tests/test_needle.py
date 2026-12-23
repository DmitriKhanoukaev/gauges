"""NeedleGauge as a widget: properties, live changes, kv and the double-tap event."""
import pytest
from kivy.lang import Builder

from kivy_garden.gauges import NeedleGauge
from kivy_garden.gauges.needle import DEFAULT_DIAL, DEFAULT_NEEDLE


def _gauge(**kwargs):
    gauge = NeedleGauge(size_hint=(None, None), size=(640, 400), pos=(10, 20), **kwargs)
    gauge._layout()
    return gauge


def test_the_default_gauge_draws_the_shipped_dial_and_needle(window):
    gauge = _gauge(value=50)
    assert gauge.dial_source == DEFAULT_DIAL and gauge.needle_source == DEFAULT_NEEDLE
    assert gauge._dial_rect.texture is not None and gauge._needle_rect.texture is not None
    # Native size (not stretched), centred; the needle box is as large as the dial
    assert tuple(gauge._dial_rect.size) == (320, 320)
    assert tuple(gauge._dial_rect.pos) == (10 + 160, 20 + 40)
    assert tuple(gauge._needle_rect.size) == (320, 320)
    assert gauge._rotate.angle == pytest.approx(135 - 50 * 2.7)
    assert gauge._label.text == "[b]50[/b]"


def test_stretch_scales_the_dial_to_the_widget_and_the_needle_with_it(window):
    gauge = _gauge(stretch=True)
    assert tuple(gauge._dial_rect.size) == (400, 400)
    assert tuple(gauge._needle_rect.size) == (400, 400)


def test_the_needle_stops_at_the_ends_but_the_readout_shows_the_true_value(window):
    gauge = _gauge(value=150)
    assert gauge.display_value == 100
    assert gauge._rotate.angle == pytest.approx(135 - 100 * 2.7)
    assert gauge._label.text == "[b]150[/b]"
    gauge.value = -20
    assert gauge.display_value == 0


def test_roll_over_wraps_the_value(window):
    gauge = _gauge(min_value=0, max_value=360, roll_over=True, value=370)
    assert gauge.display_value == pytest.approx(10)
    assert gauge._label.text == "[b]10[/b]"


def test_a_range_changes_the_needle_image(window):
    gauge = _gauge(needle_ranges=[(None, 20, DEFAULT_DIAL)], value=50)
    normal = gauge._needle_rect.texture
    gauge.value = 10
    assert gauge._needle_rect.texture is not normal
    gauge.value = 20
    assert gauge._needle_rect.texture is normal


def test_half_dials_turn_round_the_pivot_on_their_straight_edge(window):
    gauge = _gauge(orientation="left")
    dial_x, dial_y = gauge._dial_rect.pos
    assert tuple(gauge._rotate.origin[:2]) == (dial_x + 320, dial_y + 160)
    gauge.pivot_offset = (0, 0.25)
    gauge._layout()
    assert tuple(gauge._rotate.origin[:2]) == (dial_x + 160, dial_y + 240)


def test_the_anchor_places_the_dial_in_the_widget(window):
    gauge = _gauge(anchor="right-top")
    assert tuple(gauge._dial_rect.pos) == (10 + 320, 20 + 80)
    gauge.anchor = "left"
    gauge._layout()
    assert tuple(gauge._dial_rect.pos) == (10, 20 + 40)


def test_face_box_is_where_the_dial_is_drawn(window):
    gauge = _gauge(anchor="right-top")
    assert gauge.face_box == [10 + 320, 20 + 80, 320, 320]
    gauge.stretch = True
    gauge._layout()
    assert gauge.face_box == [10 + 240, 20, 400, 400]


def test_properties_change_the_gauge_live(window):
    gauge = _gauge(value=10)
    gauge.degrees_per_unit = 1
    gauge.direction = "ccw"
    assert gauge._rotate.angle == pytest.approx(135 + 10)
    gauge.label_format = "{0:.1f} %"
    assert gauge._label.text == "10.0 %"
    gauge.show_label = False
    assert gauge._label.parent is None
    gauge.show_label = True
    assert gauge._label.parent is gauge


def test_the_readout_moves_with_its_shift(window):
    gauge = _gauge(label_pos_shift=(0.25, -0.5))
    cx, cy = gauge.center
    assert tuple(gauge._label.center) == (cx + 80, cy - 160)


def test_the_gauge_can_be_made_in_kv(window):
    gauge = Builder.load_string(
        "NeedleGauge:\n"
        "    min_value: -50\n"
        "    max_value: 50\n"
        "    value: 25\n"
        "    zero_angle: 0\n"
        "    degrees_per_unit: 2\n"
        "    label_format: '{0:+.0f}'\n")
    assert isinstance(gauge, NeedleGauge)
    assert gauge.display_value == 25 and gauge._label.text == "+25"
    assert gauge._rotate.angle == pytest.approx(-50)


def test_a_double_tap_fires_on_double_tap_and_a_tap_outside_is_not_taken(window, touch):
    gauge = _gauge()
    taps = []
    gauge.bind(on_double_tap=taps.append)
    assert gauge.on_touch_down(touch((0, 0))) is False
    gauge.on_touch_down(touch((50, 50)))
    assert taps == []
    assert gauge.on_touch_down(touch((50, 50))) is True
    assert taps == [gauge]
    gauge.on_touch_down(touch((50, 50)))  # a third tap starts a new double-tap
    assert taps == [gauge]


def test_wrong_settings_fail_at_once(window):
    with pytest.raises(ValueError):
        NeedleGauge(min_value=10, max_value=10)
    with pytest.raises(ValueError):
        NeedleGauge(anchor="middle")


def test_a_missing_image_leaves_the_gauge_empty_instead_of_failing(window):
    gauge = _gauge(dial_source="no/such/file.png", needle_source="no/such/needle.png")
    assert tuple(gauge._dial_rect.size) == (0, 0) and tuple(gauge._needle_rect.size) == (0, 0)


def test_a_value_out_of_range_at_start_shows_the_minimum(window):
    assert NeedleGauge(min_value=8, max_value=16).value == 8
    assert NeedleGauge(min_value=-10, max_value=10).value == 0
