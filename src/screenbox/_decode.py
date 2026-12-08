"""Decoding image files.

Decoding PNG and JPEG by hand is a project of its own, so this goes through
SDL_image — which already ships with `pysdl2-dll`, the same package that provides
SDL itself. That means a student can drop in a PNG or a JPEG from anywhere.

Everything comes back as 8-bit RGB, three bytes per pixel, row-major: the same
layout `Screen.save()` writes and `setframe()` accepts.
"""

from __future__ import annotations

import ctypes
import os

import sdl2
from sdl2 import sdlimage as img

_ready = False


def _init() -> None:
    global _ready
    if sdl2.SDL_WasInit(0) == 0 and sdl2.SDL_Init(0) != 0:
        raise RuntimeError(
            f"SDL could not start: {sdl2.SDL_GetError().decode(errors='replace')}"
        )
    if not _ready:
        if not img.IMG_Init(img.IMG_INIT_PNG | img.IMG_INIT_JPG):
            raise RuntimeError(
                "SDL_image could not start: "
                + img.IMG_GetError().decode(errors="replace")
            )
        _ready = True


def load_rgb(path) -> tuple[int, int, bytes]:
    """Read an image file as (width, height, rgb bytes)."""
    _init()
    surface = img.IMG_Load(os.fsencode(str(path)))
    if not surface:
        message = img.IMG_GetError().decode(errors="replace")
        if not os.path.exists(path):
            raise FileNotFoundError(f"no such image: {path}")
        raise RuntimeError(f"could not read {path}: {message}")

    try:
        converted = sdl2.SDL_ConvertSurfaceFormat(
            surface, sdl2.SDL_PIXELFORMAT_RGB24, 0
        )
        if not converted:
            raise RuntimeError(
                "could not convert the image: "
                + sdl2.SDL_GetError().decode(errors="replace")
            )
        try:
            width = converted.contents.w
            height = converted.contents.h
            pitch = converted.contents.pitch
            data = ctypes.string_at(converted.contents.pixels, pitch * height)
        finally:
            sdl2.SDL_FreeSurface(converted)
    finally:
        sdl2.SDL_FreeSurface(surface)

    stride = width * 3
    if pitch == stride:
        return width, height, data
    # Rows can be padded; copy them out so the caller sees a tight buffer.
    tight = bytearray(stride * height)
    for y in range(height):
        tight[y * stride : (y + 1) * stride] = data[y * pitch : y * pitch + stride]
    return width, height, bytes(tight)


def read_image(path, *, list: bool = False):
    """Read a PNG or JPEG into pixels.

    Two shapes, same picture:

    ``read_image(path)``
        ``(width, height, pixels)`` with ``pixels`` a bytearray of three bytes
        per pixel — red, green, blue — row by row. Pixel (x, y) starts at
        ``(y * width + x) * 3``. Cheap: a 640x360 photo is 0.7 MB.

    ``read_image(path, list=True)``
        ``(width, height, columns)`` with ``columns[x][y]`` an ``(r, g, b)``
        tuple, indexed the same way as ``setpixel(x, y)``. Readable, but every
        pixel is an object: the same photo costs ~20 MB, and a phone photo about
        a gigabyte. Use it for pictures small enough to think about.

    Nothing is scaled or cropped; the image comes back at its own size. Shrinking
    one — every Nth pixel, or averaging blocks — is a good first exercise.
    """
    width, height, rgb = load_rgb(path)
    if not list:
        return width, height, bytearray(rgb)

    stride = width * 3
    columns = []
    for x in range(width):
        column = []
        index = x * 3
        for _ in range(height):
            column.append((rgb[index], rgb[index + 1], rgb[index + 2]))
            index += stride
        columns.append(column)
    return width, height, columns
