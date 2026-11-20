"""Anti-aliased text for the chrome. Rendered at physical-pixel size so it stays
sharp on Retina, and cached per string so the status bar costs one blit."""

from __future__ import annotations

import ctypes
import os
from pathlib import Path

import sdl2
from sdl2 import sdlttf as ttf

_FALLBACK_FONTS = (
    "/System/Library/Fonts/SFNSMono.ttf",
    "/System/Library/Fonts/Menlo.ttc",
    "/Library/Fonts/JetBrainsMono-Regular.ttf",
)


def _font_path() -> bytes:
    asset = Path(__file__).parent / "assets" / "JetBrainsMono-Regular.ttf"
    if asset.exists():
        return str(asset).encode()
    for candidate in _FALLBACK_FONTS:
        if os.path.exists(candidate):
            return candidate.encode()
    raise RuntimeError(
        "screenbox could not find a monospace font; expected "
        f"{asset}"
    )


class TextRenderer:
    def __init__(self, renderer) -> None:
        self.ren = renderer
        self._fonts: dict[int, object] = {}
        self._tex: dict[tuple, tuple] = {}
        self._path = _font_path()

    # -- resources -------------------------------------------------------

    def _font(self, size: int):
        font = self._fonts.get(size)
        if font is None:
            font = ttf.TTF_OpenFont(self._path, size)
            if not font:
                raise RuntimeError(
                    f"could not open font at {size}px: {ttf.TTF_GetError().decode()}"
                )
            self._fonts[size] = font
        return font

    def line_height(self, size: int) -> int:
        return int(ttf.TTF_FontHeight(self._font(size)))

    def clear_cache(self) -> None:
        for tex, _, _ in self._tex.values():
            if tex:
                sdl2.SDL_DestroyTexture(tex)
        self._tex.clear()

    def close(self) -> None:
        self.clear_cache()
        for font in self._fonts.values():
            ttf.TTF_CloseFont(font)
        self._fonts.clear()

    # -- drawing ---------------------------------------------------------

    def _texture(self, s: str, size: int, color: tuple[int, int, int]):
        key = (s, size, color)
        hit = self._tex.get(key)
        if hit is not None:
            return hit

        if len(self._tex) >= 400:
            self.clear_cache()

        font = self._font(size)
        surface = ttf.TTF_RenderUTF8_Blended(font, s.encode(), sdl2.SDL_Color(*color, 255))
        if not surface:
            return (None, 0, 0)
        try:
            texture = sdl2.SDL_CreateTextureFromSurface(self.ren, surface)
            width = int(surface.contents.w)
            height = int(surface.contents.h)
        finally:
            sdl2.SDL_FreeSurface(surface)
        if texture:
            sdl2.SDL_SetTextureBlendMode(texture, sdl2.SDL_BLENDMODE_BLEND)
        result = (texture, width, height)
        self._tex[key] = result
        return result

    def width(self, s: str, size: int, color: tuple[int, int, int] = (255, 255, 255)) -> int:
        return self._texture(s, size, color)[1]

    def height(self, s: str, size: int, color: tuple[int, int, int] = (255, 255, 255)) -> int:
        return self._texture(s, size, color)[2]

    def draw(
        self,
        s: str,
        x: int,
        y: int,
        size: int,
        color: tuple[int, int, int],
        align: str = "left",
    ) -> int:
        texture, width, height = self._texture(s, size, color)
        if not texture:
            return width
        if align == "right":
            x -= width
        elif align == "center":
            x -= width // 2
        dst = sdl2.SDL_Rect(int(x), int(y), width, height)
        sdl2.SDL_RenderCopy(self.ren, texture, None, ctypes.byref(dst))
        return width
