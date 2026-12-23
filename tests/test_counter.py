"""Mechanical carries, limits, and the clipped tapes of CounterGauge."""
import pytest

from kivy_garden.gauges import CounterGauge
from kivy_garden.gauges.counter import _drum_positions


@pytest.mark.parametrize(('value', 'positions'), [
    (9.985, [0, 9, 9, 8.5]),
    (9.995, [0.5, 9.5, 9.5, 9.5]),
    (10.0, [1, 0, 0, 0]),
    (1.15, [0, 1, 1, 5]),
])
def test_only_the_lowest_and_carrying_drums_move(value, positions):
    assert _drum_positions(value, 4, 2) == positions


@pytest.mark.parametrize(('digits', 'decimals'), [(0, 0), (3.5, 1), (2, 2)])
def test_invalid_counter_format_is_rejected(digits, decimals):
    with pytest.raises(ValueError, match='CounterGauge needs'):
        CounterGauge(digits=digits, decimals=decimals)


def test_counter_uses_its_capacity_for_rollover_and_clamping(window):
    counter = CounterGauge(digits=4, decimals=2, value=100.25)
    assert counter.display_value == 99.99
    counter.roll_over = True
    assert counter.display_value == pytest.approx(0.25)
    counter.value = -0.01
    assert counter.display_value == pytest.approx(99.99)
    counter.roll_over = False
    assert counter.display_value == 0


def test_font_drums_clip_both_glyphs_at_the_window(window):
    counter = CounterGauge(digits=2, decimals=1, value=0.95)
    counter._layout()
    _, bg, _, (current, incoming), _, _ = counter._wheels[1]
    assert current.size[1] == pytest.approx(bg.size[1] / 2)
    assert incoming.pos == bg.pos
    assert current.pos[1] + current.size[1] == pytest.approx(bg.pos[1] + bg.size[1])
    assert current.texture is counter._glyph(9)
    assert incoming.texture is counter._glyph(0)
    assert counter._point.size[0] > 0
    counter.show_decimal = False
    counter._layout()
    assert counter._point.size[0] == 0


def test_artwork_wraps_from_last_strip_row_to_first_and_draws_point_image(
        window, monkeypatch):
    from kivy.graphics.texture import Texture

    textures = {'whole.png': Texture.create(size=(8, 100)),
                'fraction.png': Texture.create(size=(8, 100)),
                'dot.png': Texture.create(size=(8, 10))}
    monkeypatch.setattr('kivy_garden.gauges.counter.load_texture',
                        lambda source, owner: textures.get(source))
    counter = CounterGauge(digits=2, decimals=1, value=0.95,
                           digit_source='whole.png', fraction_source='fraction.png',
                           decimal_source='dot.png')
    counter._layout()
    _, _, _, (integer, _), _, _ = counter._wheels[0]
    _, _, _, (current, incoming), _, _ = counter._wheels[1]
    assert integer.texture is textures['whole.png']
    assert current.texture is incoming.texture is textures['fraction.png']
    assert current.tex_coords == pytest.approx([0, 0, 1, 0, 1, .05, 0, .05])
    assert incoming.tex_coords == pytest.approx([0, .95, 1, .95, 1, 1, 0, 1])
    assert counter._point.texture is textures['dot.png']
    assert counter._point.size[0] > 0
