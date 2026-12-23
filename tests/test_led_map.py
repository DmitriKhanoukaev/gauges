"""led_map: reading an LED gauge drawn as pictures, without a window (doc/led-pictures.md)."""
import pytest

from kivy_garden.gauges.led_map import (Raster, along_path, bleed_owner, centroid, cut_pieces,
                                        order_segments, read_map, touch_mask)

CLEAR, WHITE, RED = (0, 0, 0, 0), (255, 255, 255, 255), (255, 0, 0, 255)


def raster(rows):
    """A raster from rows of one-letter pixels: . clear, w white, r red, p pink (between)."""
    colours = {'.': CLEAR, 'w': WHITE, 'r': RED, 'p': (250, 200, 200, 255),
               'g': (255, 255, 255, 60)}
    data = b''.join(bytes(colours[c]) for row in rows for c in row)
    return Raster(len(rows[0]), len(rows), data)


KEYS = {'main': (255, 255, 255), 'lamp': (255, 0, 0)}


def test_blobs_of_each_key_colour_are_the_segments():
    image = raster(['ww.w..r',
                    'ww.w...',
                    '...w.rr',
                    'p......'])
    assert [len(b) for b in read_map(image, KEYS)['main']] == [4]  # 4 pixels at least by default
    found = read_map(image, KEYS, min_area=1)
    assert sorted(len(b) for b in found['main']) == [1, 3, 4]  # the pink pixel is nearest white
    assert [len(b) for b in found['lamp']] == [1, 2]
    found = read_map(image, KEYS, min_area=2)
    assert sorted(len(b) for b in found['main']) == [3, 4] and len(found['lamp']) == 1


def test_pixels_touching_at_a_corner_are_one_segment_and_faint_ones_are_not_counted():
    image = raster(['w...',
                    '.w..',
                    '...g'])
    found = read_map(image, KEYS, min_area=1)
    assert [len(b) for b in found['main']] == [2]


def test_the_segments_are_numbered_by_the_rule_of_the_chain():
    # Four single pixels: left, top, right, bottom of a 5 x 5 picture (design box 5 x 5, y up)
    left, top, right, bottom = [2 * 5 + 0], [0 * 5 + 2], [2 * 5 + 4], [4 * 5 + 2]
    segments = [right, bottom, left, top]
    by = {'by': 'angle', 'center': [2, 3], 'start_angle': -90}
    assert order_segments(segments, by, (5, 5), (5, 5)) == [left, top, right, bottom]
    assert order_segments(segments, dict(by, direction='ccw'), (5, 5), (5, 5))[1] == bottom
    assert order_segments(segments, {'by': 'x'}, (5, 5), (5, 5))[0] == left
    assert order_segments(segments, {'by': '-y'}, (5, 5), (5, 5))[0] == top
    path = {'by': 'path', 'points': [[0, 0], [0, 5], [5, 5]]}  # up the left, along the top
    assert order_segments([top, left], path, (5, 5), (5, 5)) == [left, top]


def test_a_point_is_placed_along_a_path():
    path = [[0, 0], [0, 10], [10, 10]]
    assert along_path((1, 4), path) == pytest.approx(4)
    assert along_path((6, 11), path) == pytest.approx(16)
    assert centroid([0, 1, 4, 5], 4) == (0.5, 0.5)


def test_the_bleed_gives_the_pixels_around_a_segment_to_the_nearest_one():
    owner = bleed_owner([[1], [4]], 6, 1, 1)
    assert owner == {1: 0, 4: 1, 0: 0, 2: 0, 3: 1, 5: 1}
    assert bleed_owner([[1], [4]], 6, 1, 0) == {1: 0, 4: 1}


def test_a_piece_is_the_picture_inside_its_segment_and_clear_elsewhere():
    picture = raster(['rwr',
                      'www'])
    pieces = cut_pieces(picture, {0: 0, 4: 0, 2: 1}, 2, 3)
    x, y, w, h, data = pieces[0]
    assert (x, y, w, h) == (0, 0, 2, 2)
    assert data == bytes(RED) + bytes(CLEAR) + bytes(CLEAR) + bytes(WHITE)
    assert pieces[1][:4] == (2, 0, 1, 1)
    assert cut_pieces(None, {0: 0}, 1, 3)[0][4] == bytes(WHITE)


def test_the_touch_map_is_its_opaque_pixels():
    assert list(touch_mask(raster(['w.g', 'rr.']))) == [1, 0, 0, 1, 1, 0]


def test_pixels_of_another_order_or_format_become_rgba_top_row_first():
    bottom_first_bgr = bytes([0, 0, 255, 9]) + bytes([255, 255, 255, 9])  # 1 x 2, a padding byte
    image = Raster.from_pixels(1, 2, bottom_first_bgr, 'bgr', top_first=False, row_length=4)
    assert image.data == bytes(WHITE) + bytes(RED)
    with pytest.raises(ValueError):
        Raster.from_pixels(1, 1, b'\x00', 'luminance')
