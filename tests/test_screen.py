"""The student-facing object, without a window."""

import time

import pytest

from screenbox import Screen


def screen() -> Screen:
    return Screen(8, 4, view=False)


def test_headless_starts_black_and_refresh_is_harmless():
    s = screen()
    s.refresh()
    assert s.to_ascii() == "\n".join(["." * 8] * 4)


def test_drawing_through_the_facade():
    s = screen()
    s.setpixel(1, 1, 1)
    assert s.getpixel(1, 1) == 1
    assert s.clipped == 0
    s.setpixel(99, 99, 1)
    assert s.clipped == 1
    s.clear()
    assert s.getpixel(1, 1) == 0


def test_line_from_interpolation():
    s = Screen(16, 16, view=False)
    for x in range(16):
        s.setpixel(x, int(0.5 * x + 10), 1)
    # Steep enough to run off the bottom: those writes are clipped, not errors.
    assert s.clipped > 0
    assert s.getpixel(0, 10) == 1
    assert s.getpixel(1, 10) == 1
    assert s.getpixel(2, 11) == 1


def test_setframe_and_frame_round_trip():
    s = screen()
    columns = [[0] * 4 for _ in range(8)]
    columns[5][2] = 1
    s.setframe(columns)
    assert s.frame(list=True) == columns
    assert s.getpixel(5, 2) == 1


def test_default_title_and_headless_title():
    s = screen()
    assert s.title == "Monochrome, 8×4 pixel"
    assert repr(s) == "<Screen 8x4 headless>"


def test_close_on_headless_is_harmless():
    s = screen()
    s.close()
    s.refresh()
    assert s.getpixel(0, 0) == 0


def test_bad_dimensions_are_rejected():
    for w, h in [(0, 4), (4, 0)]:
        with pytest.raises(ValueError):
            Screen(w, h, view=False)


def test_wait_without_a_window_returns_immediately():
    s = screen()
    start = time.perf_counter()
    s.wait(0.5)
    assert time.perf_counter() - start < 0.1
    assert s.getpixel(0, 0) == 0
