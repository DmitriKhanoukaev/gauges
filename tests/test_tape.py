"""The tape gauges as widgets: properties, the pointer look, roll over and the drawn scale."""
import pytest
from kivy.lang import Builder

from kivy_garden.gauges import DrawnTapeGauge, ImageTapeGauge
from kivy_garden.gauges.needle import DEFAULT_DIAL, DEFAULT_NEEDLE
from kivy_garden.gauges.tape import AMBER

STRIP = DEFAULT_DIAL  # any image works as a strip: 320 px long


def _image_tape(**kwargs):
    options = dict(source=STRIP, scale_value_range=(0, 100), min_value=0, max_value=100,
                   size_hint=(None, None), size=(160, 320), pos=(0, 0))
    options.update(kwargs)
    gauge = ImageTapeGauge(**options)
    gauge._layout()
    return gauge


def _visible(pieces):
    return [p for p in pieces if tuple(p.size) != (0, 0)]


def test_the_strip_shows_the_part_around_the_value(window):
    # A 320 px thick strip in a 320 px thick widget: zoom 1, so the 160 px window shows half the
    # strip, centred on the value
    gauge = _image_tape(value=50)
    pieces = _visible(gauge._pieces)
    assert len(pieces) == 1
    assert (pieces[0].tex_coords[0], pieces[0].tex_coords[2]) == pytest.approx((0.25, 0.75))
    gauge.value = 25
    gauge._layout()
    assert (pieces[0].tex_coords[0], pieces[0].tex_coords[2]) == pytest.approx((0.0, 0.5))


def test_without_roll_over_nothing_is_drawn_past_the_end_and_with_it_the_strip_repeats(window):
    gauge = _image_tape(value=100)
    assert len(_visible(gauge._pieces)) == 1
    assert tuple(_visible(gauge._pieces)[0].size)[0] == pytest.approx(80)  # half the window
    gauge.roll_over = True
    gauge.value = 99.9
    gauge._layout()
    assert len(_visible(gauge._pieces)) == 2


def test_the_pointer_look_follows_the_ranges(window):
    gauge = _image_tape(pointer_ranges=[(None, 10, (1, 0, 0, 1)), (90, None, DEFAULT_NEEDLE)],
                        value=50)
    assert tuple(gauge._pointer_color.rgba) == pytest.approx(AMBER)
    gauge.value = 5
    assert tuple(gauge._pointer_color.rgba) == (1, 0, 0, 1)
    gauge.value = 95
    assert gauge._pointer_image_color.a == 1 and gauge._pointer_color.a == 0
    gauge.pointer_ranges = []
    assert gauge._pointer_image_color.a == 0


def test_a_pointer_image_replaces_the_drawn_pointer(window):
    gauge = _image_tape(pointer_source=DEFAULT_NEEDLE)
    assert gauge._pointer_image_color.a == 1 and gauge._pointer_color.a == 0
    gauge.pointer_source = ""
    assert gauge._pointer_image_color.a == 0


def test_stretch_makes_the_face_as_thick_as_the_widget_allows(window):
    # A vertical 320 x 320 strip at 3.2 px per unit in a 400 x 640 widget. Filling the 400 px
    # thickness is a zoom of 1.25; the visible span may only lower it
    gauge = _image_tape(size=(400, 640), orientation="vertical", stretch=True,
                        visible_span=50)
    assert gauge._face_rect == (0, 0, 400, 640)  # 160 strip px of 50 units need zoom <= 4
    gauge.visible_span = 100
    gauge._layout()
    assert gauge._face_rect == (0, 0, 400, 640)  # 320 px need zoom <= 2
    gauge.visible_span = 400  # 1280 px need zoom <= 0.5: a 160 px face, centred
    gauge._layout()
    assert gauge._face_rect == pytest.approx((120, 0, 160, 640))


def test_equal_marks_fail_at_once_and_a_missing_strip_draws_nothing(window):
    with pytest.raises(ValueError):
        ImageTapeGauge(source=STRIP, scale_value_range=(5, 5))
    gauge = _image_tape(source="no/such/strip.png")
    assert _visible(gauge._pieces) == []


def test_the_drawn_tape_draws_ticks_numbers_and_bands(window):
    gauge = DrawnTapeGauge(min_value=0, max_value=100, value=50, visible_span=40, major_tick=10,
                           minor_tick=2, bands=[(0, 60, (0, 1, 0, 1))], tick_labels={50: "half"},
                           size_hint=(None, None), size=(400, 60))
    gauge._layout()
    # Spine + ticks from 30 to 70 (plus the margin for the numbers)
    assert len(gauge._ticks.indices) // 6 > 20
    numbers = [r for r in gauge._label_rects if tuple(r.size) != (0, 0)]
    assert len(numbers) >= 4
    assert "half" in gauge._textures
    assert len(gauge._bands.children) > 0


def test_the_drawn_tape_follows_its_properties(window):
    gauge = DrawnTapeGauge(size_hint=(None, None), size=(400, 60), value=50)
    gauge._layout()
    ticks = len(gauge._ticks.indices)
    gauge.minor_tick = 0
    gauge._layout()
    assert len(gauge._ticks.indices) < ticks
    gauge.tick_color = (1, 0, 0, 1)
    assert tuple(gauge._ticks_color.rgba) == (1, 0, 0, 1)


def test_a_roll_over_tape_shows_the_point_on_the_circle(window):
    gauge = DrawnTapeGauge(min_value=0, max_value=360, roll_over=True, value=-30)
    assert gauge._label.text == "[b]330[/b]"
    assert gauge._tick_text(390) == "30"


def test_the_drawn_tape_checks_its_settings(window):
    with pytest.raises(ValueError):
        DrawnTapeGauge(orientation="horizontal", tick_side="left")
    with pytest.raises(ValueError):
        DrawnTapeGauge(major_tick=0)
    with pytest.raises(ValueError):
        DrawnTapeGauge(min_value=5, max_value=1)


def test_a_tape_can_be_made_in_kv(window):
    gauge = Builder.load_string(
        "DrawnTapeGauge:\n"
        "    orientation: 'vertical'\n"
        "    min_value: 8\n"
        "    max_value: 16\n"
        "    value: 13.8\n"
        "    label_format: '{0:.1f} V'\n"
        "    bands: [(8, 10, (1, 0, 0, 1))]\n")
    assert gauge.orientation == "vertical" and gauge._label.text == "13.8 V"


def test_animation_glides_to_the_new_value(window):
    gauge = DrawnTapeGauge(animation_duration=0.5, value=0)
    gauge.value = 80
    assert gauge.display_value < 80  # it starts gliding
    gauge.animation_duration = 0
    gauge.value = 30
    assert gauge.display_value == 30


def _drawn(**kwargs):
    options = dict(orientation="vertical", size_hint=(None, None), size=(300, 200), pos=(0, 0))
    options.update(kwargs)
    gauge = DrawnTapeGauge(**options)
    gauge._layout()
    return gauge


def test_face_box_is_the_face_of_the_tape(window):
    assert _drawn(thickness=60, anchor="right").face_box == [240, 0, 60, 200]


def test_a_thinner_tape_is_placed_across_itself_by_the_anchor(window):
    assert _drawn()._face_rect == (0, 0, 300, 200)  # default: the whole widget
    assert _drawn(thickness=60)._face_rect == (120, 0, 60, 200)
    assert _drawn(thickness=60, anchor="right")._face_rect == (240, 0, 60, 200)
    assert _drawn(thickness=60, anchor="left-top")._face_rect == (0, 0, 60, 200)
    # Along the tape the face always takes the whole length: "top" changes nothing
    assert _drawn(thickness=60, anchor="top")._face_rect == (120, 0, 60, 200)
    # The offset is a fraction of the face, and the face stays inside the widget
    shifted = _drawn(thickness=60, anchor="right", anchor_offset=(-0.5, 0))
    assert shifted._face_rect == (210, 0, 60, 200)
    pushed_out = _drawn(thickness=60, anchor="right", anchor_offset=(1, 0))
    assert pushed_out._face_rect == (240, 0, 60, 200)
    assert _drawn(thickness=500)._face_rect == (0, 0, 300, 200)


def test_a_horizontal_tape_is_moved_up_or_down(window):
    gauge = _drawn(orientation="horizontal", size=(300, 200), thickness=50, anchor="bottom")
    assert gauge._face_rect == (0, 0, 300, 50)
    gauge.anchor = "top"
    gauge._layout()
    assert gauge._face_rect == (0, 150, 300, 50)


def test_pointer_readout_and_face_colour_follow_the_placed_face(window):
    gauge = _drawn(thickness=60, anchor="right", face_color=(0, 0, 1, 1), value=50)
    assert tuple(gauge._face_fill.pos) == (240, 0) and tuple(gauge._face_fill.size) == (60, 200)
    assert gauge._label.center_x == 270
    assert tuple(gauge._pointer_line.size)[0] == 60


def test_thickness_limits_the_room_of_a_stretched_strip(window):
    # A vertical 320 x 320 strip: stretched into 160 px instead of the 400 px of the widget
    gauge = _image_tape(size=(400, 640), orientation="vertical", stretch=True, thickness=160,
                        anchor="left")
    assert gauge._face_rect == (0, 0, 160, 640)
    gauge.thickness = None
    gauge._layout()
    assert gauge._face_rect == (0, 0, 400, 640)


def test_a_wrong_tape_anchor_fails_at_once(window):
    with pytest.raises(ValueError):
        DrawnTapeGauge(anchor="middle")
