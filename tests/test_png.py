"""Saving: real PNGs, exact pixels, optional blow-up."""

import struct
import zlib
from pathlib import Path

import pytest

from screenbox import Screen
from screenbox._canvas import Canvas
from screenbox._png import png_path, upscale_rgb, write_png


def read_png(path):
    """A minimal decoder: enough to prove the file is a valid 8-bit RGB PNG."""
    data = Path(path).read_bytes()
    assert data[:8] == b"\x89PNG\r\n\x1a\n", "not a PNG"
    pos = 8
    idat = b""
    width = height = None
    while pos < len(data):
        length = struct.unpack(">I", data[pos : pos + 4])[0]
        tag = data[pos + 4 : pos + 8]
        body = data[pos + 8 : pos + 8 + length]
        if tag == b"IHDR":
            width, height, depth, colour_type = struct.unpack(">IIBB", body[:10])
            assert depth == 8, depth
            assert colour_type == 2, "expected 8-bit RGB"
        elif tag == b"IDAT":
            idat += body
        pos += length + 12
    raw = zlib.decompress(idat)
    stride = width * 3
    rows = []
    for y in range(height):
        base = y * (stride + 1)
        assert raw[base] == 0, "only filter type 0 is written"
        rows.append(raw[base + 1 : base + 1 + stride])
    return width, height, rows


def test_mono_saves_exact_black_and_white(tmp_path):
    c = Canvas(2, 2)
    c.setpixel(1, 0, 1)
    path = c.save(tmp_path / "mono")
    assert path.name == "mono.png" and path.exists()
    w, h, rows = read_png(path)
    assert (w, h) == (2, 2)
    assert rows[0] == bytes([0, 0, 0, 255, 255, 255])
    assert rows[1] == bytes([0, 0, 0, 0, 0, 0])


def test_gray_saves_each_level(tmp_path):
    c = Canvas(3, 1, "gray")
    for x, v in enumerate((0, 128, 255)):
        c.setpixel(x, 0, v)
    _, _, rows = read_png(c.save(tmp_path / "g.png"))
    assert rows[0] == bytes([0, 0, 0, 128, 128, 128, 255, 255, 255])


def test_rgb_keeps_channel_order(tmp_path):
    c = Canvas(2, 1, "rgb")
    c.setpixel(0, 0, (255, 128, 0))
    c.setpixel(1, 0, (1, 2, 3))
    _, _, rows = read_png(c.save(tmp_path / "rgb.png"))
    assert rows[0] == bytes([255, 128, 0, 1, 2, 3])


def test_scale_blows_up_with_hard_edges(tmp_path):
    c = Canvas(2, 1, "rgb")
    c.setpixel(0, 0, (10, 20, 30))
    c.setpixel(1, 0, (40, 50, 60))
    w, h, rows = read_png(c.save(tmp_path / "big.png", scale=3))
    assert (w, h) == (6, 3)
    expected = bytes([10, 20, 30] * 3 + [40, 50, 60] * 3)
    assert rows[0] == expected
    assert rows[2] == expected


def test_suffix_is_added_only_when_missing():
    assert png_path("drawing").name == "drawing.png"
    assert png_path("drawing.png").name == "drawing.png"
    assert png_path("out/final").name == "final.png"


def test_scale_must_be_a_positive_whole_number():
    c = Canvas(1, 1)
    with pytest.raises(ValueError):
        c.save("/tmp/nope.png", scale=0)
    with pytest.raises(ValueError):
        c.save("/tmp/nope.png", scale=1.5)


def test_wrong_buffer_length_is_rejected():
    with pytest.raises(ValueError):
        write_png("/tmp/nope.png", 2, 2, bytes(11))


def test_upscale_is_nearest_neighbour():
    rgb = bytes([1, 2, 3, 4, 5, 6])
    assert upscale_rgb(rgb, 2, 1, 2) == bytes(
        [1, 2, 3] * 2 + [4, 5, 6] * 2 + [1, 2, 3] * 2 + [4, 5, 6] * 2
    )


def test_screen_save_works_headless(tmp_path):
    s = Screen(4, 2, mode="rgb", view=False)
    for x in range(4):
        s.setpixel(x, 1, (x * 60, 0, 0))
    path = s.save(tmp_path / "screen")
    w, h, rows = read_png(path)
    assert (w, h) == (4, 2)
    assert rows[1] == bytes([0, 0, 0, 60, 0, 0, 120, 0, 0, 180, 0, 0])
