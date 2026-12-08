"""Grayscale and RGB screens: values, clamping, frames and ASCII."""

import pytest

from screenbox import Screen
from screenbox._canvas import Canvas


def test_mode_must_be_known():
    with pytest.raises(ValueError):
        Canvas(4, 4, "cmyk")
    with pytest.raises(ValueError):
        Screen(4, 4, mode="sepia", view=False)


# -- gray ---------------------------------------------------------------

def test_gray_round_trips_through_the_buffer():
    c = Canvas(4, 2, "gray")
    c.setpixel(1, 1, 128)
    assert c.getpixel(1, 1) == 128
    assert c.getpixel(0, 0) == 0


def test_gray_clamps_instead_of_crashing():
    c = Canvas(4, 2, "gray")
    c.setpixel(0, 0, 300)
    c.setpixel(1, 0, -40)
    c.setpixel(2, 0, 128.6)
    assert c.getpixel(0, 0) == 255
    assert c.getpixel(1, 0) == 0
    assert c.getpixel(2, 0) == 129


def test_gray_clear():
    c = Canvas(4, 2, "gray")
    c.clear(200)
    assert all(v == 200 for row in c.frame(list=True) for v in row)


def test_gray_flat_frame_of_bytes():
    c = Canvas(3, 2, "gray")
    c.setframe(bytes([0, 10, 20, 30, 40, 50]))   # row-major, the storage order
    assert c.frame(list=True) == [[0, 30], [10, 40], [20, 50]]


def test_gray_ascii_is_a_ramp():
    c = Canvas(3, 1, "gray")
    c.setpixel(0, 0, 0)
    c.setpixel(1, 0, 128)
    c.setpixel(2, 0, 255)
    a, b, d = c.to_ascii()
    assert a < b < d, (a, b, d)


# -- rgb ----------------------------------------------------------------

def test_rgb_accepts_tuples_and_packed_ints():
    c = Canvas(4, 2, "rgb")
    c.setpixel(0, 0, (255, 128, 0))
    c.setpixel(1, 0, 0xFF8000)
    assert c.getpixel(0, 0) == (255, 128, 0)
    assert c.getpixel(0, 0) == c.getpixel(1, 0)


def test_rgb_clamps_each_channel():
    c = Canvas(2, 1, "rgb")
    c.setpixel(0, 0, (300, -5, 12.4))
    assert c.getpixel(0, 0) == (255, 0, 12)


def test_rgb_rejects_things_that_are_not_colours():
    c = Canvas(2, 1, "rgb")
    with pytest.raises(TypeError):
        c.setpixel(0, 0, "red")


def test_rgb_flat_frame_is_three_bytes_per_pixel():
    c = Canvas(2, 1, "rgb")
    c.setframe(bytes([255, 0, 0, 0, 0, 255]))
    assert c.getpixel(0, 0) == (255, 0, 0)
    assert c.getpixel(1, 0) == (0, 0, 255)
    with pytest.raises(ValueError):
        c.setframe(bytes(5))


def test_rgb_columns_frame():
    c = Canvas(2, 1, "rgb")
    c.setframe([[(1, 2, 3)], [(4, 5, 6)]])
    assert c.frame(list=True) == [[(1, 2, 3)], [(4, 5, 6)]]


def test_rgb_ascii_follows_luminance():
    c = Canvas(2, 1, "rgb")
    c.setpixel(0, 0, (0, 0, 0))
    c.setpixel(1, 0, (0, 255, 0))   # green is perceptually the brightest primary
    dark, bright = c.to_ascii()
    assert dark < bright


# -- through the facade -------------------------------------------------

def test_screen_titles_name_the_mode():
    assert Screen(8, 4, view=False).title == "Monochrome, 8×4 pixel"
    assert Screen(8, 4, mode="gray", view=False).title == "Grayscale, 8×4 pixel"
    assert Screen(8, 4, mode="rgb", view=False).title == "RGB, 8×4 pixel"


def test_screen_mode_is_readable():
    assert Screen(8, 4, view=False).mode == "mono"
    assert Screen(8, 4, mode="rgb", view=False).mode == "rgb"


def test_screen_gradient_end_to_end():
    s = Screen(4, 1, mode="gray", view=False)
    for x in range(4):
        s.setpixel(x, 0, int(255 * x / 3))
    assert [s.getpixel(x, 0) for x in range(4)] == [0, 85, 170, 255]


def test_gray_frame_bytes_are_one_byte_per_pixel():
    c = Canvas(3, 2, "gray")
    c.setpixel(1, 1, 200)
    flat = c.frame()
    assert isinstance(flat, bytearray)
    assert len(flat) == 6
    assert flat[1 * 3 + 1] == 200       # row-major: (y * width + x)


def test_rgb_frame_bytes_are_three_per_pixel_in_order():
    c = Canvas(2, 1, "rgb")
    c.setpixel(0, 0, (1, 2, 3))
    c.setpixel(1, 0, (4, 5, 6))
    assert list(c.frame()) == [1, 2, 3, 4, 5, 6]


def test_flat_frame_round_trips_in_every_mode():
    for mode, value in (("mono", 1), ("gray", 128), ("rgb", (10, 20, 30))):
        c = Canvas(4, 3, mode)
        c.setpixel(2, 1, value)
        other = Canvas(4, 3, mode)
        other.setframe(c.frame())
        assert other.frame(list=True) == c.frame(list=True), mode
