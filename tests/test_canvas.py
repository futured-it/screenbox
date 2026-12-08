from screenbox._canvas import Canvas


def canvas() -> Canvas:
    return Canvas(8, 4)


def test_starts_black():
    c = canvas()
    assert c.getpixel(0, 0) == 0
    assert c.to_ascii() == "\n".join(["." * 8] * 4)


def test_setpixel_and_getpixel():
    c = canvas()
    c.setpixel(1, 2, 1)
    assert c.getpixel(1, 2) == 1
    assert c.getpixel(2, 2) == 0
    assert sum(c.frame()) == 1


def test_setpixel_truthiness():
    c = canvas()
    for value in (1, True, 255, 0.5):
        c.clear()
        c.setpixel(0, 0, value)
        assert c.getpixel(0, 0) == 1, value
    for value in (0, False, None, 0.0):
        c.clear()
        c.setpixel(0, 0, value)
        assert c.getpixel(0, 0) == 0, value


def test_out_of_bounds_writes_clip_silently():
    c = canvas()
    for x, y in [(-1, 0), (0, -1), (8, 0), (0, 4), (-5, -5), (100, 100)]:
        c.setpixel(x, y, 1)
    assert c.clipped == 6
    assert sum(c.frame()) == 0


def test_float_coordinates_truncate():
    c = canvas()
    c.setpixel(2.9, 1.9, 1)
    assert c.getpixel(2, 1) == 1


def test_getpixel_out_of_bounds_raises():
    c = canvas()
    for x, y in [(-1, 0), (0, -1), (8, 0), (0, 4)]:
        try:
            c.getpixel(x, y)
        except IndexError:
            pass
        else:
            raise AssertionError(f"({x}, {y}) should raise")


def test_clear():
    c = canvas()
    c.clear(1)
    assert sum(c.frame()) == 32
    c.clear()
    assert sum(c.frame()) == 0


def test_setframe_from_columns():
    c = canvas()
    columns = [[0] * 4 for _ in range(8)]
    columns[2][1] = 1          # frame[x][y], same order as setpixel
    columns[7][3] = 1
    c.setframe(columns)
    assert c.frame(list=True) == columns
    assert c.getpixel(2, 1) == 1
    assert c.getpixel(7, 3) == 1


def test_setframe_from_flat():
    c = canvas()
    flat = bytearray(32)
    flat[2 + 1 * 8] = 1
    c.setframe(flat)
    assert c.getpixel(2, 1) == 1
    assert sum(c.frame()) == 1


def test_setframe_rejects_wrong_shapes():
    c = canvas()
    for bad in (
        [[0] * 8 for _ in range(3)],          # too few rows
        [[0] * 8 for _ in range(5)],          # too many rows
        [[0] * 7 for _ in range(4)],          # short row
        bytearray(31),                        # short flat frame
        "not a frame",
    ):
        try:
            c.setframe(bad)
        except (ValueError, TypeError):
            pass
        else:
            raise AssertionError(f"{bad!r} should be rejected")


def test_bad_dimensions():
    for w, h in [(0, 4), (4, 0), (-1, 4)]:
        try:
            Canvas(w, h)
        except ValueError:
            pass
        else:
            raise AssertionError(f"{w}x{h} should be rejected")


def test_frame_bytes_round_trip_through_setframe():
    c = canvas()
    c.setpixel(0, 0, 1)
    c.setpixel(7, 3, 1)
    flat = c.frame()
    assert isinstance(flat, bytearray)
    assert len(flat) == 8 * 4
    other = canvas()
    other.setframe(flat)
    assert other.frame(list=True) == c.frame(list=True)


def test_frame_bytes_are_zero_and_one_for_mono():
    c = canvas()
    c.clear(1)
    assert set(c.frame()) == {1}
    c.clear(0)
    assert set(c.frame()) == {0}
