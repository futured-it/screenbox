"""Camera behaviour: zoom anchoring, clamping and settling."""

import math

import pytest

from screenbox._camera import Camera


def test_zoom_keeps_the_point_under_the_cursor():
    cam = Camera(64, 64, 8.0)
    cam.centre(512.0, 512.0)
    # Cursor over canvas pixel (10, 20), i.e. the middle of that texel.
    sx, sy = 10.5 * 8, 20.5 * 8
    before = cam.canvas_point(sx, sy)
    cam.zoom_at(sx, sy, 2.0)
    # No clamping here: the anchor maths alone must hold the cursor still.
    for _ in range(120):
        cam.update(1 / 60)
        if cam.settled:
            break
    assert cam.zoom == pytest.approx(16.0)
    assert cam.canvas_point(sx, sy) == pytest.approx(before, abs=1e-9)


def test_zoom_is_clamped():
    cam = Camera(64, 64, 8.0)
    cam.centre(512.0, 512.0)
    for _ in range(50):
        cam.zoom_at(256, 256, 4.0)
    assert cam.target <= 64.0
    for _ in range(100):
        cam.zoom_at(256, 256, 0.25)
    assert cam.target >= 1.0


def test_zoom_eases_then_settles():
    cam = Camera(64, 64, 8.0)
    cam.centre(512.0, 512.0)
    cam.zoom_at(256, 256, 2.0)
    assert not cam.settled
    cam.update(1 / 60)
    assert 8.0 < cam.zoom < 16.0
    for _ in range(120):
        cam.update(1 / 60)
    assert cam.settled
    assert cam.zoom == pytest.approx(16.0)


def test_pan_clamps_at_the_edges():
    cam = Camera(64, 64, 16.0)   # canvas is 1024 pt, window 512 pt
    cam.centre(512.0, 512.0)
    cam.pan(-10_000, -10_000, 512.0, 512.0)
    assert cam.ox == 512.0 - 1024.0
    assert cam.oy == 512.0 - 1024.0
    cam.pan(10_000, 10_000, 512.0, 512.0)
    assert cam.ox == 0.0
    assert cam.oy == 0.0


def test_small_canvas_is_centred():
    cam = Camera(32, 32, 4.0)
    cam.clamp(512.0, 512.0)
    assert cam.ox == (512.0 - 128.0) / 2
    assert cam.oy == (512.0 - 128.0) / 2


def test_fit_uses_whole_pixels_and_centres():
    cam = Camera(64, 64, 8.0)
    cam.fit(512.0, 512.0, 1.0)
    assert cam.zoom == 7.0            # (512 - 32) / 64 = 7.5 -> 7 whole pixels
    assert cam.ox == (512.0 - 448.0) / 2


def _notch(cam, direction=1):
    cam.zoom_at(256.0, 256.0, math.exp(0.12 * direction), snap_raw=True)
    return cam.target


def test_a_discrete_notch_always_moves_at_least_one_pixel():
    # At 4x, one notch out is 3.55, which rounds back to 4 and would stall.
    cam = Camera(64, 64, 8.0)
    cam.set_quantum(1.0)
    cam.centre(512.0, 512.0)
    targets = [_notch(cam, -1) for _ in range(12)]
    assert targets == [7, 6, 5, 4, 3, 2, 1, 1, 1, 1, 1, 1]


def test_notches_reach_both_ends_without_stalling():
    cam = Camera(64, 64, 8.0)
    cam.set_quantum(1.0)
    cam.centre(512.0, 512.0)
    for _ in range(40):
        _notch(cam, 1)
    assert cam.target == 64.0
    for _ in range(80):
        _notch(cam, -1)
    assert cam.target == 1.0


def test_discrete_notches_are_evenly_sized():
    cam = Camera(64, 64, 8.0)
    cam.set_quantum(1.0)
    cam.centre(512.0, 512.0)
    targets = [cam.target] + [_notch(cam, 1) for _ in range(10)]
    ratios = [b / a for a, b in zip(targets, targets[1:])]
    assert all(1.05 < r < 1.25 for r in ratios), ratios


def test_fine_input_is_never_rounded_away():
    # Trackpad deltas must accumulate across frames, not each get snapped.
    cam = Camera(64, 64, 8.0)
    cam.set_quantum(1.0)
    cam.centre(512.0, 512.0)
    for _ in range(20):
        cam.zoom_at(256.0, 256.0, math.exp(0.01))
    assert cam.target > 8.5
