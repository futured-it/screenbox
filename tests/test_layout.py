"""The geometry that makes Retina and fractional zoom behave."""

from screenbox._camera import Camera
from screenbox._layout import compute, hit_test


def test_default_view_is_exact():
    # A 64x64 canvas at 8 point-pixels, on a 512x542 point 1x window.
    L = compute(64, 64, 8.0, 0.0, 0.0, 512, 542, 1.0)
    assert L.bar == 30
    assert L.area_h == 512
    assert L.scale == 8.0
    assert (L.x, L.y, L.w, L.h) == (0, 0, 512, 512)


def test_retina_doubles_everything_but_points_stay_points():
    L = compute(64, 64, 8.0, 0.0, 0.0, 1024, 1084, 2.0)
    assert L.bar == 60
    assert L.area_h == 1024
    assert L.scale == 16.0
    assert (L.x, L.y, L.w, L.h) == (0, 0, 1024, 1024)


def test_fractional_zoom_keeps_its_fraction_and_centres_the_rect():
    # Mid-animation the scale is fractional; the rect is what gets rounded.
    L = compute(64, 64, 2.6, 0.0, 0.0, 512, 542, 1.0)
    assert L.scale == 2.6
    assert L.w == 166
    assert L.x == (512 - 166) // 2
    assert L.y == (512 - 166) // 2


def test_zoom_below_one_physical_pixel_still_draws_something():
    L = compute(64, 64, 0.2, 0.0, 0.0, 200, 200, 1.0)
    assert L.scale == 0.2
    assert L.w == 13


def test_panning_clamps_instead_of_scrolling_away():
    # Zoomed in far past the window: the canvas must stay flush, never gap.
    L = compute(64, 64, 16.0, -10000.0, -10000.0, 512, 542, 1.0)
    assert L.x == 512 - 1024
    assert L.y == 512 - 1024
    L = compute(64, 64, 16.0, 10000.0, 10000.0, 512, 542, 1.0)
    assert L.x == 0
    assert L.y == 0


def test_hit_test_maps_cursor_to_pixel():
    L = compute(64, 64, 8.0, 0.0, 0.0, 512, 542, 1.0)
    assert hit_test(L, 0, 0) == (0, 0)
    assert hit_test(L, 7.9, 7.9) == (0, 0)
    assert hit_test(L, 8, 8) == (1, 1)
    assert hit_test(L, 511, 511) == (63, 63)


def test_hit_test_ignores_the_status_bar_and_the_void():
    L = compute(32, 32, 4.0, 0.0, 0.0, 512, 542, 1.0)
    # Canvas is 128x128, centred.
    assert L.x == 192 and L.y == 192
    assert hit_test(L, 191, 200) is None     # left of the canvas
    assert hit_test(L, 200, 191) is None     # above
    assert hit_test(L, 200, 321) is None     # below
    assert hit_test(L, 200, 530) is None     # in the status bar
    assert hit_test(L, 200, 200) == (2, 2)


def test_hit_test_never_returns_an_index_outside_the_canvas():
    # Float rounding can put the last column one pixel past the edge at dpi 2.
    L = compute(64, 64, 8.0, 0.0, 0.0, 1024, 1084, 2.0)
    assert hit_test(L, 1023, 1023) == (63, 63)


def _zoom_frames(canvas=64, start=12.0, factor=1.45, dpi=1.0, out=512):
    cam = Camera(canvas, canvas, start)
    cam.set_quantum(1.0 / dpi)
    cam.centre(out, out)
    cam.zoom_at(out * 0.6, out * 0.4, factor)
    frames = []
    for _ in range(60):
        cam.update(1 / 60)
        cam.clamp(out, out)
        L = compute(canvas, canvas, cam.zoom, cam.ox, cam.oy, out, out, dpi)
        frames.append((L.x, L.x + L.w, L.w, L.scale))
        if cam.settled:
            break
    return frames


def test_zoom_animation_never_moves_backwards():
    """The twitch: a snapped texel size made the canvas jump, sometimes inwards."""
    frames = _zoom_frames()
    left = [f[0] for f in frames]
    right = [f[1] for f in frames]
    width = [f[2] for f in frames]
    assert all(b <= a for a, b in zip(left, left[1:])), "left edge moved right"
    assert all(b >= a for a, b in zip(right, right[1:])), "right edge moved left"
    assert all(b >= a for a, b in zip(width, width[1:])), "canvas shrank while zooming in"


def test_zoom_animation_changes_size_in_similar_steps():
    """No 64-pixel jumps: every frame moves the edges a comparable amount."""
    frames = _zoom_frames()
    steps = [abs(b - a) for a, b in zip([f[0] for f in frames], [f[0] for f in frames][1:])]
    biggest = max(steps)
    first_small = next(i for i, s in enumerate(steps) if s <= 3)
    # Once the easing has slowed down it must stay slow; a jump after that would
    # mean the size is snapping rather than scaling.
    assert max(steps[first_small:]) <= 3, f"jump after settling down: {steps}"


def test_settled_zoom_finishes_on_whole_physical_pixels():
    frames = _zoom_frames()
    assert frames[-1][3] == round(frames[-1][3]), "settled on a fractional texel size"
