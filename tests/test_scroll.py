"""Scroll normalisation: one mouse notch and a trackpad flick must not teleport."""

import pytest

from screenbox._scroll import DISCRETE_THRESHOLD, normalise


def test_mouse_notch_in_pixels_is_one_notch():
    # A precise-scrolling mouse reports ~30 pixel-units for one notch.
    assert normalise(30.0, False) == (1.0, True)
    assert normalise(-30.0, False) == (-1.0, True)


def test_mouse_notch_one_direction_is_never_the_opposite():
    assert normalise(45.0, False)[0] > 0
    assert normalise(-0.4, False)[0] < 0


def test_trackpad_deltas_are_proportional():
    assert normalise(0.25, False) == (0.25, False)
    assert normalise(-0.75, False) == (-0.75, False)


def test_a_frame_can_never_exceed_one_notch():
    for total in (1.5, 2.9, 12.0, 500.0):
        step, _ = normalise(total, False)
        assert abs(step) <= 1.0


def test_burst_tail_is_dropped_while_locked():
    # The momentum after a notch keeps arriving; none of it should zoom.
    assert normalise(8.0, True) == (0.0, False)
    assert normalise(0.2, True) == (0.0, False)


def test_threshold_boundary():
    assert normalise(DISCRETE_THRESHOLD, False) == (1.0, True)
    assert normalise(DISCRETE_THRESHOLD - 0.01, False)[1] is False


def test_zero_is_a_no_op():
    assert normalise(0.0, False) == (0.0, False)
