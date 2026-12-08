"""read_image: raw pixels, the index formula, and fitting."""

import pytest

from screenbox import Screen, read_image
from screenbox._canvas import Canvas


def make_image(tmp_path, name, rows):
    """Write known pixels as a PNG with our own writer, and return the path."""
    height = len(rows)
    width = len(rows[0])
    canvas = Canvas(width, height, "rgb")
    for y, row in enumerate(rows):
        for x, colour in enumerate(row):
            canvas.setpixel(x, y, colour)
    return canvas.save(tmp_path / name)


def test_reads_raw_rgb_bytes_at_native_size(tmp_path):
    path = make_image(
        tmp_path,
        "exact",
        [
            [(255, 0, 0), (0, 255, 0)],
            [(0, 0, 255), (10, 20, 30)],
        ],
    )
    width, height, pixels = read_image(path)
    assert (width, height) == (2, 2)
    assert isinstance(pixels, bytearray)
    assert bytes(pixels) == bytes(
        [255, 0, 0, 0, 255, 0, 0, 0, 255, 10, 20, 30]
    )


def test_pixel_index_formula(tmp_path):
    path = make_image(tmp_path, "grid", [[(0, 0, 0)] * 3] * 2)
    width, height, pixels = read_image(path)
    # pixel (2, 1) is the last one: (y * width + x) * 3 == 15
    pixels[(1 * width + 2) * 3] = 99
    assert pixels[15] == 99
    assert len(pixels) == width * height * 3


def test_pixels_are_mutable_and_usable_as_a_frame(tmp_path):
    path = make_image(tmp_path, "flat", [[(10, 20, 30), (40, 50, 60)]])
    width, height, pixels = read_image(path)
    for i in range(0, len(pixels), 3):
        pixels[i] = pixels[i + 1] = pixels[i + 2] = 255

    screen = Screen(width, height, mode="rgb", view=False)
    screen.setframe(pixels)
    assert screen.getpixel(0, 0) == (255, 255, 255)
    assert screen.getpixel(1, 0) == (255, 255, 255)


def test_a_flat_frame_keeps_row_order(tmp_path):
    path = make_image(
        tmp_path,
        "square",
        [
            [(1, 1, 1), (2, 2, 2)],
            [(3, 3, 3), (4, 4, 4)],
        ],
    )
    width, height, pixels = read_image(path)
    screen = Screen(width, height, mode="rgb", view=False)
    screen.setframe(pixels)
    assert screen.getpixel(0, 0) == (1, 1, 1)
    assert screen.getpixel(1, 0) == (2, 2, 2)
    assert screen.getpixel(0, 1) == (3, 3, 3)
    assert screen.getpixel(1, 1) == (4, 4, 4)


def test_missing_file_says_so(tmp_path):
    with pytest.raises(FileNotFoundError):
        read_image(tmp_path / "nope.png")


def test_something_that_is_not_an_image_raises(tmp_path):
    bogus = tmp_path / "not-really.png"
    bogus.write_bytes(b"this is not a png")
    with pytest.raises(RuntimeError):
        read_image(bogus)


def test_reading_a_png_we_wrote_ourselves(tmp_path):
    screen = Screen(2, 2, mode="rgb", view=False)
    screen.setpixel(0, 0, (1, 2, 3))
    screen.setpixel(1, 1, (250, 251, 252))
    path = screen.save(tmp_path / "roundtrip")
    width, height, pixels = read_image(path)
    assert (width, height) == (2, 2)
    assert bytes(pixels[0:3]) == bytes([1, 2, 3])
    assert bytes(pixels[9:12]) == bytes([250, 251, 252])


def test_list_is_indexed_x_then_y(tmp_path):
    path = make_image(
        tmp_path,
        "grid2",
        [
            [(1, 1, 1), (2, 2, 2)],
            [(3, 3, 3), (4, 4, 4)],
        ],
    )
    width, height, columns = read_image(path, list=True)
    assert (width, height) == (2, 2)
    assert columns[0][0] == (1, 1, 1)
    assert columns[1][0] == (2, 2, 2)
    assert columns[0][1] == (3, 3, 3)
    assert columns[1][1] == (4, 4, 4)


def test_columns_and_bytes_are_the_same_picture(tmp_path):
    path = make_image(
        tmp_path,
        "both",
        [[(255, 0, 0), (0, 255, 0)], [(0, 0, 255), (9, 8, 7)]],
    )
    width, height, pixels = read_image(path)
    _, _, columns = read_image(path, list=True)
    for x in range(width):
        for y in range(height):
            i = (y * width + x) * 3
            assert columns[x][y] == (pixels[i], pixels[i + 1], pixels[i + 2])


def test_columns_round_trip_through_setframe(tmp_path):
    path = make_image(tmp_path, "rt", [[(1, 2, 3), (4, 5, 6)], [(7, 8, 9), (10, 11, 12)]])
    width, height, columns = read_image(path, list=True)
    screen = Screen(width, height, mode="rgb", view=False)
    screen.setframe(columns)
    assert screen.frame(list=True) == columns
