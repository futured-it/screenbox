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


def read_image(path) -> tuple[int, int, bytearray]:
    """Read a PNG or JPEG into raw pixels.

    Returns ``(width, height, pixels)``, where ``pixels`` is a bytearray with
    three bytes per pixel — red, green, blue — going row by row. Pixel (x, y)
    starts at ``(y * width + x) * 3``.

    The image comes back at its own size; nothing is scaled or cropped. A phone
    photo is therefore tens of millions of bytes, which is exactly why shrinking
    one is a good first exercise.
    """
    width, height, rgb = load_rgb(path)
    return width, height, bytearray(rgb)
