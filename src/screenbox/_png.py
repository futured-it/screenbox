"""A tiny PNG writer.

No Pillow, no ImageMagick, no dependency: a PNG is a signature, three chunks and
a zlib stream, and every Python install ships zlib. Images are written as 8-bit
RGB with no alpha, because a screen has no transparency — every pixel is fully
opaque.
"""

from __future__ import annotations

import struct
import zlib
from pathlib import Path

_SIGNATURE = b"\x89PNG\r\n\x1a\n"


def _chunk(tag: bytes, data: bytes) -> bytes:
    return (
        struct.pack(">I", len(data))
        + tag
        + data
        + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
    )


def png_path(path) -> Path:
    """``"drawing"`` -> ``drawing.png``; an explicit name is left alone."""
    p = Path(path)
    return p if p.suffix else p.with_suffix(".png")


def write_png(path, width: int, height: int, rgb: bytes) -> Path:
    """Write ``rgb`` (three bytes per pixel, row-major) as a PNG. Returns the path."""
    expected = width * height * 3
    if len(rgb) != expected:
        raise ValueError(f"expected {expected} bytes of rgb, got {len(rgb)}")

    raw = bytearray()
    stride = width * 3
    for y in range(height):
        raw.append(0)                       # filter type 0: none
        raw += rgb[y * stride : (y + 1) * stride]

    png = _SIGNATURE
    png += _chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
    png += _chunk(b"IDAT", zlib.compress(bytes(raw), 9))
    png += _chunk(b"IEND", b"")

    out = png_path(path)
    out.write_bytes(png)
    return out


def upscale_rgb(rgb: bytes, width: int, height: int, factor: int) -> bytes:
    """Nearest-neighbour blow-up, so a saved screen can look like the window."""
    out = bytearray()
    stride = width * 3
    for y in range(height):
        row = rgb[y * stride : (y + 1) * stride]
        wide = bytearray()
        for x in range(width):
            wide += row[x * 3 : x * 3 + 3] * factor
        out += wide * factor
    return bytes(out)
